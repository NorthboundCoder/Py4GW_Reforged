"""Bounded Guardian queue using the existing modular compiler and BT helpers.

Initial group: the four opening Prophecies missions. Routes remain owned by
json/modular; this widget owns selection, party preparation and retries.
No core changes or AU3 runtime dependency. Followers use existing Messaging
and multibox helpers. Default retry budget is three after the initial attempt.
Previously earned mission/bonus targets are skipped unless replay is enabled;
replays are not claimed as newly earned rewards. Live injected verification is still required.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from typing import Protocol
from typing import cast

import PyImGui
import PySystem

from Py4GWCoreLib import GLOBAL_CACHE
from Py4GWCoreLib import Agent
from Py4GWCoreLib import AgentArray
from Py4GWCoreLib import ImGui
from Py4GWCoreLib import Inventory
from Py4GWCoreLib import Map
from Py4GWCoreLib import ModelID
from Py4GWCoreLib import Party
from Py4GWCoreLib import Player
from Py4GWCoreLib import Range
from Py4GWCoreLib import SharedCommandType
from Py4GWCoreLib.BottingTree import BottingTree
from Py4GWCoreLib.GlobalCache.shared_memory_src.AccountStruct import AccountStruct
from Py4GWCoreLib.modular import JsonBTCompilerContext
from Py4GWCoreLib.modular import compile_recipe_step_to_bt
from Py4GWCoreLib.modular import load_recipe
from Py4GWCoreLib.modular.domain.target_registry import get_named_agent_target
from Py4GWCoreLib.modular.hero_setup import get_team_by_priority
from Py4GWCoreLib.modular.hero_setup_ui import draw_team_configuration_window
from Py4GWCoreLib.modular.hero_setup_ui import toggle_team_configuration_window
from Py4GWCoreLib.modular.ui_scope import disabled_scope
from Py4GWCoreLib.modular.ui_scope import tab_bar_scope
from Py4GWCoreLib.modular.ui_scope import tab_item_scope
from Py4GWCoreLib.modular.ui_scope import window_scope
from Py4GWCoreLib.native_src.context.WorldContext import WorldContext
from Py4GWCoreLib.py4gwcorelib_src.BehaviorTree import BehaviorTree
from Py4GWCoreLib.py4gwcorelib_src.Settings import Settings
from Py4GWCoreLib.routines_src.BehaviourTrees import BT
from Py4GWCoreLib.routines_src.behaviourtrees_src.botting_consumables import consumable_specs

MODULE_NAME = "Legendary Guardian BT"
MODULE_ICON = "Assets/Textures/Module_Icons/Legendary Guardian.png"
MODULE_DESCRIPTION = "BT mission queue: first four Prophecies missions, solo heroes or leader-controlled multibox."
MODULE_TAGS = ["Prophecies", "Missions", "BT", "Multibox"]
SETTINGS_DOCUMENT = "Widgets/Automation/LegendaryGuardianBT.ini"


@dataclass(frozen=True)
class Mission:
    title: str
    outpost: int
    destination: int
    recipe: str
    capacity: int = 4
    required_heroes: tuple[int, ...] = ()


MISSIONS: tuple[Mission, ...] = (
    Mission("The Great Northern Wall", 28, 29, "missions/prophecies/the_great_northern_wall.json"),
    Mission("Fort Ranik", 29, 135, "missions/prophecies/fort_ranik.json"),
    Mission("Ruins of Surmia", 30, 32, "missions/prophecies/ruins_of_surmia.json"),
    Mission("Nolani Academy", 32, 134, "missions/prophecies/nolani_academy.json"),
)


@dataclass(frozen=True)
class ArmorStop:
    route: str
    label: str
    model_id: int
    anchor: tuple[float, float]


# Wreckage anchors are distinct from route endpoints (leggau g_a_MsnGwPieces).
GNW_ARMOR_STOPS: tuple[ArmorStop, ...] = (
    ArmorStop("West Patrol", "Crest", ModelID.Kilhn_Testibries_Crest.value, (-11343, 6726)),
    ArmorStop("East Patrol", "Cuisse", ModelID.Kilhn_Testibries_Cuisse.value, (-5219, 7776)),
    ArmorStop("North Patrol", "Greaves", ModelID.Kilhn_Testibries_Greaves.value, (-7902, 14187)),
    ArmorStop("To Bonfire", "Pauldron", ModelID.Kilhn_Testibries_Pauldron.value, (-2337, 19004)),
)


@dataclass(frozen=True)
class FortPart:
    label: str
    objective_id: int
    source_route: str
    return_route: str
    anchor: tuple[float, float]


# IDs, objective IDs and anchors from ZaishenRunner/Missions/FortRanik.au3.
FORT_PARTS: tuple[FortPart, ...] = (
    FortPart("Restraining Bolt", 265, "Path 4", "Path 5", (3998, 18024)),
    FortPart("Release Lever", 267, "Path 6", "Path 5A", (4460, 14979)),
    FortPart("Arming Crank", 266, "Path 7", "Path 8", (2686, 12879)),
)


class _ServiceHost(Protocol):
    def AddServiceTree(self, name: str, subtree_or_builder: object) -> None: ...


class _HeroFlags(Protocol):
    def IsHeroFlagged(self, hero_party_number: int) -> bool: ...
    def GetHeroAgentIDByPartyPosition(self, hero_position: int) -> int: ...
    def FlagHero(self, agent_id: int, x: float, y: float) -> None: ...
    def UnflagHero(self, hero_position: int) -> None: ...


class _PlayerActions(Protocol):
    def ChangeTarget(self, agent_id: int) -> None: ...
    def Interact(self, agent_id: int, call_target: bool = False) -> None: ...


class _PartyNames(Protocol):
    def GetPlayerNameByLoginNumber(self, login_number: int) -> str: ...


class _InventoryCounts(Protocol):
    def GetModelCount(self, model_id: int) -> int: ...


class _EscapeControls(Protocol):
    def SetCombatEnabled(self, enabled: bool) -> bool: ...

    def SetLootingEnabled(self, enabled: bool) -> bool: ...


class _LootControls(Protocol):
    def IsLootingEnabled(self) -> bool: ...

    def SetLootingEnabled(self, enabled: bool) -> bool: ...


def bitmap_contains(words: Sequence[int], map_id: int) -> bool:
    index, bit = divmod(map_id, 32)
    return 0 <= index < len(words) and bool(int(words[index]) & (1 << bit))


def party_counts(mission: Mission, multibox: bool) -> tuple[int, int]:
    heroes = len(mission.required_heroes) if multibox else mission.capacity - 1
    return mission.capacity - heroes, heroes


def _ready() -> bool:
    return bool(Map.IsMapReady() and Party.IsPartyLoaded() and Player.IsPlayerLoaded())


def _accounts() -> dict[str, AccountStruct]:
    return {str(account.AccountEmail): account for account in GLOBAL_CACHE.ShMem.GetAllAccountData()}


def _local_rewards(mission: Mission, hard_mode: bool) -> tuple[bool, bool]:
    completed = Player.GetMissionsCompletedHM() if hard_mode else Player.GetMissionsCompleted()
    bonus = Player.GetMissionsBonusCompletedHM() if hard_mode else Player.GetMissionsBonusCompleted()
    return bitmap_contains(completed, mission.outpost), bitmap_contains(bonus, mission.outpost)


def _account_rewards(account: AccountStruct, mission: Mission, hard_mode: bool) -> tuple[bool, bool]:
    data = account.MissionData
    completed = data.HardModeCompleted if hard_mode else data.NormalModeCompleted
    bonus = data.HardModeBonus if hard_mode else data.NormalModeBonus
    return bitmap_contains(completed, mission.outpost), bitmap_contains(bonus, mission.outpost)


def _action(name: str, callback: Callable[[], None]) -> BehaviorTree.Node:
    def run() -> BehaviorTree.NodeState:
        callback()
        return BehaviorTree.NodeState.SUCCESS

    return BehaviorTree.ActionNode(name=name, action_fn=run)


class Guardian:
    def __init__(self) -> None:
        self.settings = Settings(SETTINGS_DOCUMENT, "account")
        self.multibox = self.settings.get_bool("Run", "multibox", True)
        self.hard_mode = self.settings.get_bool("Run", "hard_mode", False)
        self.replay_completed = self.settings.get_bool("Run", "replay_completed", False)
        self.settings_open = False
        self.use_consets = self.settings.get_bool("Cons", "use_consets", False)
        self.use_compass = self.settings.get_bool("Cons", "use_compass", False)
        self.use_rations = self.settings.get_bool("Cons", "use_rations", False)
        self.allow_single_use = self.settings.get_bool("Cons", "allow_single_use", False)
        self.consets_allowed = False
        self.exploration_attempted: set[int] = set()
        self.replaying_completed = False
        self.retries = max(0, min(20, self.settings.get_int("Run", "retries", 3)))
        self.timeout_minutes = max(5, min(180, self.settings.get_int("Run", "timeout_minutes", 45)))
        self.selected = [self.settings.get_bool("Missions", str(m.outpost), True) for m in MISSIONS]
        self.running = False
        self.paused = False
        self.status = "Ready. Start in an outpost on the leader account."
        self.step = ""
        self.step_number = 0
        self.step_started = 0.0
        self.history: list[str] = []
        self.tree: BottingTree | None = None
        self.queue: list[Mission] = []
        self.index = 0
        self.attempt = 0
        self.phase = "idle"
        self.outcome = ""
        self.expected_accounts: set[str] = set()
        self.waiting_disconnect = False
        self.resume_attempt = False
        self.advance_after_recovery = False
        self.resign_sent = False
        self.return_sent_at = 0.0
        self.recovery_started = 0.0
        self.attempt_started = 0.0
        self.cinematic_started: float | None = None
        self.cinematic_elapsed = 0.0
        self.fort_looting_before_delivery: bool | None = None
        self.fort_carried_part = ""
        self.nolani_tome_verified = False
        self.nolani_bonus_verified = False
        self.nolani_rendezvous = False
        self.nolani_delivery_objectives: dict[int, int] = {}
        self.nolani_bonus_before_delivery = False
        self.nolani_looting_before: bool | None = None
        self.gnw_scouted = False
        self.owned_hero_flags: list[int] = []
        self.ignored_foes: set[int] = set()
        self.mission_error = ""
        self.pause_started = 0.0
        self.steps_done = 0
        self.steps_total = 0
        self.request_start = False
        self.request_stop = False

    def save(self) -> None:
        for key, value in (
            ("multibox", self.multibox),
            ("hard_mode", self.hard_mode),
            ("replay_completed", self.replay_completed),
            ("retries", self.retries),
            ("timeout_minutes", self.timeout_minutes),
        ):
            self.settings.set("Run", key, value)
        for key, value in (
            ("use_consets", self.use_consets),
            ("use_compass", self.use_compass),
            ("use_rations", self.use_rations),
            ("allow_single_use", self.allow_single_use),
        ):
            self.settings.set("Cons", key, value)
        for mission, selected in zip(MISSIONS, self.selected, strict=False):
            self.settings.set("Missions", str(mission.outpost), selected)

    def log(self, text: str) -> None:
        self.status = text
        self.history.append(text)
        self.history = self.history[-12:]
        PySystem.Console.Log(MODULE_NAME, text, PySystem.Console.MessageType.Info)

    def setup_status(self, text: str) -> None:
        self.step = text
        self.log(text)

    def step_context(self) -> str:
        if not _ready():
            return "map/player not ready"
        x, y = Player.GetXY()
        target = int(Player.GetTargetID() or 0)
        name = Agent.GetNameByID(target) if target > 0 and Agent.IsValid(target) else ""
        return f"map={Map.GetMapID()}, pos=({x:.0f}, {y:.0f}), target={target} {name!r}"

    def begin_step(self, number: int, title: str) -> None:
        self.step_number = number
        self.steps_done = number - 1
        self.step = title
        self.step_started = time.monotonic()
        self.log(f"START step {number}/{self.steps_total}: {title}; {self.step_context()}")

    def finish_step(self, number: int, title: str) -> None:
        self.steps_done = number
        elapsed = time.monotonic() - self.step_started
        self.log(f"DONE step {number}/{self.steps_total}: {title}; elapsed={elapsed:.1f}s; {self.step_context()}")

    def accounts_at_outpost(self, *, leader_only: bool = False) -> bool:
        if not _ready() or not Map.IsOutpost():
            return False
        target = (Map.GetMapID(), int(Map.GetRegion()[0]), Map.GetDistrict(), int(Map.GetLanguage()[0]))
        accounts = _accounts()
        recipients = {str(Player.GetAccountEmail())} if leader_only else self.expected_accounts
        if not recipients:
            return False
        for email in recipients:
            if email not in accounts:
                return False
            published_map = accounts[email].AgentData.Map
            if (published_map.MapID, published_map.Region, published_map.District, published_map.Language) != target:
                return False
        return True

    def gnw_armor_step(self, stop: ArmorStop, anchor: tuple[float, float]) -> BehaviorTree.Node:
        def build(_node: BehaviorTree.Node) -> BehaviorTree:
            inventory = cast(_InventoryCounts, Inventory)
            if inventory.GetModelCount(stop.model_id) > 0:
                self.log(f"GNW bonus: {stop.label} already in the leader's inventory.")
                return BehaviorTree(BehaviorTree.SucceederNode())
            selected: dict[str, int] = {"gadget_id": 0}

            def find_wreckage() -> BehaviorTree.NodeState:
                if not _ready() or not Map.IsExplorable() or Map.GetMapID() != 28:
                    return BehaviorTree.NodeState.RUNNING
                candidates: list[tuple[float, int]] = []
                for agent_id in AgentArray.GetGadgetArray():
                    x, y = Agent.GetXY(agent_id)
                    distance_sq = (x - anchor[0]) ** 2 + (y - anchor[1]) ** 2
                    if distance_sq <= 700**2 and Agent.GetNameByID(agent_id).strip().casefold() == "wreckage":
                        candidates.append((distance_sq, agent_id))
                for _distance, agent_id in sorted(candidates):
                    gadget_id = Agent.GetGadgetID(agent_id)
                    if gadget_id > 0:
                        selected["gadget_id"] = gadget_id
                        self.log(f"GNW {stop.label}: verified Wreckage agent={agent_id}, gadget={gadget_id}.")
                        return BehaviorTree.NodeState.SUCCESS
                return BehaviorTree.NodeState.RUNNING

            def ground_piece() -> bool:
                return any(
                    self.distance(Agent.GetXY(agent), anchor) <= 900
                    and GLOBAL_CACHE.Item.GetModelID(Agent.GetItemAgentItemID(agent)) == stop.model_id
                    for agent in AgentArray.GetItemArray()
                )

            def open_wreckage(_node: BehaviorTree.Node) -> BehaviorTree:
                return BT.Agents.MoveAndInteractWithGadget(
                    gadget_id=selected["gadget_id"],
                    pos=anchor,
                    search_distance=700,
                    interaction_count=1,
                    interaction_interval_ms=750,
                    timeout_ms=30000,
                    multi_account=False,
                    log=True,
                )

            return BehaviorTree(
                BehaviorTree.SequenceNode(
                    name=f"GNW {stop.label}",
                    children=[
                        _action(
                            "FindWreckage",
                            lambda: self.setup_status(
                                f"GNW bonus: finding Wreckage for {stop.label}; anchor={anchor}, player={Player.GetXY()}."
                            ),
                        ),
                        BehaviorTree.ChoiceNode(
                            name="Existing armor drop or open Wreckage",
                            children=[
                                BehaviorTree.ConditionNode(condition_fn=ground_piece),
                                BehaviorTree.SequenceNode(
                                    children=[
                                        BehaviorTree.WaitUntilNode(
                                            name=f"Find{stop.label}Wreckage",
                                            condition_fn=find_wreckage,
                                            timeout_ms=30000,
                                            throttle_interval_ms=250,
                                        ),
                                        BehaviorTree.SubtreeNode(name="OpenVerifiedWreckage", subtree_fn=open_wreckage),
                                    ]
                                ),
                            ],
                        ),
                        BT.Items.PickupGroundItemByModelID(
                            model_ids=stop.model_id,
                            max_distance=900,
                            timeout_ms=30000,
                            allow_unassigned=True,
                            log=True,
                        ).root,
                        # Disappearance of an item agent alone does not prove
                        # this account received it. Confirm the inventory model.
                        BehaviorTree.WaitUntilNode(
                            name=f"Verify{stop.label}InInventory",
                            condition_fn=lambda: (
                                BehaviorTree.NodeState.SUCCESS
                                if inventory.GetModelCount(stop.model_id) > 0
                                else BehaviorTree.NodeState.RUNNING
                            ),
                            timeout_ms=10000,
                            throttle_interval_ms=250,
                        ),
                        _action(
                            "ArmorCollected",
                            lambda: self.log(f"GNW bonus: confirmed {stop.label} in the leader's inventory."),
                        ),
                    ],
                )
            )

        return BehaviorTree.SelectorNode(
            name=f"Collect GNW {stop.label}",
            children=[
                BehaviorTree.SubtreeNode(name=f"{stop.label} attempt {i+1}/4", subtree_fn=build) for i in range(4)
            ],
        )

    def verify_gnw_armor(self) -> BehaviorTree.NodeState:
        inventory = cast(_InventoryCounts, Inventory)
        missing = [stop.label for stop in GNW_ARMOR_STOPS if inventory.GetModelCount(stop.model_id) <= 0]
        if missing:
            self.log(f"GNW bonus incomplete; missing {', '.join(missing)}. Not proceeding to Kilnn.")
            return BehaviorTree.NodeState.FAILURE
        self.log("GNW bonus: all four distinct armor pieces verified before visiting Kilnn.")
        return BehaviorTree.NodeState.SUCCESS

    @staticmethod
    def fort_objective(objective_id: int, map_id: int = 29) -> int:
        if not _ready() or Map.GetMapID() != map_id or not Map.IsExplorable() or Map.IsInCinematic():
            return -1
        context = WorldContext.get_context()
        if context is not None:
            for objective in context.mission_objectives or []:
                if objective.objective_id == objective_id:
                    # Current native quest bindings also use bit 0x2 for completion.
                    return 1 if objective.type & 2 else 0
        return -1

    def active_time(self) -> float:
        return time.monotonic() - self.cinematic_elapsed

    def foes_near(self, point: tuple[float, float], radius: float) -> list[int]:
        return [
            agent
            for agent in AgentArray.GetEnemyArray()
            if Agent.IsAlive(agent) and self.distance(Agent.GetXY(agent), point) <= radius
        ]

    @staticmethod
    def distance(a: tuple[float, float], b: tuple[float, float]) -> float:
        return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5

    def flag_available_heroes(self, point: tuple[float, float], *, last_only: bool = False) -> None:
        # Existing helpers use agent IDs to flag, and one-based positions to unflag.
        # Leave pre-existing individual and party flags under their original owner.
        if not self.hard_mode or Party.Heroes.IsAllFlagged():
            return
        positions = list(range(1, Party.GetHeroCount() + 1))
        if last_only:
            positions = positions[-1:]
        for position in positions:
            if cast(_HeroFlags, Party.Heroes).IsHeroFlagged(position):
                continue
            agent = int(cast(_HeroFlags, Party.Heroes).GetHeroAgentIDByPartyPosition(position) or 0)
            if agent and Agent.IsAlive(agent):
                cast(_HeroFlags, Party.Heroes).FlagHero(agent, *point)
                self.owned_hero_flags.append(position)
                self.log(f"Mission tactic: flagged hero position {position} at {point}.")

    def release_hero_flags(self) -> None:
        if _ready() and Map.IsExplorable():
            for position in self.owned_hero_flags:
                cast(_HeroFlags, Party.Heroes).UnflagHero(position)
        self.owned_hero_flags.clear()

    def checked_gnw_interaction(self, *, lever: bool = False, ending: bool = False) -> BehaviorTree.Node:
        model, anchor = (2130, (5008.0, -12094.0))
        crossing = (-5237.0, 4971.0) if lever else (5688.0, -9558.0)
        label = "GNW gate lever" if lever else "Captain Calhaan"
        passage_points: list[tuple[float, float]] = [crossing]
        if not lever and not ending:
            recipe_steps = cast(list[dict[str, Any]], load_recipe(MISSIONS[0].recipe)["steps"])
            route = next(step for step in recipe_steps if step.get("name") == "Through Wall")
            points = cast(list[list[float]], route["points"])
            gate_index = next(
                (
                    i
                    for i, point in enumerate(points)
                    if self.distance((float(point[0]), float(point[1])), crossing) <= 1
                ),
                None,
            )
            if gate_index is None:
                raise ValueError("GNW Through Wall route must contain the first gate passage anchor")
            passage_points = [(float(x), float(y)) for x, y in points[: gate_index + 1]]

        def attempt(_node: BehaviorTree.Node) -> BehaviorTree:
            selected: dict[str, int] = {"agent": 0}

            def find() -> BehaviorTree.NodeState:
                for agent in AgentArray.GetNPCMinipetArray():
                    if Agent.GetModelID(agent) == model and self.distance(Agent.GetXY(agent), anchor) < 1200:
                        selected["agent"] = agent
                        npc_pos = Agent.GetXY(agent)
                        self.log(
                            f"{label}: agent={agent}, NPC pos={npc_pos}, player pos={Player.GetXY()}, "
                            f"distance={self.distance(Player.GetXY(),npc_pos):.0f}; letting the NPC interaction handle approach."
                        )
                        return BehaviorTree.NodeState.SUCCESS
                return BehaviorTree.NodeState.RUNNING

            reach_started: float | None = None
            still_since = 0.0
            last_position: tuple[float, float] | None = None

            def reached_npc() -> BehaviorTree.NodeState:
                nonlocal reach_started, still_since, last_position
                now = self.active_time()
                position = Player.GetXY()
                if reach_started is None:
                    reach_started = still_since = now
                    last_position = position
                if last_position is None or self.distance(position, last_position) > 40:
                    still_since = now
                    last_position = position
                separation = self.distance(position, Agent.GetXY(selected["agent"]))
                # Match leggau's NPC-owned approach: accept normal talking range,
                # or a settled nearby interaction. Never drive Move onto the NPC.
                if separation <= 180 or (separation <= 400 and now - still_since >= 3):
                    return BehaviorTree.NodeState.SUCCESS
                return BehaviorTree.NodeState.RUNNING

            interaction = (
                self.gnw_lever_step((-3358.0, 4113.0))
                if lever
                else BehaviorTree.SequenceNode(
                    children=[
                        BehaviorTree.WaitUntilNode(name=f"Find {label}", condition_fn=find, timeout_ms=15000),
                        _action(
                            "Target Captain Calhaan",
                            lambda: cast(_PlayerActions, Player).ChangeTarget(selected["agent"]),
                        ),
                        BehaviorTree.SubtreeNode(
                            name=f"Talk to {label}",
                            subtree_fn=lambda _n: BT.Player.InteractAgent(selected["agent"], log=True),
                        ),
                        BehaviorTree.WaitUntilNode(
                            name=f"Wait for native approach to {label}",
                            condition_fn=reached_npc,
                            timeout_ms=15000,
                        ),
                        # InteractAgent acknowledges dispatch, not arrival or dialogue.
                        # Keep the gate walk from cancelling Calhaan's interaction.
                        BT.Player.Wait(3000, log=True).root,
                    ]
                )
            )
            check = (
                BehaviorTree.WaitUntilNode(
                    name="Verify GNW ending",
                    condition_fn=lambda: (
                        BehaviorTree.NodeState.SUCCESS
                        if (_ready() and Map.IsOutpost() and Map.GetMapID() == 29) or self.fort_objective(256, 28) == 1
                        else BehaviorTree.NodeState.RUNNING
                    ),
                    timeout_ms=15000,
                )
                if ending
                else BT.Movement.Move(
                    x=crossing[0],
                    y=crossing[1],
                    tolerance=250,
                    timeout_ms=12000,
                    path_points_override=passage_points,
                    log=True,
                ).root
            )
            return BehaviorTree(BehaviorTree.SequenceNode(children=[interaction, check]))

        return BehaviorTree.SelectorNode(
            name=f"Verify {label} effect",
            children=[BehaviorTree.SubtreeNode(name=f"{label} attempt {i+1}/4", subtree_fn=attempt) for i in range(4)],
        )

    def gnw_bonus_step(self) -> BehaviorTree.Node:
        def attempt(_node: BehaviorTree.Node) -> BehaviorTree:
            selected: dict[str, int] = {"agent": 0}

            def find() -> BehaviorTree.NodeState:
                for agent in AgentArray.GetNPCMinipetArray():
                    if Agent.GetModelID(agent) == 2505 and self.distance(Agent.GetXY(agent), (-157, 14249)) < 1200:
                        selected["agent"] = agent
                        return BehaviorTree.NodeState.SUCCESS
                return BehaviorTree.NodeState.RUNNING

            return BehaviorTree(
                BehaviorTree.SequenceNode(
                    children=[
                        BehaviorTree.WaitUntilNode(name="Find Kilnn", condition_fn=find, timeout_ms=15000),
                        BehaviorTree.SubtreeNode(
                            name="Speak to Kilnn",
                            subtree_fn=lambda _n: BT.Player.InteractAgent(selected["agent"], log=True),
                        ),
                        BehaviorTree.WaitUntilNode(
                            name="Require current GNW bonus objective",
                            condition_fn=lambda: (
                                BehaviorTree.NodeState.SUCCESS
                                if self.fort_objective(261, 28) == 1
                                else BehaviorTree.NodeState.RUNNING
                            ),
                            timeout_ms=15000,
                        ),
                    ]
                )
            )

        return BehaviorTree.SelectorNode(
            name="Kilnn bonus hand-in",
            children=[BehaviorTree.SubtreeNode(name=f"Kilnn talk {i+1}/4", subtree_fn=attempt) for i in range(4)],
        )

    def gnw_trigger_step(self) -> BehaviorTree.Node:
        started: float | None = None
        sent = -1.0
        offset = 0
        goal: tuple[float, float] | None = None

        def trigger() -> BehaviorTree.NodeState:
            nonlocal started, sent, offset, goal
            now = self.active_time()
            if self.gnw_scouted or self.fort_objective(257, 28) == 1 or self.fort_objective(259, 28) >= 0:
                self.gnw_scouted = True
                Player.Move(*Player.GetXY())
                return BehaviorTree.NodeState.SUCCESS
            if started is None:
                started = now
            if now - started >= 240:
                self.log("GNW scouting objective never appeared after the bounded trigger approach.")
                return BehaviorTree.NodeState.FAILURE
            if goal is None or self.distance(Player.GetXY(), goal) < 150 or now - sent >= 20:
                # Finish short approaches before advancing; if necessary use the
                # reference's bounded north-east/backtracking fallback.
                goal = (
                    (-16350.0 + offset, 15775.0)
                    if offset <= 400
                    else ((-15300.0, 16000.0) if ((offset - 450) // 50) % 2 == 0 else (-16887.0, 15565.0))
                )
                Player.Move(*goal)
                offset += 50
                sent = now
            return BehaviorTree.NodeState.RUNNING

        return BehaviorTree.ActionNode(name="Confirm Charr scouting objective", action_fn=trigger)

    def gnw_bridge_step(self, points: list[list[float]]) -> BehaviorTree.Node:
        started: float | None = None
        last_order = -1.0
        low_y = float("inf")
        layered = False

        def cross() -> BehaviorTree.NodeState:
            nonlocal started, last_order, low_y, layered
            now = self.active_time()
            x, y = Player.GetXY()
            if y < 9772:
                self.log("GNW: verified the retreat crossed the bridge.")
                return BehaviorTree.NodeState.SUCCESS
            if started is None:
                started = now
            if now - started >= 120:
                self.log(f"GNW bridge crossing timed out at {(x, y)}; retrying the mission.")
                return BehaviorTree.NodeState.FAILURE
            if y > low_y + 300:
                layered = True
            low_y = min(low_y, y)
            if now - last_order >= 0.25:
                goal, plane = (-14573.0, 10833.0), 0
                if x < -15200:
                    goal = (float(points[0][0]), float(points[0][1]))
                elif y < 10983:
                    goal = (-14692.0, 9622.0)
                elif layered:
                    goal = next(((float(a), float(b)) for a, b in points[:7] if b < y - 150), goal)
                    plane = 14 if 10950 < goal[1] < 12250 else 0
                Player.Move(*goal, plane)
                last_order = now
            return BehaviorTree.NodeState.RUNNING

        return BehaviorTree.ActionNode(name="Cross GNW raised walkway and bridge", action_fn=cross)

    def gnw_escape_step(self, step: dict[str, Any]) -> BehaviorTree.Node:
        points = cast(list[list[float]], step["points"])
        split = int(step["devourer_index"])
        if not 7 <= split < len(points) - 1:
            raise ValueError("GNW escape recipe requires bridge and devourer boundaries")

        def walk(route: list[list[float]]) -> BehaviorTree.Node:
            return BT.Movement.Move(
                x=float(route[-1][0]),
                y=float(route[-1][1]),
                tolerance=200,
                timeout_ms=30000,
                pause_on_combat=False,
                path_points_override=[(float(x), float(y)) for x, y in route],
                log=True,
            ).root

        started: float | None = None
        sent = -1.0

        def clear_devourers() -> BehaviorTree.NodeState:
            nonlocal started, sent
            now = self.active_time()
            if started is None:
                started = now
            foes = self.foes_near((-13300, 3420), 1200)
            if not foes or now - started >= 30:
                self.log(f"GNW retreat: devourer stop finished; remaining foes={len(foes)}.")
                return BehaviorTree.NodeState.SUCCESS
            if now - sent >= 0.75:
                cast(_PlayerActions, Player).ChangeTarget(foes[0])
                cast(_PlayerActions, Player).Interact(foes[0], False)
                sent = now
            return BehaviorTree.NodeState.RUNNING

        return BehaviorTree.SequenceNode(
            name="GNW staged retreat",
            children=[
                _action("Begin GNW escape", self.begin_gnw_escape),
                self.gnw_bridge_step(points),
                walk(points[7 : split + 1]),
                BehaviorTree.ActionNode(name="Clear retreat devourers for up to 30 seconds", action_fn=clear_devourers),
                _action("Conditional HM rear guard", lambda: self.flag_available_heroes((-13300, 3420))),
                walk(points[split + 1 :]),
            ],
        )

    def fort_fight_step(self, point: tuple[float, float] | None, radius: float) -> BehaviorTree.Node:
        last_progress = self.active_time()
        last_order = -1.0
        previous: tuple[int, float, float] | None = None

        def fight() -> BehaviorTree.NodeState:
            nonlocal previous, last_progress, last_order
            now = self.active_time()
            foes = [a for a in self.foes_near(point or Player.GetXY(), radius) if a not in self.ignored_foes]
            if not foes:
                return BehaviorTree.NodeState.FAILURE  # Reactive choice resumes movement.
            near = min(self.distance(Player.GetXY(), Agent.GetXY(a)) for a in foes)
            state = (len(foes), sum(Agent.GetHealth(a) for a in foes), near)
            if (
                previous is None
                or state[0] != previous[0]
                or state[1] < previous[1] - 0.05
                or near < previous[2] - 100
                or near <= 500
            ):
                previous, last_progress = state, now
            if now - last_progress >= 30:
                if any(Agent.GetModelID(a) == 1625 for a in foes):
                    self.mission_error = "Torch Spitfur is unreachable; retrying the boss approach."
                    return BehaviorTree.NodeState.RUNNING
                self.ignored_foes.update(foes)
                self.log(
                    f"Fort: leaving stalled distant foes {foes}; count={state[0]}, HP={state[1]:.2f}, nearest={near:.0f}."
                )
                return BehaviorTree.NodeState.FAILURE
            if now - last_order >= 0.75:
                cast(_PlayerActions, Player).ChangeTarget(
                    min(foes, key=lambda a: self.distance(Player.GetXY(), Agent.GetXY(a)))
                )
                cast(_PlayerActions, Player).Interact(Player.GetTargetID(), False)
                last_order = now
            return BehaviorTree.NodeState.RUNNING

        return BehaviorTree.ActionNode(name="Fort bounded fight", action_fn=fight)

    def fort_armin_guard(self) -> BehaviorTree.Node:
        started: float | None = None
        last_order = -1.0

        def guard() -> BehaviorTree.NodeState:
            nonlocal started, last_order
            armin = next((a for a in AgentArray.GetNPCMinipetArray() if Agent.GetModelID(a) == 2156), 0)
            if not armin:
                return BehaviorTree.NodeState.FAILURE
            if Agent.IsDead(armin):
                self.mission_error = "Armin died before the bonus was secured."
                return BehaviorTree.NodeState.RUNNING
            point = Agent.GetXY(armin)
            foes = self.foes_near(point, 1000)
            if not foes:
                started = None
                return BehaviorTree.NodeState.FAILURE
            now = self.active_time()
            if started is None:
                started = now
                self.log(f"Fort: returning to defend Armin at {point}; enemies={foes}.")
            if now - started >= 90:
                self.mission_error = "Could not clear Armin's attackers within 90 seconds."
                return BehaviorTree.NodeState.RUNNING
            if now - last_order >= 0.75:
                if self.distance(Player.GetXY(), point) > 500:
                    Player.Move(*point)
                else:
                    cast(_PlayerActions, Player).ChangeTarget(foes[0])
                    cast(_PlayerActions, Player).Interact(foes[0], False)
                last_order = now
            return BehaviorTree.NodeState.RUNNING

        return BehaviorTree.ActionNode(name="Protect Armin while approaching", action_fn=guard)

    def fort_wait_objective(self, objective_id: int, *, completed: bool, timeout_ms: int) -> BehaviorTree.Node:
        started: float | None = None

        def check() -> BehaviorTree.NodeState:
            nonlocal started
            active_time = time.monotonic() - self.cinematic_elapsed
            if started is None:
                started = active_time
            state = self.fort_objective(objective_id)
            if state == 1 or (not completed and state == 0):
                self.log(f"Fort Ranik objective {objective_id}: {'complete' if state == 1 else 'active'} verified.")
                return BehaviorTree.NodeState.SUCCESS
            if (active_time - started) * 1000 >= timeout_ms:
                self.log(f"Fort Ranik objective {objective_id}: timed out; observed state={state}.")
                return BehaviorTree.NodeState.FAILURE
            return BehaviorTree.NodeState.RUNNING

        return BehaviorTree.WaitUntilNode(
            name=f"Verify Fort objective {objective_id}", condition_fn=check, timeout_ms=0
        )

    def fort_npc_step(
        self,
        label: str,
        model_id: int,
        anchor: tuple[float, float],
        objective_id: int,
        *,
        completed: bool,
    ) -> BehaviorTree.Node:
        def build(_node: BehaviorTree.Node) -> BehaviorTree:
            state = self.fort_objective(objective_id)
            if state == 1 or (not completed and state == 0):
                return BehaviorTree(BehaviorTree.SucceederNode(name="Fort objective already verified"))
            self.log(f"Fort Ranik: seeking {label}, model={model_id}, anchor={anchor}; objective={objective_id}.")
            selected: dict[str, int] = {"agent": 0}

            def find() -> BehaviorTree.NodeState:
                if not _ready() or not Map.IsExplorable() or Map.GetMapID() != 29:
                    return BehaviorTree.NodeState.RUNNING
                for agent_id in AgentArray.GetNPCMinipetArray():
                    x, y = Agent.GetXY(agent_id)
                    if (
                        Agent.GetModelID(agent_id) == model_id
                        and (x - anchor[0]) ** 2 + (y - anchor[1]) ** 2 <= 1200**2
                    ):
                        selected["agent"] = agent_id
                        self.log(f"Fort Ranik {label}: identified agent={agent_id}, model={model_id}, pos=({x}, {y}).")
                        return BehaviorTree.NodeState.SUCCESS
                return BehaviorTree.NodeState.RUNNING

            return BehaviorTree(
                BehaviorTree.SequenceNode(
                    name=f"Talk to {label}",
                    children=[
                        BehaviorTree.WaitUntilNode(name=f"Find {label}", condition_fn=find, timeout_ms=30000),
                        BehaviorTree.SubtreeNode(
                            name=f"Interact with {label}",
                            subtree_fn=lambda _node: BT.Player.InteractAgent(selected["agent"], log=True),
                        ),
                        self.fort_wait_objective(objective_id, completed=completed, timeout_ms=30000),
                    ],
                )
            )

        # Finite talk retries, each with a fresh objective wait. The mission's
        # separately configured retry budget still governs whole attempts.
        return BehaviorTree.SelectorNode(
            name=f"Confirm {label} objective {objective_id}",
            children=[BehaviorTree.SubtreeNode(name=f"{label} talk {i + 1}/4", subtree_fn=build) for i in range(4)],
        )

    def fort_part_step(self, part: FortPart) -> BehaviorTree.Node:
        def build(_node: BehaviorTree.Node) -> BehaviorTree:
            if self.fort_objective(part.objective_id) == 1:
                return BehaviorTree(BehaviorTree.SucceederNode(name="Fort part already delivered"))
            if self.fort_carried_part == part.label and Agent.IsHoldingItem(Player.GetAgentID()):
                return BehaviorTree(BehaviorTree.SucceederNode(name="Already carrying identified part"))
            if Agent.IsHoldingItem(Player.GetAgentID()):
                self.log(f"Fort: refusing to replace an unrelated held item while fetching {part.label}.")
                return BehaviorTree(BehaviorTree.FailerNode())
            selected: dict[str, int] = {"model": 0}
            last_report = -5.0

            def find_item() -> BehaviorTree.NodeState:
                nonlocal last_report
                if not _ready() or not Map.IsExplorable() or Map.GetMapID() != 29:
                    return BehaviorTree.NodeState.RUNNING
                candidates: list[tuple[int, str, int]] = []
                for agent_id in AgentArray.GetItemArray():
                    x, y = Agent.GetXY(agent_id)
                    if (x - part.anchor[0]) ** 2 + (y - part.anchor[1]) ** 2 > 700**2:
                        continue
                    item_id = Agent.GetItemAgentItemID(agent_id)
                    owner = Agent.GetItemAgentOwnerID(agent_id)
                    name = GLOBAL_CACHE.Item.GetName(item_id)
                    candidates.append((agent_id, name, owner))
                    plain_name = " ".join(ImGui.strip_markdown(name.strip()).split()).casefold()
                    expected_name = part.label.casefold()
                    if owner not in (0, Player.GetAgentID()) or plain_name not in (
                        expected_name,
                        f"salvaged {expected_name}",
                    ):
                        continue
                    model = GLOBAL_CACHE.Item.GetModelID(item_id)
                    if model > 0:
                        selected["model"] = model
                        self.log(
                            f"Fort Ranik {part.label}: identified item agent={agent_id}, model={model}, owner={owner}."
                        )
                        return BehaviorTree.NodeState.SUCCESS
                now = time.monotonic()
                if now - last_report >= 5:
                    last_report = now
                    self.log(f"Fort Ranik {part.label}: waiting for eligible named drop; nearby items={candidates!r}")
                return BehaviorTree.NodeState.RUNNING

            return BehaviorTree(
                BehaviorTree.SequenceNode(
                    name=f"Collect {part.label}",
                    children=[
                        BehaviorTree.ChoiceNode(
                            name="Existing part or open its catapult",
                            children=[
                                BehaviorTree.ConditionNode(
                                    condition_fn=lambda: find_item() == BehaviorTree.NodeState.SUCCESS
                                ),
                                BT.Agents.MoveAndInteractWithGadget(
                                    gadget_id=1782,
                                    pos=part.anchor,
                                    search_distance=700,
                                    interaction_count=1,
                                    timeout_ms=30000,
                                    multi_account=False,
                                    log=True,
                                ).root,
                            ],
                        ),
                        BehaviorTree.WaitUntilNode(
                            name=f"Identify {part.label}", condition_fn=find_item, timeout_ms=30000
                        ),
                        BehaviorTree.SubtreeNode(
                            name=f"Approach {part.label} around the catapult",
                            subtree_fn=lambda _node: BT.Movement.Move(
                                x=part.anchor[0] + 150,
                                y=part.anchor[1] + 150,
                                tolerance=150,
                                timeout_ms=15000,
                                log=True,
                            ),
                        ),
                        BehaviorTree.SubtreeNode(
                            name=f"Pick up {part.label}",
                            subtree_fn=lambda _node: BT.Items.PickupGroundItemByModelID(
                                selected["model"], max_distance=1000, timeout_ms=30000, log=True
                            ),
                        ),
                    ],
                )
            )

        def verified(_node: BehaviorTree.Node) -> BehaviorTree:
            if self.fort_objective(part.objective_id) == 1:
                return BehaviorTree(BehaviorTree.SucceederNode(name="Part already delivered"))
            return BehaviorTree(
                BehaviorTree.SequenceNode(
                    children=[
                        BehaviorTree.SubtreeNode(name="Fetch identified part", subtree_fn=build),
                        BehaviorTree.WaitUntilNode(
                            name="Verify held Fort bundle",
                            condition_fn=lambda: (
                                BehaviorTree.NodeState.SUCCESS
                                if Agent.IsHoldingItem(Player.GetAgentID())
                                else BehaviorTree.NodeState.RUNNING
                            ),
                            timeout_ms=5000,
                        ),
                        _action(
                            "Remember verified carried part", lambda: setattr(self, "fort_carried_part", part.label)
                        ),
                    ]
                )
            )

        return BehaviorTree.SelectorNode(
            name=f"Collect named Fort part: {part.label}",
            children=[
                BehaviorTree.SubtreeNode(name=f"{part.label} pickup {i+1}/3", subtree_fn=verified) for i in range(3)
            ],
        )

    def begin_fort_delivery(self) -> None:
        if self.tree is None:
            raise RuntimeError("Fort Ranik delivery requires the owning BottingTree")
        controls = cast(_LootControls, self.tree)
        if self.fort_looting_before_delivery is None:
            self.fort_looting_before_delivery = controls.IsLootingEnabled()
        controls.SetLootingEnabled(False)

    def finish_fort_delivery(self) -> None:
        self.fort_carried_part = ""
        if self.fort_looting_before_delivery is not None:
            if self.tree is not None:
                cast(_LootControls, self.tree).SetLootingEnabled(self.fort_looting_before_delivery)
            self.fort_looting_before_delivery = None

    def fort_trebuchet_step(self, number: int) -> BehaviorTree.Node:
        gadget_id, anchor = (1790, (2280, 15306)) if number == 1 else (1791, (-2357, 19213))

        def activate() -> BehaviorTree.Node:
            return BT.Agents.MoveAndInteractWithGadget(
                gadget_id=gadget_id,
                pos=anchor,
                search_distance=700,
                interaction_count=1,
                timeout_ms=30000,
                multi_account=False,
                log=True,
            ).root

        if number == 2:

            def lure_ready() -> BehaviorTree.NodeState:
                return (
                    BehaviorTree.NodeState.SUCCESS
                    if not self.owned_hero_flags or len(self.foes_near((-6000, 17300), 900)) >= 4
                    else BehaviorTree.NodeState.RUNNING
                )

            return BehaviorTree.SequenceNode(
                name="Second trebuchet with conditional HM lure",
                children=[
                    activate(),
                    _action(
                        "Lure with available last hero",
                        lambda: self.flag_available_heroes((-5400, 17500), last_only=True),
                    ),
                    BT.Player.Wait(10000, log=True).root,
                    BehaviorTree.SelectorNode(
                        children=[
                            BehaviorTree.WaitUntilNode(
                                name="Wait for Charr in blast", condition_fn=lure_ready, timeout_ms=35000
                            ),
                            _action(
                                "Lure wait elapsed",
                                lambda: self.log("Fort: bounded lure wait ended; firing with current foes."),
                            ),
                        ]
                    ),
                    activate(),
                    _action("Release lure hero", self.release_hero_flags),
                ],
            )

        before: dict[str, int] = {"count": 0}

        def observe() -> None:
            before["count"] = len(self.foes_near((-1400, 16400), 1100))
            self.log(f"Fort first trebuchet: {before['count']} foes initially in the blast area.")

        def pull(index: int) -> BehaviorTree.Node:
            def shot() -> BehaviorTree.NodeState:
                remaining = len(self.foes_near((-1400, 16400), 1100))
                if (before["count"] > 0 and remaining * 3 <= before["count"]) or (before["count"] == 0 and index >= 2):
                    self.log(f"Fort first trebuchet: pull {index}, initial={before['count']}, remaining={remaining}.")
                    return BehaviorTree.NodeState.SUCCESS
                return BehaviorTree.NodeState.RUNNING

            return BehaviorTree.SequenceNode(
                name=f"Trebuchet pull {index}/4",
                children=[
                    activate(),
                    BehaviorTree.WaitUntilNode(name="Verify shot effect", condition_fn=shot, timeout_ms=14000),
                ],
            )

        return BehaviorTree.SequenceNode(
            name="Repair and verify first trebuchet",
            children=[
                BehaviorTree.ConditionNode(
                    condition_fn=lambda: all(self.fort_objective(p.objective_id) == 1 for p in FORT_PARTS)
                ),
                BT.Player.Wait(8000, log=True).root,
                _action("Observe first blast area", observe),
                BehaviorTree.SelectorNode(
                    name="Retry lever until shot verified", children=[pull(i) for i in range(1, 5)]
                ),
            ],
        )

    def fort_boss_step(self) -> BehaviorTree.Node:
        started: float | None = None
        last_order = -1.0
        seen = False

        def finish() -> BehaviorTree.NodeState:
            nonlocal started, last_order, seen
            if _ready() and Map.IsOutpost() and Map.GetMapID() == 135:
                return BehaviorTree.NodeState.SUCCESS
            now = self.active_time()
            if started is None:
                started = now
            bosses = [a for a in AgentArray.GetEnemyArray() if Agent.GetModelID(a) == 1625]
            if bosses:
                seen = True
                if all(Agent.IsDead(a) for a in bosses):
                    self.log("Fort: Torch Spitfur's death verified.")
                    return BehaviorTree.NodeState.SUCCESS
            if seen and not bosses and not self.foes_near(Player.GetXY(), 1200):
                return BehaviorTree.NodeState.SUCCESS
            if now - started >= 360:
                self.log("Fort: final boss did not finish within six minutes.")
                return BehaviorTree.NodeState.FAILURE
            if now - last_order >= 0.75:
                if bosses:
                    cast(_PlayerActions, Player).ChangeTarget(bosses[0])
                    cast(_PlayerActions, Player).Interact(bosses[0], False)
                else:
                    Player.Move(-5158, 20313)
                last_order = now
            return BehaviorTree.NodeState.RUNNING

        return BehaviorTree.ActionNode(name="Finish Torch Spitfur encounter", action_fn=finish)

    def gnw_lever_step(self, anchor: tuple[float, float]) -> BehaviorTree.Node:
        selected: dict[str, int] = {"gadget_id": 0}
        last_report = -5.0

        def find_lever() -> BehaviorTree.NodeState:
            nonlocal last_report
            if not _ready() or not Map.IsExplorable() or Map.GetMapID() != 28:
                return BehaviorTree.NodeState.RUNNING
            candidates: list[tuple[float, int, int, str]] = []
            for agent_id in AgentArray.GetGadgetArray():
                x, y = Agent.GetXY(agent_id)
                distance = ((x - anchor[0]) ** 2 + (y - anchor[1]) ** 2) ** 0.5
                if distance <= 700:
                    candidates.append((distance, agent_id, Agent.GetGadgetID(agent_id), Agent.GetNameByID(agent_id)))
            for distance, agent_id, gadget_id, name in sorted(candidates):
                if name.strip().casefold() == "lever" and gadget_id > 0:
                    selected["gadget_id"] = gadget_id
                    self.log(
                        f"GNW lever identified: agent={agent_id}, gadget={gadget_id}, "
                        f"name={name!r}, distance from approach={distance:.0f}."
                    )
                    return BehaviorTree.NodeState.SUCCESS
            now = time.monotonic()
            if now - last_report >= 5:
                last_report = now
                self.log(f"GNW lever search: anchor={anchor}, radius=700; nearby gadgets={sorted(candidates)!r}")
            return BehaviorTree.NodeState.RUNNING

        return BehaviorTree.SequenceNode(
            name="Identify and activate GNW lever",
            children=[
                BehaviorTree.WaitUntilNode(name="Find named GNW lever", condition_fn=find_lever, timeout_ms=30000),
                BehaviorTree.SubtreeNode(
                    name="Activate GNW lever once",
                    subtree_fn=lambda _node: BT.Agents.MoveAndInteractWithGadget(
                        gadget_id=selected["gadget_id"],
                        pos=anchor,
                        search_distance=700,
                        interaction_count=1,
                        timeout_ms=30000,
                        multi_account=False,
                        log=True,
                    ),
                ),
                BT.Player.Wait(1000, log=True).root,
            ],
        )

    def combat_route(self, step: dict[str, Any], *, direct: bool = False) -> BehaviorTree.Node:
        # MoveAndKillPath does not expose Move's nearby-enemy gate or timeout.
        # Compose the public helpers so a fight cannot consume a movement budget
        # merely because HeroAI's COMBAT_ACTIVE flag briefly drops.
        points = cast(list[list[float]], step.get("points", [step["point"]] if "point" in step else []))
        if not points or any(len(point) != 2 for point in points):
            raise ValueError(f"Invalid combat route: {step.get('name')}")
        radius = float(step.get("clear_area_radius", step.get("range", 2500.0)))
        nodes: list[BehaviorTree.Node] = []
        fort = bool(self.queue and self.queue[self.index].outpost == 29)
        if fort:
            for x, y in points:
                move = BT.Movement.Move(
                    x=float(x),
                    y=float(y),
                    tolerance=250,
                    timeout_ms=60000,
                    pause_on_combat=False,
                    path_points_override=[(float(x), float(y))],
                    log=True,
                ).root
                choices = [self.fort_fight_step(None, min(radius, 1200)), move]
                if step.get("name") == "Path 1":
                    choices.insert(0, self.fort_armin_guard())
                nodes.append(BehaviorTree.ChoiceNode(name="Fort fight, escort guard, or move", children=choices))
            if step.get("name") == "Path 10":
                nodes.append(self.fort_boss_step())
            return BehaviorTree.SequenceNode(name=str(step.get("name", "Fort route")), children=nodes)
        for x, y in points:
            for tolerance, clear_after in ((300.0, True), (400.0, False)):
                nodes.append(
                    BT.Movement.Move(
                        x=float(x),
                        y=float(y),
                        tolerance=tolerance,
                        timeout_ms=60000,
                        pause_on_combat=True,
                        pause_on_nearby_enemy_range=min(radius, float(Range.Spellcast.value)),
                        combat_release_delay_ms=500,
                        path_points_override=[(float(x), float(y))] if direct else None,
                        log=True,
                    ).root
                )
                if clear_after:
                    nodes.append(BT.Agents.ClearEnemiesInArea(x=float(x), y=float(y), radius=radius, log=True).root)
        return BehaviorTree.SequenceNode(name=str(step.get("name", "Combat route")), children=nodes)

    def gnw_scouting_route(self, step: dict[str, Any]) -> BehaviorTree.Node:
        return BehaviorTree.SequenceNode(
            name="GNW scouting cinematic handoff",
            children=[
                BehaviorTree.ChoiceNode(
                    name="Stop scouting route when cinematic starts",
                    children=[
                        BehaviorTree.ConditionNode(condition_fn=lambda: self.gnw_scouted),
                        self.combat_route(step, direct=True),
                    ],
                ),
                self.gnw_trigger_step(),
                BehaviorTree.WaitUntilNode(
                    name="Wait for GNW scouting cinematic",
                    condition_fn=lambda: (
                        BehaviorTree.NodeState.SUCCESS if self.gnw_scouted else BehaviorTree.NodeState.RUNNING
                    ),
                    timeout_ms=0,
                ),
                BehaviorTree.WaitUntilNode(
                    name="Wait for control after GNW cinematic",
                    condition_fn=lambda: (
                        BehaviorTree.NodeState.SUCCESS
                        if _ready() and Map.IsExplorable() and Map.GetMapID() == 28 and not Map.IsInCinematic()
                        else BehaviorTree.NodeState.RUNNING
                    ),
                    timeout_ms=0,
                ),
            ],
        )

    def begin_gnw_escape(self) -> None:
        if self.tree is None:
            raise RuntimeError("GNW escape requires the owning BottingTree")
        # Keep HeroAI alive for following; disable only this leader's fighting
        # and looting. A fresh runtime is created for the next attempt/mission.
        controls = cast(_EscapeControls, self.tree)
        controls.SetCombatEnabled(False)
        controls.SetLootingEnabled(False)
        self.log("GNW: cinematic finished; running back to the wall without combat or looting stops.")

    def stop_tree(self) -> None:
        self.finish_nolani_bundle()
        self.consets_allowed = False
        self.finish_fort_delivery()
        self.release_hero_flags()
        if self.tree is not None:
            self.tree.Stop()
            self.tree = None
        self.cinematic_started = None

    def stop(self, reason: str = "Stopped by user.") -> None:
        self.stop_tree()
        self.running = False
        self.paused = False
        self.waiting_disconnect = False
        self.phase = "idle"
        self.log(reason)

    def start(self) -> None:
        if not _ready() or not Map.IsOutpost():
            self.log("Start requires a fully loaded outpost.")
            return
        if not Party.IsPartyLeader():
            self.log("Start this runner on the party leader only.")
            return
        if self.hard_mode and not Party.IsHardModeUnlocked():
            self.log("Hard Mode is not unlocked on this character.")
            return
        self.queue = [m for m, selected in zip(MISSIONS, self.selected, strict=False) if selected]
        if not self.queue:
            self.log("Select at least one mission.")
            return
        self.save()
        self.index = 0
        self.attempt = 0
        self.history.clear()
        self.expected_accounts.clear()
        self.resume_attempt = False
        self.advance_after_recovery = False
        self.running = True
        self.paused = False
        self.phase = "prepare"
        self.log(
            "Starting mission queue; completed missions will be replayed for testing."
            if self.replay_completed
            else "Starting mission queue; already-earned mission and bonus targets will be skipped."
        )

    def set_paused(self, paused: bool) -> None:
        if paused == self.paused:
            return
        self.paused = paused
        if paused:
            self.pause_started = time.monotonic()
            if self.tree is not None:
                self.tree.Pause(True)
        else:
            elapsed = time.monotonic() - self.pause_started
            self.attempt_started += elapsed
            self.recovery_started += elapsed
            # Helper timers are wall-clock based. Restart the attempt safely,
            # without charging a retry, instead of resuming an expired wait.
            self.resume_attempt = self.resume_attempt or (self.phase == "attempt" and self.attempt > 0)
            self.begin_recovery("Resuming after pause; regrouping without charging a retry.")

    def all_rewards(self, mission: Mission) -> bool:
        if not all(_local_rewards(mission, self.hard_mode)):
            return False
        accounts = _accounts()
        return all(
            email in accounts and all(_account_rewards(accounts[email], mission, self.hard_mode))
            for email in self.expected_accounts
            if email != str(Player.GetAccountEmail())
        )

    def disconnected(self) -> bool:
        if not self.multibox or not self.expected_accounts:
            return False
        available = _accounts()
        if self.expected_accounts - available.keys():
            return True
        # A zeroed map snapshot during loading is not a disconnect.
        return _ready() and any(not member.is_connected for member in Party.GetPlayers())

    def prepare(self) -> None:
        if not _ready():
            self.status = "Waiting for the client and party to load."
            return
        if not Map.IsOutpost():
            self.begin_recovery("Returning to an outpost before party preparation.")
            return
        if not Party.IsPartyLeader():
            self.stop("Party leadership changed; stopped before sending commands.")
            return
        mission = self.queue[self.index]
        if not Map.IsMapUnlocked(mission.outpost):
            self.advance(f"Skipped {mission.title}: mission outpost is locked.")
            return
        if Party.GetHenchmanCount():
            self.status = "Remove henchmen before continuing; Guardian does not use henchmen."
            return
        players, heroes = party_counts(mission, self.multibox)
        if Party.GetHeroCount() > heroes:
            self.status = f"Remove extra heroes before continuing; {mission.title} allows {heroes} heroes in this mode."
            return
        if self.multibox:
            active = _accounts()
            if len(active) != players:
                self.status = f"{mission.title}: waiting for exactly {players} active accounts; found {len(active)}."
                return
            self.expected_accounts = set(active)
        elif Party.GetPlayerCount() != 1:
            self.status = "Single-account mode needs one player in the party."
            return
        else:
            self.expected_accounts.clear()
        already_earned = self.all_rewards(mission)
        if already_earned and not self.replay_completed:
            self.advance(f"Skipped {mission.title}: mission and bonus already earned by every participant.")
            return
        self.replaying_completed = already_earned
        if self.replaying_completed:
            self.log(f"Replaying {mission.title}: rewards are already earned; testing mission execution.")
        if not self.resume_attempt:
            self.attempt += 1
        self.resume_attempt = False
        try:
            self.build_attempt(mission)
        except Exception as exc:
            self.stop(f"Could not build {mission.title}: {type(exc).__name__}: {exc}")

    def nolani_objectives(self) -> dict[int, int]:
        if not _ready() or not Map.IsExplorable() or Map.GetMapID() != 32:
            return {}
        context = WorldContext.get_context()
        return {int(obj.objective_id): int(obj.type) for obj in context.mission_objectives or []} if context else {}

    def nolani_find_agent(
        self, label: str, anchor: tuple[float, float], *, gadget: bool = False, radius: float = 1600
    ) -> int:
        definition = get_named_agent_target("gadget" if gadget else "npc", label)
        agents = AgentArray.GetGadgetArray() if gadget else AgentArray.GetNPCMinipetArray()
        for agent in agents:
            if self.distance(Agent.GetXY(agent), anchor) > radius:
                continue
            if definition and definition.encoded_names:
                if tuple(Agent.GetEncNameByID(agent)) in definition.encoded_names:
                    return agent
            if " ".join(ImGui.strip_markdown(Agent.GetNameByID(agent)).split()).casefold() == label.casefold():
                return agent
        return 0

    def nolani_talk_step(
        self,
        label: str,
        anchor: tuple[float, float],
        *,
        gadget: bool = False,
        verified: Callable[[], bool] | None = None,
    ) -> BehaviorTree.Node:
        def build(_node: BehaviorTree.Node) -> BehaviorTree:
            selected = 0
            next_scan = 0.0

            def find() -> BehaviorTree.NodeState:
                nonlocal selected, next_scan
                if not _ready() or not Map.IsExplorable() or Map.GetMapID() != 32:
                    return BehaviorTree.NodeState.RUNNING
                if time.monotonic() < next_scan:
                    return BehaviorTree.NodeState.RUNNING
                next_scan = time.monotonic() + 1
                selected = self.nolani_find_agent(label, anchor, gadget=gadget)
                if selected:
                    self.log(f"Nolani: identified {label}, agent={selected}, pos={Agent.GetXY(selected)}.")
                    return BehaviorTree.NodeState.SUCCESS
                return BehaviorTree.NodeState.RUNNING

            children: list[BehaviorTree.Node] = [
                BehaviorTree.WaitUntilNode(name=f"Find {label}", condition_fn=find, timeout_ms=20000),
                BehaviorTree.SubtreeNode(
                    name=f"Interact with {label}", subtree_fn=lambda _node: BT.Player.InteractAgent(selected, log=True)
                ),
                BehaviorTree.WaitUntilNode(
                    name=f"Native approach to {label}",
                    condition_fn=lambda: (
                        BehaviorTree.NodeState.SUCCESS
                        if _ready()
                        and Map.IsExplorable()
                        and Map.GetMapID() == 32
                        and self.distance(Player.GetXY(), Agent.GetXY(selected)) <= 350
                        else BehaviorTree.NodeState.RUNNING
                    ),
                    timeout_ms=20000,
                ),
            ]
            if verified is not None:
                check: Callable[[], bool] = verified
                children.append(
                    BehaviorTree.WaitUntilNode(
                        name=f"Verify {label} interaction",
                        condition_fn=lambda: (
                            BehaviorTree.NodeState.SUCCESS if check() else BehaviorTree.NodeState.RUNNING
                        ),
                        timeout_ms=20000,
                    )
                )
            return BehaviorTree(BehaviorTree.SequenceNode(name=f"Checked {label} interaction", children=children))

        return BehaviorTree.SelectorNode(
            name=f"Retry {label} interaction",
            children=[BehaviorTree.SubtreeNode(name=f"{label} attempt {i + 1}/3", subtree_fn=build) for i in range(3)],
        )

    def nolani_tome_model(self) -> int:
        if not _ready() or not Map.IsExplorable() or Map.GetMapID() != 32:
            return 0
        for agent in AgentArray.GetItemArray():
            if self.distance(Agent.GetXY(agent), (10591, 1549)) > 1600:
                continue
            if Agent.GetItemAgentOwnerID(agent) not in (0, Player.GetAgentID()):
                continue
            item = Agent.GetItemAgentItemID(agent)
            name = " ".join(ImGui.strip_markdown(GLOBAL_CACHE.Item.GetName(item)).split()).casefold()
            if name == "tome of the fallen":
                return int(GLOBAL_CACHE.Item.GetModelID(item))
        return 0

    def begin_nolani_bundle(self) -> None:
        if self.tree is not None and self.nolani_looting_before is None:
            controls = cast(_LootControls, self.tree)
            self.nolani_looting_before = controls.IsLootingEnabled()
            controls.SetLootingEnabled(False)

    def finish_nolani_bundle(self) -> None:
        if self.tree is not None and self.nolani_looting_before is not None:
            cast(_LootControls, self.tree).SetLootingEnabled(self.nolani_looting_before)
        self.nolani_looting_before = None

    def nolani_pickup_step(self) -> BehaviorTree.Node:
        def build(_node: BehaviorTree.Node) -> BehaviorTree:
            model = self.nolani_tome_model()
            if Agent.IsHoldingItem(Player.GetAgentID()):
                return BehaviorTree(
                    BehaviorTree.SucceederNode() if self.nolani_tome_verified else BehaviorTree.FailerNode()
                )
            if not model:
                return BehaviorTree(BehaviorTree.FailerNode(name="Identified Tome of the Fallen required"))
            return BehaviorTree(
                BehaviorTree.SequenceNode(
                    children=[
                        BT.Items.PickupGroundItemByModelID(model, max_distance=1800, timeout_ms=20000, log=True).root,
                        BehaviorTree.WaitUntilNode(
                            name="Verify held Tome of the Fallen",
                            condition_fn=lambda: (
                                BehaviorTree.NodeState.SUCCESS
                                if Agent.IsHoldingItem(Player.GetAgentID())
                                else BehaviorTree.NodeState.RUNNING
                            ),
                            timeout_ms=5000,
                        ),
                        _action("Remember verified Tome", lambda: setattr(self, "nolani_tome_verified", True)),
                    ]
                )
            )

        return BehaviorTree.SelectorNode(
            name="Collect identified Tome of the Fallen",
            children=[BehaviorTree.SubtreeNode(name=f"Tome pickup {i + 1}/3", subtree_fn=build) for i in range(3)],
        )

    def nolani_pedestal_step(self) -> BehaviorTree.Node:
        def begin() -> None:
            self.nolani_delivery_objectives = self.nolani_objectives()
            self.nolani_bonus_before_delivery = _local_rewards(MISSIONS[3], self.hard_mode)[1]

        return BehaviorTree.SequenceNode(
            name="Deliver verified Tome",
            children=[
                BehaviorTree.ConditionNode(
                    condition_fn=lambda: self.nolani_tome_verified and Agent.IsHoldingItem(Player.GetAgentID())
                ),
                _action("Snapshot objectives before Tome delivery", begin),
                self.nolani_talk_step(
                    "Tome Pedestal",
                    (-13485, -6067),
                    gadget=True,
                    verified=lambda: (
                        not Agent.IsHoldingItem(Player.GetAgentID())
                        and bool(self.nolani_find_agent("Old Ascalon Spirit", (-13485, -6067)))
                    ),
                ),
            ],
        )

    def nolani_bonus_complete(self) -> bool:
        if not _ready() or not Map.IsExplorable() or Map.GetMapID() != 32:
            return False
        completed = [
            identifier
            for identifier, flags in self.nolani_objectives().items()
            if flags & 2 and not self.nolani_delivery_objectives.get(identifier, 0) & 2
        ]
        fresh_credit = not self.nolani_bonus_before_delivery and _local_rewards(MISSIONS[3], self.hard_mode)[1]
        if len(completed) == 1 or fresh_credit:
            if not self.nolani_bonus_verified:
                self.log(
                    f"Nolani: fresh bonus completion after Tome delivery; objective delta={completed}, new credit={fresh_credit}."
                )
            self.nolani_bonus_verified = True
        return self.nolani_bonus_verified

    def nolani_rurik_guard(self) -> BehaviorTree.Node:
        selected = 0
        next_scan = 0.0
        waiting_since: float | None = None
        fight: BehaviorTree.Node | None = None

        def tick() -> BehaviorTree.NodeState:
            nonlocal selected, next_scan, waiting_since, fight
            if not _ready() or not Map.IsExplorable() or Map.GetMapID() != 32:
                return BehaviorTree.NodeState.RUNNING
            if self.active_time() >= next_scan:
                next_scan = self.active_time() + 1
                selected = self.nolani_find_agent("Prince Rurik", Player.GetXY(), radius=10000)
            if not selected:
                if waiting_since is None:
                    waiting_since = self.active_time()
                    self.log("Nolani: waiting to identify Prince Rurik before advancing.")
                elif self.active_time() - waiting_since > 45:
                    self.mission_error = "Nolani: Prince Rurik could not be identified within 45 seconds."
                return BehaviorTree.NodeState.RUNNING
            if Agent.IsDead(selected):
                self.mission_error = "Nolani: Prince Rurik is dead; restarting the attempt."
                return BehaviorTree.NodeState.RUNNING
            if self.distance(Player.GetXY(), Agent.GetXY(selected)) > 1400:
                if waiting_since is None:
                    waiting_since = self.active_time()
                    self.log("Nolani: waiting for Prince Rurik to catch up.")
                elif self.active_time() - waiting_since > 45:
                    self.mission_error = "Nolani: Prince Rurik did not catch up within 45 seconds."
                return BehaviorTree.NodeState.RUNNING
            waiting_since = None
            if fight is None and self.foes_near(Agent.GetXY(selected), 1000):
                x, y = Agent.GetXY(selected)
                fight = BT.Agents.ClearEnemiesInArea(x=x, y=y, radius=1000, log=True).root
            if fight is not None:
                if fight.tick() != BehaviorTree.NodeState.RUNNING:
                    fight = None
                return BehaviorTree.NodeState.RUNNING
            return BehaviorTree.NodeState.FAILURE

        return BehaviorTree.ActionNode(name="Protect Prince Rurik and wait for escort", action_fn=tick)

    def can_use_consumables(self) -> bool:
        return bool(
            _ready()
            and Map.IsExplorable()
            and not Map.IsInCinematic()
            and Agent.IsAlive(Player.GetAgentID())
            and not Agent.IsHoldingItem(Player.GetAgentID())
        )

    def consumables_step(self, *, exploration: bool = False) -> BehaviorTree.Node:
        nodes: list[BehaviorTree.Node] = []

        def guarded(model: int, effect: str = "") -> BehaviorTree.Node:
            return BehaviorTree.ChoiceNode(
                name="Skip consumable while unavailable or carrying a bundle",
                children=[
                    BehaviorTree.ConditionNode(condition_fn=lambda: not self.can_use_consumables()),
                    BT.Items.UseConsumable(model, effect_name=effect, aftercast_ms=1000).root,
                ],
            )

        if self.use_consets:
            nodes.extend(guarded(model, effect) for model, effect in consumable_specs("conset"))
        if exploration:
            # No verified effect IDs for these items: attempt once per entry,
            # never infer expiry and repeatedly spend items during a mission.
            def select_item(enabled: bool, infinite: int, single: int) -> None:
                if not enabled:
                    return

                def choose(_node: BehaviorTree.Node) -> BehaviorTree.Node:
                    if single in self.exploration_attempted or not self.can_use_consumables():
                        return BehaviorTree.SucceederNode(name="Exploration item already attempted or unavailable")
                    if GLOBAL_CACHE.Inventory.GetFirstModelID(infinite):
                        self.exploration_attempted.add(single)
                        return guarded(infinite)
                    if self.allow_single_use and GLOBAL_CACHE.Inventory.GetFirstModelID(single):
                        self.exploration_attempted.add(single)
                        return guarded(single)
                    return BehaviorTree.SucceederNode(name="Optional exploration item absent or disabled")

                nodes.append(BehaviorTree.SubtreeNode(name="Prefer infinite exploration item", subtree_fn=choose))

            select_item(self.use_compass, ModelID.Infinite_Birds_Eye_Compass.value, ModelID.Birds_Eye_Compass.value)
            select_item(self.use_rations, ModelID.Infinite_Stalkers_Ration.value, ModelID.Stalkers_Ration.value)
        return BehaviorTree.SequenceNode(name="Leader inventory consumables", children=nodes)

    def conset_service(self) -> BehaviorTree:
        pending: BehaviorTree.Node | None = None
        next_check = 0.0

        def tick() -> BehaviorTree.NodeState:
            nonlocal pending, next_check
            if not self.consets_allowed or not self.can_use_consumables():
                if pending is not None:
                    pending.reset()
                    pending = None
                return BehaviorTree.NodeState.RUNNING
            if time.monotonic() < next_check:
                return BehaviorTree.NodeState.RUNNING
            if pending is None:
                pending = self.consumables_step()
            if pending.tick() != BehaviorTree.NodeState.RUNNING:
                pending = None
                next_check = time.monotonic() + 10.0
            return BehaviorTree.NodeState.RUNNING

        return BehaviorTree(BehaviorTree.ActionNode(name="Guardian local conset upkeep", action_fn=tick))

    def install_tree(self, nodes: list[BehaviorTree.Node], *, recovery: bool = False) -> None:
        if recovery:
            nodes = [BottingTree.DisableHeroAITree().root, *nodes]

        def mark(result: str) -> None:
            self.outcome = result

        def hold() -> BehaviorTree.Node:
            return BehaviorTree.RepeaterForeverNode(BehaviorTree.SucceederNode(name="AwaitGuardian"))

        # Keep the runtime alive until the controller calls Stop, ensuring its
        # standard widget/isolation restoration runs on both terminal paths.
        root = BehaviorTree.SelectorNode(
            name="GuardianAttempt",
            children=[
                BehaviorTree.SequenceNode(
                    children=[*nodes, _action("AttemptSucceeded", lambda: mark("success")), hold()]
                ),
                BehaviorTree.SequenceNode(children=[_action("AttemptFailed", lambda: mark("failure")), hold()]),
            ],
        )
        tree = BottingTree(
            MODULE_NAME,
            pause_on_combat=False,
            multi_account=self.multibox,
            isolation_enabled=False if self.multibox else True,
        )
        tree.SetPlannerTree(BehaviorTree(root))
        if self.use_consets and not recovery:
            cast(_ServiceHost, tree).AddServiceTree("Guardian local consets", self.conset_service())
        self.outcome = ""
        self.tree = tree
        tree.Start()

    def build_attempt(self, mission: Mission) -> None:
        self.nolani_tome_verified = False
        self.nolani_bonus_verified = False
        self.nolani_rendezvous = False
        self.nolani_delivery_objectives.clear()
        self.exploration_attempted.clear()
        self.consets_allowed = False
        self.gnw_scouted = False
        self.ignored_foes.clear()
        self.mission_error = ""
        self.cinematic_elapsed = 0.0
        recipe = load_recipe(mission.recipe)
        raw_steps: object = recipe.get("steps")
        if not isinstance(raw_steps, list) or not raw_steps:
            raise ValueError("Recipe has no steps")
        steps = cast(list[dict[str, Any]], raw_steps)
        armor_steps: dict[int, tuple[ArmorStop, tuple[float, float]]] = {}
        replaced_pickups: set[int] = set()
        fort_parts: dict[int, FortPart] = {}
        fort_npcs: dict[int, tuple[str, int, tuple[float, float], int, bool]] = {}
        fort_firing: dict[int, int] = {}
        if mission.outpost == 29:
            routes = {str(step.get("name")): index for index, step in enumerate(steps) if step.get("type") == "route"}
            if len(routes) != sum(step.get("type") == "route" for step in steps):
                raise ValueError("Fort Ranik recipe contains duplicate route names")

            def following(route: str, targets: tuple[str, ...]) -> int:
                if route not in routes:
                    raise ValueError(f"Fort Ranik recipe missing {route}")
                first = routes[route] + 1
                for offset, target in enumerate(targets):
                    if first + offset >= len(steps) or (
                        steps[first + offset].get("type"),
                        steps[first + offset].get("target"),
                    ) != ("interact", target):
                        raise ValueError(f"Fort Ranik {route}: expected {targets} interaction layout")
                return first

            npc_routes: dict[str, tuple[str, int, tuple[float, float], int, bool]] = {
                "Path 1": ("Master Armin Saberlin", 2156, (-382, -10209), 268, False),
                "Path 2": ("Trooper Deeter Saberlin", 2153, (6727, -1978), 268, True),
                "Path 3": ("Siegemaster Lormar", 2155, (2066, 15588), 265, False),
            }
            for route, details in npc_routes.items():
                fort_npcs[following(route, ("npc",))] = details
            for part in FORT_PARTS:
                index = following(part.source_route, ("gadget", "item"))
                fort_parts[index] = part
                replaced_pickups.add(index + 1)
                fort_npcs[following(part.return_route, ("npc",))] = (
                    "Siegemaster Lormar",
                    2155,
                    (2066, 15588),
                    part.objective_id,
                    True,
                )
            first_fire = following("Path 8", ("npc", "gadget", "gadget", "gadget")) + 1
            second_fire = following("Path 9", ("gadget", "gadget", "gadget"))
            for index, number in ((first_fire, 1), (second_fire, 2)):
                fort_firing[index] = number
                replaced_pickups.update((index + 1, index + 2))
        if mission.outpost == 28:
            for stop in GNW_ARMOR_STOPS:
                matches = [i for i, step in enumerate(steps) if step.get("name") == stop.route]
                if len(matches) != 1:
                    raise ValueError(f"GNW recipe must contain exactly one {stop.route} route")
                route_index = matches[0]
                pair = steps[route_index + 1 : route_index + 3]
                if len(pair) != 2 or any(
                    step.get("type") != "interact" or step.get("target") != target
                    for step, target in zip(pair, ("gadget", "item"), strict=False)
                ):
                    raise ValueError(f"GNW {stop.route}: expected wreckage/pickup pair")
                points = cast(list[list[float]], steps[route_index].get("points", []))
                if not points or len(points[-1]) != 2:
                    raise ValueError(f"GNW {stop.route}: missing wreckage approach coordinate")
                armor_steps[route_index + 1] = (stop, stop.anchor)
                replaced_pickups.add(route_index + 2)
        context = JsonBTCompilerContext(recipe_name=mission.title)
        nodes: list[BehaviorTree.Node] = []
        self.steps_total = len(steps) + 1
        self.steps_done = 0

        for index, step in enumerate(steps):
            if index in replaced_pickups:
                continue
            kind, action = str(step.get("type", "")), str(step.get("action", ""))
            previous_route = next(
                (
                    str(previous.get("name", "route"))
                    for previous in reversed(steps[:index])
                    if previous.get("type") == "route"
                ),
                "mission entry",
            )
            opening_calhaan = mission.outpost == 28 and kind == "interact" and index == 4
            gate_lever = (
                mission.outpost == 28
                and kind == "interact"
                and step.get("target") == "gadget"
                and previous_route == "Through Wall"
            )
            title = str(
                step.get("name")
                or (
                    "Interact with Captain Calhaan (open gate)"
                    if opening_calhaan
                    else (
                        f"Interact with {step.get('target', 'target')} after {previous_route}"
                        if kind == "interact"
                        else f"{kind}: {action or index + 1}"
                    )
                )
            )
            if index in armor_steps:
                title = f"Collect {armor_steps[index][0].label} from Wreckage after {previous_route}"
            elif gate_lever:
                title = "Identify and activate gate lever after Through Wall"
            elif index in fort_parts:
                title = f"Collect {fort_parts[index].label} from its Wrecked Catapult"
            elif index in fort_npcs:
                label, _model, _anchor, objective, completed = fort_npcs[index]
                title = f"Speak to {label}; verify objective {objective} {'complete' if completed else 'active'}"
            elif index in fort_firing:
                title = f"Load and fire trebuchet {fort_firing[index]}"

            def progress(
                index: int = index,
                title: str = title,
                upkeep: bool = kind == "route" and title not in ("Defend the Wall", "Return to Start"),
            ) -> None:
                self.consets_allowed = upkeep
                self.begin_step(index + 1, title)

            step_start = len(nodes)
            nodes.append(_action(f"Progress{index}", progress))
            segment_start = len(nodes)
            if mission.outpost == 32 and title == "Speak to Watchman Pramas":
                nodes.extend(
                    [
                        _action("Suspend loot during Tome delivery", self.begin_nolani_bundle),
                        BehaviorTree.ConditionNode(
                            condition_fn=lambda: not Agent.IsHoldingItem(Player.GetAgentID())
                            or self.nolani_tome_verified
                        ),
                        self.nolani_talk_step(
                            "Watchman Pramas", (10591, 1549), verified=lambda: self.nolani_tome_model() > 0
                        ),
                    ]
                )
            elif mission.outpost == 32 and title == "Collect Tome of the Fallen":
                nodes.append(self.nolani_pickup_step())
            elif mission.outpost == 32 and title == "Interact Tome Pedestal":
                nodes.append(self.nolani_pedestal_step())
            elif mission.outpost == 32 and title == "Interact Old Ascalon Spirit":
                nodes.extend(
                    [
                        self.nolani_talk_step(
                            "Old Ascalon Spirit", (-13485, -6067), verified=self.nolani_bonus_complete
                        ),
                        _action("Restore loot after Tome bonus", self.finish_nolani_bundle),
                    ]
                )
            elif mission.outpost == 32 and title == "Verify Tome bonus before departure":
                nodes.append(BehaviorTree.ConditionNode(condition_fn=lambda: self.nolani_bonus_verified))
            elif mission.outpost == 32 and title == "Wait for Rurik rendezvous cinematic":
                nodes.append(
                    BehaviorTree.WaitUntilNode(
                        name="Verify Rurik rendezvous",
                        condition_fn=lambda: (
                            BehaviorTree.NodeState.SUCCESS if self.nolani_rendezvous else BehaviorTree.NodeState.RUNNING
                        ),
                        timeout_ms=90000,
                    )
                )
            elif mission.outpost == 32 and title == "Path 3":
                nodes.append(
                    BehaviorTree.ChoiceNode(
                        name="Rurik rendezvous cinematic or follow Path 3",
                        children=[
                            BehaviorTree.ConditionNode(condition_fn=lambda: self.nolani_rendezvous),
                            self.combat_route(step, direct=True),
                        ],
                    )
                )
            elif mission.outpost == 32 and title in ("Path 4", "Path 5"):
                nodes.append(
                    BehaviorTree.ChoiceNode(
                        name="Rurik escort or continue route",
                        children=[
                            self.nolani_rurik_guard(),
                            self.combat_route(step, direct=True),
                        ],
                    )
                )
            elif index in fort_parts:
                nodes.append(_action("Suspend loot during Fort part delivery", self.begin_fort_delivery))
                nodes.append(self.fort_part_step(fort_parts[index]))
            elif index in fort_npcs:
                label, model_id, anchor, objective_id, completed = fort_npcs[index]
                npc = self.fort_npc_step(label, model_id, anchor, objective_id, completed=completed)
                nodes.append(
                    BehaviorTree.ChoiceNode(children=[self.fort_armin_guard(), npc]) if model_id == 2156 else npc
                )
                if completed and objective_id in {part.objective_id for part in FORT_PARTS}:
                    nodes.append(_action("Restore loot after verified Fort delivery", self.finish_fort_delivery))
            elif index in fort_firing:
                nodes.append(self.fort_trebuchet_step(fort_firing[index]))
            elif opening_calhaan:
                if step.get("target") != "npc" or previous_route != "To Gate":
                    raise ValueError("GNW opening interaction must follow To Gate and target an NPC")
                nodes.append(self.checked_gnw_interaction())
            elif gate_lever:
                if index == 0 or steps[index - 1].get("name") != "Through Wall":
                    raise ValueError("GNW lever interaction must immediately follow Through Wall")
                points = cast(list[list[float]], steps[index - 1].get("points", []))
                if not points or len(points[-1]) != 2:
                    raise ValueError("GNW lever approach requires a final waypoint pair")
                nodes.append(self.checked_gnw_interaction(lever=True))
            elif index in armor_steps:
                stop, anchor = armor_steps[index]
                nodes.append(self.gnw_armor_step(stop, anchor))
            elif mission.outpost == 28 and kind == "route" and step.get("name") == "To Kilnn":
                nodes.append(BehaviorTree.ActionNode(name="RequireFourArmorPieces", action_fn=self.verify_gnw_armor))
                nodes.append(self.combat_route(step, direct=True))
            elif mission.outpost == 28 and kind == "interact" and previous_route == "To Kilnn":
                if index == next(i for i, x in enumerate(steps) if x.get("name") == "To Kilnn") + 1:
                    nodes.append(self.gnw_bonus_step())
            elif mission.outpost == 28 and kind == "route" and step.get("name") == "Defend the Wall":
                nodes.append(self.gnw_scouting_route(step))
            elif mission.outpost == 28 and kind == "route" and step.get("name") == "Return to Start":
                nodes.append(self.gnw_escape_step(step))
            elif mission.outpost == 28 and kind == "interact" and previous_route == "Return to Start":
                nodes.append(
                    BehaviorTree.ChoiceNode(
                        name="GNW ending or checked Calhaan interaction",
                        children=[
                            BehaviorTree.ConditionNode(
                                condition_fn=lambda: _ready() and Map.IsOutpost() and Map.GetMapID() == 29
                            ),
                            self.checked_gnw_interaction(ending=True),
                        ],
                    )
                )
            elif mission.outpost == 28 and kind == "route" and step.get("name") in ("Through Wall", "West Patrol"):

                def join(_node: BehaviorTree.Node, route: dict[str, Any] = step) -> BehaviorTree:
                    points = cast(list[list[float]], route["points"])
                    closest = min(
                        enumerate(points),
                        key=lambda candidate: self.distance(
                            Player.GetXY(), (float(candidate[1][0]), float(candidate[1][1]))
                        ),
                    )[0]
                    return BehaviorTree(self.combat_route({**route, "points": points[closest:]}, direct=True))

                nodes.append(BehaviorTree.SubtreeNode(name="Join checked gate route", subtree_fn=join))
            elif kind == "route" and step.get("mode") == "kill":
                route_step = {**step, "clear_area_radius": 1200.0} if mission.outpost == 29 else step
                nodes.append(self.combat_route(route_step, direct=mission.outpost in (28, 29, 30, 32)))
            elif kind == "map" and action == "travel":
                # The generic compiler's travel action leaves the party. The
                # existing travel helper itself preserves it and is reusable.
                target = int(step.get("target_map_id", step.get("map_id", 0)))
                nodes.append(BT.Map.TravelToOutpost(outpost_id=target, timeout=60000, log=True).root)
            elif kind == "party" and action == "load":
                heroes = (
                    list(mission.required_heroes)
                    if self.multibox
                    else get_team_by_priority(mission.capacity, list(mission.required_heroes))
                )
                # clear_existing invokes native KickAllHeroes even for an
                # empty hero list. The 2026-11-27 startup crash was in that
                # operation. Preserve existing heroes; never clear them here.
                if heroes:
                    nodes.append(BT.Party.LoadParty(hero_ids=heroes, clear_existing=False, log=True).root)
                if self.multibox:
                    nodes.extend(
                        [
                            BT.Map.WaitforMapLoad(map_id=mission.outpost, timeout=60000, log=True).root,
                            _action(
                                "LeaderMapPublication",
                                lambda: self.setup_status("Waiting for leader's outpost snapshot before summoning."),
                            ),
                            BehaviorTree.WaitUntilNode(
                                name="WaitLeaderOutpostPublication",
                                condition_fn=lambda: (
                                    BehaviorTree.NodeState.SUCCESS
                                    if self.accounts_at_outpost(leader_only=True)
                                    else BehaviorTree.NodeState.RUNNING
                                ),
                                timeout_ms=30000,
                            ),
                            _action(
                                "DetachPlayerParty",
                                lambda: self.setup_status("Outpost ready; detaching existing follower accounts."),
                            ),
                            # Match Totem's outpost-only kick/summon/settle/invite
                            # flow. Followers must be free to travel independently.
                            BT.Multibox.KickAllAccounts(timeout_ms=30000, log=True).root,
                            _action(
                                "SummonPlayerAccounts",
                                lambda: self.setup_status("Summoning active accounts; waiting for their arrival."),
                            ),
                            BT.Multibox.SummonAllAccounts(timeout_ms=60000, log=True).root,
                            BT.Player.Wait(duration_ms=4000).root,
                            BehaviorTree.WaitUntilNode(
                                name="VerifyAllAccountsAtLeaderOutpost",
                                condition_fn=lambda: (
                                    BehaviorTree.NodeState.SUCCESS
                                    if self.accounts_at_outpost()
                                    else BehaviorTree.NodeState.RUNNING
                                ),
                                timeout_ms=60000,
                            ),
                            _action(
                                "InviteArrivedPlayers",
                                lambda: self.setup_status(
                                    "Accounts confirmed in this outpost instance; inviting party."
                                ),
                            ),
                            BT.Multibox.InviteAllAccounts(timeout_ms=60000, log=True).root,
                        ]
                    )
                nodes.append(BT.Map.SetHardMode(hard_mode=self.hard_mode, log=True).root)
                nodes.append(
                    BehaviorTree.WaitUntilNode(
                        name="WaitForFullParty",
                        condition_fn=lambda: (
                            BehaviorTree.NodeState.SUCCESS
                            if self.party_ready(mission)
                            else BehaviorTree.NodeState.RUNNING
                        ),
                        timeout_ms=60000,
                    )
                )
            elif kind == "map" and action == "enter_challenge":
                target = int(step.get("target_map_id", step.get("map_id", mission.outpost)))
                nodes.extend(
                    [
                        compile_recipe_step_to_bt(dict(step), context).root,
                        _action(
                            "WaitForMissionInstance",
                            lambda: self.setup_status("Waiting for mission countdown and explorable instance load."),
                        ),
                        # GNW and the other initial missions share an ID with
                        # their outposts. An ID match cannot prove mission entry.
                        BT.Map.WaitUntilOnExplorable(timeout_ms=90000, log=True).root,
                        BT.Map.WaitforMapLoad(map_id=target, timeout=90000, log=True).root,
                        _action(
                            "MissionInstanceReady",
                            lambda: self.setup_status("Mission instance loaded; starting the route."),
                        ),
                        self.consumables_step(exploration=True),
                    ]
                )
            else:
                nodes.append(compile_recipe_step_to_bt(dict(step), context).root)

            if mission.outpost == 29 and index > 2:
                segment = nodes[segment_start:]
                nodes[segment_start:] = [
                    BehaviorTree.ChoiceNode(
                        name="Fort Ranik mission ended or execute step",
                        children=[
                            BehaviorTree.ConditionNode(
                                condition_fn=lambda: _ready() and Map.IsOutpost() and Map.GetMapID() == 135
                            ),
                            BehaviorTree.SequenceNode(name=title, children=segment),
                        ],
                    )
                ]
            nodes.append(
                _action(
                    f"Complete{index}",
                    lambda index=index, title=title: self.finish_step(index + 1, title),
                )
            )

            if mission.outpost in (30, 32) and index > 2:
                # Surmia can end while a route is still running. Check every
                # tick, including before logging/starting the next recipe step.
                segment = nodes[step_start:]
                nodes[step_start:] = [
                    BehaviorTree.ChoiceNode(
                        name=f"{'Surmia' if mission.outpost == 30 else 'Nolani'} mission ended or execute {title}",
                        children=[
                            BehaviorTree.ConditionNode(
                                condition_fn=lambda: (
                                    _ready() and Map.IsOutpost() and Map.GetMapID() == mission.destination
                                )
                            ),
                            BehaviorTree.SequenceNode(name=title, children=segment),
                        ],
                    )
                ]

        def verifying() -> None:
            self.consets_allowed = False
            self.begin_step(
                len(steps) + 1,
                (
                    "Verify replay destination and recorded rewards"
                    if self.replaying_completed
                    else "Verify mission and bonus for every participant"
                ),
            )

        nodes.append(_action("VerifyingRewards", verifying))
        nodes.append(
            BehaviorTree.WaitUntilNode(
                name="VerifyMissionAndBonus",
                condition_fn=lambda: (
                    BehaviorTree.NodeState.SUCCESS
                    if (
                        _ready()
                        and Map.IsOutpost()
                        and Map.GetMapID() == mission.destination
                        and self.all_rewards(mission)
                    )
                    else BehaviorTree.NodeState.RUNNING
                ),
                timeout_ms=30000,
            )
        )
        nodes.append(
            _action(
                "RewardsVerified",
                lambda: self.finish_step(
                    len(steps) + 1,
                    (
                        "Verify replay destination and recorded rewards"
                        if self.replaying_completed
                        else "Verify mission and bonus for every participant"
                    ),
                ),
            )
        )
        self.install_tree(nodes)
        self.phase = "attempt"
        self.attempt_started = time.monotonic()
        self.log(f"{mission.title}: attempt {self.attempt}/{self.retries + 1}.")
        if mission.outpost == 28:
            self.log("GNW route mode: follow authored waypoints directly; no route generation between points.")
        elif mission.outpost == 29:
            self.log(
                "Fort Ranik: authored/direct routes, identified NPCs/parts, verified objectives and load/fire cycles."
            )

    def party_ready(self, mission: Mission) -> bool:
        if not _ready() or not Map.IsOutpost() or not Party.IsPartyLeader():
            return False
        players, heroes = party_counts(mission, self.multibox)
        if (Party.GetPlayerCount(), Party.GetHeroCount(), Party.GetHenchmanCount()) != (players, heroes, 0):
            return False
        if self.multibox:
            names = {
                str(a.AgentData.CharacterName) for a in _accounts().values() if a.AccountEmail in self.expected_accounts
            }
            players_api = cast(_PartyNames, Party.Players)
            actual_names = {
                players_api.GetPlayerNameByLoginNumber(member.login_number) for member in Party.GetPlayers()
            }
            if names != actual_names:
                return False
        return bool(Party.IsHardMode()) == self.hard_mode

    def advance(self, reason: str) -> None:
        self.stop_tree()
        self.log(reason)
        self.index += 1
        self.attempt = 0
        self.step = ""
        self.expected_accounts.clear()
        self.resume_attempt = False
        self.advance_after_recovery = False
        if self.index >= len(self.queue):
            self.stop("Mission queue finished. See results below.")
        else:
            self.phase = "prepare"

    def fail(self, reason: str) -> None:
        self.advance_after_recovery = self.attempt >= self.retries + 1
        self.begin_recovery(reason)

    def begin_recovery(self, reason: str) -> None:
        self.stop_tree()
        self.phase = "recover"
        self.recovery_started = time.monotonic()
        self.resign_sent = False
        self.return_sent_at = 0.0
        self.log(reason)

    def recover(self) -> None:
        if not _ready():
            return
        if Map.IsOutpost():
            self.stop_tree()
            if self.advance_after_recovery:
                self.advance(f"Skipped {self.queue[self.index].title}: retry budget exhausted.")
            else:
                self.phase = "prepare"
            return
        now = time.monotonic()
        if now - self.recovery_started > 120:
            self.stop("Recovery timed out. Return the party to an outpost, then start again.")
            return
        if Party.IsPartyDefeated():
            self.stop_tree()
            if now - self.return_sent_at >= 5:
                GLOBAL_CACHE.Party.ReturnToOutpost()
                self.return_sent_at = now
            return
        if not self.resign_sent:
            nodes: list[BehaviorTree.Node] = []
            if self.multibox:
                nodes.append(
                    BT.Shared.SendCommand(
                        SharedCommandType.Resign,
                        recipients=sorted(self.expected_accounts - {str(Player.GetAccountEmail())}),
                        log=True,
                    ).root
                )
            nodes.append(BT.Party.Resign(log=True).root)
            self.install_tree(nodes, recovery=True)
            self.resign_sent = True
        if self.tree is not None:
            if self.outcome:
                self.stop_tree()
            else:
                self.tree.tick()

    def update(self) -> None:
        if self.request_stop:
            self.request_stop = False
            self.request_start = False
            self.stop()
        if self.request_start:
            self.request_start = False
            self.start()
        if not self.running or self.paused:
            return
        if self.disconnected():
            if not self.waiting_disconnect:
                if self.tree is not None:
                    self.tree.Pause(True)
                self.waiting_disconnect = True
                self.resume_attempt = self.resume_attempt or (self.phase == "attempt" and self.attempt > 0)
                self.log("Waiting for disconnected party accounts. No retry is being charged.")
            return
        if self.waiting_disconnect:
            self.waiting_disconnect = False
            self.begin_recovery("Accounts returned. Regrouping before restarting the same attempt.")
        if self.phase == "attempt" and self.queue[self.index].outpost in (28, 29, 30, 32):
            mission = self.queue[self.index]
            now = time.monotonic()
            if (
                mission.outpost == 28
                and self.step == "Defend the Wall"
                and (self.fort_objective(257, 28) == 1 or self.fort_objective(259, 28) >= 0)
            ):
                self.gnw_scouted = True
            if Map.IsMapReady() and Map.IsInCinematic():
                if mission.outpost == 32 and self.step == "Path 3":
                    self.nolani_rendezvous = True
                if self.cinematic_started is None:
                    self.cinematic_started = now
                    self.log(f"{mission.title}: cinematic at {self.step}; waiting for playback or skipping to finish.")
                if mission.outpost == 28 and self.step == "Defend the Wall":
                    self.gnw_scouted = True
                return
            if self.cinematic_started is not None:
                duration = now - self.cinematic_started
                self.attempt_started += duration
                self.cinematic_elapsed += duration
                self.cinematic_started = None
                if mission.outpost == 28 and self.gnw_scouted:
                    Player.Move(*Player.GetXY())
                self.log(f"{mission.title}: cinematic ended; resuming the mission.")
        if not _ready():
            return
        if self.phase == "prepare":
            self.prepare()
        elif self.phase == "recover":
            self.recover()
        elif self.tree is not None:
            if self.outcome == "success":
                self.advance(
                    f"Replay finished {self.queue[self.index].title}: mission steps and destination verified; rewards were already earned."
                    if self.replaying_completed
                    else f"Completed {self.queue[self.index].title}: mission and bonus verified for all participants."
                )
            elif self.outcome == "failure":
                self.fail(
                    f"{self.queue[self.index].title}: FAILED step {self.step_number}/{self.steps_total}: {self.step}; "
                    f"elapsed={time.monotonic() - self.step_started:.1f}s; {self.step_context()}"
                )
            elif self.mission_error:
                self.fail(self.mission_error)
            elif Party.IsPartyDefeated():
                self.fail(f"{self.queue[self.index].title}: party defeated.")
            elif time.monotonic() - self.attempt_started > self.timeout_minutes * 60:
                self.fail(f"{self.queue[self.index].title}: attempt time limit reached at {self.step}.")
            else:
                self.tree.tick()

    def draw_settings(self) -> None:
        if not self.settings_open:
            return
        with window_scope("Guardian Settings###LegendaryGuardianBTSettings") as visible:
            if not visible:
                return
            if PyImGui.button("Close settings"):
                self.settings_open = False
            if self.running:
                PyImGui.text_wrapped("Stop the mission queue to change settings.")
            previous = self.configuration()
            with disabled_scope(self.running), tab_bar_scope("GuardianSettingsTabs") as tabs:
                if tabs:
                    with tab_item_scope("Core Settings") as core:
                        if core:
                            self.multibox = PyImGui.checkbox("Multibox (leader invites active accounts)", self.multibox)
                            self.hard_mode = PyImGui.checkbox("Hard Mode", self.hard_mode)
                            self.replay_completed = PyImGui.checkbox(
                                "Rerun completed missions (testing)", self.replay_completed
                            )
                            if self.replay_completed:
                                PyImGui.text_wrapped(
                                    "Runs selected missions even when everyone already has mission and bonus credit."
                                )
                            self.retries = max(
                                0, min(20, PyImGui.input_int("Retries after first attempt", self.retries))
                            )
                            self.timeout_minutes = max(
                                5, min(180, PyImGui.input_int("Attempt limit (minutes)", self.timeout_minutes))
                            )
                            if PyImGui.button("Configure solo hero team"):
                                toggle_team_configuration_window(MODULE_NAME)
                    with tab_item_scope("Cons") as cons:
                        if cons:
                            self.use_consets = PyImGui.checkbox("Use consets", self.use_consets)
                            PyImGui.text_wrapped(
                                "Essence of Celerity, Grail of Might and Armor of Salvation. Uses missing effects on entry and maintains them during normal route steps."
                            )
                            self.use_compass = PyImGui.checkbox("Use Bird's Eye Compass", self.use_compass)
                            self.use_rations = PyImGui.checkbox("Use Stalker's Rations", self.use_rations)
                            self.allow_single_use = PyImGui.checkbox(
                                "Allow single-use Compass / Rations", self.allow_single_use
                            )
                            PyImGui.text_wrapped(
                                "Compass and Rations: once per mission entry, including retries. Infinite versions are preferred; single-use versions require the option above."
                            )
                            PyImGui.text_wrapped(
                                "Uses this leader account's inventory. Followers do not consume items through these settings. Missing items are skipped."
                            )
            if self.configuration() != previous:
                self.save()

    def configuration(self) -> tuple[bool | int, ...]:
        return (
            self.multibox,
            self.hard_mode,
            self.replay_completed,
            self.retries,
            self.timeout_minutes,
            self.use_consets,
            self.use_compass,
            self.use_rations,
            self.allow_single_use,
        )

    def draw(self) -> None:
        with window_scope(MODULE_NAME) as visible:
            if visible:
                self.draw_main()
        self.draw_settings()
        draw_team_configuration_window(MODULE_NAME, title="Guardian solo hero team")

    def draw_main(self) -> None:
        PyImGui.text("First group: Prophecies missions 1-4")
        PyImGui.text_wrapped(self.status)
        if PyImGui.button("Settings"):
            self.settings_open = not self.settings_open
        PyImGui.text(
            f"{'Hard' if self.hard_mode else 'Normal'} Mode | {'Multibox' if self.multibox else 'Solo heroes'} | {'Rerun enabled' if self.replay_completed else 'Skip completed'}"
        )
        with disabled_scope(self.running):
            previous = tuple(self.selected)
            for index, mission in enumerate(MISSIONS):
                self.selected[index] = PyImGui.checkbox(mission.title, self.selected[index])
            if tuple(self.selected) != previous:
                self.save()
            if PyImGui.button("Start selected missions"):
                self.request_start = True
        if self.running:
            if PyImGui.button("Resume" if self.paused else "Pause"):
                self.set_paused(not self.paused)
            PyImGui.same_line()
            if PyImGui.button("Stop"):
                self.request_stop = True
            PyImGui.text(f"Mission {self.index + 1}/{len(self.queue)}; attempt {self.attempt}/{self.retries + 1}")
            PyImGui.text_wrapped(self.step)
            PyImGui.progress_bar(self.steps_done / max(1, self.steps_total))
        PyImGui.separator()
        PyImGui.text_wrapped(
            "Mission outposts must be unlocked. Followers need Messaging and the existing multibox runtime."
        )
        PyImGui.text_wrapped(
            "Factions and Nightfall integration is pending. Existing mission recipes are live-test candidates."
        )
        for line in self.history:
            PyImGui.text_wrapped(line)


_guardian: Guardian | None = None


def _get_guardian() -> Guardian | None:
    global _guardian
    if _guardian is None and _ready():
        _guardian = Guardian()
    return _guardian


def update() -> None:
    guardian = _get_guardian()
    if guardian is not None:
        try:
            guardian.update()
        except Exception as exc:
            guardian.stop(f"Stopped after runtime error: {type(exc).__name__}: {exc}")


def main() -> None:
    guardian = _get_guardian()
    if guardian is not None:
        guardian.draw()


def tooltip() -> None:
    PyImGui.text_wrapped(MODULE_DESCRIPTION)

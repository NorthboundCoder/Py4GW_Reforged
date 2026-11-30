"""Bounded Guardian queue using the existing modular compiler and BT helpers.

Initial group: the four opening Prophecies missions. Routes remain owned by
json/modular; this widget owns selection, party preparation and retries.
No core changes or AU3 runtime dependency. Followers use existing Messaging
and multibox helpers. Default retry budget is three after the initial attempt.
Previously earned mission/bonus targets are skipped rather than claimed as
evidence of a new completion. Live injected verification is still required.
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
from Py4GWCoreLib.modular.hero_setup import get_team_by_priority
from Py4GWCoreLib.modular.hero_setup_ui import draw_team_configuration_window
from Py4GWCoreLib.modular.hero_setup_ui import toggle_team_configuration_window
from Py4GWCoreLib.modular.ui_scope import disabled_scope
from Py4GWCoreLib.modular.ui_scope import window_scope
from Py4GWCoreLib.native_src.context.WorldContext import WorldContext
from Py4GWCoreLib.py4gwcorelib_src.BehaviorTree import BehaviorTree
from Py4GWCoreLib.py4gwcorelib_src.Settings import Settings
from Py4GWCoreLib.routines_src.BehaviourTrees import BT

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


GNW_ARMOR_STOPS: tuple[ArmorStop, ...] = (
    ArmorStop("West Patrol", "Crest", ModelID.Kilhn_Testibries_Crest.value),
    ArmorStop("East Patrol", "Cuisse", ModelID.Kilhn_Testibries_Cuisse.value),
    ArmorStop("North Patrol", "Greaves", ModelID.Kilhn_Testibries_Greaves.value),
    ArmorStop("To Bonfire", "Pauldron", ModelID.Kilhn_Testibries_Pauldron.value),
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
        self.gnw_scouted = False
        self.pause_started = 0.0
        self.steps_done = 0
        self.steps_total = 0
        self.request_start = False
        self.request_stop = False

    def save(self) -> None:
        for key, value in (
            ("multibox", self.multibox),
            ("hard_mode", self.hard_mode),
            ("retries", self.retries),
            ("timeout_minutes", self.timeout_minutes),
        ):
            self.settings.set("Run", key, value)
        for mission, selected in zip(MISSIONS, self.selected):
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

            def open_wreckage(_node: BehaviorTree.Node) -> BehaviorTree:
                return BT.Agents.MoveAndInteractWithGadget(
                    gadget_id=selected["gadget_id"],
                    pos=anchor,
                    search_distance=700,
                    interaction_count=2,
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
                            lambda: self.setup_status(f"GNW bonus: finding Wreckage for {stop.label}."),
                        ),
                        BehaviorTree.WaitUntilNode(
                            name=f"Find{stop.label}Wreckage",
                            condition_fn=find_wreckage,
                            timeout_ms=30000,
                            throttle_interval_ms=250,
                        ),
                        BehaviorTree.SubtreeNode(name="OpenVerifiedWreckage", subtree_fn=open_wreckage),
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

        return BehaviorTree.SubtreeNode(name=f"Collect GNW {stop.label}", subtree_fn=build)

    def verify_gnw_armor(self) -> BehaviorTree.NodeState:
        inventory = cast(_InventoryCounts, Inventory)
        missing = [stop.label for stop in GNW_ARMOR_STOPS if inventory.GetModelCount(stop.model_id) <= 0]
        if missing:
            self.log(f"GNW bonus incomplete; missing {', '.join(missing)}. Not proceeding to Kilnn.")
            return BehaviorTree.NodeState.FAILURE
        self.log("GNW bonus: all four distinct armor pieces verified before visiting Kilnn.")
        return BehaviorTree.NodeState.SUCCESS

    @staticmethod
    def fort_objective(objective_id: int) -> int:
        if not _ready() or Map.GetMapID() != 29 or not Map.IsExplorable() or Map.IsInCinematic():
            return -1
        context = WorldContext.get_context()
        if context is not None:
            for objective in context.mission_objectives or []:
                if objective.objective_id == objective_id:
                    # Current native quest bindings also use bit 0x2 for completion.
                    return 1 if objective.type & 2 else 0
        return -1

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
                    if owner not in (0, Player.GetAgentID()) or name.strip().casefold() != part.label.casefold():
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
                        BT.Agents.MoveAndInteractWithGadget(
                            gadget_id=1782,
                            pos=part.anchor,
                            search_distance=700,
                            interaction_count=1,
                            timeout_ms=30000,
                            multi_account=False,
                            log=True,
                        ).root,
                        BehaviorTree.WaitUntilNode(
                            name=f"Identify {part.label}", condition_fn=find_item, timeout_ms=30000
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

        return BehaviorTree.SubtreeNode(name=f"Collect named Fort part: {part.label}", subtree_fn=build)

    def begin_fort_delivery(self) -> None:
        if self.tree is None:
            raise RuntimeError("Fort Ranik delivery requires the owning BottingTree")
        controls = cast(_LootControls, self.tree)
        if self.fort_looting_before_delivery is None:
            self.fort_looting_before_delivery = controls.IsLootingEnabled()
        controls.SetLootingEnabled(False)

    def finish_fort_delivery(self) -> None:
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

        nodes: list[BehaviorTree.Node] = []
        if number == 1:
            nodes.append(
                BehaviorTree.ConditionNode(
                    condition_fn=lambda: all(self.fort_objective(p.objective_id) == 1 for p in FORT_PARTS)
                )
            )
        nodes.extend(
            [
                _action(
                    "Load trebuchet", lambda: self.log(f"Fort Ranik trebuchet {number}: loading (gadget={gadget_id}).")
                ),
                activate(),
                BT.Player.Wait(10000, log=True).root,
                _action(
                    "Fire trebuchet", lambda: self.log(f"Fort Ranik trebuchet {number}: firing (gadget={gadget_id}).")
                ),
                activate(),
                BT.Player.Wait(3000, log=True).root,
            ]
        )
        return BehaviorTree.SequenceNode(name=f"Load and fire Fort trebuchet {number}", children=nodes)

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
        self.finish_fort_delivery()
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
        self.queue = [m for m, selected in zip(MISSIONS, self.selected) if selected]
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
        self.log("Starting mission queue; already-earned mission and bonus targets will be skipped.")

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
        if self.all_rewards(mission):
            self.advance(f"Skipped {mission.title}: mission and bonus already earned by every participant.")
            return
        if not self.resume_attempt:
            self.attempt += 1
        self.resume_attempt = False
        try:
            self.build_attempt(mission)
        except Exception as exc:
            self.stop(f"Could not build {mission.title}: {type(exc).__name__}: {exc}")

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
        self.outcome = ""
        self.tree = tree
        tree.Start()

    def build_attempt(self, mission: Mission) -> None:
        self.gnw_scouted = False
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
                    for step, target in zip(pair, ("gadget", "item"))
                ):
                    raise ValueError(f"GNW {stop.route}: expected wreckage/pickup pair")
                points = cast(list[list[float]], steps[route_index].get("points", []))
                if not points or len(points[-1]) != 2:
                    raise ValueError(f"GNW {stop.route}: missing wreckage approach coordinate")
                armor_steps[route_index + 1] = (stop, (float(points[-1][0]), float(points[-1][1])))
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

            def progress(index: int = index, title: str = title) -> None:
                self.begin_step(index + 1, title)

            nodes.append(_action(f"Progress{index}", progress))
            segment_start = len(nodes)
            if index in fort_parts:
                nodes.append(_action("Suspend loot during Fort part delivery", self.begin_fort_delivery))
                nodes.append(self.fort_part_step(fort_parts[index]))
            elif index in fort_npcs:
                label, model_id, anchor, objective_id, completed = fort_npcs[index]
                nodes.append(self.fort_npc_step(label, model_id, anchor, objective_id, completed=completed))
                if completed and objective_id in {part.objective_id for part in FORT_PARTS}:
                    nodes.append(_action("Restore loot after verified Fort delivery", self.finish_fort_delivery))
            elif index in fort_firing:
                nodes.append(self.fort_trebuchet_step(fort_firing[index]))
            elif opening_calhaan:
                if step.get("target") != "npc" or previous_route != "To Gate":
                    raise ValueError("GNW opening interaction must follow To Gate and target an NPC")
                nodes.extend(
                    [
                        BT.Agents.TargetAndInteract(target_distance=700, log=True).root,
                        BT.Player.Wait(int(step.get("ms", 1000)), log=True).root,
                    ]
                )
            elif gate_lever:
                if index == 0 or steps[index - 1].get("name") != "Through Wall":
                    raise ValueError("GNW lever interaction must immediately follow Through Wall")
                points = cast(list[list[float]], steps[index - 1].get("points", []))
                if not points or len(points[-1]) != 2:
                    raise ValueError("GNW lever approach requires a final waypoint pair")
                nodes.append(self.gnw_lever_step((float(points[-1][0]), float(points[-1][1]))))
            elif index in armor_steps:
                stop, anchor = armor_steps[index]
                nodes.append(self.gnw_armor_step(stop, anchor))
            elif mission.outpost == 28 and kind == "route" and step.get("name") == "To Kilnn":
                nodes.append(BehaviorTree.ActionNode(name="RequireFourArmorPieces", action_fn=self.verify_gnw_armor))
                nodes.append(self.combat_route(step, direct=True))
            elif mission.outpost == 28 and kind == "route" and step.get("name") == "Defend the Wall":
                nodes.append(
                    BehaviorTree.WaitUntilNode(
                        name="VerifyGNWBonusTurnIn",
                        condition_fn=lambda: (
                            BehaviorTree.NodeState.SUCCESS
                            if _local_rewards(mission, self.hard_mode)[1]
                            else BehaviorTree.NodeState.RUNNING
                        ),
                        timeout_ms=30000,
                    )
                )
                nodes.append(self.gnw_scouting_route(step))
            elif mission.outpost == 28 and kind == "route" and step.get("name") == "Return to Start":
                nodes.append(_action("BeginGNWEscape", self.begin_gnw_escape))
                # Match the original GNW FollowPath route. As with MoveDirect,
                # supply the authored points to Move instead of replanning them.
                points = cast(list[list[float]], step.get("points", []))
                if not points or any(len(point) != 2 for point in points):
                    raise ValueError("GNW return route requires authored waypoint pairs")
                nodes.append(
                    BT.Movement.Move(
                        x=float(points[-1][0]),
                        y=float(points[-1][1]),
                        tolerance=300,
                        pause_on_combat=False,
                        path_points_override=[(float(x), float(y)) for x, y in points],
                        log=True,
                    ).root
                )
            elif (
                mission.outpost == 28
                and kind == "interact"
                and index > 0
                and steps[index - 1].get("name") == "Return to Start"
            ):
                nodes.append(
                    BehaviorTree.ChoiceNode(
                        name="GNW captain interaction or completed return",
                        children=[
                            BehaviorTree.ConditionNode(
                                condition_fn=lambda: _ready() and Map.IsOutpost() and Map.GetMapID() == 29
                            ),
                            compile_recipe_step_to_bt(dict(step), context).root,
                        ],
                    )
                )
            elif kind == "route" and step.get("mode") == "kill":
                route_step = {**step, "clear_area_radius": 1200.0} if mission.outpost == 29 else step
                nodes.append(self.combat_route(route_step, direct=mission.outpost in (28, 29)))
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

        def verifying() -> None:
            self.begin_step(len(steps) + 1, "Verify mission and bonus for every participant")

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
                lambda: self.finish_step(len(steps) + 1, "Verify mission and bonus for every participant"),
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
        if self.phase == "attempt" and self.queue[self.index].outpost in (28, 29):
            mission = self.queue[self.index]
            now = time.monotonic()
            if Map.IsMapReady() and Map.IsInCinematic():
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
                    f"Completed {self.queue[self.index].title}: mission and bonus verified for all participants."
                )
            elif self.outcome == "failure":
                self.fail(
                    f"{self.queue[self.index].title}: FAILED step {self.step_number}/{self.steps_total}: {self.step}; "
                    f"elapsed={time.monotonic() - self.step_started:.1f}s; {self.step_context()}"
                )
            elif Party.IsPartyDefeated():
                self.fail(f"{self.queue[self.index].title}: party defeated.")
            elif time.monotonic() - self.attempt_started > self.timeout_minutes * 60:
                self.fail(f"{self.queue[self.index].title}: attempt time limit reached at {self.step}.")
            else:
                self.tree.tick()

    def draw(self) -> None:
        with window_scope(MODULE_NAME) as visible:
            if not visible:
                return
            PyImGui.text("First group: Prophecies missions 1-4")
            PyImGui.text_wrapped(self.status)
            with disabled_scope(self.running):
                previous = (self.multibox, self.hard_mode, self.retries, self.timeout_minutes, tuple(self.selected))
                self.multibox = PyImGui.checkbox("Multibox (leader invites active accounts)", self.multibox)
                self.hard_mode = PyImGui.checkbox("Hard Mode", self.hard_mode)
                self.retries = max(0, min(20, PyImGui.input_int("Retries after first attempt", self.retries)))
                self.timeout_minutes = max(
                    5, min(180, PyImGui.input_int("Attempt limit (minutes)", self.timeout_minutes))
                )
                for index, mission in enumerate(MISSIONS):
                    self.selected[index] = PyImGui.checkbox(mission.title, self.selected[index])
                current = (self.multibox, self.hard_mode, self.retries, self.timeout_minutes, tuple(self.selected))
                if current != previous:
                    self.save()
                if PyImGui.button("Configure solo hero team"):
                    toggle_team_configuration_window(MODULE_NAME)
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
        draw_team_configuration_window(MODULE_NAME, title="Guardian solo hero team")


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

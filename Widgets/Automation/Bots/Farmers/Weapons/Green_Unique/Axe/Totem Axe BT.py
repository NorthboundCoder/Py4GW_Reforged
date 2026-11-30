from __future__ import annotations

from typing import Protocol
from typing import cast

from PyParty import PlayerPartyMember

from Py4GWCoreLib import GLOBAL_CACHE
from Py4GWCoreLib import Map
from Py4GWCoreLib import ModelID
from Py4GWCoreLib import Player
from Py4GWCoreLib import SharedCommandType
from Py4GWCoreLib import get_texture_for_model
from Py4GWCoreLib.BottingTree import BottingTree
from Py4GWCoreLib.Listeners import Listeners
from Py4GWCoreLib.py4gwcorelib_src.BehaviorTree import BehaviorTree
from Py4GWCoreLib.routines_src.BehaviourTrees import BT as RoutinesBT
from Sources.ApoSource.ApoBottingLib import wrappers as BT

BOT_NAME = "Totem Axe Farm BT"
MODULE_NAME = BOT_NAME
MODULE_ICON = "Assets\\Textures\\Module_Icons\\Totem Axe.png"
VENTARIS_REFUGE = 139
ETTINS_BACK = 44
REED_BOG = 45
THE_FALLS = 46

REED_BOG_PATH: list[tuple[float, float]] = [
    (-2194.33, -7495.35),
    (-2927.30, -6533.62),
    (-2630.00, -6562.77),
    (-6298.86, -7133.81),
]
FALLS_APPROACH: list[tuple[float, float]] = [
    (2705.70, -16301.66),
    (-6753.60, -19203.25),
    (-14549.87, -13156.52),
    (-18459.97, -8492.36),
    (-12080.85, -4276.94),
    (-13002.76, -5426.64),
]
BEHEMOTH_PATH: list[tuple[float, float]] = [
    (-4378.27, -3069.98),
    (-1975.55, -3460.72),
    (-269.69, -7053.63),
    (3633.49, -4326.72),
    (70.69, -1777.78),
    (-1975.55, -3460.72),
    (70.69, -1777.78),
    (-349.57, 2146.79),
    (1647.16, 2389.09),
    (1359.23, 4266.31),
    (-3830.96, 3598.69),
    (-5256.69, 4596.09),
    (-5391.62, 5708.04),
    (-10584.81, 7791.51),
    (2899.82, 6330.49),
    (3293.26, 8932.29),
    (1663.14, 10357.10),
    (2047.11, 12849.01),
    (3149.54, 15254.85),
]
BEHEMOTH_PATH_2: list[tuple[float, float]] = [
    (-3537.32, 19198.30),
    (-5542.02, 18472.33),
    (-7835.15, 18384.68),
    (-9752.22, 19234.68),
    (-6088.62, 16294.07),
    (-6110.05, 12170.46),
    (-5908.28, 14143.33),
    (-1520.87, 16605.64),
    (-269.50, 15357.26),
]

botting_tree: BottingTree | None = None


class _PartyPlayerNames(Protocol):
    def GetPlayerNameByLoginNumber(self, login_number: int) -> str: ...


def _pixel_stack() -> BehaviorTree:
    def _build(_node: BehaviorTree.Node) -> BehaviorTree:
        x, y = Player.GetXY()
        sender_email = Player.GetAccountEmail()
        players = cast(list[PlayerPartyMember], GLOBAL_CACHE.Party.GetPlayers())
        party_players = cast(_PartyPlayerNames, GLOBAL_CACHE.Party.Players)
        player_names = {party_players.GetPlayerNameByLoginNumber(player.login_number) for player in players}
        # Match the original farmer: only stack party players on this map.
        recipients = [
            account.AccountEmail
            for account in GLOBAL_CACHE.ShMem.GetAllAccountData()
            if account.AccountEmail != sender_email
            and account.AgentData.Map.MapID == Map.GetMapID()
            and account.AgentData.CharacterName in player_names
        ]
        # Match the FSM: dispatch once, then use the route's bridge settle wait.
        # A follower may take longer than a dispatch timeout to finish stacking.
        return RoutinesBT.Shared.SendCommand(
            command=SharedCommandType.PixelStack,
            params=(x, y, 0.0, 0.0),
            recipients=recipients,
            refs_blackboard_key="totem_axe_stack_refs",
            log=True,
        )

    return BT.Subtree("PixelStackParty", _build)


def _farm_cycle() -> BehaviorTree:
    return BT.Sequence(
        name="TotemAxeFarmCycle",
        children=[
            BT.Subtree("ConfigureMultibox", lambda _node: _get_bot().Config.Multibox_Aggressive()),
            # A failed route restarts this named step, including from an explorable.
            # Party changes must only run after travel has completed in the outpost.
            BT.Travel(target_map_id=VENTARIS_REFUGE, hard_mode=False, log=True),
            BT.WaitUntilOnOutpost(),
            # The FSM farmer only kicks followers. CreateParty also calls the
            # native LeaveParty path, which crashed the reported startup runs.
            RoutinesBT.Multibox.KickAllAccounts(),
            RoutinesBT.Multibox.SummonAllAccounts(),
            BT.Wait(4000),
            RoutinesBT.Multibox.InviteAllAccounts(),
            BT.MoveAndExitMap((-15432.0, 115.0), target_map_id=ETTINS_BACK),
            BT.MoveAndExitMap((-23253.0, -11516.0), target_map_id=REED_BOG),
            BT.Move(REED_BOG_PATH),
            BT.MoveAndExitMap((-6489.0, -8230.0), target_map_id=THE_FALLS),
            BT.Move(FALLS_APPROACH),
            _pixel_stack(),
            BT.Wait(6000),
            BT.Move([(-11127.64, -1070.10), (-5447.10, -1369.62)]),
            BT.Move(BEHEMOTH_PATH),
            _pixel_stack(),
            BT.Wait(6000),
            BT.MoveDirect((3062.96, 15896.36)),
            _pixel_stack(),
            BT.Wait(4000),
            BT.MoveDirect((2835.07, 17391.36)),
            _pixel_stack(),
            BT.Wait(6000),
            BT.Move(BEHEMOTH_PATH_2),
            BT.LogMessage("Route complete; waiting for combat before resigning.", module_name=BOT_NAME),
            BT.WaitUntilOutOfCombat(),
            BT.Resign(wait_for_map_load=True, target_map_id=VENTARIS_REFUGE, multi_account=True, log=True),
            BT.WaitUntilOnOutpost(),
            BT.LogMessage("Returned to Ventari's Refuge; starting the next farm cycle.", module_name=BOT_NAME),
        ],
    )


def _get_bot() -> BottingTree:
    global botting_tree
    if botting_tree is None:
        # Resign suppresses wipe recovery while waiting for the return map.
        # The listener owns the defeat-dialog return during that interval.
        Listeners.AutoReturnOnDefeat.Enable()
        tree = BottingTree(BOT_NAME, multi_account=True, pause_on_combat=True, auto_loot=True)
        tree.SetNamedPlannerSteps([("Farm Totem Axes", _farm_cycle)], name=BOT_NAME, repeat=True)
        tree.Config.ConfigureUpkeep(looting_enabled=True, auto_inventory_handler_enabled=True)
        botting_tree = tree
    return botting_tree


def update() -> None:
    _get_bot().tick()


def main() -> None:
    _get_bot().UI.draw_window(icon_path=get_texture_for_model(model_id=ModelID.Totem_Axe))


def tooltip() -> str:
    return (
        "Totem Axe farmer using BottingTree.\n"
        "Farms Root Behemoths in The Falls, starting at Ventari's Refuge.\n"
        "Normal Mode; 6-8 well-geared accounts, with Messaging enabled on all accounts.\n"
        "Run on the party leader only. The BT controller manages HeroAI and looting.\n"
        "The party is regrouped at the start of each run and after wipe recovery."
    )

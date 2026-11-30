"""Underworld BottingTree migration, first bounded slice.

This file deliberately stops at the legacy bot's default-config FSM step 64:
all active multibox accounts have been summoned to the selected Underworld
entry outpost and are confirmed on the leader's map. Party invitation, Hard
Mode, Passage Scroll use, and the Underworld route are intentionally outside
this first slice.
"""

from __future__ import annotations

import time
from typing import Callable

import PyImGui

from Py4GWCoreLib.BottingTree import BottingTree
from Py4GWCoreLib.enums_src.Map_enums import name_to_map_id
from Py4GWCoreLib.enums_src.Multiboxing_enums import SharedCommandType
from Py4GWCoreLib.py4gwcorelib_src.BehaviorTree import BehaviorTree
from Py4GWCoreLib.py4gwcorelib_src.Settings import Settings
from Py4GWCoreLib.routines_src.BehaviourTrees import BT as RoutinesBT
from Py4GWCoreLib.routines_src.behaviourtrees_src.shared import BTShared
from Sources.ApoSource.ApoBottingLib import wrappers as BT


MODULE_NAME = "Underworld BT"
MODULE_ICON = "Assets/Textures/Module_Icons/Underworld.png"
SETTINGS_PATH = "Widgets/Config/UnderworldBT.ini"
SETTINGS_SECTION = "Underworld BT"

Step = tuple[str, Callable[[], BehaviorTree]]

UW_ENTRYPOINTS: tuple[tuple[str, str, int], ...] = (
    ("embark_beach", "Embark Beach", int(name_to_map_id["Embark Beach"])),
    ("temple_of_the_ages", "Temple of the Ages", int(name_to_map_id["Temple of the Ages"])),
    ("chantry_of_secrets", "Chantry of Secrets", int(name_to_map_id["Chantry of Secrets"])),
    ("zin_ku_corridor", "Zin Ku Corridor", int(name_to_map_id["Zin Ku Corridor"])),
)

_settings = Settings(SETTINGS_PATH, "global")
_entrypoint_key = str(
    _settings.get_str(SETTINGS_SECTION, "entrypoint", "embark_beach")
    or "embark_beach"
)
_inventory_refill_enabled = bool(
    _settings.get_bool(SETTINGS_SECTION, "inventory_refill_enabled", True)
)
_restock_consumables = bool(
    _settings.get_bool(SETTINGS_SECTION, "restock_consumables", True)
)
_restock_quantity = max(
    0,
    int(_settings.get_int(SETTINGS_SECTION, "restock_quantity", 4)),
)

botting_tree: BottingTree | None = None
initialized = False


def _save_settings() -> None:
    _settings.set(SETTINGS_SECTION, "entrypoint", _entrypoint_key)
    _settings.set(
        SETTINGS_SECTION,
        "inventory_refill_enabled",
        _inventory_refill_enabled,
    )
    _settings.set(
        SETTINGS_SECTION,
        "restock_consumables",
        _restock_consumables,
    )
    _settings.set(SETTINGS_SECTION, "restock_quantity", _restock_quantity)


def _selected_entrypoint() -> tuple[str, int]:
    for key, label, map_id in UW_ENTRYPOINTS:
        if key == _entrypoint_key:
            return label, map_id
    return UW_ENTRYPOINTS[0][1], UW_ENTRYPOINTS[0][2]


def _draw_config() -> None:
    global _entrypoint_key
    global _inventory_refill_enabled
    global _restock_consumables
    global _restock_quantity

    labels = [label for _, label, _ in UW_ENTRYPOINTS]
    keys = [key for key, _, _ in UW_ENTRYPOINTS]
    try:
        current_index = keys.index(_entrypoint_key)
    except ValueError:
        current_index = 0

    PyImGui.text_wrapped(
        "First migration slice only: stops after every account reaches the "
        "selected UW entry outpost (legacy default-config FSM step 64)."
    )
    PyImGui.separator()

    selected_index = PyImGui.combo("Entry outpost", current_index, labels)
    selected_index = max(0, min(int(selected_index), len(keys) - 1))
    if selected_index != current_index:
        _entrypoint_key = keys[selected_index]
        _save_settings()

    refill = PyImGui.checkbox(
        "Run MerchantRules before gathering party",
        _inventory_refill_enabled,
    )
    if refill != _inventory_refill_enabled:
        _inventory_refill_enabled = bool(refill)
        _save_settings()

    restock = PyImGui.checkbox(
        "Restock conset and pcons",
        _restock_consumables,
    )
    if restock != _restock_consumables:
        _restock_consumables = bool(restock)
        _save_settings()

    quantity = max(
        0,
        int(PyImGui.input_int("Restock quantity", _restock_quantity)),
    )
    if quantity != _restock_quantity:
        _restock_quantity = quantity
        _save_settings()


def _draw_help() -> None:
    PyImGui.text_wrapped(
        "This is a deliberately incomplete BottingTree migration of the "
        "Underworld bot. It validates outpost preparation, optional inventory "
        "maintenance, randomized travel, and multibox account synchronization."
    )
    PyImGui.spacing()
    PyImGui.text_wrapped(
        "It does not invite the accounts, set Hard Mode, consume the Passage "
        "Scroll, or enter the Underworld yet. Completion at the cutoff is "
        "therefore expected, not a stalled run."
    )


def _configure_tree(tree: BottingTree) -> None:
    tree.Config.ConfigureUpkeep(
        looting_enabled=False,
        resurrection_scroll=False,
        auto_inventory_handler_enabled=True,
        enable_party_wipe_recovery=False,
        heroai_state_logging=False,
    )


def _inventory_maintenance_node() -> BehaviorTree:
    def _build(_node: BehaviorTree.Node) -> BehaviorTree:
        if not _inventory_refill_enabled:
            return BT.Succeeder("Inventory Maintenance Disabled")

        request_id = f"uw_bt_refill_{int(time.monotonic() * 1000)}"
        children: list[BehaviorTree] = [
            BT.LeaveParty(),
            BT.TravelGH(),
            RoutinesBT.Multibox.SummonAllAccounts(
                refs_blackboard_key="uw_bt_gh_summon_refs",
                timeout_ms=90_000,
                poll_interval_ms=250,
                log=True,
            ),
            BTShared.SendAndWait(
                command=SharedCommandType.MerchantRules,
                params=(3.0, 0.0, 0.0, 0.0),
                extra_data=(request_id, "Execute", "", ""),
                include_self=True,
                refs_blackboard_key="uw_bt_merchant_refs",
                timeout_ms=180_000,
                poll_interval_ms=250,
                log=True,
            ),
        ]

        if _restock_consumables and _restock_quantity > 0:
            quantity = float(_restock_quantity)
            children.extend(
                (
                    BTShared.SendAndWait(
                        command=SharedCommandType.RestockConset,
                        params=(quantity, 0.0, 0.0, 0.0),
                        include_self=True,
                        refs_blackboard_key="uw_bt_conset_restock_refs",
                        timeout_ms=180_000,
                        poll_interval_ms=250,
                        log=True,
                    ),
                    BTShared.SendAndWait(
                        command=SharedCommandType.RestockAllPcons,
                        params=(quantity, 0.0, 0.0, 0.0),
                        include_self=True,
                        refs_blackboard_key="uw_bt_pcon_restock_refs",
                        timeout_ms=180_000,
                        poll_interval_ms=250,
                        log=True,
                    ),
                )
            )

        return BT.Sequence(
            name="Optional Underworld Inventory Maintenance",
            children=children,
        )

    return BT.Subtree(
        name="Resolve Optional Inventory Maintenance",
        subtree_fn=_build,
    )


def _travel_to_entrypoint_node() -> BehaviorTree:
    def _build(_node: BehaviorTree.Node) -> BehaviorTree:
        label, map_id = _selected_entrypoint()
        return BT.Sequence(
            name=f"Travel To {label}",
            children=[
                BT.LeaveParty(),
                BT.Travel(
                    target_map_id=map_id,
                    random_travel=True,
                    region_pool="eu",
                    log=True,
                ),
            ],
        )

    return BT.Subtree(
        name="Resolve Underworld Entry Outpost",
        subtree_fn=_build,
    )


def _summon_accounts_to_entrypoint_node() -> BehaviorTree:
    return RoutinesBT.Multibox.SummonAllAccounts(
        refs_blackboard_key="uw_bt_entry_summon_refs",
        timeout_ms=90_000,
        poll_interval_ms=250,
        log=True,
    )


def _cutoff_reached_node() -> BehaviorTree:
    label, map_id = _selected_entrypoint()
    return BT.LogMessage(
        message=(
            "Underworld BT first slice complete: legacy FSM step 64 boundary "
            f"reached at {label} (map {map_id})."
        ),
        module_name=MODULE_NAME,
    )


def get_execution_steps() -> list[Step]:
    return [
        (
            "Initialize: Wait Until Outpost Is Ready",
            lambda: BT.Sequence(
                name="Wait Until Outpost Is Ready",
                children=[
                    BT.WaitUntilOnOutpost(timeout_ms=90_000),
                    BT.Wait(5_000),
                ],
            ),
        ),
        (
            "Initialize: Kick Existing Follower Accounts",
            lambda: RoutinesBT.Multibox.KickAllAccounts(
                timeout_ms=30_000,
                poll_interval_ms=250,
                log=True,
            ),
        ),
        ("Initialize: Inventory Maintenance", _inventory_maintenance_node),
        ("Initialize: Travel To Entry Outpost", _travel_to_entrypoint_node),
        (
            "Initialize: Summon Accounts To Entry Outpost",
            _summon_accounts_to_entrypoint_node,
        ),
        ("Cutoff: Legacy FSM Step 64 Reached", _cutoff_reached_node),
    ]


def ensure_botting_tree() -> BottingTree:
    global botting_tree

    if botting_tree is None:
        botting_tree = BottingTree.Create(
            MODULE_NAME,
            main_routine=get_execution_steps(),
            routine_name="MultiAccountSequence",
            repeat=False,
            multi_account=True,
            isolation_enabled=False,
            activate_widget_list=("MerchantRules",),
            configure_fn=_configure_tree,
        )
        botting_tree.UI.override_draw_help(_draw_help)

    return botting_tree


def main() -> None:
    global initialized

    if not initialized:
        ensure_botting_tree()
        initialized = True

    tree = ensure_botting_tree()
    tree.tick()
    tree.UI.draw_window(
        icon_path=MODULE_ICON,
        main_child_dimensions=(410, 400),
        extra_tabs=[("Config", _draw_config)],
    )


if __name__ == "__main__":
    main()

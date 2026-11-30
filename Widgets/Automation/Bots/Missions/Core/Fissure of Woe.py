import os
import time
from dataclasses import dataclass
from typing import Callable

import PySystem
import PyImGui

from Py4GWCoreLib.BottingTree import BottingTree
from Py4GWCoreLib.py4gwcorelib_src.Settings import Settings
from Py4GWCoreLib.py4gwcorelib_src.JsonFactory import JsonFactory
from Py4GWCoreLib.Map import Map
from Py4GWCoreLib.Player import Player
from Py4GWCoreLib.GlobalCache import GLOBAL_CACHE
from Py4GWCoreLib.Inventory import Inventory
from Py4GWCoreLib.py4gwcorelib_src.Console import ConsoleLog
from Py4GWCoreLib.enums_src.Py4GW_enums import Console
from Py4GWCoreLib.enums_src.Multiboxing_enums import SharedCommandType
from Py4GWCoreLib.enums_src.Hero_enums import HeroType
from Py4GWCoreLib.ImGui_src.ImGuisrc import ImGui

from Py4GWCoreLib.py4gwcorelib_src.BehaviorTree import BehaviorTree
from Py4GWCoreLib.routines_src.behaviourtrees_src.constants.lists import CONSET_UPKEEPS, CONSUMABLE_UPKEEPS
from Py4GWCoreLib.routines_src.behaviourtrees_src.composite import BTComposite
from Py4GWCoreLib.routines_src.behaviourtrees_src.shared import BTShared
from Py4GWCoreLib.routines_src.BehaviourTrees import BT as RoutinesBT
from Sources.ApoSource.ApoBottingLib import wrappers as BT
from Py4GWCoreLib.enums import Range
from Py4GWCoreLib.enums_src.Model_enums import ModelID
from Py4GWCoreLib.EnemyBlacklist import EnemyBlacklist
from Widgets.System.Messaging import get_inventory_state, reset_inventory_state

MODULE_NAME = 'Fissure of Woe Farm'
INI_PATH = 'Widgets/Automation/Bots/Missions/Core/Fissure of Woe Farm'
INI_FILENAME = 'Fissure_of_Woe_Farm.ini'

# ── Map IDs ──────────────────────────────────────────────────────────────────
CHANTRY_OF_SECRETS  = 393
THE_FISSURE_OF_WOE  = 34

# ── Balthazar statue donation entry (Chantry of Secrets) ─────────────────────
CHANTRY_STATUE_POS      = (-9870.0, 990.0)
FOW_DONATE_GOLD_TARGET  = 10000
FOW_DONATE_DIALOG_1     = 0x85
FOW_DONATE_DIALOG_2     = 0x86

# ── Item model IDs ────────────────────────────────────────────────────────────
FOW_SCROLL_MODEL_ID        = ModelID.Passage_Scroll_Fow.value
SUMMONING_CRYSTAL_MODEL_ID = ModelID.Legionnaire_Summoning_Crystal.value
UNHOLY_TEXTS_MODEL_ID      = 2619

# ── Consumable upkeep (conset / pcons / summoning stones) ───────────────────
# Ported from Shards Of Orr / Tunnels of the Forsaken's consumable config.
SUMMON_MODEL_IDS = (30209, 37810, 31155)  # Tengu Summon, Legionnaire Summoning Crystal, Mysterious Summon
PCON_UPKEEPS = tuple(int(model_id) for model_id in CONSUMABLE_UPKEEPS if int(model_id) not in CONSET_UPKEEPS)
CONSET_RESTOCK_ITEMS: tuple[tuple[int, int], ...] = tuple((int(model_id), 10) for model_id in CONSET_UPKEEPS)
PCON_RESTOCK_ITEMS: tuple[tuple[int, int], ...] = tuple((int(model_id), 10) for model_id in PCON_UPKEEPS)
SUMMON_RESTOCK_ITEMS: tuple[tuple[int, int], ...] = tuple((model_id, 10) for model_id in SUMMON_MODEL_IDS)

# ── Enemy model IDs ───────────────────────────────────────────────────────────
SHARD_WOLF_MODEL_ID = 2835

# ── Enemies that must never be attacked ───────────────────────────────────────
# The Wailing Lord is only pulled to check quest progress (see
# _wailing_lord_pull_loop_node); he must survive the whole run, so he is kept
# out of auto-combat targeting via the (name-based, no model ID available) blacklist.
WAILING_LORD_NAME = 'Wailing Lord'

# ── Quest IDs ─────────────────────────────────────────────────────────────────
QUEST_TOWER_OF_COURAGE          = 212
QUEST_ARMY_OF_DARKNESS          = 203
QUEST_THE_WAILING_LORD          = 204
QUEST_A_GIFT_OF_GRIFFONS        = 205
QUEST_SLAVES_OF_MENZIES         = 206
QUEST_RESTORE_THE_TEMPLE_OF_WAR = 207
QUEST_THE_HUNT                  = 208
QUEST_THE_ETERNAL_FORGEMASTER   = 209
QUEST_TOWER_OF_STRENGTH         = 211
QUEST_DEFEND_THE_TEMPLE_OF_WAR  = 202
QUEST_KHOBAY_THE_BETRAYER       = 224

# ── Quest dialog wparams (raw GW dialog codes, universal across clients) ─────
TOWER_OF_COURAGE_ACCEPT           = 0x80D401
TOWER_OF_COURAGE_REWARD           = 0x80D407
WAILING_LORD_ACCEPT               = 0x80CC01
WAILING_LORD_REWARD               = 0x80CC07
WAILING_LORD_REWARD_2             = 0x80CC06
ARMY_OF_DARKNESS_ACCEPT           = 0x80CB01
ARMY_OF_DARKNESS_PROGRESS         = 0x80CB07
ETERNAL_FORGEMASTER_ACCEPT        = 0x80D101
ETERNAL_FORGEMASTER_REWARD        = 0x80D107
DEFEND_TEMPLE_OF_WAR_ACCEPT       = 0x80CA01
DEFEND_TEMPLE_OF_WAR_REWARD       = 0x80CA07
RESTORE_TEMPLE_OF_WAR_ACCEPT      = 0x80CF01
RESTORE_TEMPLE_OF_WAR_ACCEPT_2    = 0x80CF03
RESTORE_TEMPLE_OF_WAR_REWARD      = 0x80CF07
RESTORE_TEMPLE_OF_WAR_REWARD_2    = 0x80CF06
KHOBAY_THE_BETRAYER_ACCEPT        = 0x80E001
KHOBAY_THE_BETRAYER_ACCEPT_2      = 0x80E003
KHOBAY_THE_BETRAYER_REWARD        = 0x80E007
KHOBAY_THE_BETRAYER_REWARD_2      = 0x80E006
TOWER_OF_STRENGTH_ACCEPT          = 0x80D301
TOWER_OF_STRENGTH_REWARD          = 0x80D307
THE_HUNT_ACCEPT                   = 0x80D001
SLAVES_OF_MENZIES_ACCEPT          = 0x80CE01
SLAVES_OF_MENZIES_REWARD          = 0x80CE07
A_GIFT_OF_GRIFFONS_ACCEPT         = 0x80CD01
A_GIFT_OF_GRIFFONS_REWARD         = 0x80CD07

Step = tuple[str, Callable[[], BehaviorTree]]

botting_tree: BottingTree | None = None

# ── Inventory maintenance ────────────────────────────────────────────────────
ID_KIT_MODEL_IDS = (int(ModelID.Identification_Kit.value), int(ModelID.Superior_Identification_Kit.value))
SALVAGE_KIT_MODEL_IDS = (int(ModelID.Expert_Salvage_Kit.value),)
MERCHANT_RULES_WIDGET_NAME = "MerchantRules"
INVENTORY_PLUS_WIDGET_NAME = "InventoryPlus"
INVENTORY_MAINTENANCE_RETRY_COUNT = 2
INVENTORY_SNAPSHOT_SETTLE_MS = 2_000
INVENTORY_MERCHANT_TIMEOUT_MS = 240_000
_INVENTORY_QUERY_POLL_MS = 200
_INVENTORY_QUERY_TIMEOUT_MS = 10_000

_inventory_status_snapshot: dict[str, dict[str, object]] = {}

# ── Bot settings (persisted to INI via Settings, self-binding/self-saving) ───
_SETTINGS_SECTION = 'Settings'
_settings = Settings(f'{INI_PATH}/{INI_FILENAME}', 'account')
_hero_config = JsonFactory(f'{INI_PATH}/Fissure_of_Woe_Heroes.json', 'account')
_use_hard_mode: bool = _settings.get_bool(_SETTINGS_SECTION, 'use_hard_mode', True)
_use_scrolls: bool = _settings.get_bool(_SETTINGS_SECTION, 'use_scrolls', False)
_restock_conset: bool = _settings.get_bool(_SETTINGS_SECTION, 'restock_conset', True)
_activate_conset: bool = _settings.get_bool(_SETTINGS_SECTION, 'activate_conset', True)
_restock_pcons: bool = _settings.get_bool(_SETTINGS_SECTION, 'restock_pcons', True)
_activate_pcons: bool = _settings.get_bool(_SETTINGS_SECTION, 'activate_pcons', True)
_use_summoning_stone: bool = _settings.get_bool(_SETTINGS_SECTION, 'use_summoning_stone', True)
_inventory_maintenance_enabled: bool = _settings.get_bool(_SETTINGS_SECTION, 'inventory_maintenance_enabled', True)
_inventory_min_free_slots: int = max(0, _settings.get_int(_SETTINGS_SECTION, 'inventory_min_free_slots', 5))
_inventory_min_id_kits: int = max(0, _settings.get_int(_SETTINGS_SECTION, 'inventory_min_id_kits', 1))
_inventory_min_salvage_kits: int = max(0, _settings.get_int(_SETTINGS_SECTION, 'inventory_min_salvage_kits', 2))

# ── Party mode (Single Account with Heroes / Multiboxing) ───────────────────
_party_mode: int = 1 if _settings.get_bool(_SETTINGS_SECTION, 'use_multibox_alts', True) else 0
_tree_party_mode: int | None = None  # party mode the current botting_tree was built for
_heroes_setup_done: bool = False
_configured_consumable_upkeeps: tuple[int, ...] = ()
_wailing_lord_blacklist_owned: bool = False
_fow_looting_suspended: bool = False

_RUNTIME_SECTION = 'Runtime'
_WAILING_LORD_BLACKLIST_OWNED_KEY = 'wailing_lord_blacklist_owned'
_RUN_RESTART_STEP = 'Initialize: Travel to Chantry of Secrets'


def _is_multibox() -> bool:
    return _party_mode == 1


# ── Hero config ──────────────────────────────────────────────────────────────
@dataclass
class _PartyHeroSlot:
    hero_id: int = 0
    template: str = ""


def _humanize_hero_name(enum_name: str) -> str:
    if enum_name == "None_":
        return "<Empty>"
    words: list[str] = []
    current = enum_name[0]
    for char in enum_name[1:]:
        if (char.isupper() and not current[-1].isupper()) or (char.isdigit() and not current[-1].isdigit()):
            words.append(current)
            current = char
        else:
            current += char
    words.append(current)
    return " ".join(words)


_HERO_OPTIONS: list[HeroType] = [HeroType.None_] + sorted(
    [h for h in HeroType if h != HeroType.None_],
    key=lambda h: _humanize_hero_name(h.name),
)
_HERO_OPTION_LABELS: list[str] = [_humanize_hero_name(h.name) for h in _HERO_OPTIONS]
_HERO_ID_TO_OPTION_INDEX: dict[int, int] = {int(h): i for i, h in enumerate(_HERO_OPTIONS)}

_HERO_ICON_FILENAMES: dict[HeroType, str] = {
    HeroType.Norgu: "Norgu-icon.jpg",           HeroType.Goren: "Goren-icon.jpg",
    HeroType.Tahlkora: "Tahlkora-icon.jpg",      HeroType.MasterOfWhispers: "MasterOfWhispers-icon.jpg",
    HeroType.AcolyteJin: "AcolyteSousuke-icon.jpg", HeroType.Koss: "Koss-icon.jpg",
    HeroType.Dunkoro: "Dunkoro-icon.jpg",        HeroType.AcolyteSousuke: "AcolyteSousuke-icon.jpg",
    HeroType.Melonni: "Melonni-icon.jpg",        HeroType.ZhedShadowhoof: "ZhedShadowhoof-icon.jpg",
    HeroType.GeneralMorgahn: "GeneralMorgahn-icon.jpg", HeroType.MagridTheSly: "MargridTheSly-icon.jpg",
    HeroType.Zenmai: "Zenmai-icon.jpg",          HeroType.Olias: "Olias-icon.jpg",
    HeroType.Razah: "Razah-icon.jpg",            HeroType.MOX: "M.O.X.-icon.jpg",
    HeroType.KeiranThackeray: "KeiranThackeray-icon.jpg", HeroType.Jora: "Jora-icon.jpg",
    HeroType.PyreFierceshot: "Pyre_Fierceshot-icon.jpg", HeroType.Anton: "Anton-icon.jpg",
    HeroType.Livia: "Livia-icon.jpg",            HeroType.Hayda: "Hayda-icon.jpg",
    HeroType.Kahmu: "Kahmu-icon.jpg",            HeroType.Gwen: "Gwen-icon.jpg",
    HeroType.Xandra: "Xandra-icon.jpg",          HeroType.Vekk: "Vekk-icon.jpg",
    HeroType.Ogden: "Ogden_Stonehealer-icon.jpg", HeroType.Miku: "Miku-icon.jpg",
    HeroType.ZeiRi: "Zei_Ri-icon.jpg",
}

_DEFAULT_HERO_TEMPLATES: dict[HeroType, str] = {}  # fill with preferred templates, if any

_HERO_SLOTS_COUNT = 7
_hero_slots: list[_PartyHeroSlot] = [_PartyHeroSlot() for _ in range(_HERO_SLOTS_COUNT)]
_hero_config_dirty: bool = False
_hero_config_status: str = ""
_HERO_ICONS_BASE = os.path.normpath(os.path.join(
    PySystem.Console.get_projects_path(), "..", "Property-of-Wick-Divinus-and-Kendor",
    "PVE Skills Unlocker", "Textures", "Skill_Icons",
))
_hero_icon_path_cache: dict[int, str | None] = {}


def _save_settings() -> None:
    _settings.set(_SETTINGS_SECTION, 'use_hard_mode', _use_hard_mode)
    _settings.set(_SETTINGS_SECTION, 'use_scrolls', _use_scrolls)
    _settings.set(_SETTINGS_SECTION, 'use_multibox_alts', _is_multibox())
    _settings.set(_SETTINGS_SECTION, 'restock_conset', _restock_conset)
    _settings.set(_SETTINGS_SECTION, 'activate_conset', _activate_conset)
    _settings.set(_SETTINGS_SECTION, 'restock_pcons', _restock_pcons)
    _settings.set(_SETTINGS_SECTION, 'activate_pcons', _activate_pcons)
    _settings.set(_SETTINGS_SECTION, 'use_summoning_stone', _use_summoning_stone)
    _settings.set(_SETTINGS_SECTION, 'inventory_maintenance_enabled', _inventory_maintenance_enabled)
    _settings.set(_SETTINGS_SECTION, 'inventory_min_free_slots', _inventory_min_free_slots)
    _settings.set(_SETTINGS_SECTION, 'inventory_min_id_kits', _inventory_min_id_kits)
    _settings.set(_SETTINGS_SECTION, 'inventory_min_salvage_kits', _inventory_min_salvage_kits)


def _draw_bot_config() -> None:
    global _party_mode
    global _use_hard_mode, _use_scrolls
    global _restock_conset, _activate_conset, _restock_pcons, _activate_pcons, _use_summoning_stone
    global _inventory_maintenance_enabled
    global _inventory_min_free_slots, _inventory_min_id_kits, _inventory_min_salvage_kits

    changed = False
    upkeep_changed = False

    PyImGui.text('Party Mode')
    new_mode = PyImGui.radio_button('Single Account with Heroes', _party_mode, 0)
    PyImGui.same_line(0, 16)
    new_mode = PyImGui.radio_button('Multiboxing', new_mode, 1)
    if new_mode != _party_mode:
        _party_mode = int(new_mode)
        _save_settings()
        _rebuild_tree_for_party_mode()

    if _is_multibox():
        PyImGui.text_colored('Multibox: alt accounts are summoned and invited automatically.', (0.6, 0.9, 1.0, 1.0))
    else:
        PyImGui.text_colored('Single account: heroes configured on the Heroes tab are loaded automatically.', (0.7, 1.0, 0.7, 1.0))

    PyImGui.separator()

    new_hm = PyImGui.checkbox('Hard Mode', _use_hard_mode)
    if new_hm != _use_hard_mode:
        _use_hard_mode = new_hm
        changed = True
    new_scrolls = PyImGui.checkbox('Use Passage Scrolls to enter (off = kneel & donate at the Balthazar statue)', _use_scrolls)
    if new_scrolls != _use_scrolls:
        _use_scrolls = new_scrolls
        changed = True

    PyImGui.separator()
    PyImGui.text('Consumables')

    value = PyImGui.checkbox('Restock conset from storage', _restock_conset)
    if value != _restock_conset:
        _restock_conset = value
        changed = True

    value = PyImGui.checkbox('Activate / maintain conset', _activate_conset)
    if value != _activate_conset:
        _activate_conset = value
        changed = True
        upkeep_changed = True

    value = PyImGui.checkbox('Restock pcons from storage', _restock_pcons)
    if value != _restock_pcons:
        _restock_pcons = value
        changed = True

    value = PyImGui.checkbox('Activate / maintain pcons', _activate_pcons)
    if value != _activate_pcons:
        _activate_pcons = value
        changed = True
        upkeep_changed = True

    value = PyImGui.checkbox('Use summoning stones', _use_summoning_stone)
    if value != _use_summoning_stone:
        _use_summoning_stone = value
        changed = True

    PyImGui.separator()
    PyImGui.text('Inventory maintenance')

    value = PyImGui.checkbox('Run MerchantRules when inventory is low', _inventory_maintenance_enabled)
    if value != _inventory_maintenance_enabled:
        _inventory_maintenance_enabled = value
        changed = True

    if _inventory_maintenance_enabled:
        value = max(0, int(PyImGui.input_int('Minimum free slots', _inventory_min_free_slots)))
        if value != _inventory_min_free_slots:
            _inventory_min_free_slots = value
            changed = True

        value = max(0, int(PyImGui.input_int('Minimum ID kits (0 = disabled)', _inventory_min_id_kits)))
        if value != _inventory_min_id_kits:
            _inventory_min_id_kits = value
            changed = True

        value = max(0, int(PyImGui.input_int('Minimum salvage kits (0 = disabled)', _inventory_min_salvage_kits)))
        if value != _inventory_min_salvage_kits:
            _inventory_min_salvage_kits = value
            changed = True

        PyImGui.text_wrapped(
            'Checked when every account returns to Chantry of Secrets. If any active account '
            'falls below a threshold, MerchantRules runs on ALL active accounts together.'
        )

    if changed:
        _save_settings()

    if upkeep_changed:
        _sync_consumable_upkeeps()


def _draw_help_page() -> None:
    PyImGui.text('Fissure of Woe Farm')
    PyImGui.separator()
    PyImGui.text('Requirements')
    PyImGui.separator()
    PyImGui.text('- Single Account with Heroes, or Multiboxing with up to 7 follower accounts;')
    PyImGui.text('  set in the Bot Config tab (Single Account needs heroes configured on the')
    PyImGui.text('  Heroes tab).')
    PyImGui.text('- Default entry: leader kneels and donates >= 10k gold at the Balthazar statue')
    PyImGui.text('  in Chantry of Secrets (whole party enters together, like a mission).')
    PyImGui.text('- Optional entry (Bot Config tab): each account uses its own Passage Scroll to the')
    PyImGui.text('  Fissure of Woe instead — requires every account to carry one and to have it')
    PyImGui.text('  opted in as a consumable in their Pycons config.')
    PyImGui.text('- Consets, pcons, and summoning stones restocked and maintained per the toggles on the')
    PyImGui.text('  Bot Config tab (Consumables section).')
    PyImGui.separator()
    PyImGui.text('Route')
    PyImGui.separator()
    PyImGui.text('- Travels to Chantry of Secrets, forms the party, then enters the Fissure.')
    PyImGui.text('- Clears all 9 areas: Tower of Courage, Great Battlefield, Temple of War, Spider Cave &')
    PyImGui.text('  Fissure Shore, Lake of Fire, Tower of Strength, Burning Forest, Forest of the Wailing')
    PyImGui.text('  Lord, Griffon Run, then loots the Temple.')
    PyImGui.text('- Every quest is accepted and rewarded on all 8 accounts, not just the leader.')
    PyImGui.text('- Resigns and returns to Chantry of Secrets at the end of each run.')
    PyImGui.text('- Each phase is broken into many small named steps, so a failure partway through a')
    PyImGui.text('  phase only restarts that one small step, not the whole phase.')


def _enabled_consumable_upkeeps() -> tuple[int, ...]:
    """Consumables that must be continuously maintained. Summoning stones are
    excluded -- they're one-shot items, handled separately by
    UseAvailableSummoningStone(), not the continuous upkeep service."""
    enabled: list[int] = []
    if _activate_conset:
        enabled.extend(CONSET_UPKEEPS)
    if _activate_pcons:
        enabled.extend(PCON_UPKEEPS)
    return tuple(dict.fromkeys(int(model_id) for model_id in enabled))


def _consumables_allowed() -> bool:
    return Map.IsMapReady() and not Map.IsMapLoading() and Map.GetMapID() in (CHANTRY_OF_SECRETS, THE_FISSURE_OF_WOE)


def _runtime_restock_node() -> BehaviorTree:
    def _build(_node: BehaviorTree.Node) -> BehaviorTree:
        items: list[tuple[int, int]] = []
        if _restock_conset:
            items.extend(CONSET_RESTOCK_ITEMS)
        if _restock_pcons:
            items.extend(PCON_RESTOCK_ITEMS)
        if _use_summoning_stone:
            items.extend(SUMMON_RESTOCK_ITEMS)
        if not items:
            return BT.Succeeder('RestockDisabled')
        return BT.RestockItemsFromList(tuple(items), allow_missing=True)

    return BT.Subtree(name='Restock Selected Consumables', subtree_fn=_build)


def UseAvailableSummoningStone() -> BehaviorTree:
    """Broadcast a best-effort summoning-stone request to every active account.

    The request is fire-and-forget: a client with no usable stone, an existing
    summon, or summoning sickness cannot block dungeon progression.
    """

    def _dispatch(_node: BehaviorTree.Node) -> BehaviorTree.NodeState:
        if not _use_summoning_stone or not _consumables_allowed():
            return BehaviorTree.NodeState.SUCCESS

        sender_email = str(Player.GetAccountEmail() or "").strip()
        recipients = _inventory_recipient_emails()
        if not sender_email or not recipients:
            return BehaviorTree.NodeState.SUCCESS

        for receiver_email in recipients:
            try:
                GLOBAL_CACHE.ShMem.SendMessage(
                    sender_email,
                    receiver_email,
                    SharedCommandType.UseSummoningStone,
                    (0.0, 0.0, 0.0, 0.0),
                    ("", "", "", ""),
                )
            except Exception:
                continue

        return BehaviorTree.NodeState.SUCCESS

    return BehaviorTree(
        BehaviorTree.ActionNode(
            name="Use Summoning Stone In Fissure (Multibox Non Blocking)",
            action_fn=_dispatch,
            aftercast_ms=0,
        )
    )


def _apply_upkeep_config(tree: BottingTree) -> None:
    global _configured_consumable_upkeeps
    enabled_consumables = _enabled_consumable_upkeeps()
    tree.Config.ConfigureUpkeep(
        auto_inventory_handler_enabled=True,
        consumable_upkeeps=enabled_consumables,
        heroai_state_logging=False,
    )
    _configured_consumable_upkeeps = enabled_consumables


def _sync_consumable_upkeeps() -> None:
    global _configured_consumable_upkeeps
    if botting_tree is None:
        return

    enabled_consumables = _enabled_consumable_upkeeps()
    if enabled_consumables == _configured_consumable_upkeeps:
        return

    botting_tree.Config.ConfigureUpkeep(
        looting_enabled=botting_tree.IsLootingEnabled(),
        auto_inventory_handler_enabled=True,
        consumable_upkeeps=enabled_consumables,
        heroai_state_logging=False,
    )
    _configured_consumable_upkeeps = enabled_consumables


def _rebuild_tree_for_party_mode() -> None:
    """Drop the cached BottingTree so ensure_botting_tree() rebuilds it for the new
    party mode."""
    global botting_tree, _tree_party_mode, _heroes_setup_done
    if botting_tree is not None:
        try:
            if botting_tree.IsStarted():
                botting_tree.Stop()
        except Exception:
            pass
    _release_wailing_lord_blacklist()
    botting_tree = None
    _tree_party_mode = None
    _heroes_setup_done = False


# ── Hero config I/O ───────────────────────────────────────────────────────────

def _load_hero_config(*, reload_document: bool = False) -> None:
    global _hero_slots, _hero_config_dirty, _hero_config_status
    try:
        if reload_document:
            _hero_config.reload()
        raw = _hero_config.get_json('slots', [])
        _hero_slots = _parse_hero_config_entries(raw)
        _hero_config_dirty = False
        _hero_config_status = "Loaded."
    except Exception as exc:
        _hero_config_status = f"Load error: {exc}"


def _save_hero_config() -> None:
    global _hero_config_dirty, _hero_config_status
    payload = [{"hero_id": int(s.hero_id), "template": s.template} for s in _hero_slots]
    try:
        _hero_config.set_json('slots', payload)
        _hero_config_dirty = False
        _hero_config_status = "Saved."
    except Exception as exc:
        _hero_config_status = f"Save error: {exc}"


def _reset_hero_config() -> None:
    global _hero_slots, _hero_config_dirty, _hero_config_status
    _hero_slots = [_PartyHeroSlot() for _ in range(_HERO_SLOTS_COUNT)]
    _hero_config_dirty = True
    _hero_config_status = "Reset to empty."


def _parse_hero_config_entries(raw: object) -> list[_PartyHeroSlot]:
    slots: list[_PartyHeroSlot] = []
    for i in range(_HERO_SLOTS_COUNT):
        entry = raw[i] if isinstance(raw, list) and i < len(raw) else {}
        if not isinstance(entry, dict):
            entry = {}
        hero_id = int(entry.get("hero_id", 0) or 0)
        if hero_id not in _HERO_ID_TO_OPTION_INDEX:
            hero_id = 0
        slots.append(_PartyHeroSlot(hero_id=hero_id, template=str(entry.get("template", "") or "")))
    return slots


def _get_hero_icon_path(hero_id: int) -> str | None:
    if hero_id in _hero_icon_path_cache:
        return _hero_icon_path_cache[hero_id]

    try:
        hero_type = HeroType(hero_id)
    except ValueError:
        _hero_icon_path_cache[hero_id] = None
        return None
    filename = _HERO_ICON_FILENAMES.get(hero_type)
    if not filename:
        _hero_icon_path_cache[hero_id] = None
        return None
    path = os.path.join(_HERO_ICONS_BASE, filename)
    resolved = path if os.path.exists(path) else None
    _hero_icon_path_cache[hero_id] = resolved
    return resolved


def _draw_hero_icon(hero_id: int, size: int = 24) -> None:
    path = _get_hero_icon_path(hero_id)
    if path:
        try:
            cx, cy = PyImGui.get_cursor_screen_pos()
            ImGui.DrawTextureInDrawList(pos=(float(cx), float(cy)), size=(float(size), float(size)), texture_path=path)
        except Exception:
            try:
                ImGui.DrawTexture(texture_path=path, width=size, height=size)
            except Exception:
                pass
    PyImGui.dummy((int(size), int(size)))


def _draw_hero_combo(label: str, hero_id: int) -> int:
    current_index = _HERO_ID_TO_OPTION_INDEX.get(hero_id, 0)
    preview = _HERO_OPTION_LABELS[current_index]
    if PyImGui.begin_combo(label, preview, PyImGui.ImGuiComboFlags.NoFlag):
        for index, hero in enumerate(_HERO_OPTIONS):
            if hero != HeroType.None_:
                _draw_hero_icon(int(hero), size=20)
            else:
                PyImGui.dummy((20, 20))
            PyImGui.same_line(0.0, 8.0)
            if PyImGui.selectable(f"{_HERO_OPTION_LABELS[index]}##{label}_{index}", index == current_index, 0, [0.0, 0.0]):
                current_index = index
        PyImGui.end_combo()
    return int(_HERO_OPTIONS[current_index])


def _draw_hero_slot_editor(slot_index: int) -> None:
    global _hero_config_dirty
    slot = _hero_slots[slot_index]
    combo_label_width = 70.0

    PyImGui.text(f"Hero {slot_index + 1}")
    PyImGui.same_line(combo_label_width, 8.0)
    _draw_hero_icon(slot.hero_id, size=24)
    PyImGui.same_line(0.0, 8.0)
    PyImGui.set_next_item_width(PyImGui.get_content_region_avail()[0])
    new_hero_id = _draw_hero_combo(f"##hero_{slot_index}", slot.hero_id)
    if new_hero_id != slot.hero_id:
        slot.hero_id = new_hero_id
        if slot.hero_id == HeroType.None_.value:
            slot.template = ""
        elif not slot.template.strip():
            try:
                hero_type = HeroType(slot.hero_id)
            except ValueError:
                hero_type = HeroType.None_
            slot.template = _DEFAULT_HERO_TEMPLATES.get(hero_type, "")
        _hero_config_dirty = True

    PyImGui.text("Template")
    PyImGui.same_line(0.0, 8.0)
    if PyImGui.small_button(f"Clear##slot_{slot_index}"):
        if slot.hero_id != HeroType.None_.value or slot.template:
            slot.hero_id = HeroType.None_.value
            slot.template = ""
            _hero_config_dirty = True
    PyImGui.set_next_item_width(PyImGui.get_content_region_avail()[0])
    new_template = PyImGui.input_text(f"##template_{slot_index}", slot.template)
    if new_template != slot.template:
        slot.template = new_template
        _hero_config_dirty = True


def _draw_hero_settings_tab() -> None:
    PyImGui.text("Configure up to 7 heroes for Single Account mode.")
    PyImGui.push_style_color(PyImGui.ImGuiCol.Text, (0.7, 0.7, 0.7, 1.0))
    PyImGui.text("Heroes are added in order; duplicates and empty slots are skipped.")
    PyImGui.pop_style_color(1)
    PyImGui.spacing()

    if _hero_config_dirty:
        PyImGui.push_style_color(PyImGui.ImGuiCol.Text, (1.0, 0.8, 0.2, 1.0))
        PyImGui.text("Unsaved changes")
        PyImGui.pop_style_color(1)
    elif _hero_config_status:
        PyImGui.push_style_color(PyImGui.ImGuiCol.Text, (0.6, 0.9, 0.6, 1.0))
        PyImGui.text(_hero_config_status)
        PyImGui.pop_style_color(1)

    if PyImGui.button("Save", 100, 26):
        _save_hero_config()
    PyImGui.same_line(0, 8)
    if PyImGui.button("Reload", 100, 26):
        _load_hero_config(reload_document=True)
    PyImGui.same_line(0, 8)
    if PyImGui.button("Reset", 100, 26):
        _reset_hero_config()

    PyImGui.separator()
    # Fixed height, not -1 ("fill remaining space in the current window"): the outer
    # bot window is WindowFlags.AlwaysAutoResize, so a child sized relative to the
    # window it's helping to size creates a feedback loop -- each frame's measured
    # content height feeds the next frame's window height, compounding into a
    # continuous shrink. A fixed height breaks the loop.
    if PyImGui.begin_child("HeroSlotsChild", (0, 380), True):
        for i in range(_HERO_SLOTS_COUNT):
            _draw_hero_slot_editor(i)
            if i < _HERO_SLOTS_COUNT - 1:
                PyImGui.separator()
    PyImGui.end_child()


def ensure_botting_tree() -> BottingTree:
    global botting_tree, _tree_party_mode

    if botting_tree is not None and _tree_party_mode != _party_mode:
        _rebuild_tree_for_party_mode()

    if botting_tree is None:
        multi_account = _is_multibox()
        botting_tree = BottingTree.Create(
            MODULE_NAME,
            main_routine=get_execution_steps(),
            routine_name='MultiAccountSequence',
            repeat=True,
            multi_account=multi_account,
            isolation_enabled=not multi_account,
            configure_fn=_apply_upkeep_config,
        )
        botting_tree.UI.override_draw_help(_draw_help_page)
        _tree_party_mode = _party_mode

    return botting_tree


# ── Shared helpers ─────────────────────────────────────────────────────────────

def _broadcast_use_item_node(model_id: int, name: str) -> BehaviorTree:
    """Tell every same-party follower account to use model_id from their own inventory.

    Note: each follower's Pycons config must have model_id opted in as a
    consumable, or their UseItem message handler silently ignores the broadcast.
    """

    def _dispatch(node: BehaviorTree.Node) -> BehaviorTree.NodeState:
        from Py4GWCoreLib.GlobalCache import GLOBAL_CACHE
        from Py4GWCoreLib import Player, Party
        from Py4GWCoreLib.enums_src.Multiboxing_enums import SharedCommandType

        sender_email = str(Player.GetAccountEmail() or '')
        all_accounts = list(GLOBAL_CACHE.ShMem.GetAllAccountData() or [])

        party_agent_ids: set[int] = set()
        for p in (Party.GetPlayers() or []):
            login = int(getattr(p, 'login_number', 0) or 0)
            if login:
                pid = int(Party.Players.GetAgentIDByLoginNumber(login) or 0)
                if pid:
                    party_agent_ids.add(pid)

        for account in all_accounts:
            receiver_email = str(getattr(account, 'AccountEmail', '') or '')
            if not receiver_email or receiver_email == sender_email:
                continue
            if int(account.AgentData.AgentID or 0) not in party_agent_ids:
                continue
            GLOBAL_CACHE.ShMem.SendMessage(
                sender_email,
                receiver_email,
                SharedCommandType.UseItem,
                (float(model_id), 1.0, 0.0, 0.0),
            )
        return BehaviorTree.NodeState.SUCCESS

    return BehaviorTree(BehaviorTree.ActionNode(name=name, action_fn=_dispatch))


def _pickup_ground_item_node(
    model_id: int,
    max_distance: float,
    name: str,
    timeout_ms: int = 45_000,
    retry_delay_ms: int = 1_000,
) -> BehaviorTree:
    """Retry-wrapped PickupGroundItemByModelID, modeled on Shards Of Orr BT.py's
    PickupTorch(): treats either the item showing up in inventory, or the inner
    tree's own "ground item disappeared after I interacted with it" SUCCESS, as
    proof of pickup. The inventory check alone is not enough for carried bundle
    items (e.g. Unholy Texts) which never occupy a bag slot, so relying on it
    exclusively left this step looping forever even after the item was
    genuinely picked up."""

    def _create_pickup_tree() -> BehaviorTree:
        return BT.PickupGroundItemByModelID(
            model_ids=model_id,
            max_distance=max_distance,
            timeout_ms=timeout_ms,
            allow_unassigned=True,
            interaction_interval_ms=1000,
            aftercast_ms=100,
            log=False,
        )

    state = {'tree': _create_pickup_tree(), 'started_at': 0.0, 'retry_at': 0.0}

    def _is_holding() -> bool:
        from Py4GWCoreLib import GLOBAL_CACHE
        try:
            return int(GLOBAL_CACHE.Inventory.GetFirstModelID(model_id) or 0) != 0
        except Exception:
            return False

    def _reset() -> None:
        state['tree'] = _create_pickup_tree()
        state['started_at'] = 0.0
        state['retry_at'] = 0.0

    def _step(node: BehaviorTree.Node) -> BehaviorTree.NodeState:
        now = time.monotonic()
        if state['started_at'] <= 0.0:
            state['started_at'] = now

        if _is_holding():
            _reset()
            return BehaviorTree.NodeState.SUCCESS

        elapsed_ms = int((now - state['started_at']) * 1000.0)
        if elapsed_ms >= timeout_ms:
            _reset()
            return BehaviorTree.NodeState.FAILURE

        if now < state['retry_at']:
            return BehaviorTree.NodeState.RUNNING

        state['tree'].blackboard = node.blackboard
        result = BehaviorTree.Node._normalize_state(state['tree'].tick())

        if result == BehaviorTree.NodeState.RUNNING:
            return BehaviorTree.NodeState.RUNNING

        if result == BehaviorTree.NodeState.SUCCESS:
            _reset()
            return BehaviorTree.NodeState.SUCCESS

        state['tree'] = _create_pickup_tree()
        state['tree'].blackboard = node.blackboard
        state['retry_at'] = now + (retry_delay_ms / 1000.0)
        return BehaviorTree.NodeState.RUNNING

    return BehaviorTree(BehaviorTree.ActionNode(name=name, action_fn=_step, aftercast_ms=0))


def _quest_dialog_step(
    pos: tuple[float, float],
    dialog_id: int,
    name: str,
    target_distance: float = Range.Area.value,
) -> BehaviorTree:
    """Move to pos, interact with the nearest NPC, and send dialog_id on all accounts.

    Matches Tunnels of the Forsaken's own quest-dialog steps: one
    BT.MoveAndDialog(multi_account=...) call in place of a hand-rolled
    per-follower dispatcher."""
    return BT.MoveAndDialog(
        pos,
        dialog_id=dialog_id,
        target_distance=target_distance,
        multi_account=_is_multibox(),
        log=True,
    )


def _extra_dialog_step(dialog_id: int, name: str) -> BehaviorTree:
    """Send a follow-up dialog_id to the NPC targeted by the most recent quest
    dialog step, on all accounts, without moving again.

    Uses BT.SendFollowUpDialog rather than BT.SendDialog: followers' HeroAI
    targeting is only suspended for the duration of each individual broadcast,
    not for the whole quest chain, so by the time a later step (reward,
    chained quest offer) fires, a follower may no longer be targeting the
    original NPC. SendFollowUpDialog re-sends via the target id captured
    during the original approach, re-establishing it on each follower before
    sending, instead of just hoping the target held."""
    return BT.SendFollowUpDialog(dialog_id, multi_account=_is_multibox(), log=True)


def _blacklist_wailing_lord_node() -> BehaviorTree:
    """Add the Wailing Lord to the (global, HeroAI-shared) enemy blacklist so
    Aggressive/HeroAI auto-combat never targets him. He must be pulled and kept
    alive, not killed (see _wailing_lord_pull_loop_node)."""

    def _add(node: BehaviorTree.Node) -> BehaviorTree.NodeState:
        global _wailing_lord_blacklist_owned
        blacklist = EnemyBlacklist()
        normalized_name = WAILING_LORD_NAME.lower()
        if normalized_name not in blacklist.get_all_names():
            blacklist.add_name(WAILING_LORD_NAME)
            _wailing_lord_blacklist_owned = True
            _settings.set(_RUNTIME_SECTION, _WAILING_LORD_BLACKLIST_OWNED_KEY, True)
        return BehaviorTree.NodeState.SUCCESS

    return BehaviorTree(BehaviorTree.ActionNode(name='BlacklistWailingLord', action_fn=_add))


def _unblacklist_wailing_lord_node() -> BehaviorTree:
    """Remove the Wailing Lord from the enemy blacklist once the party has left his altar."""

    def _remove(node: BehaviorTree.Node) -> BehaviorTree.NodeState:
        _release_wailing_lord_blacklist()
        return BehaviorTree.NodeState.SUCCESS

    return BehaviorTree(BehaviorTree.ActionNode(name='UnblacklistWailingLord', action_fn=_remove))


def _release_wailing_lord_blacklist() -> None:
    global _wailing_lord_blacklist_owned
    if not _wailing_lord_blacklist_owned:
        return
    EnemyBlacklist().remove_name(WAILING_LORD_NAME)
    _wailing_lord_blacklist_owned = False
    _settings.set(_RUNTIME_SECTION, _WAILING_LORD_BLACKLIST_OWNED_KEY, False)


def _recover_stale_temporary_runtime_state() -> None:
    """Clean up a blacklist entry left by a prior interrupted FoW run."""
    global _wailing_lord_blacklist_owned
    if not _settings.get_bool(_RUNTIME_SECTION, _WAILING_LORD_BLACKLIST_OWNED_KEY, False):
        return
    EnemyBlacklist().remove_name(WAILING_LORD_NAME)
    _wailing_lord_blacklist_owned = False
    _settings.set(_RUNTIME_SECTION, _WAILING_LORD_BLACKLIST_OWNED_KEY, False)


def _set_fow_looting_node(enabled: bool) -> BehaviorTree:
    def _set(node: BehaviorTree.Node) -> BehaviorTree.NodeState:
        global _fow_looting_suspended
        node.blackboard['looting_enabled_request'] = bool(enabled)
        _fow_looting_suspended = not bool(enabled)
        return BehaviorTree.NodeState.SUCCESS

    return BehaviorTree(
        BehaviorTree.ActionNode(
            name='EnableFowLooting' if enabled else 'DisableFowLooting',
            action_fn=_set,
            aftercast_ms=0,
        )
    )


def _sync_temporary_runtime_state(tree: BottingTree) -> None:
    global _fow_looting_suspended
    run_is_active = tree.IsStarted() and Map.IsMapReady() and Map.GetMapID() == THE_FISSURE_OF_WOE
    if run_is_active:
        return

    _release_wailing_lord_blacklist()
    if _fow_looting_suspended:
        tree.SetLootingEnabled(True)
        _fow_looting_suspended = False


def _kill_shard_wolves_node(name: str = 'KillShardWolves') -> BehaviorTree:
    """Repeatedly hunt down and kill every Shard Wolf within compass range."""

    def _find_and_kill(node: BehaviorTree.Node) -> BehaviorTree:
        from Py4GWCoreLib import Agent, AgentArray, Player, Utils

        px, py = Player.GetXY()
        wolves = [
            eid for eid in AgentArray.GetEnemyArray()
            if Agent.IsAlive(eid) and int(Agent.GetModelID(eid)) == SHARD_WOLF_MODEL_ID
            and Utils.Distance((px, py), Agent.GetXY(eid)) <= Range.Compass.value
        ]
        if not wolves:
            return BehaviorTree(BehaviorTree.SucceederNode(name=f'{name}Done'))

        nearest = min(wolves, key=lambda eid: Utils.Distance((px, py), Agent.GetXY(eid)))
        wx, wy = Agent.GetXY(nearest)
        return RoutinesBT.Composite.Sequence(
            BT.MoveAndKill((wx, wy), clear_area_radius=Range.Compass.value),
            BT.Subtree(name=f'{name}Recurse', subtree_fn=_find_and_kill),
            name=f'{name}Step',
        )

    return BT.Subtree(name=name, subtree_fn=_find_and_kill)


def _wait_for_rastigan_gate_node(
    gate_pos: tuple[float, float] = (-15000.0, -2000.0),
    name: str = 'WaitForRastiganGate',
) -> BehaviorTree:
    """Wait for the Tower of Courage gate NPC to reach gate_pos, nudging it if stuck."""
    state: dict = {'stall_count': 0}

    def _loop(node: BehaviorTree.Node) -> BehaviorTree:
        from Py4GWCoreLib import Player, Utils

        if Utils.Distance(Player.GetXY(), gate_pos) <= Range.Adjacent.value:
            state['stall_count'] = 0
            return BehaviorTree(BehaviorTree.SucceederNode(name=f'{name}Done'))

        if state['stall_count'] >= 20:
            state['stall_count'] = 0
            return RoutinesBT.Composite.Sequence(
                BT.VanquishNode(
                    [
                        (-15500.0, -3500.0),
                        (-17000.0, -3000.0),
                        (-19000.0, -2100.0),
                        (-17000.0, -3000.0),
                        (-15500.0, -3500.0),
                        (-14600.0, -2600.0),
                    ],
                    name='RastiganGateNudge',
                ),
                BT.Subtree(name=f'{name}Recurse', subtree_fn=_loop),
                name=f'{name}NudgeStep',
            )

        state['stall_count'] += 1
        return RoutinesBT.Composite.Sequence(
            BT.Move(gate_pos),
            BT.Wait(3000),
            BT.Subtree(name=f'{name}Recurse', subtree_fn=_loop),
            name=f'{name}PollStep',
        )

    return BT.Subtree(name=name, subtree_fn=_loop)


def _wailing_lord_pull_loop_node(name: str = 'WailingLordPullLoop') -> BehaviorTree:
    """Repeatedly pull at the Wailing Lord's altar until the quest is complete."""
    state: dict = {'count': 0}

    def _tick(node: BehaviorTree.Node) -> BehaviorTree:
        from Py4GWCoreLib.Quest import Quest
        if Quest.IsQuestCompleted(QUEST_THE_WAILING_LORD):
            return BehaviorTree(BehaviorTree.SucceederNode(name=f'{name}Done'))

        first_two = state['count'] < 2
        state['count'] += 1
        return RoutinesBT.Composite.Sequence(
            BT.Move((-21000.0, 14600.0)) if first_two else BT.Move((-21500.0, 15000.0)),
            BT.Wait(3000),
            BT.Move((-20500.0, 14200.0)),
            BT.Wait(17000 if first_two else 12000),
            BT.Subtree(name=f'{name}Recurse', subtree_fn=_tick),
            name=f'{name}Step',
        )

    return BT.Subtree(name=name, subtree_fn=_tick)


def _enter_fow_node() -> BehaviorTree:
    """Enter the Fissure of Woe from Chantry of Secrets.

    Scroll path (opt-in via the Bot Config tab): each account uses its own
    Passage Scroll to the Fissure of Woe.

    Statue path (default): the leader balances gold to FOW_DONATE_GOLD_TARGET,
    moves to the Balthazar statue, kneels, and donates — mirrors FoW.au3's
    EnterFissureOfWoe() non-scroll branch. Donating at the statue is a
    party-wide entry (like a mission NPC): only the leader performs it.
    """

    def _subtree(node: BehaviorTree.Node) -> BehaviorTree:
        if _use_scrolls:
            return RoutinesBT.Composite.Sequence(
                RoutinesBT.Items.UseConsumable(FOW_SCROLL_MODEL_ID),
                _broadcast_use_item_node(FOW_SCROLL_MODEL_ID, name='BroadcastFowScroll'),
                BT.WaitForMapLoad(map_id=THE_FISSURE_OF_WOE, timeout_ms=30000),
                name='EnterFowViaScroll',
            )
        return RoutinesBT.Composite.Sequence(
            BT.EqualizeGold(target_gold=FOW_DONATE_GOLD_TARGET, deposit_all=False, log=True),
            BT.Move(CHANTRY_STATUE_POS, log=True),
            BT.Wait(3000, emote='kneel', log=True),
            BT.MoveAndInteract(CHANTRY_STATUE_POS, target_distance=Range.Nearby.value, log=True),
            BT.Wait(750),
            BT.SendDialog(FOW_DONATE_DIALOG_1, log=True),
            BT.Wait(750),
            BT.SendDialog(FOW_DONATE_DIALOG_2, log=True),
            BT.WaitForMapLoad(map_id=THE_FISSURE_OF_WOE, timeout_ms=30000),
            name='EnterFowViaStatue',
        )

    return BT.Subtree(name='EnterFissureOfWoe', subtree_fn=_subtree)


# ── Map guards ────────────────────────────────────────────────────────────────

def _map_guarded_step(
    name: str,
    map_id: int,
    child: BehaviorTree,
    skip_if_in_maps: tuple[int, ...] = (),
) -> BehaviorTree:
    """Run a named step only on its expected map, or accept it as already done when a
    later map is already loaded. Ported from Shards Of Orr's _map_guarded_point.

    Named planner steps can be resumed directly from the BottingTree UI's "Start At"
    dropdown -- without this gate, resuming a step deep in the Fissure while still at
    Chantry of Secrets would walk explorable coordinates from the wrong map instead
    of failing loudly."""
    branches: list[BehaviorTree] = [
        BT.Sequence(name=f'{name} - Active Map', children=[BT.IsCurrentMap(map_id=map_id, log=False), child])
    ]
    for later_map_id in skip_if_in_maps:
        branches.append(
            BT.Sequence(
                name=f'{name} - Later Map {later_map_id}',
                children=[BT.IsCurrentMap(map_id=later_map_id, log=False), BT.Succeeder(f'{name}AlreadyPassed')],
            )
        )
    if map_id == THE_FISSURE_OF_WOE:
        def _restart_from_outpost(node: BehaviorTree.Node) -> BehaviorTree.NodeState:
            if not Map.IsOutpost():
                return BehaviorTree.NodeState.FAILURE
            node.blackboard['restart_step_name_request'] = _RUN_RESTART_STEP
            return BehaviorTree.NodeState.RUNNING

        branches.append(
            BehaviorTree(
                BehaviorTree.ActionNode(
                    name=f'{name} - Restart Full Run From Outpost',
                    action_fn=_restart_from_outpost,
                    aftercast_ms=0,
                )
            )
        )
    if len(branches) == 1:
        return branches[0]
    return BT.Selector(name=name, children=branches)


def _map_guarded_steps(steps: list[Step], map_id: int, *, skip_if_in_maps: tuple[int, ...] = ()) -> list[Step]:
    """Wrap every step in an existing (name, builder) list with _map_guarded_step,
    without changing the steps themselves. Used to guard a whole phase's worth of
    already-defined steps in one call rather than editing each one by hand."""
    guarded: list[Step] = []
    for name, builder in steps:
        def _build(builder=builder, name=name) -> BehaviorTree:
            return _map_guarded_step(name, map_id, builder(), skip_if_in_maps=skip_if_in_maps)
        guarded.append((name, _build))
    return guarded


# ── Multi-account helpers ────────────────────────────────────────────────────

def _all_active_accounts() -> list[object]:
    try:
        accounts = GLOBAL_CACHE.ShMem.GetAllAccountData(sort_results=False)
    except TypeError:
        accounts = GLOBAL_CACHE.ShMem.GetAllAccountData()
    except Exception:
        accounts = []

    unique: list[object] = []
    seen: set[str] = set()
    for account in accounts or []:
        email = str(getattr(account, "AccountEmail", "") or "").strip()
        if not email or email in seen:
            continue
        seen.add(email)
        unique.append(account)
    return unique


def _account_map_id(account: object) -> int:
    agent_data = getattr(account, "AgentData", None)
    map_data = getattr(agent_data, "Map", None)
    return int(getattr(map_data, "MapID", 0) or 0)


def _all_accounts_on_map(map_id: int) -> bool:
    accounts = _all_active_accounts()
    return bool(accounts) and all(_account_map_id(a) == int(map_id) for a in accounts)


def _wait_for_all_accounts_on_map(map_id: int, *, name: str, timeout_ms: int = 60000) -> BehaviorTree:
    def _check(node: BehaviorTree.Node) -> BehaviorTree.NodeState:
        if _all_accounts_on_map(map_id):
            return BehaviorTree.NodeState.SUCCESS
        return BehaviorTree.NodeState.RUNNING

    return BehaviorTree(BehaviorTree.WaitUntilNode(name=name, condition_fn=_check, throttle_interval_ms=500, timeout_ms=timeout_ms))


# ── Party setup (heroes / multibox) ──────────────────────────────────────────

def _setup_heroes_node() -> BehaviorTree:
    def _kick() -> BehaviorTree.NodeState:
        GLOBAL_CACHE.Party.Heroes.KickAllHeroes()
        return BehaviorTree.NodeState.SUCCESS

    def _add() -> BehaviorTree.NodeState:
        seen: set[int] = set()
        for slot in _hero_slots:
            hero_id = int(slot.hero_id)
            if hero_id > 0 and hero_id not in seen:
                seen.add(hero_id)
                GLOBAL_CACHE.Party.Heroes.AddHero(hero_id)
        return BehaviorTree.NodeState.SUCCESS

    def _load_templates() -> BehaviorTree.NodeState:
        template_map = {int(s.hero_id): s.template for s in _hero_slots if s.template}
        hero_count = GLOBAL_CACHE.Party.GetHeroCount()
        for pos in range(1, hero_count + 1):
            agent_id = GLOBAL_CACHE.Party.Heroes.GetHeroAgentIDByPartyPosition(pos)
            if agent_id > 0:
                hero_id = GLOBAL_CACHE.Party.Heroes.GetHeroIDByAgentID(agent_id)
                template = template_map.get(hero_id, "")
                if template:
                    GLOBAL_CACHE.SkillBar.LoadHeroSkillTemplate(pos, template)
        return BehaviorTree.NodeState.SUCCESS

    return BTComposite.Sequence(
        BehaviorTree.ActionNode(_kick, aftercast_ms=500, name="KickHeroes"),
        BehaviorTree.ActionNode(_add, aftercast_ms=1000, name="AddHeroes"),
        BehaviorTree.ActionNode(_load_templates, aftercast_ms=500, name="LoadTemplates"),
        name="SetupHeroes",
    )


def _multibox_party_setup_node() -> BehaviorTree:
    """Summon every configured alt account and invite it into the local party.
    Matches Shards Of Orr's own party-setup call exactly."""
    return BT.CreateParty(multibox_invite=True, timeout_ms=30_000, log=True)


def _maybe_setup_party_node() -> BehaviorTree:
    """One-time party setup: heroes for Single Account mode, alt accounts for
    Multiboxing. Heroes only need adding once -- unlike CreateParty (safe/idempotent
    to re-run every loop, which is how alts recover from a real-world disconnect),
    re-kicking and re-adding heroes every loop would be pure waste."""

    def _check_skip() -> bool:
        return not _is_multibox() and _heroes_setup_done

    def _mark_done() -> BehaviorTree.NodeState:
        global _heroes_setup_done
        if not _is_multibox():
            _heroes_setup_done = True
        return BehaviorTree.NodeState.SUCCESS

    def _build_setup(node: BehaviorTree.Node) -> BehaviorTree:
        return _multibox_party_setup_node() if _is_multibox() else _setup_heroes_node()

    return BehaviorTree(
        BehaviorTree.SelectorNode(
            name="MaybeSetupParty",
            children=[
                BehaviorTree.ConditionNode(_check_skip, name="AlreadySetup"),
                BehaviorTree.SequenceNode(
                    name="DoSetup",
                    children=[
                        BehaviorTree.SubtreeNode(_build_setup, name="SetupSubtree"),
                        BehaviorTree.ActionNode(_mark_done, name="MarkDone"),
                    ],
                ),
            ],
        )
    )


# ── Inventory maintenance ────────────────────────────────────────────────────

def _local_inventory_state() -> tuple[int, int, int, int]:
    occupied, capacity = Inventory.GetInventorySpace()
    id_kits = sum(int(GLOBAL_CACHE.Inventory.GetModelCount(model_id)) for model_id in ID_KIT_MODEL_IDS)
    salvage_kits = sum(int(GLOBAL_CACHE.Inventory.GetModelCount(model_id)) for model_id in SALVAGE_KIT_MODEL_IDS)
    return int(occupied), int(capacity), int(id_kits), int(salvage_kits)


def _inventory_target_accounts() -> list[tuple[str, str]]:
    """Return every active account as (email, display label), including self."""
    targets: list[tuple[str, str]] = []
    seen: set[str] = set()

    for account in _all_active_accounts():
        email = str(getattr(account, "AccountEmail", "") or "").strip()
        if not email or email in seen:
            continue
        seen.add(email)
        agent_data = getattr(account, "AgentData", None)
        character_name = str(getattr(agent_data, "CharacterName", "") or "").strip()
        targets.append((email, character_name or email))

    local_email = str(Player.GetAccountEmail() or "").strip()
    if local_email and local_email not in seen:
        local_name = str(Player.GetName() or "").strip()
        targets.append((local_email, local_name or local_email))

    return targets


def _inventory_recipient_emails() -> list[str]:
    return [email for email, _label in _inventory_target_accounts()]


def _build_inventory_status(email: str, label: str, state: tuple[int, int, int, int] | None) -> dict[str, object]:
    if state is None:
        occupied = capacity = id_kits = salvage_kits = -1
    else:
        occupied, capacity, id_kits, salvage_kits = (int(value) for value in state)

    available = capacity > 0 and occupied >= 0 and occupied <= capacity
    free_slots = max(0, capacity - occupied) if available else 0

    return {
        "email": str(email),
        "label": str(label),
        "available": available,
        "capacity": capacity,
        "occupied": occupied,
        "free_slots": free_slots,
        "id_kits": id_kits,
        "salvage_kits": salvage_kits,
    }


def _inventory_account_statuses() -> list[dict[str, object]]:
    statuses: list[dict[str, object]] = []
    for raw_status in _inventory_status_snapshot.values():
        status = dict(raw_status)
        account_issues: list[str] = []

        if not bool(status.get("available", False)):
            account_issues.append("inventory query unavailable")
        else:
            free_slots = int(status.get("free_slots", 0) or 0)
            id_kits = int(status.get("id_kits", 0) or 0)
            salvage_kits = int(status.get("salvage_kits", 0) or 0)

            if _inventory_min_free_slots > 0 and free_slots < _inventory_min_free_slots:
                account_issues.append(f"free slots {free_slots}/{_inventory_min_free_slots}")
            if _inventory_min_id_kits > 0 and id_kits < _inventory_min_id_kits:
                account_issues.append(f"ID kits {id_kits}/{_inventory_min_id_kits}")
            if _inventory_min_salvage_kits > 0 and salvage_kits < _inventory_min_salvage_kits:
                account_issues.append(f"salvage kits {salvage_kits}/{_inventory_min_salvage_kits}")

        status["issues"] = account_issues
        statuses.append(status)

    return statuses


def _inventory_maintenance_issues() -> list[str]:
    statuses = _inventory_account_statuses()
    if not statuses:
        return ["No active account inventory query result is available."]
    return [f"{status['label']}: {', '.join(status['issues'])}" for status in statuses if status["issues"]]


def _log_inventory_statuses(statuses: list[dict[str, object]]) -> None:
    if not statuses:
        ConsoleLog(MODULE_NAME, "[Inventory] No active account inventory query result is available.", Console.MessageType.Warning, True)
        return

    for status in statuses:
        issues = list(status["issues"])
        result = "MAINTENANCE" if issues else "OK"
        if bool(status.get("available", False)):
            message = (
                f"[Inventory] {status['label']}: free={status['free_slots']}/{status['capacity']}, "
                f"occupied={status['occupied']}, ID kits={status['id_kits']}, "
                f"Expert salvage kits={status['salvage_kits']} -> {result}"
            )
        else:
            message = f"[Inventory] {status['label']}: local inventory query unavailable -> {result}"
        ConsoleLog(MODULE_NAME, message, Console.MessageType.Warning if issues else Console.MessageType.Info, True)


def _query_all_inventory_states_node(name: str, *, timeout_ms: int = _INVENTORY_QUERY_TIMEOUT_MS) -> BehaviorTree:
    """Query real inventory state locally on every active Guild Wars client."""
    state: dict[str, object] = {"started": False, "request_id": "", "sender_email": "", "pending": {}, "results": {}, "started_at": 0.0}

    def _reset() -> None:
        state["started"] = False
        state["request_id"] = ""
        state["sender_email"] = ""
        state["pending"] = {}
        state["results"] = {}
        state["started_at"] = 0.0

    def _finish() -> BehaviorTree.NodeState:
        global _inventory_status_snapshot
        _inventory_status_snapshot = dict(state["results"])
        _reset()
        return BehaviorTree.NodeState.SUCCESS

    def _start() -> None:
        request_id = f"fow_inventory_state_{int(time.monotonic() * 1000)}"
        sender_email = str(Player.GetAccountEmail() or "").strip()
        targets = _inventory_target_accounts()

        results: dict[str, dict[str, object]] = {}
        pending: dict[str, str] = {}

        for email, label in targets:
            if email == sender_email:
                try:
                    local_state = _local_inventory_state()
                except Exception as exc:
                    ConsoleLog(MODULE_NAME, f"[Inventory] Local inventory query failed on {label}: {exc}", Console.MessageType.Error, True)
                    local_state = None
                results[email] = _build_inventory_status(email, label, local_state)
                continue

            if not sender_email:
                results[email] = _build_inventory_status(email, label, None)
                continue

            reset_inventory_state(email, request_id)
            GLOBAL_CACHE.ShMem.SendMessage(
                sender_email, email, SharedCommandType.InventoryQuery,
                (
                    float(ID_KIT_MODEL_IDS[0] if len(ID_KIT_MODEL_IDS) > 0 else 0),
                    float(ID_KIT_MODEL_IDS[1] if len(ID_KIT_MODEL_IDS) > 1 else 0),
                    float(SALVAGE_KIT_MODEL_IDS[0] if SALVAGE_KIT_MODEL_IDS else 0),
                    0.0,
                ),
                ("report_inventory_state", request_id, "", ""),
            )
            pending[email] = label

        state["started"] = True
        state["request_id"] = request_id
        state["sender_email"] = sender_email
        state["pending"] = pending
        state["results"] = results
        state["started_at"] = time.monotonic()

        ConsoleLog(MODULE_NAME, f"[Inventory] Requested real inventory state from {len(targets)} active account(s).", Console.MessageType.Info, True)

    def _tick(node: BehaviorTree.Node) -> BehaviorTree.NodeState:
        try:
            if bool(node.blackboard.get("USER_INTERRUPT_ACTIVE", False)):
                _reset()
                return BehaviorTree.NodeState.FAILURE

            if not bool(state["started"]):
                _start()

            pending: dict[str, str] = state["pending"]
            request_id = str(state["request_id"])

            for email in list(pending):
                reply = get_inventory_state(email, request_id)
                if reply is None:
                    continue
                label = pending.pop(email)
                state["results"][email] = _build_inventory_status(email, label, reply)

            if not pending:
                return _finish()

            elapsed_ms = int((time.monotonic() - float(state["started_at"])) * 1000.0)
            if elapsed_ms < max(0, int(timeout_ms)):
                return BehaviorTree.NodeState.RUNNING

            for email, label in list(pending.items()):
                state["results"][email] = _build_inventory_status(email, label, None)
                ConsoleLog(MODULE_NAME, f"[Inventory] Real inventory query timed out for {label}.", Console.MessageType.Warning, True)
            pending.clear()
            return _finish()

        except Exception as exc:
            ConsoleLog(MODULE_NAME, f"[Inventory] Multibox inventory-state query failed: {exc}", Console.MessageType.Error, True)
            return _finish()

    return BehaviorTree(BehaviorTree.ActionNode(name=name, action_fn=_tick, aftercast_ms=_INVENTORY_QUERY_POLL_MS))


def _inventory_maintenance_trigger_node() -> BehaviorTree:
    def _log(node: BehaviorTree.Node) -> BehaviorTree.NodeState:
        statuses = _inventory_account_statuses()
        trigger_labels = [str(status["label"]) for status in statuses if status["issues"]]
        recipients = _inventory_recipient_emails()
        trigger_text = ", ".join(trigger_labels) if trigger_labels else "inventory verification"
        recipient_text = ", ".join(str(status["label"]) for status in statuses if str(status["email"]) in recipients)
        ConsoleLog(
            MODULE_NAME,
            f"[Inventory] Maintenance triggered by: {trigger_text}. MerchantRules will run on ALL {len(recipients)} active account(s)"
            + (f": {recipient_text}." if recipient_text else "."),
            Console.MessageType.Warning,
            True,
        )
        return BehaviorTree.NodeState.SUCCESS

    return BehaviorTree(BehaviorTree.ActionNode(name="Log Collective Inventory Maintenance Trigger", action_fn=_log, aftercast_ms=0))


def _inventory_is_healthy_node(name: str, *, log_success: bool = True) -> BehaviorTree:
    def _check(node: BehaviorTree.Node) -> BehaviorTree.NodeState:
        statuses = _inventory_account_statuses()
        _log_inventory_statuses(statuses)

        if not statuses:
            ConsoleLog(MODULE_NAME, "Inventory maintenance required - no active account inventory snapshot is available.", Console.MessageType.Warning, True)
            return BehaviorTree.NodeState.FAILURE

        issues = [f"{status['label']}: {', '.join(status['issues'])}" for status in statuses if status["issues"]]
        if issues:
            ConsoleLog(MODULE_NAME, "Inventory maintenance required - " + "; ".join(issues), Console.MessageType.Warning, True)
            return BehaviorTree.NodeState.FAILURE

        if log_success:
            ConsoleLog(MODULE_NAME, "Inventory check passed on every active account.", Console.MessageType.Info, True)
        return BehaviorTree.NodeState.SUCCESS

    return BehaviorTree(BehaviorTree.ConditionNode(name=name, condition_fn=_check))


def _send_widget_state(widget_name: str, *, enabled: bool, refs_key: str) -> BehaviorTree:
    return BTShared.SendAndWait(
        command=SharedCommandType.EnableWidget if enabled else SharedCommandType.DisableWidget,
        extra_data=(widget_name, "", "", ""),
        include_self=True,
        refs_blackboard_key=refs_key,
        timeout_ms=20000,
        poll_interval_ms=100,
        log=True,
    )


def _set_local_auto_inventory_handler(enabled: bool) -> BehaviorTree:
    def _set(node: BehaviorTree.Node) -> BehaviorTree.NodeState:
        if botting_tree is None:
            return BehaviorTree.NodeState.SUCCESS
        fn = getattr(botting_tree, "SetAutoInventoryHandlerEnabled", None)
        if fn is None:
            return BehaviorTree.NodeState.SUCCESS
        try:
            fn(enabled)
        except Exception:
            return BehaviorTree.NodeState.SUCCESS
        return BehaviorTree.NodeState.SUCCESS

    return BehaviorTree(BehaviorTree.ActionNode(name="Enable Local Auto Inventory Handler" if enabled else "Disable Local Auto Inventory Handler", action_fn=_set, aftercast_ms=0))


def _restore_inventoryplus_after_merchant(attempt_key: str) -> BehaviorTree:
    return BT.Sequence(
        name="Restore InventoryPlus After MerchantRules",
        children=[
            _send_widget_state(INVENTORY_PLUS_WIDGET_NAME, enabled=True, refs_key=f"{attempt_key}_enable_inventoryplus_refs"),
            _set_local_auto_inventory_handler(True),
        ],
    )


def _run_merchant_rules(attempt_key: str) -> BehaviorTree:
    def _build(node: BehaviorTree.Node) -> BehaviorTree:
        recipients = _inventory_recipient_emails()
        if not recipients:
            ConsoleLog(MODULE_NAME, "[Inventory] MerchantRules aborted: no active account recipients.", Console.MessageType.Error, True)
            return BehaviorTree(BehaviorTree.FailerNode(name="No Active MerchantRules Recipients"))

        request_id = f"fow_inventory_{attempt_key}_{int(time.monotonic() * 1000)}"
        ConsoleLog(MODULE_NAME, f"[Inventory] Dispatching MerchantRules to all {len(recipients)} active account(s).", Console.MessageType.Info, True)
        execute = BTShared.SendAndWait(
            command=SharedCommandType.MerchantRules,
            params=(3.0, 0.0, 0.0, 0.0),
            extra_data=(request_id, "", "0", "0"),
            recipients=recipients,
            include_self=True,
            refs_blackboard_key=f"{attempt_key}_merchant_rules_refs",
            timeout_ms=INVENTORY_MERCHANT_TIMEOUT_MS,
            poll_interval_ms=250,
            log=True,
        )

        return BT.Selector(
            name="Execute MerchantRules And Restore InventoryPlus",
            children=[
                BT.Sequence(name="MerchantRules Completed", children=[execute, _restore_inventoryplus_after_merchant(attempt_key)]),
                BT.Sequence(name="Restore InventoryPlus After MerchantRules Failure", children=[_restore_inventoryplus_after_merchant(f"{attempt_key}_failure"), BehaviorTree(BehaviorTree.FailerNode(name="Propagate MerchantRules Failure"))]),
            ],
        )

    return BT.Subtree(name="Run MerchantRules On All Active Accounts", subtree_fn=_build)


def _inventory_maintenance_attempt(attempt_number: int) -> BehaviorTree:
    attempt_key = f"inventory_attempt_{attempt_number}"
    return BT.Sequence(
        name=f"Inventory Maintenance Attempt {attempt_number}",
        children=[
            BT.LogMessage(message=f"Inventory maintenance attempt {attempt_number}/{INVENTORY_MAINTENANCE_RETRY_COUNT}.", module_name=MODULE_NAME),
            _set_local_auto_inventory_handler(False),
            _send_widget_state(INVENTORY_PLUS_WIDGET_NAME, enabled=False, refs_key=f"{attempt_key}_disable_inventoryplus_refs"),
            _send_widget_state(MERCHANT_RULES_WIDGET_NAME, enabled=True, refs_key=f"{attempt_key}_enable_merchant_rules_refs"),
            BT.Wait(1_000),
            _run_merchant_rules(attempt_key),
            BT.Wait(INVENTORY_SNAPSHOT_SETTLE_MS),
            _query_all_inventory_states_node(name=f"Refresh Real Inventories After Attempt {attempt_number}"),
            _inventory_is_healthy_node(f"Verify Inventory After Attempt {attempt_number}", log_success=True),
        ],
    )


def _stop_for_inventory_failure_node() -> BehaviorTree:
    stopped = False

    def _stop(node: BehaviorTree.Node) -> BehaviorTree.NodeState:
        nonlocal stopped
        if not stopped:
            stopped = True
            issues = _inventory_maintenance_issues()
            issue_text = "; ".join(issues) if issues else "unknown verification error"
            ConsoleLog(MODULE_NAME, f"Inventory maintenance failed twice. The bot was paused safely. Remaining issue(s): {issue_text}", Console.MessageType.Error, True)

            if botting_tree is not None:
                fn = getattr(botting_tree, "SetAutoInventoryHandlerEnabled", None)
                if callable(fn):
                    try:
                        fn(True)
                    except Exception:
                        pass

            sender_email = str(Player.GetAccountEmail() or "").strip()
            for account in _all_active_accounts():
                receiver_email = str(getattr(account, "AccountEmail", "") or "").strip()
                if not sender_email or not receiver_email:
                    continue
                GLOBAL_CACHE.ShMem.SendMessage(sender_email, receiver_email, SharedCommandType.EnableWidget, (0.0, 0.0, 0.0, 0.0), (INVENTORY_PLUS_WIDGET_NAME, "", "", ""))

            if botting_tree is not None:
                fn = getattr(botting_tree, "Pause", None)
                if callable(fn):
                    try:
                        fn(True)
                    except Exception:
                        pass

        return BehaviorTree.NodeState.RUNNING

    return BehaviorTree(BehaviorTree.ActionNode(name="Pause Bot After Inventory Maintenance Failure", action_fn=_stop, aftercast_ms=0))


def InventoryCheckAndMaintenance() -> BehaviorTree:
    """Query every active account's real inventory; if anyone is below threshold, run
    MerchantRules across the whole party. Ported from Tunnels of the Forsaken's
    InventoryCheckAndMaintenance(), itself ported from LBSS / Shards Of Orr. Only
    leaves/re-forms the party around maintenance in Multiboxing -- in Single Account
    mode that would just eject the heroes for no reason."""
    disabled = BehaviorTree(BehaviorTree.ConditionNode(name="Inventory Maintenance Disabled", condition_fn=lambda node: not _inventory_maintenance_enabled))

    maintenance_attempts = [_inventory_maintenance_attempt(n) for n in range(1, INVENTORY_MAINTENANCE_RETRY_COUNT + 1)]
    maintenance_attempts.append(_stop_for_inventory_failure_node())

    maintenance_children: list[BehaviorTree | BehaviorTree.Node] = [_inventory_maintenance_trigger_node()]
    if _is_multibox():
        maintenance_children.append(BT.LeaveParty())
    maintenance_children.append(BT.Wait(INVENTORY_SNAPSHOT_SETTLE_MS))
    maintenance_children.append(BT.Selector(name="Retry Inventory Maintenance At Outpost", children=maintenance_attempts))
    if _is_multibox():
        maintenance_children.append(_multibox_party_setup_node())

    enabled_flow = BT.Sequence(
        name="Enabled Inventory Check And Maintenance",
        children=[
            _query_all_inventory_states_node(name="Query Real Inventory State On Every Active Account"),
            BT.Selector(
                name="Check Inventory Thresholds",
                children=[
                    _inventory_is_healthy_node("Inventory Thresholds Already Satisfied", log_success=True),
                    BT.Sequence(name="Run Inventory Maintenance", children=maintenance_children),
                ],
            ),
        ],
    )

    return _map_guarded_step(
        'Inventory Check And Maintenance Map Guard',
        CHANTRY_OF_SECRETS,
        BT.Selector(name="Inventory Check And Maintenance", children=[disabled, enabled_flow]),
    )


# ── Bot phases (mirrors FoW.au3's phase functions) ────────────────────────────
# Each phase is a flat list of small, individually named steps rather than one
# monolithic sequence: BottingTree restarts the *current named step* on failure,
# so fine-grained steps mean a failure only redoes a few seconds of work instead
# of a whole area (and does not resend quest dialogs that already succeeded).

def _travel_to_chantry_node() -> BehaviorTree:
    # Deliberately NOT wrapped by _map_guarded_step's "must already be on
    # map_id" gate below -- that gate assumes the step's own destination is
    # already the active map, which is never true for the one step whose job
    # is to get us there. This only needs to skip once the run has already
    # moved past Chantry (e.g. resuming from a later named step).
    return BT.Selector(
        name='Initialize: Travel to Chantry of Secrets',
        children=[
            BT.Sequence(
                name='Initialize: Travel to Chantry of Secrets - Already In Fissure',
                children=[BT.IsCurrentMap(map_id=THE_FISSURE_OF_WOE, log=False), BT.Succeeder('AlreadyPastChantry')],
            ),
            BT.Travel(target_map_id=CHANTRY_OF_SECRETS, random_travel=False, hard_mode=_use_hard_mode, log=True),
        ],
    )


def InitializeBotSteps() -> list[Step]:
    """Steps that run at/before Chantry of Secrets, before the party is inside the
    Fissure. Guarded separately from InitializeInFissureSteps() below since this
    phase spans the one real map transition in the whole run."""
    return [
        ('Initialize: Configure Aggressive', lambda: ensure_botting_tree().Config.Aggressive(multi_account=_is_multibox(), account_isolation=not _is_multibox())),
        ('Initialize: Setup Party', _maybe_setup_party_node),
        ('Initialize: Restock Consumables', _runtime_restock_node),
        ('Initialize: Enter Fissure of Woe', _enter_fow_node),
    ]


def InitializeInFissureSteps() -> list[Step]:
    return [
        ('Initialize: Use Summoning Stone', UseAvailableSummoningStone),
        ('Initialize: Wait For Paragon Refrains', lambda: BT.WaitForParagonRefrains(log=True)),
    ]


def TowerOfCourageSteps() -> list[Step]:
    return [
        ('TowerOfCourage: Summon Crystal', lambda: RoutinesBT.Items.UseConsumable(SUMMONING_CRYSTAL_MODEL_ID)),
        ('TowerOfCourage: Wait For Paragon Refrains', lambda: BT.WaitForParagonRefrains(log=True)),
        ('TowerOfCourage_PreClear', lambda: BT.VanquishNode(
            [
                (-21000.0, 1500.0), (-19500.0, 1000.0), (-21000.0, 1500.0), (-22000.0, -2000.0),
                (-22000.0, -6000.0), (-20000.0, -6000.0), (-19000.0, -4000.0), (-17000.0, -5000.0),
                (-17000.0, -2500.0), (-14000.0, -3000.0),
                (-14000.0, -1000.0), (-15000.0, 0.0), (-14600.0, -2600.0),
            ],
            name='TowerOfCourage_PreClear',
        )),
        ('WaitForRastiganGate', _wait_for_rastigan_gate_node),
        ('TowerOfCourage: Kill At Gate', lambda: BT.MoveAndKill((-15500.0, -2000.0))),
        ('TowerOfCourageAccept', lambda: _quest_dialog_step((-15700.0, -1700.0), TOWER_OF_COURAGE_ACCEPT, name='TowerOfCourageAccept')),
        ('TowerOfCourageReward', lambda: _extra_dialog_step(TOWER_OF_COURAGE_REWARD, name='TowerOfCourageReward')),
        ('WailingLordAccept', lambda: _extra_dialog_step(WAILING_LORD_ACCEPT, name='WailingLordAccept')),
    ]


def TheGreatBattleFieldSteps() -> list[Step]:
    o = {'clear_area_radius': Range.Earshot.value}
    return [
        ('TheGreatBattleField: Summon Crystal', lambda: RoutinesBT.Items.UseConsumable(SUMMONING_CRYSTAL_MODEL_ID)),
        ('TheGreatBattleField: Wait For Paragon Refrains', lambda: BT.WaitForParagonRefrains(log=True)),
        ('GreatBattlefield_Approach', lambda: BT.VanquishNode([(-9500.0, -6000.0)], name='GreatBattlefield_Approach')),
        ('GreatBattlefield_ToArmyOfDarkness', lambda: BT.VanquishNode(
            [
                {'pos': (-6300.0, 1700.0), **o},
                {'pos': (-4700.0, 2900.0), **o},
                {'pos': (-5000.0, 10000.0), **o},
                {'pos': (-7000.0, 11400.0), **o},
            ],
            name='GreatBattlefield_ToArmyOfDarkness',
        )),
        ('ArmyOfDarknessAccept', lambda: _quest_dialog_step((-7326.0, 11892.0), ARMY_OF_DARKNESS_ACCEPT, name='ArmyOfDarknessAccept')),
        ('GreatBattlefield_UnholyTexts', lambda: BT.VanquishNode(
            [
                {'pos': (-1800.0, 14400.0), **o},
                {'pos': (1500.0, 16600.0), **o},
                (2800.0, 15900.0),
                (2400.0, 14650.0),
            ],
            name='GreatBattlefield_UnholyTexts',
        )),
        ('PickUpUnholyTexts', lambda: _pickup_ground_item_node(UNHOLY_TEXTS_MODEL_ID, max_distance=Range.Spirit.value, name='PickUpUnholyTexts')),
        ('GreatBattlefield: Move To Forge Approach', lambda: BT.Move((2100.0, 16500.0))),
        ('GreatBattlefield_BackToForgemasterNPC', lambda: BT.VanquishNode(
            [
                {'pos': (-3700.0, 13400.0), **o},
                {'pos': (-6700.0, 11200.0), **o},
            ],
            name='GreatBattlefield_BackToForgemasterNPC',
        )),
        ('ArmyOfDarknessProgress', lambda: _quest_dialog_step((-7350.0, 11875.0), ARMY_OF_DARKNESS_PROGRESS, name='ArmyOfDarknessProgress')),
        ('EternalForgemasterAccept', lambda: _quest_dialog_step((-7450.0, 11700.0), ETERNAL_FORGEMASTER_ACCEPT, name='EternalForgemasterAccept')),
        ('GreatBattlefield_ToForge', lambda: BT.VanquishNode(
            [
                {'pos': (-4400.0, 10900.0), **o},
                {'pos': (700.0, 7600.0), **o},
            ],
            name='GreatBattlefield_ToForge',
        )),
        ('GreatBattlefield: Wait At Forge', lambda: BT.Wait(20000, log=True)),
        ('GreatBattlefield_Forge', lambda: BT.VanquishNode(
            [
                {'pos': (2800.0, 7900.0), **o},
                {'pos': (700.0, 7600.0), **o},
                (1400.0, 6100.0),
            ],
            name='GreatBattlefield_Forge',
        )),
    ]


def TheTempleOfWarSteps() -> list[Step]:
    return [
        ('TempleOfWar: Summon Crystal', lambda: RoutinesBT.Items.UseConsumable(SUMMONING_CRYSTAL_MODEL_ID)),
        ('TempleOfWar: Wait For Paragon Refrains', lambda: BT.WaitForParagonRefrains(log=True)),
        ('TempleOfWar_ClearArea', lambda: BT.VanquishNode(
            [
                (1800.0, 2100.0), (4300.0, 800.0), (4000.0, -1400.0), (2500.0, -2700.0),
                (1000.0, -2600.0), (-600.0, -1500.0), (-400.0, 800.0),
            ],
            name='TempleOfWar_ClearArea',
        )),
        ('TempleOfWar: Move To Center', lambda: BT.Move((300.0, 1300.0))),
        ('TempleOfWar_ClearCenter', lambda: BT.VanquishNode(
            [(1000.0, 500.0), (2000.0, 250.0), (2500.0, -300.0),(1855.72, 252.55), (1850.0, -150.0)],
            name='TempleOfWar_ClearCenter',
        )),
        ('TempleOfWar: Wait For Forgemaster Complete', lambda: BT.WaitForQuestState(
            QUEST_THE_ETERNAL_FORGEMASTER, state='complete', timeout_ms=600000, throttle_interval_ms=1000, log=True,
        )),
        ('TempleOfWar: Return To Forge NPC', lambda: BT.Move((2500.0, -300.0))),
        ('EternalForgemasterReward', lambda: _quest_dialog_step((1850.0, -200.0), ETERNAL_FORGEMASTER_REWARD, name='EternalForgemasterReward')),
        ('DefendTempleAccept', lambda: _extra_dialog_step(DEFEND_TEMPLE_OF_WAR_ACCEPT, name='DefendTempleAccept')),
        ('TempleOfWar: Wait For Defense', lambda: BT.WaitForQuestState(
            QUEST_DEFEND_THE_TEMPLE_OF_WAR, state='complete', timeout_ms=0, throttle_interval_ms=1000, log=True,
        )),
        ('DefendTempleReward', lambda: _quest_dialog_step((1850.0, -150.0), DEFEND_TEMPLE_OF_WAR_REWARD, name='DefendTempleReward')),
        ('RestoreTempleAccept', lambda: _extra_dialog_step(RESTORE_TEMPLE_OF_WAR_ACCEPT, name='RestoreTempleAccept')),
        ('RestoreTempleAcceptConfirm', lambda: _extra_dialog_step(RESTORE_TEMPLE_OF_WAR_ACCEPT_2, name='RestoreTempleAcceptConfirm')),
        ('KhobayAccept', lambda: _extra_dialog_step(KHOBAY_THE_BETRAYER_ACCEPT, name='KhobayAccept')),
        ('KhobayAcceptConfirm', lambda: _extra_dialog_step(KHOBAY_THE_BETRAYER_ACCEPT_2, name='KhobayAcceptConfirm')),
        ('TowerOfStrengthAccept', lambda: _quest_dialog_step((150.0, -1950.0), TOWER_OF_STRENGTH_ACCEPT, name='TowerOfStrengthAccept')),
    ]


def TheSpiderCaveAndFissureShoreSteps() -> list[Step]:
    return [
        ('SpiderCaveAndFissureShore: Summon Crystal', lambda: RoutinesBT.Items.UseConsumable(SUMMONING_CRYSTAL_MODEL_ID)),
        ('SpiderCaveAndFissureShore: Wait For Paragon Refrains', lambda: BT.WaitForParagonRefrains(log=True)),
        ('SpiderCave_ToNimros', lambda: BT.VanquishNode([(1800.0, -3700.0), (1800.0, -6900.0)], name='SpiderCave_ToNimros')),
        ('SpiderCave: Wait For Nimros', lambda: BT.Wait(30000, log=True)),
        ('SpiderCave_ApproachHunt', lambda: BT.VanquishNode(
            [(2800.0, -9700.0), (1800.0, -12000.0), (1100.0, -13500.0)],
            name='SpiderCave_ApproachHunt',
        )),
        ('TheHuntAccept', lambda: _quest_dialog_step((3000.0, -14850.0), THE_HUNT_ACCEPT, name='TheHuntAccept')),
        ('SpiderCave_FirstWolf', lambda: _kill_shard_wolves_node('SpiderCave_FirstWolf')),
        ('SpiderCave_ClearCave', lambda: BT.VanquishNode(
            [
                (1400.0, -11600.0), (-900.0, -9400.0), (-2500.0, -8500.0), (-4000.0, -9400.0),
                (-6100.0, -11400.0), (-7800.0, -13400.0), (-8400.0, -15800.0), (-8600.0, -17300.0),
            ],
            name='SpiderCave_ClearCave',
        )),
        ('SpiderCave: Kill 1', lambda: BT.MoveAndKill((-10000.0, -18500.0))),
        ('SpiderCave: Kill 2', lambda: BT.MoveAndKill((-12900.0, -18000.0))),
        ('SpiderCave_SecondWolf', lambda: _kill_shard_wolves_node('SpiderCave_SecondWolf')),
        ('SpiderCave: Kill 3', lambda: BT.MoveAndKill((-13440.0, -15840.0))),
        ('SpiderCave_ThirdWolf', lambda: _kill_shard_wolves_node('SpiderCave_ThirdWolf')),
        ('SpiderCave: Kill 4', lambda: BT.MoveAndKill((-14800.0, -15600.0))),
        ('SpiderCave_FourthWolf', lambda: _kill_shard_wolves_node('SpiderCave_FourthWolf')),
        ('SpiderCave_GoingBack', lambda: BT.VanquishNode(
            [(-11800.0, -18400.0), (-8800.0, -18200.0), (-8500.0, -16200.0)],
            name='SpiderCave_GoingBack',
        )),
        ('SpiderCave: Move 1', lambda: BT.Move((-6700.0, -11750.0))),
        ('SpiderCave: Move 2', lambda: BT.Move((-1600.0, -8750.0))),
        ('SpiderCave: Move 3', lambda: BT.Move((1000.0, -11200.0))),
    ]


def LakeOfFireSteps() -> list[Step]:
    return [
        ('LakeOfFire: Summon Crystal', lambda: RoutinesBT.Items.UseConsumable(SUMMONING_CRYSTAL_MODEL_ID)),
        ('LakeOfFire: Wait For Paragon Refrains', lambda: BT.WaitForParagonRefrains(log=True)),
        ('LakeOfFire_Approach', lambda: BT.VanquishNode(
            [(4500.0, -9800.0), (7350.0, -11250.0), (9600.0, -8500.0), (15250.0, -9500.0)],
            name='LakeOfFire_Approach',
        )),
        ('LakeOfFire_KhobayHunt', lambda: BT.VanquishNode(
            [
                {'pos': (20500.0, -8100.0), 'clear_area_radius': Range.Earshot.value},
                {'pos': (20500.0, -12400.0), 'clear_area_radius': Range.Earshot.value},
                {'pos': (18300.0, -14000.0), 'clear_area_radius': Range.Earshot.value},
                {'pos': (19500.0, -15000.0), 'clear_area_radius': Range.Longbow.value},
            ],
            name='LakeOfFire_KhobayHunt',
        )),
    ]


def TowerOfStrengthSteps() -> list[Step]:
    o = {'clear_area_radius': Range.Earshot.value}
    return [
        ('TowerOfStrength: Wait For Paragon Refrains', lambda: BT.WaitForParagonRefrains(log=True)),
        ('TowerOfStrength: Move 1', lambda: BT.Move((18300.0, -14000.0))),
        ('TowerOfStrength: Move 2', lambda: BT.Move((20500.0, -12400.0))),
        ('TowerOfStrength: Move 3', lambda: BT.Move((20500.0, -8100.0))),
        ('TowerOfStrength: Move 4', lambda: BT.Move((15250.0, -9500.0))),
        ('TowerOfStrength: Move 5', lambda: BT.Move((9600.0, -8500.0))),
        ('TowerOfStrength_ClearArea1', lambda: BT.VanquishNode(
            [
                (11500.0, -4600.0),
                {'pos': (15000.0, -3100.0), **o},
                {'pos': (15800.0, -300.0), **o},
            ],
            name='TowerOfStrength_ClearArea1',
        )),
        ('TowerOfStrength_ClearArea2', lambda: BT.VanquishNode([(17600.0, 2200.0), (15000.0, 1000.0)], name='TowerOfStrength_ClearArea2')),
        ('TowerOfStrength: Kill 1', lambda: BT.MoveAndKill((13000.0, 500.0), clear_area_radius=Range.Earshot.value)),
        ('TowerOfStrength_FirstWolf', lambda: _kill_shard_wolves_node('TowerOfStrength_FirstWolf')),
        ('TowerOfStrength: Kill 2', lambda: BT.MoveAndKill((12000.0, 0.0), clear_area_radius=Range.Earshot.value)),
        ('TowerOfStrength_SecondWolf', lambda: _kill_shard_wolves_node('TowerOfStrength_SecondWolf')),
        ('TowerOfStrength: Kill 3', lambda: BT.MoveAndKill((15000.0, -1000.0))),
        ('TowerOfStrength_GoBackForMage', lambda: BT.VanquishNode(
            [(10300.0, -5900.0), (6500.0, -11200.0), (1600.0, -7200.0)],
            name='TowerOfStrength_GoBackForMage',
        )),
        ('TowerOfStrength_BackToTower', lambda: BT.VanquishNode(
            [(6500.0, -12000.0), (10300.0, -5900.0), (15400.0, -1400.0)],
            name='TowerOfStrength_BackToTower',
        )),
        ('TowerOfStrength: Move To Tower', lambda: BT.Move((16700.0, -1700.0))),
    ]


def BurningForestSteps() -> list[Step]:
    o_longbow = {'clear_area_radius': Range.Longbow.value, 'flag_heroes_to_waypoint': True}
    o_earshot = {'clear_area_radius': Range.Earshot.value, 'flag_heroes_to_waypoint': True}
    return [
        ('BurningForest: Wait For Paragon Refrains', lambda: BT.WaitForParagonRefrains(log=True)),
        ('BurningForest_Approach', lambda: BT.VanquishNode(
            [(15200.0, -1100.0), (17400.0, 3300.0), (14100.0, 4000.0), (12100.0, 6750.0)],
            name='BurningForest_Approach',
        )),
        ('SlavesOfMenziesAccept', lambda: _quest_dialog_step((12000.0, 6600.0), SLAVES_OF_MENZIES_ACCEPT, name='SlavesOfMenziesAccept')),
        ('BurningForest_SafetyPull1', lambda: RoutinesBT.Composite.Sequence(
            BT.MoveAndKill((12600.0, 8000.0), clear_area_radius=Range.Longbow.value),
            BT.FlagAllHeroes(12000.0, 6600.0),
            BT.MoveAndKill((12000.0, 6600.0), clear_area_radius=Range.Longbow.value),
            BT.Wait(2500),
            name='BurningForest_SafetyPull1',
        )),
        ('BurningForest_SafetyPull2', lambda: RoutinesBT.Composite.Sequence(
            BT.MoveAndKill((12600.0, 8000.0), clear_area_radius=Range.Longbow.value),
            BT.FlagAllHeroes(12000.0, 6600.0),
            BT.MoveAndKill((12000.0, 6600.0), clear_area_radius=Range.Longbow.value),
            BT.Wait(2500),
            name='BurningForest_SafetyPull2',
        )),
        ('BurningForest_SafetyPull3', lambda: RoutinesBT.Composite.Sequence(
            BT.MoveAndKill((12600.0, 8000.0), clear_area_radius=Range.Longbow.value),
            BT.FlagAllHeroes(12000.0, 6600.0),
            BT.MoveAndKill((12000.0, 6600.0), clear_area_radius=Range.Longbow.value),
            BT.Wait(2500),
            name='BurningForest_SafetyPull3',
        )),
        ('BurningForest_ClearMain1', lambda: BT.VanquishNode(
            [
                {'pos': (13090.0, 7580.0), **o_longbow},
                {'pos': (14800.0, 8500.0), **o_longbow},
                {'pos': (16500.0, 9100.0), **o_earshot},
                {'pos': (19000.0, 8400.0), **o_earshot},
                {'pos': (20800.0, 8500.0), **o_earshot},
            ],
            name='BurningForest_ClearMain1',
        )),
        ('BurningForest_ClearMain2', lambda: BT.VanquishNode(
            [
                {'pos': (21700.0, 12600.0), **o_earshot},
                {'pos': (23000.0, 13100.0), **o_earshot},
                {'pos': (22880.0, 15000.0), **o_earshot},
                {'pos': (22200.0, 15800.0), **o_earshot},
                {'pos': (20900.0, 15900.0), **o_earshot},
            ],
            name='BurningForest_ClearMain2',
        )),
        ('BurningForest: Kill 1', lambda: BT.MoveAndKill((21240.0, 14530.0), **o_earshot)),
        ('BurningForest: Kill 2', lambda: BT.MoveAndKill((21700.0, 12600.0), **o_earshot)),
        ('BurningForest_FirstWolf', lambda: _kill_shard_wolves_node('BurningForest_FirstWolf')),
        ('BurningForest: Kill 3', lambda: BT.MoveAndKill((19800.0, 11900.0), **o_earshot)),
        ('BurningForest_SecondWolf', lambda: _kill_shard_wolves_node('BurningForest_SecondWolf')),
        ('BurningForest: Kill 4', lambda: BT.MoveAndKill((18900.0, 12880.0), **o_earshot)),
        ('BurningForest_ThirdWolf', lambda: _kill_shard_wolves_node('BurningForest_ThirdWolf')),
        ('BurningForest: Kill 5', lambda: BT.MoveAndKill((17150.0, 12000.0), **o_earshot)),
        ('BurningForest_FourthWolf', lambda: _kill_shard_wolves_node('BurningForest_FourthWolf')),
        ('BurningForest_ClearBack', lambda: BT.VanquishNode(
            [
                {'pos': (16200.0, 11000.0), **o_earshot},
                {'pos': (14800.0, 8500.0), **o_earshot},
                {'pos': (13000.0, 7700.0), **o_earshot},
            ],
            name='BurningForest_ClearBack',
        )),
        ('BurningForest: Unflag After Clear', lambda: BT.UnflagAllHeroes()),
        ('SlavesOfMenziesReward', lambda: _quest_dialog_step((12000.0, 6600.0), SLAVES_OF_MENZIES_REWARD, name='SlavesOfMenziesReward')),
        ('BurningForest_ToWailingLord1', lambda: BT.VanquishNode(
            [(9200.0, 12500.0), (1600.0, 12300.0)],
            name='BurningForest_ToWailingLord1',
        )),
        ('BurningForest_FifthWolf', lambda: _kill_shard_wolves_node('BurningForest_FifthWolf')),
        ('BurningForest: Kill 6', lambda: BT.MoveAndKill((-3250.0, 12160.0))),
        ('BurningForest_SixthWolf', lambda: _kill_shard_wolves_node('BurningForest_SixthWolf')),
        ('BurningForest_ToWailingLord2', lambda: BT.VanquishNode(
            [
                {'pos': (-5180.0, 8820.0), **o_longbow},
                {'pos': (-10750.0, 6300.0), **o_longbow},
            ],
            name='BurningForest_ToWailingLord2',
        )),
        ('BurningForest: Unflag After ToWailingLord2', lambda: BT.UnflagAllHeroes()),
    ]


def ForestOfTheWailingLordSteps() -> list[Step]:
    o1 = {'clear_area_radius': Range.Longbow.value}
    o2 = {'clear_area_radius': Range.Earshot.value}
    o3 = {'clear_area_radius': Range.Earshot.value * 1.1}
    return [
        ('WailingLord: Wait For Paragon Refrains', lambda: BT.WaitForParagonRefrains(log=True)),
        ('WailingLord: Blacklist Wailing Lord', _blacklist_wailing_lord_node),
        ('WailingLord: Disable Looting', lambda: _set_fow_looting_node(False)),
        ('WailingLord_ClearForest1', lambda: BT.VanquishNode([(-17500.0, 9750.0), {'pos': (-20200.0, 9500.0), **o1}], name='WailingLord_ClearForest1')),
        ('WailingLord_ClearForest2', lambda: BT.VanquishNode([{'pos': (-22000.0, 11000.0), **o2}, {'pos': (-20000.0, 13000.0), **o2}], name='WailingLord_ClearForest2')),
        ('WailingLord: Kill 1', lambda: BT.MoveAndKill((-18000.0, 15000.0))),
        ('WailingLord: Kill 2', lambda: BT.MoveAndKill((-18000.0, 14000.0), **o3)),
        ('WailingLord_FirstWolf', lambda: _kill_shard_wolves_node('WailingLord_FirstWolf')),
        ('WailingLord: Kill 3', lambda: BT.MoveAndKill((-16300.0, 12000.0))),
        ('WailingLord_SecondWolf', lambda: _kill_shard_wolves_node('WailingLord_SecondWolf')),
        ('WailingLord: Kill 4', lambda: BT.MoveAndKill((-15400.0, 11950.0))),
        ('WailingLord_ThirdWolf', lambda: _kill_shard_wolves_node('WailingLord_ThirdWolf')),
        ('WailingLord_ClearForest3', lambda: BT.VanquishNode(
            [
                {'pos': (-16160.0, 13325.0), **o2},
                {'pos': (-16000.0, 13500.0), **o2},
                {'pos': (-20000.0, 13000.0), **o2},
                {'pos': (-18000.0, 11000.0), **o2},
                {'pos': (-20200.0, 14000.0), **o2},
            ],
            name='WailingLord_ClearForest3',
        )),
        ('WailingLord_FlagFollowers', lambda: RoutinesBT.Composite.Sequence(
            BT.FlagHero(1, -20200.0, 13600.0),
            BT.FlagHero(2, -19900.0, 14000.0),
            BT.FlagHero(3, -20400.0, 13500.0),
            BT.FlagHero(4, -19900.0, 14250.0),
            BT.FlagHero(5, -20000.0, 13800.0),
            BT.FlagHero(6, -19750.0, 13800.0),
            BT.FlagHero(7, -19900.0, 13600.0),
            name='WailingLord_FlagFollowers',
        )),
        ('WailingLordPullLoop', _wailing_lord_pull_loop_node),
        ('WailingLord: Unflag', lambda: BT.UnflagAllHeroes()),
        ('WailingLord: Cleanup Kill 1', lambda: BT.MoveAndKill((-20200.0, 14000.0), clear_area_radius=Range.Spirit.value)),
        ('WailingLord: Cleanup Kill 2', lambda: BT.MoveAndKill((-21500.0, 15000.0), clear_area_radius=Range.Spirit.value)),
        ('WailingLord: Loot', lambda: BT.LootItems()),
        ('WailingLord: Move To Chest', lambda: BT.Move((-21500.0, 15400.0))),
        ('WailingLord: Open Chest', lambda: BT.MoveAndInteractWithGadget((-21500.0, 15400.0), multi_account=_is_multibox(), log=True)),
        ('WailingLord: Loot Chest', lambda: BT.LootItems()),
        ('WailingLord: Unblacklist Wailing Lord', _unblacklist_wailing_lord_node),
    ]


def GriffonRunSteps() -> list[Step]:
    return [
        ('GriffonRun: Wait For Paragon Refrains', lambda: BT.WaitForParagonRefrains(log=True)),
        ('GiftOfGriffonsAccept', lambda: _quest_dialog_step((-21500.0, 15000.0), A_GIFT_OF_GRIFFONS_ACCEPT, name='GiftOfGriffonsAccept')),
        ('GriffonRun: Enable Looting', lambda: _set_fow_looting_node(True)),
        ('GriffonRun_PreClear', lambda: BT.VanquishNode(
            [
                (-22000.0, 11000.0), (-17300.0, 9600.0), (-16500.0, 8500.0), (-7500.0, 5000.0),
                (-6750.0, -4250.0), (-9500.0, -6000.0), (-13750.0, -2750.0), (-15750.0, -1750.0),
            ],
            name='GriffonRun_PreClear',
        )),
        ('GriffonRun: Wait', lambda: BT.Wait(5000)),
        ('GriffonRun_ToFirstWolf', lambda: RoutinesBT.Composite.Sequence(
            BT.MoveAndKill((-14430.0, -2750.0)),
            BT.MoveAndKill((-18000.0, -3500.0)),
            name='GriffonRun_ToFirstWolf',
        )),
        ('GriffonRun_FirstWolf', lambda: _kill_shard_wolves_node('GriffonRun_FirstWolf')),
        ('GriffonRun: Kill 2', lambda: BT.MoveAndKill((-17600.0, -4800.0))),
        ('GriffonRun_SecondWolf', lambda: _kill_shard_wolves_node('GriffonRun_SecondWolf')),
        ('GriffonRun: Kill 3', lambda: BT.MoveAndKill((-16575.0, -5200.0))),
        ('GriffonRun_ThirdWolf', lambda: _kill_shard_wolves_node('GriffonRun_ThirdWolf')),
        ('GriffonRun_ReturnKills', lambda: RoutinesBT.Composite.Sequence(
            BT.MoveAndKill((-18000.0, -3500.0)),
            BT.MoveAndKill((-13750.0, -2750.0)),
            name='GriffonRun_ReturnKills',
        )),
        ('GriffonRun: Kill 4', lambda: BT.MoveAndKill((-15750.0, -1750.0))),
        ('GriffonRun_GrabGriffons', lambda: BT.VanquishNode(
            [
                (-13750.0, -2750.0), (-9500.0, -6000.0), (-6750.0, -4250.0),
                (-7500.0, 5000.0), (-18250.0, 9500.0), (-20000.0, 9500.0),
            ],
            name='GriffonRun_GrabGriffons',
        )),
        ('GriffonRun: Kill 5', lambda: BT.MoveAndKill((-22000.0, 11000.0))),
        ('GriffonRun: Wait Short', lambda: BT.Wait(1000)),
        ('GriffonRun_LeadBack', lambda: BT.VanquishNode(
            [
                (-17300.0, 9600.0), (-16500.0, 8500.0), (-7500.0, 5000.0),
                (-6750.0, -4250.0), (-9500.0, -6000.0), (-13750.0, -2750.0), (-15750.0, -1750.0),
            ],
            name='GriffonRun_LeadBack',
        )),
        ('GriffonRun: Wait Post LeadBack', lambda: BT.Wait(5000)),
        ('GriffonRun_HuntCheck', lambda: BT.Selector(
            [
                BT.IsQuestState(QUEST_THE_HUNT, state='complete', log=True),
                RoutinesBT.Composite.Sequence(
                    BT.MoveAndKill((-14430.0, -2750.0)),
                    BT.MoveAndKill((-18000.0, -3500.0)),
                    _kill_shard_wolves_node('GriffonRun_FourthWolf'),
                    BT.MoveAndKill((-17600.0, -4800.0)),
                    _kill_shard_wolves_node('GriffonRun_FifthWolf'),
                    BT.MoveAndKill((-16575.0, -5200.0)),
                    _kill_shard_wolves_node('GriffonRun_SixthWolf'),
                    BT.MoveAndKill((-18000.0, -3500.0)),
                    BT.MoveAndKill((-13750.0, -2750.0)),
                    BT.MoveAndKill((-15750.0, -1750.0)),
                    BT.Wait(5000),
                    name='GriffonRun_HuntCleanup',
                ),
            ],
            name='GriffonRun_HuntCheck',
        )),
        ('WailingLordReward', lambda: _quest_dialog_step((-15750.0, -1700.0), WAILING_LORD_REWARD, name='WailingLordReward')),
        ('WailingLordRewardConfirm', lambda: _extra_dialog_step(WAILING_LORD_REWARD_2, name='WailingLordRewardConfirm')),
        ('GiftOfGriffonsReward', lambda: _extra_dialog_step(A_GIFT_OF_GRIFFONS_REWARD, name='GiftOfGriffonsReward')),
        ('GriffonRun: Move To Chest', lambda: BT.Move((-15650.0, -1860.0))),
        ('GriffonRun: Wait For Chest', lambda: BT.Wait(5000)),
        ('GriffonRun: Open Chest', lambda: BT.MoveAndInteractWithGadget((-15650.0, -1860.0), multi_account=_is_multibox(), log=True)),
        ('GriffonRun: Loot Chest', lambda: BT.LootItems()),
        ('GriffonRun: Unflag', lambda: BT.UnflagAllHeroes()),
    ]


def TempleLootSteps() -> list[Step]:
    return [
        ('TempleLoot: Wait For Paragon Refrains', lambda: BT.WaitForParagonRefrains(log=True)),
        ('TempleLoot: Kill 1', lambda: BT.MoveAndKill((-9800.0, -4800.0))),
        ('TempleLoot: Kill 2', lambda: BT.MoveAndKill((-6800.0, -3800.0))),
        ('TempleLoot: Kill 3', lambda: BT.MoveAndKill((-8000.0, 5100.0))),
        ('TempleLoot_HuntCheck', lambda: BT.Selector(
            [
                BT.IsQuestState(QUEST_THE_HUNT, state='complete', log=True),
                RoutinesBT.Composite.Sequence(
                    BT.MoveAndKill((-5066.0, 11490.0), clear_area_radius=Range.Earshot.value * 2),
                    _kill_shard_wolves_node('TempleLoot_FirstWolf'),
                    BT.MoveAndKill((-3455.0, 14190.0), clear_area_radius=Range.Earshot.value * 2),
                    _kill_shard_wolves_node('TempleLoot_SecondWolf'),
                    BT.MoveAndKill((-1310.0, 14520.0), clear_area_radius=Range.Earshot.value * 2),
                    _kill_shard_wolves_node('TempleLoot_ThirdWolf'),
                    BT.MoveAndKill((-685.0, 10980.0), clear_area_radius=Range.Earshot.value * 2),
                    _kill_shard_wolves_node('TempleLoot_FourthWolf'),
                    name='TempleLoot_HuntCleanup',
                ),
            ],
            name='TempleLoot_HuntCheck',
        )),
        ('TempleLoot: Kill 4', lambda: BT.MoveAndKill((1550.0, 5200.0))),
        ('TempleLoot: Kill 5', lambda: BT.MoveAndKill((1700.0, 2400.0))),
        ('TempleLoot: Move To Entrance', lambda: BT.Move((1585.0, -520.0))),
        ('TempleLoot: Loot Entrance Chest', lambda: BT.MoveAndInteractWithGadget((1585.0, -520.0), search_distance=Range.Spirit.value, multi_account=_is_multibox(), log=True)),
        ('TempleLoot: Loot Ground', lambda: BT.LootItems()),
        ('TempleLoot_MissionChest', lambda: BT.Repeater(
            name='TempleLoot_MissionChest',
            repeat_count=3,
            children=[
                BT.Move((1800.0, 400.0)),
                BT.Wait(5000),
                BT.MoveAndInteractWithGadget((1800.0, 400.0), multi_account=_is_multibox(), log=True),
                BT.Wait(2500),
                BT.LootItems(),
            ],
        )),
        ('RestoreTempleReward', lambda: _quest_dialog_step((1850.0, -200.0), RESTORE_TEMPLE_OF_WAR_REWARD, name='RestoreTempleReward')),
        ('RestoreTempleRewardConfirm', lambda: _extra_dialog_step(RESTORE_TEMPLE_OF_WAR_REWARD_2, name='RestoreTempleRewardConfirm')),
        ('KhobayReward', lambda: _extra_dialog_step(KHOBAY_THE_BETRAYER_REWARD, name='KhobayReward')),
        ('KhobayRewardConfirm', lambda: _extra_dialog_step(KHOBAY_THE_BETRAYER_REWARD_2, name='KhobayRewardConfirm')),
        ('TowerOfStrengthReward', lambda: _quest_dialog_step((200.0, -1900.0), TOWER_OF_STRENGTH_REWARD, name='TowerOfStrengthReward')),
        ('TempleLoot: Unflag', lambda: BT.UnflagAllHeroes()),
        ('TempleLoot: Resign', lambda: BT.Resign(wait_for_map_load=True, target_map_id=CHANTRY_OF_SECRETS, multi_account=_is_multibox(), log=True)),
    ]


def TempleReturnSteps() -> list[Step]:
    """Runs after Resign has already landed the leader back at Chantry of Secrets --
    guarded separately from TempleLootSteps() since Resign is the one map transition
    inside this phase."""
    return [
        ('TempleLoot: Wait For Party Return', lambda: _wait_for_all_accounts_on_map(CHANTRY_OF_SECRETS, name='Wait For Party Return To Chantry')),
    ]


def get_execution_steps() -> list[Step]:
    # Fissure of Woe is a single explorable map (unlike Tunnels of the Forsaken's
    # 3 floors), so every step from "Enter Fissure of Woe" onward guards on
    # THE_FISSURE_OF_WOE alone -- no skip_if_in_maps chain needed. Only the
    # Initialize phase spans the one real map transition (Chantry -> Fissure).
    steps: list[Step] = []
    steps.append(('Initialize: Travel to Chantry of Secrets', _travel_to_chantry_node))
    steps += _map_guarded_steps(InitializeBotSteps(), CHANTRY_OF_SECRETS, skip_if_in_maps=(THE_FISSURE_OF_WOE,))
    steps += _map_guarded_steps(InitializeInFissureSteps(), THE_FISSURE_OF_WOE)
    steps += _map_guarded_steps(TowerOfCourageSteps(), THE_FISSURE_OF_WOE)
    steps += _map_guarded_steps(TheGreatBattleFieldSteps(), THE_FISSURE_OF_WOE)
    steps += _map_guarded_steps(TheTempleOfWarSteps(), THE_FISSURE_OF_WOE)
    steps += _map_guarded_steps(TheSpiderCaveAndFissureShoreSteps(), THE_FISSURE_OF_WOE)
    steps += _map_guarded_steps(LakeOfFireSteps(), THE_FISSURE_OF_WOE)
    steps += _map_guarded_steps(TowerOfStrengthSteps(), THE_FISSURE_OF_WOE)
    steps += _map_guarded_steps(BurningForestSteps(), THE_FISSURE_OF_WOE)
    steps += _map_guarded_steps(ForestOfTheWailingLordSteps(), THE_FISSURE_OF_WOE)
    steps += _map_guarded_steps(GriffonRunSteps(), THE_FISSURE_OF_WOE)
    steps += _map_guarded_steps(TempleLootSteps(), THE_FISSURE_OF_WOE)
    steps += _map_guarded_steps(TempleReturnSteps(), CHANTRY_OF_SECRETS)
    steps.append(('Inventory Check And Maintenance', InventoryCheckAndMaintenance))
    return steps


initialized = False


def main() -> None:
    global initialized

    if not initialized:
        _recover_stale_temporary_runtime_state()
        if _hero_config.is_ready():
            _load_hero_config()
            initialized = True

    tree = ensure_botting_tree()
    _sync_consumable_upkeeps()
    tree.tick()
    _sync_temporary_runtime_state(tree)
    tree.UI.draw_window(extra_tabs=[('Bot Config', _draw_bot_config), ('Heroes', _draw_hero_settings_tab)])


if __name__ == '__main__':
    main()

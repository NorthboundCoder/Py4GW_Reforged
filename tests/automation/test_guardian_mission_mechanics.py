"""Offline mission regressions using the actual Guardian and BehaviorTree nodes.

Run with Python 3.13: python tests/automation/test_guardian_mission_mechanics.py
Only injected bindings and action helpers are simulated; no game is contacted.
"""

from __future__ import annotations
import ast
import json
import runpy
import sys
import types
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


class Symbols:

    def __getattr__(self, name: str) -> Any:
        return self

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self


class MissionSimulation:

    def __init__(self) -> None:

        def simulate_get_base_timestamp() -> Any:
            return int(self.now * 1000)

        def simulate_console_log(*a: Any, **k: Any) -> Any:
            return None

        def simulate_get_bool(_s: Any, _k: Any, d: Any) -> Any:
            return d

        def simulate_get_int(_s: Any, _k: Any, d: Any) -> Any:
            return d

        def simulate_settings(*a: Any) -> Any:
            return types.SimpleNamespace(get_bool=simulate_get_bool, get_int=simulate_get_int)

        def simulate_is_map_ready() -> Any:
            return True

        def simulate_get_map_i_d() -> Any:
            return self.map_id

        def simulate_is_explorable() -> Any:
            return not self.outpost

        def simulate_is_outpost() -> Any:
            return self.outpost

        def simulate_is_in_cinematic() -> Any:
            return False

        def simulate_is_party_loaded() -> Any:
            return True

        def simulate_get_hero_count() -> Any:
            return len(self.heroes)

        def simulate_is_all_flagged() -> Any:
            return False

        def simulate_is_hero_flagged(p: Any) -> Any:
            return p in self.flagged

        def simulate_get_hero_agent_i_d_by_party_position(p: Any) -> Any:
            return self.heroes.get(p, 0)

        def simulate_flag_hero(a: Any, x: Any, y: Any) -> Any:
            return self.flag_calls.append(a)

        def simulate_unflag_hero(p: Any) -> Any:
            return self.unflag_calls.append(p)

        def simulate_is_player_loaded() -> Any:
            return True

        def simulate_get_agent_i_d() -> Any:
            return 1

        def simulate_player_position() -> Any:
            return self.xy

        def simulate_interact(a: Any, call: Any = False) -> Any:
            return None

        def simulate_get_target_i_d() -> Any:
            return self.target

        def simulate_agent_position(a: Any) -> Any:
            return self.xy if a == 1 else self.agents[a]['xy']

        def simulate_get_model_i_d(a: Any) -> Any:
            return self.agents[a]['model']

        def simulate_is_alive(a: Any) -> Any:
            return not self.agents.get(a, {}).get('dead', False)

        def simulate_is_dead(a: Any) -> Any:
            return self.agents.get(a, {}).get('dead', False)

        def simulate_get_health(a: Any) -> Any:
            return self.agents[a].get('hp', 1.0)

        def simulate_is_holding_item(_a: Any) -> Any:
            return self.held

        def simulate_get_enemy_array() -> Any:
            return [a for a, v in self.agents.items() if v.get('enemy')]

        def simulate_get_n_p_c_minipet_array() -> Any:
            return [a for a, v in self.agents.items() if not v.get('enemy')]

        def simulate_get_item_array() -> Any:
            return list[int]()

        def simulate_get_context() -> Any:
            return types.SimpleNamespace(
                mission_objectives=[
                    types.SimpleNamespace(objective_id=k, type=2 if v else 0) for k, v in self.objectives.items()
                ]
            )

        def simulate_monotonic() -> Any:
            return self.now

        def simulate_install_tree(nodes: Any, **_kwargs: Any) -> Any:
            return setattr(self, 'planned', nodes)

        def simulated_call_35(*_args: Any) -> Any:
            return list[int]()

        def simulated_call_36(**_kwargs: Any) -> Any:
            return None

        def simulated_call_37(*_args: Any) -> Any:
            return self.success()

        def simulated_call_38(name: Any) -> Any:
            return json.loads((ROOT / 'json/modular' / name).read_text())

        def simulate_clear_enemies_in_area(**_kwargs: Any) -> Any:
            return self.success()

        def simulate_travel_to_outpost(**_k: Any) -> Any:
            return self.success()

        def simulate_set_hard_mode(**_k: Any) -> Any:
            return self.success()

        def simulate_wait_until_on_explorable(**_k: Any) -> Any:
            return self.success()

        def simulate_waitfor_map_load(**_k: Any) -> Any:
            return self.success()

        self.now = 100.0
        self.map_id = 29
        self.outpost = False
        self.xy = (0.0, 0.0)
        self.move_enabled = True
        self.native_npc_approach = True
        self.agents: dict[int, dict[str, Any]] = {}
        self.objectives: dict[int, int] = {}
        self.moves: list[tuple[float, float, int]] = []
        self.pulls: list[tuple[int, float]] = []
        self.talks: list[int] = []
        self.talk_positions: list[tuple[float, float]] = []
        self.talk_times: list[float] = []
        self.move_times: list[float] = []
        self.target = 0
        self.heroes: dict[int, int] = {}
        self.flagged: set[int] = set()
        self.flag_calls: list[int] = []
        self.unflag_calls: list[int] = []
        self.inventory: dict[int, int] = {}
        self.held = False
        self.pickup_holds = True
        self.pickup_count = 0
        self.armor_drop_model = 0
        self.opened_gadget_positions: list[tuple[float, float]] = []
        self.shot_after = 0
        self.gate_failures = 0
        self.logs: list[str] = []
        self.planned: list[Any] = []
        clock = types.SimpleNamespace(GetBaseTimestamp=simulate_get_base_timestamp)
        self.ns: dict[str, Any] = {
            '__name__': 'guardian_offline',
            'Utils': clock,
            'Color': Symbols(),
            'ColorPalette': Symbols(),
            'IconsFontAwesome5': Symbols(),
            'Console': Symbols(),
            'ConsoleLog': simulate_console_log,
            'PyImGui': Symbols(),
        }
        self.load(ROOT / 'Py4GWCoreLib/py4gwcorelib_src/BehaviorTree.py')
        imgui_ast = ast.parse((ROOT / 'Py4GWCoreLib/ImGui_src/ImGuisrc.py').read_text(encoding='utf-8-sig'))
        imgui_class = next(n for n in imgui_ast.body if isinstance(n, ast.ClassDef) and n.name == 'ImGui')
        strip_method = next(
            n for n in imgui_class.body if isinstance(n, ast.FunctionDef) and n.name == 'strip_markdown'
        )
        strip_module = ast.Module(
            body=[ast.ClassDef(name='ImGui', bases=[], keywords=[], body=[strip_method], decorator_list=[])],
            type_ignores=[],
        )
        ast.fix_missing_locations(strip_module)
        exec(compile(strip_module, 'ImGui.strip_markdown', 'exec'), self.ns)
        self.tree = self.ns['BehaviorTree']
        self.state = self.tree.NodeState
        self.ns.update(
            {
                'ModelID': types.SimpleNamespace(
                    **{
                        name: types.SimpleNamespace(value=value)
                        for name, value in {
                            'Kilhn_Testibries_Crest': 2115,
                            'Kilhn_Testibries_Cuisse': 2113,
                            'Kilhn_Testibries_Greaves': 2114,
                            'Kilhn_Testibries_Pauldron': 2116,
                            'Infinite_Birds_Eye_Compass': 38616,
                            'Birds_Eye_Compass': 38614,
                            'Infinite_Stalkers_Ration': 38615,
                            'Stalkers_Ration': 38613,
                        }.items()
                    }
                ),
                'Range': types.SimpleNamespace(Spellcast=types.SimpleNamespace(value=1248)),
                'Settings': simulate_settings,
                'Map': types.SimpleNamespace(
                    IsMapReady=simulate_is_map_ready,
                    GetMapID=simulate_get_map_i_d,
                    IsExplorable=simulate_is_explorable,
                    IsOutpost=simulate_is_outpost,
                    IsInCinematic=simulate_is_in_cinematic,
                ),
                'Party': types.SimpleNamespace(
                    IsPartyLoaded=simulate_is_party_loaded,
                    GetHeroCount=simulate_get_hero_count,
                    Heroes=types.SimpleNamespace(
                        IsAllFlagged=simulate_is_all_flagged,
                        IsHeroFlagged=simulate_is_hero_flagged,
                        GetHeroAgentIDByPartyPosition=simulate_get_hero_agent_i_d_by_party_position,
                        FlagHero=simulate_flag_hero,
                        UnflagHero=simulate_unflag_hero,
                    ),
                ),
                'Player': types.SimpleNamespace(
                    IsPlayerLoaded=simulate_is_player_loaded,
                    GetAgentID=simulate_get_agent_i_d,
                    GetXY=simulate_player_position,
                    Move=self.move,
                    ChangeTarget=self.change_target,
                    Interact=simulate_interact,
                    GetTargetID=simulate_get_target_i_d,
                ),
                'Agent': types.SimpleNamespace(
                    GetXY=simulate_agent_position,
                    GetModelID=simulate_get_model_i_d,
                    IsAlive=simulate_is_alive,
                    IsDead=simulate_is_dead,
                    GetHealth=simulate_get_health,
                    IsHoldingItem=simulate_is_holding_item,
                ),
                'AgentArray': types.SimpleNamespace(
                    GetEnemyArray=simulate_get_enemy_array,
                    GetNPCMinipetArray=simulate_get_n_p_c_minipet_array,
                    GetItemArray=simulate_get_item_array,
                ),
                'WorldContext': types.SimpleNamespace(get_context=simulate_get_context),
            }
        )
        self.load(ROOT / 'Widgets/Automation/Bots/Missions/Legendary Guardian BT.py')
        self.ns['time'] = types.SimpleNamespace(monotonic=simulate_monotonic)
        self.ns['get_named_agent_target'] = runpy.run_path(
            str(ROOT / 'Py4GWCoreLib/modular/domain/target_registry.py')
        )['get_named_agent_target']
        self.g = self.ns['Guardian']()
        self.g.multibox = False
        self.g.log = self.logs.append
        self.g.install_tree = simulate_install_tree
        self.ns['get_team_by_priority'] = simulated_call_35
        self.ns['JsonBTCompilerContext'] = simulated_call_36
        self.ns['compile_recipe_step_to_bt'] = simulated_call_37
        self.ns['load_recipe'] = simulated_call_38
        self.ns['Inventory'] = types.SimpleNamespace(GetModelCount=self.inventory_count)
        self.ns['Agent'].GetNameByID = self.item_name
        self.ns['Agent'].GetGadgetID = self.gadget_id
        self.ns['AgentArray'].GetGadgetArray = self.gadget_array
        self.ns['Agent'].GetItemAgentItemID = self.item_id
        self.ns['Agent'].GetItemAgentOwnerID = self.item_owner
        self.ns['AgentArray'].GetItemArray = self.item_array
        self.ns['GLOBAL_CACHE'] = types.SimpleNamespace(
            Item=types.SimpleNamespace(GetName=self.item_name, GetModelID=self.item_model)
        )
        self.ns['BT'] = types.SimpleNamespace(
            Items=types.SimpleNamespace(PickupGroundItemByModelID=self.pickup),
            Agents=types.SimpleNamespace(
                MoveAndInteractWithGadget=self.gadget, ClearEnemiesInArea=simulate_clear_enemies_in_area
            ),
            Player=types.SimpleNamespace(Wait=self.wait, InteractAgent=self.talk),
            Movement=types.SimpleNamespace(Move=self.movement),
            Map=types.SimpleNamespace(
                TravelToOutpost=simulate_travel_to_outpost,
                SetHardMode=simulate_set_hard_mode,
                WaitUntilOnExplorable=simulate_wait_until_on_explorable,
                WaitforMapLoad=simulate_waitfor_map_load,
            ),
        )

    def load(self, path: Path) -> None:
        module = ast.parse(path.read_text(encoding='utf-8-sig'), filename=str(path))
        module.body = [
            n
            for n in module.body
            if not (
                isinstance(n, ast.ImportFrom)
                and (n.level or (n.module or '').startswith('Py4GWCoreLib'))
                or (isinstance(n, ast.Import) and any((a.name in {'PyImGui', 'PySystem'} for a in n.names)))
            )
        ]
        backing = types.ModuleType('guardian_offline')
        backing.__dict__.update(self.ns)
        sys.modules['guardian_offline'] = backing
        exec(compile(module, str(path), 'exec'), backing.__dict__)
        self.ns = backing.__dict__

    def planned_node(self, name: str) -> Any:
        pending = list(self.planned)
        while pending:
            node = pending.pop(0)
            if node.name == name:
                return node
            pending.extend(node.get_children())
        raise AssertionError(f'No planned node named {name!r}')

    def inventory_count(self, model: int) -> int:
        return self.inventory.get(model, 0)

    def item_id(self, agent: int) -> int:
        return agent

    def item_owner(self, agent: int) -> int:
        return int(self.agents[agent].get('owner', 0))

    def gadget_id(self, agent: int) -> int:
        return int(self.agents[agent]["gadget"])

    def gadget_array(self) -> list[int]:
        return [a for a, v in self.agents.items() if v.get("gadget")]

    def item_array(self) -> list[int]:
        return [a for a, v in self.agents.items() if v.get('item')]

    def item_name(self, item: int) -> str:
        return str(self.agents[item].get('name', ''))

    def item_model(self, item: int) -> int:
        return int(self.agents[item]['model'])

    def pickup(self, model: int = 0, **_kwargs: Any) -> Any:
        model = int(_kwargs.get("model_ids", model))

        def take() -> Any:
            for agent in self.item_array():
                if self.agents[agent]['model'] == model:
                    del self.agents[agent]
                    self.pickup_count += 1
                    self.held = self.pickup_holds
                    if model in (2113, 2114, 2115, 2116):
                        self.inventory[model] = self.inventory.get(model, 0) + 1
                    break
            return self.state.SUCCESS

        return self.tree(self.tree.ActionNode(action_fn=take))

    def change_target(self, agent: int) -> None:
        self.target = agent

    def move(self, x: float, y: float, plane: int = 0) -> None:
        self.moves.append((x, y, plane))
        self.move_times.append(self.now)
        if self.move_enabled:
            self.xy = (x, y)

    def success(self) -> Any:
        return self.tree(self.tree.SucceederNode())

    def wait(self, milliseconds: int, **_kwargs: Any) -> Any:
        started: list[float] = []

        def tick() -> Any:
            if not started:
                started.append(self.now)
            return self.state.SUCCESS if self.now - started[0] >= milliseconds / 1000 else self.state.RUNNING

        return self.tree(self.tree.ActionNode(action_fn=tick))

    def movement(self, **kwargs: Any) -> Any:

        def tick() -> Any:
            if self.gate_failures and kwargs["x"] in (5688, -5237):
                self.gate_failures -= 1
                return self.state.FAILURE
            self.move(kwargs['x'], kwargs['y'])
            return self.state.SUCCESS

        return self.tree(self.tree.ActionNode(action_fn=tick))

    def talk(self, agent: int, **_kwargs: Any) -> Any:

        def simulate_action_fn() -> Any:
            return self.talk_action(agent)

        return self.tree(self.tree.ActionNode(action_fn=simulate_action_fn))

    def talk_action(self, agent: int) -> Any:
        self.talks.append(agent)
        self.talk_positions.append(self.xy)
        self.talk_times.append(self.now)
        if self.native_npc_approach and agent in self.agents:
            self.xy = self.agents[agent]["xy"]
        return self.state.SUCCESS

    def gadget(self, **kwargs: Any) -> Any:

        def tick() -> Any:
            gadget = kwargs['gadget_id']
            self.pulls.append((gadget, self.now))
            if gadget == 1784 and self.armor_drop_model:
                self.opened_gadget_positions.append(kwargs["pos"])
                self.agents[41] = {
                    "xy": kwargs["pos"],
                    "model": self.armor_drop_model,
                    "name": "Armor piece",
                    "item": True,
                }
            if gadget == 1782:
                self.agents[40] = {
                    'xy': (3998, 18024),
                    'model': 999,
                    'name': '<c=@ItemCommon>Salvaged Restraining Bolt</c>',
                    'item': True,
                }
            if gadget == 1790 and self.shot_after and (sum((g == 1790 for g, _ in self.pulls)) >= self.shot_after):
                for a in list(self.agents)[:7]:
                    self.agents[a]['dead'] = True
            return self.state.SUCCESS

        return self.tree(self.tree.ActionNode(action_fn=tick))

    def run(self, node: Any, seconds: int = 180) -> Any:
        for _ in range(seconds * 2):
            state = node.tick()
            if state != self.state.RUNNING:
                return state
            self.now += 0.5
        raise AssertionError(f'node={node.name}, timed out, pulls={self.pulls}, logs={self.logs}')

    def enemy(self, agent: int, xy: tuple[float, float], model: int = 100) -> None:
        self.agents[agent] = {'xy': xy, 'model': model, 'enemy': True, 'hp': 1.0}


class GuardianMechanicsTests(unittest.TestCase):

    def setUp(self) -> None:
        self.sim = MissionSimulation()
        self.g = self.sim.g

    def test_gnw_gate_retries_failed_crossing(self) -> None:
        s = self.sim
        s.map_id = 28
        s.gate_failures = 1
        s.agents[9] = {'model': 2130, 'xy': (5008, -12094)}
        self.assertEqual(s.run(self.g.checked_gnw_interaction()), s.state.SUCCESS)
        self.assertEqual(s.talks, [9, 9], f'gate passage must be checked; talks={s.talks}')

    def test_calhaan_interaction_owns_approach_before_gate_walk(self) -> None:
        s = self.sim
        s.map_id = 28
        s.xy = (5265, -12140)
        s.agents[9] = {"model": 2130, "xy": (4986.84, -12152.93)}
        self.assertEqual(s.run(self.g.checked_gnw_interaction()), s.state.SUCCESS)
        self.assertEqual(s.talks, [9])
        self.assertEqual(s.talk_positions[0], (5265, -12140), "Send NPC interaction before any coordinate walk")
        self.assertEqual(s.target, 9)
        self.assertEqual(len(s.moves), 1, "Only the gate passage may issue a coordinate movement")
        self.assertEqual(s.moves[0][:2], (5688, -9558))
        self.assertGreaterEqual(s.move_times[0] - s.talk_times[0], 3)

    def test_settled_nearby_calhaan_does_not_trigger_coordinate_chasing(self) -> None:
        s = self.sim
        s.map_id = 28
        s.xy = (5265, -12140)
        s.native_npc_approach = False
        s.agents[9] = {"model": 2130, "xy": (4986.84, -12152.93)}
        self.assertEqual(s.run(self.g.checked_gnw_interaction()), s.state.SUCCESS)
        self.assertEqual(s.talks, [9])
        self.assertEqual(len(s.moves), 1)
        self.assertGreaterEqual(
            s.move_times[0] - s.talk_times[0], 6, "Allow the nearby interaction to settle, then wait before the gate"
        )

    def test_distant_unreached_calhaan_blocks_gate_walk(self) -> None:
        s = self.sim
        s.map_id = 28
        s.xy = (5600, -12140)
        s.native_npc_approach = False
        s.agents[9] = {"model": 2130, "xy": (4986.84, -12152.93)}
        self.assertEqual(s.run(self.g.checked_gnw_interaction()), s.state.FAILURE)
        self.assertEqual(len(s.talks), 4, "Retry NPC interaction rather than steering into his collision radius")
        self.assertEqual(s.moves, [], "A distant unresolved interaction must not start the gate walk")

    def test_gnw_bonus_requires_current_objective(self) -> None:
        s = self.sim
        s.map_id = 28
        s.agents[9] = {'model': 2505, 'xy': (-157, 14249)}
        self.assertEqual(s.run(self.g.gnw_bonus_step()), s.state.FAILURE)
        self.assertEqual(len(s.talks), 4, 'Missing bonus must exhaust exactly four local talks')

    def test_gnw_scouting_objective_survives_missed_cinematic(self) -> None:
        s = self.sim
        s.map_id = 28
        s.objectives[259] = 0
        self.assertEqual(s.run(self.g.gnw_trigger_step()), s.state.SUCCESS)
        self.assertTrue(self.g.gnw_scouted)
        self.assertEqual(s.moves[-1][:2], s.xy, 'Old movement order must be cancelled at the cinematic drop')

    def test_gnw_walkway_uses_plane_only_after_reversal(self) -> None:
        s = self.sim
        s.map_id = 28
        s.xy = (-14503, 12000)
        s.move_enabled = False
        points = json.loads((ROOT / 'json/modular/missions/prophecies/the_great_northern_wall.json').read_text())[
            'steps'
        ]
        node = self.g.gnw_bridge_step(next((x['points'] for x in points if x.get('name') == 'Return to Start')))
        self.assertEqual(node.tick(), s.state.RUNNING)
        self.assertEqual(s.moves[-1][2], 0)
        s.xy = (-14503, 12400)
        s.now += 1
        node.tick()
        self.assertEqual(s.moves[-1][2], 14, f'raised walkway fallback missing: {s.moves}')
        s.xy = (-14692, 9622)
        self.assertEqual(s.run(node), s.state.SUCCESS)

    def test_gnw_bridge_failure_is_bounded(self) -> None:
        s = self.sim
        s.map_id = 28
        s.move_enabled = False
        s.xy = (-14503, 12000)
        node = self.g.gnw_bridge_step([[-14497, 12717], [-14503, 12188]])
        self.assertEqual(node.tick(), s.state.RUNNING)
        s.now += 121
        self.assertEqual(s.run(node, seconds=2), s.state.FAILURE)

    def test_fort_protects_armin_and_rejects_his_death(self) -> None:
        s = self.sim
        s.agents[9] = {'model': 2156, 'xy': (2000, 2000)}
        s.enemy(10, (2100, 2000))
        node = self.g.fort_armin_guard()
        self.assertEqual(node.tick(), s.state.RUNNING)
        self.assertEqual(s.moves[-1][:2], (2000, 2000))
        s.agents[9]['dead'] = True
        node.tick()
        self.assertIn('Armin died', self.g.mission_error)

    def test_fort_stalled_distant_foes_do_not_pin_route(self) -> None:
        s = self.sim
        s.enemy(10, (900, 0))
        node = self.g.fort_fight_step(None, 1200)
        self.assertEqual(node.tick(), s.state.RUNNING)
        s.now += 31
        self.assertEqual(s.run(node, seconds=2), s.state.FAILURE)
        self.assertEqual(self.g.ignored_foes, {10})

    def test_first_trebuchet_requires_all_repairs(self) -> None:
        s = self.sim
        self.assertEqual(s.run(self.g.fort_trebuchet_step(1)), s.state.FAILURE)
        self.assertEqual(s.pulls, [])

    def test_first_trebuchet_retries_and_observes_shot(self) -> None:
        s = self.sim
        s.objectives = {265: 1, 267: 1, 266: 1}
        s.shot_after = 3
        for a in range(10, 19):
            s.enemy(a, (-1400, 16400))
        self.assertEqual(s.run(self.g.fort_trebuchet_step(1)), s.state.SUCCESS)
        self.assertEqual(len(s.pulls), 3, f'expected load, failed shot, retry: {s.pulls}')
        self.assertGreaterEqual(s.pulls[0][1], 108)
        self.assertGreaterEqual(s.pulls[1][1] - s.pulls[0][1], 14)

    def test_first_trebuchet_failure_is_bounded(self) -> None:
        s = self.sim
        s.objectives = {265: 1, 267: 1, 266: 1}
        s.enemy(10, (-1400, 16400))
        self.assertEqual(s.run(self.g.fort_trebuchet_step(1)), s.state.FAILURE)
        self.assertEqual(len(s.pulls), 4)

    def test_full_player_party_gets_no_lure_hero(self) -> None:
        s = self.sim
        self.g.hard_mode = True
        self.assertEqual(s.run(self.g.fort_trebuchet_step(2)), s.state.SUCCESS)
        self.assertEqual(s.flag_calls, [])
        self.assertEqual(len(s.pulls), 2)
        self.assertGreaterEqual(s.pulls[1][1] - s.pulls[0][1], 10)

    def test_flags_preserve_existing_owner(self) -> None:
        s = self.sim
        self.g.hard_mode = True
        s.heroes = {1: 101, 2: 102, 3: 103}
        s.flagged = {1}
        self.g.flag_available_heroes((-5400, 17500), last_only=True)
        self.assertEqual(s.flag_calls, [103])
        self.g.release_hero_flags()
        self.assertEqual(s.unflag_calls, [3])
        self.assertEqual(s.flagged, {1})

    def test_delivered_part_does_not_require_a_held_bundle(self) -> None:
        s = self.sim
        part = s.ns['FORT_PARTS'][0]
        s.objectives[part.objective_id] = 1
        self.assertEqual(s.run(self.g.fort_part_step(part)), s.state.SUCCESS)
        self.assertEqual(s.pulls, [])

    def test_pickup_disappearance_without_held_bundle_fails(self) -> None:
        s = self.sim
        s.pickup_holds = False
        self.assertEqual(s.run(self.g.fort_part_step(s.ns['FORT_PARTS'][0])), s.state.FAILURE)
        self.assertEqual(s.pickup_count, 3, 'False pickup success must trigger bounded retries')
        self.assertEqual(self.g.fort_carried_part, '')

    def test_pickup_confirms_and_remembers_held_named_bundle(self) -> None:
        s = self.sim
        self.assertEqual(s.run(self.g.fort_part_step(s.ns['FORT_PARTS'][0])), s.state.SUCCESS)
        self.assertEqual(self.g.fort_carried_part, 'Restraining Bolt')
        self.assertTrue(s.held)

    def test_salvaged_color_tagged_parts_are_accepted(self) -> None:
        for part in self.sim.ns["FORT_PARTS"]:
            with self.subTest(part=part.label):
                s = MissionSimulation()
                s.agents[40] = {
                    "xy": part.anchor,
                    "model": 999,
                    "name": f"<c=@ItemCommon>Salvaged {part.label}</c>",
                    "item": True,
                }
                self.assertEqual(s.run(s.g.fort_part_step(part)), s.state.SUCCESS)
                self.assertEqual(s.g.fort_carried_part, part.label)
                self.assertEqual(s.pulls, [], "An existing valid part should bypass the catapult")

    def test_foreign_salvaged_drop_is_still_rejected(self) -> None:
        s = self.sim
        part = s.ns["FORT_PARTS"][0]
        s.agents[40] = {
            "xy": part.anchor,
            "model": 999,
            "name": "<c=@ItemCommon>Salvaged Restraining Bolt</c>",
            "owner": 77,
            "item": True,
        }

        def preserve_foreign_drop(**_kwargs: Any) -> Any:
            return s.success()

        s.ns["BT"].Agents.MoveAndInteractWithGadget = preserve_foreign_drop
        node = s.g.fort_part_step(part)
        for _ in range(8):
            self.assertEqual(node.tick(), s.state.RUNNING)
            s.now += 0.5
        self.assertEqual(s.pickup_count, 0, "Allocation to another account must still block pickup")

    def test_real_planner_uses_wreckage_anchor_not_route_endpoint(self) -> None:
        recipe = json.loads((ROOT / "json/modular/missions/prophecies/the_great_northern_wall.json").read_text())
        routes = {step["name"]: step["points"] for step in recipe["steps"] if step.get("type") == "route"}
        for stop in self.sim.ns["GNW_ARMOR_STOPS"]:
            with self.subTest(piece=stop.label):
                s = MissionSimulation()
                s.map_id = 28
                s.xy = (
                    (-10656, 6119)
                    if stop.label == "Crest"
                    else (float(routes[stop.route][-1][0]), float(routes[stop.route][-1][1]))
                )
                s.armor_drop_model = stop.model_id
                s.agents[9] = {"xy": stop.anchor, "model": 0, "name": "Wreckage", "gadget": 1784}
                mission = s.ns["MISSIONS"][0]
                s.g.queue = [mission]
                s.g.index = 0
                s.g.build_attempt(mission)
                node = next(node for node in s.planned if node.name == f"Collect GNW {stop.label}")
                self.assertEqual(
                    s.run(node), s.state.SUCCESS, f"piece={stop.label}; player={s.xy}; wreckage={stop.anchor}"
                )
                self.assertEqual(s.opened_gadget_positions, [stop.anchor])
                self.assertEqual(s.inventory[stop.model_id], 1)
        self.assertGreater(
            self.g.distance(tuple(routes["West Patrol"][-1]), (-11343, 6726)),
            700,
            "Fixture must reproduce the route/search-anchor mismatch",
        )

    def test_gnw_existing_armor_drop_is_not_reopened(self) -> None:
        s = self.sim
        s.map_id = 28
        s.agents[40] = {"xy": (-11343, 6726), "model": 2115, "name": "Crest", "item": True}
        self.assertEqual(s.run(self.g.gnw_armor_step(s.ns["GNW_ARMOR_STOPS"][0], (-11343, 6726))), s.state.SUCCESS)
        self.assertEqual(s.inventory[2115], 1)
        self.assertEqual(s.pulls, [], "Existing matching armor drop must bypass the Wreckage")

    def test_boss_death_is_checked(self) -> None:
        s = self.sim
        s.enemy(50, (-5158, 20313), model=1625)
        node = self.g.fort_boss_step()
        self.assertEqual(node.tick(), s.state.RUNNING)
        s.agents[50]['dead'] = True
        self.assertEqual(s.run(node), s.state.SUCCESS)

    def test_missing_boss_has_bounded_wait(self) -> None:
        s = self.sim
        node = self.g.fort_boss_step()
        node.tick()
        s.now += 361
        self.assertEqual(s.run(node, seconds=2), s.state.FAILURE)

    def test_stop_releases_only_mission_owned_flags(self) -> None:
        s = self.sim
        self.g.hard_mode = True
        s.heroes = {1: 101, 2: 102}
        s.flagged = {1}
        self.g.flag_available_heroes((-13300, 3420))
        self.g.stop('Offline stop check')
        self.assertEqual(s.unflag_calls, [2])
        self.assertFalse(self.g.owned_hero_flags)

    def replay_preflight(self) -> list[int]:
        s = self.sim
        s.outpost = True
        s.map_id = 28
        self.g.queue = [s.ns["MISSIONS"][0]]
        self.g.index = 0
        built: list[int] = []

        def yes() -> bool:
            return True

        def unlocked(_map: int) -> bool:
            return True

        def zero() -> int:
            return 0

        def one() -> int:
            return 1

        def earned(_mission: Any) -> bool:
            return True

        def build(mission: Any) -> None:
            built.append(mission.outpost)

        s.ns["Party"].IsPartyLeader = yes
        s.ns["Party"].GetHenchmanCount = zero
        s.ns["Party"].GetPlayerCount = one
        s.ns["Map"].IsMapUnlocked = unlocked
        self.g.all_rewards = earned
        self.g.build_attempt = build
        return built

    def test_completed_missions_still_skip_by_default(self) -> None:
        built = self.replay_preflight()
        self.assertFalse(self.g.replay_completed)
        self.g.prepare()
        self.assertEqual(built, [])
        self.assertTrue(any("Skipped The Great Northern Wall" in line for line in self.sim.logs))

    def test_replay_completed_gnw_builds_a_fresh_attempt(self) -> None:
        built = self.replay_preflight()
        self.g.replay_completed = True
        self.g.prepare()
        self.assertEqual(built, [28], "Replay must reach mission construction despite historical reward bits")
        self.assertEqual(self.g.attempt, 1)
        self.assertTrue(self.g.replaying_completed)

    def test_replay_option_is_saved_through_settings_owner(self) -> None:
        saved: dict[tuple[str, str], object] = {}

        def save(section: str, key: str, value: object) -> None:
            saved[(section, key)] = value

        self.g.settings.set = save
        self.g.replay_completed = True
        self.g.save()
        self.assertIs(saved[("Run", "replay_completed")], True)

    def test_replay_result_does_not_claim_new_reward_credit(self) -> None:
        self.replay_preflight()
        s = self.sim
        self.g.replay_completed = True
        self.g.replaying_completed = True
        self.g.running = True
        self.g.phase = "attempt"
        self.g.outcome = "success"

        def stop() -> None:
            pass

        self.g.tree = types.SimpleNamespace(Stop=stop)
        self.g.update()
        self.assertTrue(any("Replay finished The Great Northern Wall" in line for line in s.logs), s.logs)
        self.assertTrue(any("rewards were already earned" in line for line in s.logs), s.logs)
        self.assertFalse(any(line.startswith("Completed The Great Northern Wall") for line in s.logs), s.logs)

    def test_surmia_recorded_route_does_not_require_autopath_after_combat(self) -> None:
        s = self.sim
        mission = s.ns['MISSIONS'][2]
        self.g.queue = [mission]
        self.g.index = 0
        self.g.build_attempt(mission)
        route = s.planned_node('Path 1')
        calls: list[dict[str, Any]] = []
        original = s.ns['BT'].Movement.Move

        def move(**kwargs: Any) -> Any:
            calls.append(kwargs)
            if kwargs.get('path_points_override') is None:
                return s.tree(s.tree.FailerNode(name='Reported empty autopath'))
            return original(**kwargs)

        # Movement nodes were built above. Rebuild through the actual planner
        # with a boundary that fails whenever a route asks for autopath.
        s.ns['BT'].Movement.Move = move
        self.g.build_attempt(mission)
        route = s.planned_node('Path 1')
        s.xy = (-2378, -1064)
        self.assertEqual(s.run(route), s.state.SUCCESS)
        recipe = s.ns['load_recipe'](mission.recipe)
        points = recipe['steps'][3]['points']
        self.assertEqual(
            len(calls),
            2
            * sum(
                len(step.get('points', [step['point']] if 'point' in step else []))
                for step in recipe['steps']
                if step.get('mode') == 'kill'
            ),
        )
        for call in calls:
            self.assertEqual(call['path_points_override'], [(float(call['x']), float(call['y']))])
            self.assertEqual(call['timeout_ms'], 60000)
            self.assertTrue(call['pause_on_combat'])
        self.assertEqual(s.moves[: len(points) * 2], [(float(x), float(y), 0) for x, y in points for _ in range(2)])
        self.assertIn((-3241.0, -1427.0, 0), s.moves, 'Reported failed waypoint must remain in the route')

    def test_surmia_destination_interrupts_active_last_route_and_skips_final_map_step(self) -> None:
        s = self.sim
        mission = s.ns['MISSIONS'][2]
        self.g.queue = [mission]
        s.map_id = 30
        moves: list[tuple[float, float]] = []

        def blocked_move(**kwargs: Any) -> Any:
            def tick() -> Any:
                moves.append((kwargs['x'], kwargs['y']))
                return s.state.RUNNING

            return s.tree(s.tree.ActionNode(action_fn=tick))

        s.ns['BT'].Movement.Move = blocked_move
        self.g.build_attempt(mission)
        route = s.planned_node('Surmia mission ended or execute Path 8')
        for _ in range(4):
            self.assertEqual(route.tick(), s.state.RUNNING)
        self.assertTrue(moves, 'Path 8 must have been active before the transition')
        s.map_id = mission.destination
        s.outpost = True
        before = len(moves)
        self.assertEqual(route.tick(), s.state.SUCCESS)
        self.assertEqual(len(moves), before, 'No movement after the destination loads')
        self.assertFalse(any('DONE step 26/' in line for line in s.logs), s.logs)
        final_map_step = s.planned_node('Surmia mission ended or execute map: wait_for_map_load')
        self.assertEqual(s.run(final_map_step), s.state.SUCCESS)
        self.assertFalse(any('START step 27/' in line for line in s.logs), s.logs)

    def test_surmia_completion_keeps_reward_verification_and_rejects_wrong_map(self) -> None:
        s = self.sim
        mission = s.ns['MISSIONS'][2]
        self.g.queue = [mission]
        self.g.build_attempt(mission)
        guard = s.planned_node('Surmia mission ended or execute Path 8')
        s.map_id = mission.destination
        s.outpost = False
        self.assertEqual(guard.tick(), s.state.RUNNING, 'Map ID without outpost state cannot end the route')
        s.outpost = True
        s.map_id = mission.outpost
        self.assertEqual(guard.tick(), s.state.RUNNING, 'Return to the mission outpost cannot claim success')
        s.map_id = mission.destination
        self.assertEqual(guard.tick(), s.state.SUCCESS)
        rewards = False

        def all_rewards(_mission: Any) -> bool:
            return rewards

        self.g.all_rewards = all_rewards
        verify = s.planned_node('VerifyMissionAndBonus')
        self.assertEqual(verify.tick(), s.state.RUNNING, 'Destination alone does not prove bonus credit')
        rewards = True
        self.assertEqual(s.run(verify), s.state.SUCCESS)

    def test_surmia_cinematic_pauses_route_and_excludes_playback_from_attempt_budget(self) -> None:
        s = self.sim
        self.g.queue = [s.ns['MISSIONS'][2]]
        self.g.running = True
        self.g.phase = 'attempt'
        self.g.attempt_started = s.now
        ticking: list[float] = []
        cinematic = True

        def in_cinematic() -> bool:
            return cinematic

        def alive() -> bool:
            return False

        def tick() -> None:
            ticking.append(s.now)

        s.ns['Map'].IsInCinematic = in_cinematic
        s.ns['Party'].IsPartyDefeated = alive
        self.g.tree = types.SimpleNamespace(tick=tick)
        self.g.update()
        s.now += 20
        self.g.update()
        self.assertEqual(ticking, [], 'No remaining route actions during the ending cinematic')
        cinematic = False
        self.g.update()
        self.assertEqual(ticking, [s.now])
        self.assertEqual(self.g.cinematic_elapsed, 20)
        self.assertEqual(self.g.attempt_started, s.now)
        self.assertEqual(s.moves, [], 'Surmia must not inherit GNW retreat movement')

    def test_surmia_starting_at_destination_does_not_skip_party_and_mission_entry(self) -> None:
        s = self.sim
        self.g.build_attempt(s.ns['MISSIONS'][2])
        names = [node.name for node in s.planned]
        self.assertIn('WaitForMissionInstance', names)
        self.assertIn('MissionInstanceReady', names)
        self.assertLess(names.index('MissionInstanceReady'), names.index('Surmia mission ended or execute Path 1'))

    def test_both_recipes_build_through_real_guardian(self) -> None:
        s = self.sim
        for mission in s.ns['MISSIONS'][:2]:
            self.g.queue = [mission]
            self.g.index = 0
            self.g.build_attempt(mission)
            self.assertGreater(len(s.planned), 20, f'mission={mission.title}, planner must contain mission checks')


class NolaniMechanicsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sim = MissionSimulation()
        self.g = self.sim.g
        s = self.sim
        self.g.queue = [s.ns['MISSIONS'][3]]
        s.map_id = 32
        self.bonus = False
        self.credit_on_talk = True
        s.agents[2] = {'name': 'Watchman Pramas', 'model': 900, 'xy': (10591, 1549)}
        s.agents[3] = {'name': 'Tome Pedestal', 'model': 901, 'xy': (-13485, -6067), 'gadget': 700}

        def enc_name(_agent: int) -> list[int]:
            return []

        def rewards(_mission: Any, _hard: bool) -> tuple[bool, bool]:
            return False, self.bonus

        def interact(agent: int, **_kwargs: Any) -> Any:
            def tick() -> Any:
                s.talk_action(agent)
                if agent == 2:
                    s.objectives[999] = 0
                    s.agents[40] = {
                        'name': '<c=@ItemCommon>Tome of the Fallen</c>',
                        'model': 777,
                        'xy': (10591, 1549),
                        'item': True,
                    }
                elif agent == 3:
                    s.held = False
                    s.agents[4] = {'name': 'Old Ascalon Spirit', 'model': 902, 'xy': (-13485, -6067)}
                elif agent == 4 and self.credit_on_talk:
                    s.objectives[999] = 1
                    self.bonus = True
                return s.state.SUCCESS

            return s.tree(s.tree.ActionNode(action_fn=tick))

        s.ns['Agent'].GetEncNameByID = enc_name
        s.ns['_local_rewards'] = rewards
        s.ns['BT'].Player.InteractAgent = interact

    def accept_and_pick_up(self) -> None:
        s = self.sim
        self.assertEqual(
            s.run(
                self.g.nolani_talk_step(
                    'Watchman Pramas', (10591, 1549), verified=lambda: self.g.nolani_tome_model() > 0
                )
            ),
            s.state.SUCCESS,
        )
        self.assertEqual(s.run(self.g.nolani_pickup_step()), s.state.SUCCESS)

    def test_exact_pramas_selection_native_approach_and_identified_tome(self) -> None:
        s = self.sim
        s.agents[9] = {'name': 'Ascalon Watchman', 'model': 903, 'xy': (10747, 1753)}
        s.xy = (10747, 1753)
        self.accept_and_pick_up()
        self.assertEqual(s.talks, [2])
        self.assertTrue(self.g.nolani_tome_verified)
        self.assertTrue(s.held)
        self.assertEqual(s.moves, [], 'Native NPC interaction owns approach; do not orbit its coordinates')

    def test_tome_scan_rejects_foreign_and_unrelated_drops(self) -> None:
        s = self.sim
        s.agents[40] = {'name': 'Tome of the Fallen', 'model': 777, 'xy': (10591, 1549), 'item': True, 'owner': 99}
        s.agents[41] = {'name': 'Water Wand', 'model': 778, 'xy': (10591, 1549), 'item': True}
        self.assertEqual(self.g.nolani_tome_model(), 0)
        s.agents[40]['owner'] = 0
        self.assertEqual(self.g.nolani_tome_model(), 777)
        s.held = True
        self.assertEqual(
            s.run(self.g.nolani_pickup_step()), s.state.FAILURE, 'Unidentified held bundle cannot count as the Tome'
        )

    def test_tome_disappearance_without_held_bundle_does_not_count(self) -> None:
        s = self.sim
        s.agents[40] = {'name': 'Tome of the Fallen', 'model': 777, 'xy': (10591, 1549), 'item': True}
        s.pickup_holds = False
        self.assertEqual(s.run(self.g.nolani_pickup_step()), s.state.FAILURE)
        self.assertFalse(self.g.nolani_tome_verified)

    def test_delivery_waits_for_spirit_and_fresh_current_run_bonus(self) -> None:
        s = self.sim
        self.accept_and_pick_up()
        self.assertEqual(s.run(self.g.nolani_pedestal_step()), s.state.SUCCESS)
        self.assertFalse(s.held)
        self.assertEqual(
            s.run(
                self.g.nolani_talk_step('Old Ascalon Spirit', (-13485, -6067), verified=self.g.nolani_bonus_complete)
            ),
            s.state.SUCCESS,
        )
        self.assertEqual(s.talks, [2, 3, 4])
        self.assertTrue(self.g.nolani_bonus_verified)
        self.assertEqual(s.moves, [], 'Stay at the spirit until its current-run completion is verified')

    def test_historical_bonus_credit_cannot_satisfy_replay(self) -> None:
        s = self.sim
        self.bonus = True
        self.credit_on_talk = False
        self.accept_and_pick_up()
        self.assertEqual(s.run(self.g.nolani_pedestal_step()), s.state.SUCCESS)
        self.assertEqual(
            s.run(
                self.g.nolani_talk_step('Old Ascalon Spirit', (-13485, -6067), verified=self.g.nolani_bonus_complete)
            ),
            s.state.FAILURE,
        )
        self.assertFalse(self.g.nolani_bonus_verified)
        self.assertEqual(s.talks.count(4), 3, 'Spirit dialogue retries must be bounded')

    def test_replay_can_verify_fresh_objective_despite_historical_bonus(self) -> None:
        s = self.sim
        self.bonus = True
        self.accept_and_pick_up()
        self.assertEqual(s.run(self.g.nolani_pedestal_step()), s.state.SUCCESS)
        self.assertEqual(
            s.run(
                self.g.nolani_talk_step('Old Ascalon Spirit', (-13485, -6067), verified=self.g.nolani_bonus_complete)
            ),
            s.state.SUCCESS,
        )
        self.assertTrue(self.g.nolani_bonus_verified)

    def test_known_encoded_pedestal_name_is_reused(self) -> None:
        s = self.sim
        definition = s.ns['get_named_agent_target']('gadget', 'Tome Pedestal')
        s.agents[3]['name'] = 'Localized pedestal name'

        def encoded(agent: int) -> list[int]:
            return list(definition.encoded_names[0]) if agent == 3 else []

        s.ns['Agent'].GetEncNameByID = encoded
        self.assertEqual(self.g.nolani_find_agent('Tome Pedestal', (-13485, -6067), gadget=True), 3)

    def test_tome_loot_suspension_restores_exact_prior_setting_on_stop(self) -> None:
        for initial in (False, True):
            s = MissionSimulation()
            changes: list[bool] = []

            def current(initial: bool = initial) -> bool:
                return initial

            def set_loot(value: bool, changes: list[bool] = changes) -> None:
                changes.append(value)

            def stop() -> None:
                pass

            s.g.tree = types.SimpleNamespace(IsLootingEnabled=current, SetLootingEnabled=set_loot, Stop=stop)
            s.g.begin_nolani_bundle()
            s.g.stop_tree()
            self.assertEqual(changes, [False, initial])
            self.assertIsNone(s.g.nolani_looting_before)

    def test_rurik_guard_defends_nearby_enemies_before_resuming_route(self) -> None:
        s = self.sim
        s.agents[5] = {'name': 'Prince Rurik', 'model': 904, 'xy': s.xy}
        s.enemy(6, (100, 0))
        clears: list[float] = []

        def clear(**kwargs: Any) -> Any:
            def tick() -> Any:
                clears.append(kwargs['radius'])
                s.agents[6]['dead'] = True
                return s.state.SUCCESS

            return s.tree(s.tree.ActionNode(action_fn=tick))

        s.ns['BT'].Agents.ClearEnemiesInArea = clear
        guard = self.g.nolani_rurik_guard()
        for _ in range(10):
            guard.tick()
            s.now += 0.5
        self.assertEqual(clears, [1000])
        self.assertEqual(s.run(guard), s.state.FAILURE, 'Guard yields to the route when Rurik is safe')

    def test_named_target_not_loaded_gets_bounded_polling(self) -> None:
        s = self.sim
        del s.agents[2]
        start = s.now
        self.assertEqual(s.run(self.g.nolani_talk_step('Watchman Pramas', (10591, 1549))), s.state.FAILURE)
        self.assertEqual(s.talks, [])
        self.assertLess(s.now - start, 100)

    def test_rurik_wait_and_death_abort_are_bounded(self) -> None:
        s = self.sim
        s.agents[5] = {'name': 'Prince Rurik', 'model': 904, 'xy': (2500, 0)}
        guard = self.g.nolani_rurik_guard()
        for _ in range(100):
            guard.tick()
            s.now += 0.5
        self.assertIn('catch up', self.g.mission_error)
        self.g.mission_error = ''
        s.agents[5]['xy'] = s.xy
        s.agents[5]['dead'] = True
        guard = self.g.nolani_rurik_guard()
        guard.tick()
        self.assertIn('dead', self.g.mission_error)

    def test_missing_rurik_cannot_silently_advance(self) -> None:
        s = self.sim
        guard = self.g.nolani_rurik_guard()
        for _ in range(100):
            self.assertEqual(guard.tick(), s.state.RUNNING)
            s.now += 0.5
        self.assertIn('could not be identified', self.g.mission_error)

    def test_cinematic_interrupts_path3_and_destination_skips_remaining_routes(self) -> None:
        s = self.sim
        self.g.build_attempt(s.ns['MISSIONS'][3])
        handoff = s.planned_node('Rurik rendezvous cinematic or follow Path 3')
        self.g.running = True
        self.g.step = 'Path 3'

        def cinematic() -> bool:
            return True

        s.ns['Map'].IsInCinematic = cinematic
        self.g.update()
        self.assertTrue(self.g.nolani_rendezvous, 'Actual cinematic update must record the phase handoff')
        self.assertEqual(s.run(handoff), s.state.SUCCESS)
        self.assertEqual(s.moves, [])
        self.assertEqual(s.run(s.planned_node('Verify Rurik rendezvous')), s.state.SUCCESS)
        s.outpost = True
        s.map_id = 134
        for name in ('Path 4', 'Path 5', 'map: wait_for_map_load'):
            self.assertEqual(s.run(s.planned_node(f'Nolani mission ended or execute {name}')), s.state.SUCCESS)
        self.assertEqual(s.moves, [])
        self.assertFalse(any('START step 14/' in line for line in s.logs))

    def test_missing_rendezvous_never_passes_same_map_id_check(self) -> None:
        s = self.sim
        self.g.build_attempt(s.ns['MISSIONS'][3])
        self.assertEqual(s.run(s.planned_node('Verify Rurik rendezvous')), s.state.FAILURE)
        self.assertFalse(self.g.nolani_rendezvous)

    def test_nolani_planner_has_named_mechanics_and_retains_route_points(self) -> None:
        s = self.sim
        calls: list[dict[str, Any]] = []
        original = s.ns['BT'].Movement.Move

        def move(**kwargs: Any) -> Any:
            calls.append(kwargs)
            return original(**kwargs)

        s.ns['BT'].Movement.Move = move
        self.g.build_attempt(s.ns['MISSIONS'][3])
        for name in (
            'Retry Watchman Pramas interaction',
            'Collect identified Tome of the Fallen',
            'Deliver verified Tome',
            'Retry Old Ascalon Spirit interaction',
            'Protect Prince Rurik and wait for escort',
        ):
            self.assertIsNotNone(s.planned_node(name))
        for call in calls:
            self.assertEqual(call['path_points_override'], [(float(call['x']), float(call['y']))])
            self.assertEqual(call['timeout_ms'], 60000)
        self.assertEqual(self.g.steps_total, 17)


class GuardianSettingsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sim = MissionSimulation()
        self.g = self.sim.g
        s = self.sim
        self.used: list[int] = []
        self.effects: set[int] = set()
        # Keep actual item IDs, conset specs and UseConsumable logic. Only the
        # injected inventory/effect/map bindings below are simulated.
        model_ast = ast.parse((ROOT / 'Py4GWCoreLib/enums_src/Model_enums.py').read_text())
        model_class = next(n for n in model_ast.body if isinstance(n, ast.ClassDef) and n.name == 'ModelID')
        for node in model_class.body:
            if (
                isinstance(node, ast.Assign)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, int)
            ):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        setattr(s.ns['ModelID'], target.id, types.SimpleNamespace(value=node.value.value))
        spec_ast = ast.parse((ROOT / 'Py4GWCoreLib/routines_src/behaviourtrees_src/botting_consumables.py').read_text())
        specs = next(n for n in spec_ast.body if isinstance(n, ast.FunctionDef) and n.name == 'consumable_specs')
        specs.body = [n for n in specs.body if not isinstance(n, ast.ImportFrom)]
        exec(compile(ast.Module(body=[specs], type_ignores=[]), 'consumable_specs', 'exec'), s.ns)
        self.specs: list[tuple[int, str]] = s.ns['consumable_specs']('conset')
        effect_ids = {name: i + 100 for i, (_model, name) in enumerate(self.specs)}
        model_effect = {model: effect_ids[name] for model, name in self.specs}

        def item(model: int) -> int:
            return model if s.inventory.get(model, 0) else 0

        def use(model: int) -> None:
            self.used.append(model)
            if model not in (38615, 38616):
                s.inventory[model] -= 1
            if model in model_effect:
                self.effects.add(model_effect[model])

        def get_effect(name: str) -> int:
            return effect_ids[name]

        def has_effect(_agent: int, effect: int) -> bool:
            return effect in self.effects

        def map_valid() -> bool:
            return bool(s.ns['_ready']())

        s.ns['GLOBAL_CACHE'].Inventory = types.SimpleNamespace(GetFirstModelID=item, UseItem=use)
        s.ns['GLOBAL_CACHE'].Skill = types.SimpleNamespace(GetID=get_effect)
        s.ns['GLOBAL_CACHE'].Effects = types.SimpleNamespace(HasEffect=has_effect)
        s.ns['Checks'] = types.SimpleNamespace(Map=types.SimpleNamespace(MapValid=map_valid))
        s.ns['CONSUMABLE_MODELID_TO_EFFECT_NAME'] = {}
        item_ast = ast.parse((ROOT / 'Py4GWCoreLib/routines_src/behaviourtrees_src/items.py').read_text())
        item_class = next(n for n in item_ast.body if isinstance(n, ast.ClassDef) and n.name == 'BTItems')
        item_class.body = [
            n
            for n in item_class.body
            if isinstance(n, ast.FunctionDef) and n.name in ('UseConsumable', '_resolve_model_id_value')
        ]

        class BindingImports(ast.NodeTransformer):
            def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
                return None

        BindingImports().visit(item_class)
        exec(compile(ast.Module(body=[item_class], type_ignores=[]), 'BTItems.UseConsumable', 'exec'), s.ns)
        s.ns['BT'].Items.UseConsumable = s.ns['BTItems'].UseConsumable

    def test_consumables_default_off_and_settings_preserve_core_keys(self) -> None:
        self.assertFalse(any((self.g.use_consets, self.g.use_compass, self.g.use_rations, self.g.allow_single_use)))
        saved: dict[tuple[str, str], object] = {}

        def save(section: str, key: str, value: object) -> None:
            saved[(section, key)] = value

        self.g.settings.set = save
        self.g.use_compass = True
        self.g.save()
        self.assertTrue(saved[('Cons', 'use_compass')])
        self.assertIn(('Run', 'replay_completed'), saved)
        self.assertIn(('Run', 'hard_mode'), saved)

    def test_infinite_items_preferred_and_finite_items_not_spent(self) -> None:
        s = self.sim
        s.inventory = {38613: 3, 38614: 3, 38615: 1, 38616: 1}
        self.g.use_compass = self.g.use_rations = self.g.allow_single_use = True
        self.assertEqual(s.run(self.g.consumables_step(exploration=True)), s.state.SUCCESS)
        self.assertEqual(self.used, [38616, 38615])
        self.assertEqual(s.inventory[38613], 3)
        self.assertEqual(s.inventory[38614], 3)

    def test_finite_items_require_opt_in_and_use_once_per_entry(self) -> None:
        s = self.sim
        s.inventory = {38613: 3, 38614: 3}
        self.g.use_compass = self.g.use_rations = True
        s.run(self.g.consumables_step(exploration=True))
        self.assertEqual(self.used, [])
        self.g.allow_single_use = True
        entry = self.g.consumables_step(exploration=True)
        s.run(entry)
        for _ in range(100):
            entry.tick()
        self.assertEqual(self.used, [38614, 38613])
        # Actual attempt construction resets entry-scoped consumption state.
        self.g.build_attempt(s.ns['MISSIONS'][0])
        s.run(self.g.consumables_step(exploration=True))
        self.assertEqual(self.used, [38614, 38613, 38614, 38613])

    def test_no_consumption_in_outpost_dead_cinematic_or_holding_bundle(self) -> None:
        s = self.sim
        self.g.use_consets = self.g.use_compass = True
        for scenario in ('outpost', 'dead', 'cinematic', 'held'):
            with self.subTest(scenario=scenario):
                s.inventory = {38616: 1, **{model: 2 for model, _ in self.specs}}
                s.outpost = scenario == 'outpost'
                s.held = scenario == 'held'
                s.agents[1] = {'dead': scenario == 'dead'}

                def cinematic(scenario: str = scenario) -> bool:
                    return scenario == 'cinematic'

                s.ns['Map'].IsInCinematic = cinematic
                s.run(self.g.consumables_step(exploration=True))
                self.assertEqual(self.used, [])

    def test_conset_upkeep_checks_effects_and_never_reuses_exploration_items(self) -> None:
        s = self.sim
        self.g.use_consets = self.g.use_compass = self.g.use_rations = True
        s.inventory = {38615: 1, 38616: 1, **{model: 5 for model, _ in self.specs}}
        s.run(self.g.consumables_step(exploration=True))
        self.assertEqual(len(self.used), 5)
        service = self.g.conset_service()
        self.g.consets_allowed = True
        for _ in range(80):
            service.tick()
            s.now += 0.5
        self.assertEqual(len(self.used), 5, 'Active consets and exploration items must not be spent again')
        self.effects.clear()
        self.g.consets_allowed = False
        for _ in range(40):
            service.tick()
            s.now += 0.5
        self.assertEqual(len(self.used), 5, 'Interaction/retreat steps suspend upkeep')
        self.g.consets_allowed = True
        for _ in range(50):
            service.tick()
            s.now += 0.5
        self.assertEqual(len(self.used), 8)
        self.assertEqual(self.used.count(38616), 1)
        self.assertEqual(self.used.count(38615), 1)

    def test_planner_adds_exactly_one_entry_pass_and_disables_upkeep_for_interactions(self) -> None:
        s = self.sim
        for mission in s.ns['MISSIONS'][:2]:
            self.g.build_attempt(mission)
            passes = [n for n in s.planned if n.name == 'Leader inventory consumables']
            self.assertEqual(len(passes), 1, mission.title)
            for node in s.planned:
                if node.name.startswith('Progress'):
                    s.run(node)
                    if self.g.step.startswith(('Interact', 'Collect', 'Speak', 'Load')) or self.g.step in (
                        'Defend the Wall',
                        'Return to Start',
                    ):
                        self.assertFalse(self.g.consets_allowed, self.g.step)

    def test_service_is_registered_only_for_enabled_mission_attempts(self) -> None:
        s = self.sim
        registrations: list[str] = []

        class Runtime:
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                pass

            def SetPlannerTree(self, tree: Any) -> None:
                pass

            def AddServiceTree(self, name: str, tree: Any) -> None:
                registrations.append(name)

            def Start(self) -> None:
                pass

            @staticmethod
            def DisableHeroAITree() -> Any:
                return s.success()

        s.ns['BottingTree'] = Runtime
        install: Any = s.ns['Guardian'].install_tree
        install(self.g, [])
        self.assertEqual(registrations, [])
        self.g.use_consets = True
        install(self.g, [], recovery=True)
        self.assertEqual(registrations, [])
        install(self.g, [])
        self.assertEqual(registrations, ['Guardian local consets'])

    def test_settings_window_draws_with_collapsed_main_and_balanced_scopes(self) -> None:
        s = self.sim
        calls: list[str] = []

        class UI:
            def __getattr__(self, name: str) -> Any:
                def call(*args: Any, **kwargs: Any) -> Any:
                    calls.append(name)
                    if name == 'begin':
                        return str(args[0]).startswith('Guardian Settings')
                    if name in ('begin_tab_bar', 'begin_tab_item'):
                        return True
                    if name in ('checkbox', 'input_int'):
                        return args[1]
                    return False

                return call

        def team(*args: Any, **kwargs: Any) -> None:
            calls.append('hero_team')

        ui_ast = ast.parse((ROOT / 'Py4GWCoreLib/modular/ui_scope.py').read_text())
        ui_ast.body = [
            n for n in ui_ast.body if not isinstance(n, ast.Import) or not any(a.name == 'PyImGui' for a in n.names)
        ]
        exec(compile(ui_ast, 'ui_scope', 'exec'), s.ns)
        s.ns['PyImGui'] = UI()
        s.ns['draw_team_configuration_window'] = team
        self.g.settings_open = True
        self.g.draw()
        self.assertEqual(calls.count('begin'), 2)
        self.assertEqual(calls.count('end'), 2)
        self.assertEqual(calls.count('begin_tab_item'), 2)
        self.assertEqual(calls.count('end_tab_item'), 2)
        self.assertEqual(calls.count('begin_tab_bar'), calls.count('end_tab_bar'))
        self.assertEqual(calls.count('begin_disabled'), calls.count('end_disabled'))
        self.assertIn('hero_team', calls)
        self.assertEqual(self.used, [], 'Drawing settings must not issue inventory actions')


if __name__ == '__main__':
    unittest.main(verbosity=2)

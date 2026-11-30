# BottingTree And BT Routines Guide

This document explains the current botting wrapper stack built around:

- `Py4GWCoreLib/BottingTree.py`
- `Py4GWCoreLib/routines_src/BehaviourTrees.py`
- `Py4GWCoreLib/py4gwcorelib_src/BehaviorTree.py`

It covers:

- what `BottingTree` owns
- how planner sequences are injected and restarted
- how upkeep/service trees work
- what `RoutinesBT` provides
- how a script should integrate with the system
- important execution details that affect behavior

## Overview

The runtime is split into three layers:

1. `BehaviorTree`
   - The generic BT framework: nodes, sequences, selectors, parallel nodes, subtree nodes, waits, action nodes, blackboard propagation, and state normalization.

2. `RoutinesBT` (`BehaviourTrees.py`)
   - A library of reusable behavior-tree helpers.
   - These helpers return ready-to-run `BehaviorTree` instances for common game actions such as movement, targeting, dialog, map travel, and imp handling.
   - Discovery for the upcoming configurator is now expected to be metadata-driven from this layer.

3. `BottingTree`
   - A wrapper/controller that runs:
      - headless HeroAI
      - the user planner tree
      - optional upkeep/service trees
   - It exposes a script-friendly API for start/stop/pause, planner sequencing, restart-from-step, and movement overlay drawing.

There is also a common project-local authoring facade above that runtime in some scripts:

4. `ApoSource` BT wrappers
   - Example: `Sources/ApoSource/ApoBottingLib/wrappers.py`
   - This is not a new execution engine and not a replacement for `RoutinesBT`.
   - It is a script-facing convenience facade that:
     - re-exports a curated subset of `RoutinesBT`
     - renames helpers into a smaller script DSL
     - adapts script-local argument shapes such as `Vec2f`
     - keeps authored sequence files shorter and more readable

So the full authoring path in those scripts is usually:

- `BehaviorTree` supplies node semantics and execution rules
- `RoutinesBT` builds reusable domain subtrees
- `ApoSource` wrappers provide a local ergonomic facade over those subtree builders
- `BottingTree` owns planner/service orchestration and runtime control

## The Actual BehaviorTree Layer

`BottingTree` and `RoutinesBT` are both built on top of the core `BehaviorTree` framework in [BehaviorTree.py](../../../Py4GWCoreLib/py4gwcorelib_src/BehaviorTree.py).

That framework provides:

- the canonical `NodeState`
- node lifecycle and `tick()`
- composite nodes such as sequence/selector/parallel
- decorator and utility nodes
- `SubtreeNode` for runtime-built subtrees
- blackboard propagation
- timing and tracing support

In practice:

- `RoutinesBT` is a library of prebuilt `BehaviorTree` subtrees
- `BottingTree` is a higher-level orchestration wrapper that assembles multiple trees into one root parallel execution model

So the relationship is:

- `BehaviorTree` defines how trees run
- `RoutinesBT` defines reusable trees
- `ApoSource` wrappers optionally rename/adapt those reusable trees for one script family
- `BottingTree` decides which trees run together, when they start, and how scripts interact with them

This matters because `ApoSource` wrappers and `BottingTree` solve different problems:

- wrappers make authored planner code cleaner
- `BottingTree` controls runtime ownership, lifecycle, and parallel execution
- `RoutinesBT` remains the reusable behavior catalog underneath both

## Discovery Contract

The BT helper layer is now expected to participate in configurator discovery through a shared docstring contract.

The important rule is:

- metadata is mandatory for discovery
- no metadata means ignore

This means the parser should not attempt to infer user-facing meaning from:

- helper-only support code
- low-level implementation details
- nested local routines that did not opt in through metadata

### Contract Shape

Discoverable surfaces use:

1. a human-readable description
2. a structured `Meta:` block

Current `Meta:` keys used in the BT helper preparation work:

- `Expose`
- `Audience`
- `Display`
- `Purpose`
- `UserDescription`
- `Notes`

This applies to:

- the BT root catalog surface in `BehaviourTrees.py`
- grouped BT helper classes
- BT helper routines that are intended to be visible to the upcoming configurator

Support/helper code can still carry metadata too, typically with `Expose: false`, so discovery does not have to guess intent.

## BehaviorTree Concepts That Matter

### NodeState

The only valid runtime state is `BehaviorTree.NodeState`.

The framework normalizes node return values to that canonical enum. This is important because planner logic, wrapper logic, and helper logic all depend on terminal state propagation being consistent.

Valid states are:

- `RUNNING`
- `SUCCESS`
- `FAILURE`

### Nodes And Trees

A `BehaviorTree` instance wraps a root node.

That means there are two related but different concepts:

- `BehaviorTree.Node`
- `BehaviorTree`

Most user-facing helper APIs return a full `BehaviorTree`, because that is easier to compose safely in scripts.

Internally, the framework can often coerce between the two:

- if a full `BehaviorTree` is passed where a node is expected, the framework can use `.root`
- if a node is passed where a tree is needed, it can be wrapped as `BehaviorTree(node)`

This compatibility matters because planners, composites, and subtree factories often mix both forms.

### Blackboard

Every node can access a shared `blackboard` dictionary.

This is the main data-sharing mechanism between:

- HeroAI service logic
- planner logic
- movement runtime state
- service/upkeep trees

`BottingTree.blackboard` is effectively the root shared state for the wrapper.

### Composite Nodes

The framework provides standard control-flow nodes such as:

- `SequenceNode`
- `SelectorNode`
- `ChoiceNode`
- `ParallelNode`

These are the building blocks behind most `RoutinesBT` helpers.

Typical use:

- `SequenceNode`: run steps in order
- `ParallelNode`: run watchers/services beside a main task
- `SubtreeNode`: build a child tree at runtime
- `SwitchNode`: select one subtree from a runtime value such as profession, mode, or route variant

## Current Preparation Status

For the current session state:

- `BehaviourTrees.py` is the intended BT helper catalog root
- extracted BT helper group files now follow the shared contract guidance
- BT helper discovery should be treated as metadata-gated rather than inference-driven
- `Composite` is support/helper code, not a primary discovery target
- `BottingTree` remains runtime/orchestration infrastructure, not a helper catalog source

For the project status beyond metadata preparation:

- BT discovery is already loading metadata successfully
- parsed signatures are already available on the discoverable helper surface
- stable call references are already available for generated code targets such as `RoutinesBT.Map.TravelToOutpost`
- the remaining work is primarily taking discovered signatures, filling them with chosen values, and rendering valid Python calls

This is why the current state is closer to generation than it may initially appear:

- discovery is no longer the main blocker
- helper identity is no longer the main blocker
- the next bridge is parameter-value modeling and final code emission

### ActionNode

`ActionNode` has an important behavior that affects helper design.

It does not immediately emit terminal state after the action function returns `SUCCESS` or `FAILURE`.

Instead:

1. the action function returns a terminal state
2. `ActionNode` stores that result
3. it returns `RUNNING` during its `aftercast_ms`
4. once aftercast finishes, it emits the final state

This makes `ActionNode` good for:

- actions with a built-in wait
- commands that need settle time

But it also means it is not ideal for every watcher/helper. Some helpers need immediate terminal propagation instead of the extra delayed tick shape.

### SubtreeNode

`SubtreeNode` is one of the most important pieces for this wrapper stack.

It allows a node to build a full subtree dynamically from a factory.

That is what makes helpers like runtime movement and named planner steps practical:

- the subtree can be built when it is first ticked
- it can read live context
- it can be reset and rebuilt cleanly later

Current framework behavior:

- subtree is created lazily
- the parent blackboard is propagated
- on reset, the subtree is reset and discarded
- next execution gets a fresh subtree instance

This is critical for avoiding stale state across repeated planner executions.

### SwitchNode

`BehaviorTree.SwitchNode` is the generic value-based branch selector.

Use it when:

- a planner step depends on a runtime value already stored on the blackboard
- the branch is not naturally modeled as selector success/failure
- you want a single generic routing node instead of profession-specific or quest-specific wrappers

Example:

```python
BehaviorTree.SwitchNode(
    selector_fn=lambda node: node.blackboard.get("player_primary_profession_name", ""),
    cases=[
        ("Warrior", Warrior_001_Sequence),
        ("Ranger", Ranger_001_Sequence),
        ("Monk", Monk_001_Sequence),
    ],
    name="RunProfessionSequence",
)
```

This is the preferred pattern for route/profession switching in scripts.

## Core Composition

`BottingTree` builds one root parallel tree.

That root contains:

- a HeroAI service branch
- a planner service branch
- zero or more service/upkeep branches

Conceptually:

```text
Root Parallel
|- HeroAIService
|- PlannerService
|- ServiceTree: OutpostImpService
|- ServiceTree: ExplorableImpService
|- ...
```

This means:

- HeroAI is always ticked as a service
- the planner is the main user script flow
- upkeepers run independently beside the planner

## How BottingTree Uses BehaviorTree

`BottingTree` is itself not a replacement for `BehaviorTree`. It is a wrapper that builds and owns several actual trees.

Internally it maintains:

- one planner `BehaviorTree`
- one root parallel `BehaviorTree`
- zero or more service `BehaviorTree` instances
- one headless HeroAI tree that is ticked as a service branch

The wrapper then exposes script-level lifecycle control around that underlying BT execution.

Conceptually:

```text
Script
  -> BottingTree
      -> Root Parallel BehaviorTree
          -> HeroAI service tick branch
          -> Planner tick branch
          -> Upkeep/service branches
```

This separation is important:

- script authors usually work with `BottingTree` and `RoutinesBT`
- helper authors usually work with `BehaviorTree` node semantics
- wrapper bugs often come from the relationship between terminal state propagation and wrapper ownership

## Why The Relationship Matters

Most of the subtle behavior in this system comes from how `BottingTree` depends on correct `BehaviorTree` semantics.

Examples:

- if a planner subtree never propagates `SUCCESS`, `BottingTree` cannot auto-stop
- if a service tree returns terminal every tick, the wrapper will keep resetting it
- if a `SubtreeNode` keeps stale state, repeated planner legs can reuse old runtime data
- if a helper uses `ActionNode` where immediate terminal propagation was required, wrapper-level behavior can appear delayed or incorrect

So when troubleshooting:

- `BehaviorTree` explains how state propagates
- `RoutinesBT` explains what the helper is trying to do
- `BottingTree` explains how the wrapper reacts to that state

## BottingTree Responsibilities

`BottingTree` is the script-facing controller.

Main responsibilities:

- own the headless HeroAI instance
- own the current planner tree
- own upkeep/service trees
- maintain the shared blackboard
- expose planner sequence management
- expose movement path drawing helpers
- auto-stop when the planner reaches terminal state

Important constructor:

```python
botting_tree = BottingTree(INI_KEY, pause_on_combat=True)
```

### Blackboard Access Helpers

`BottingTree` also exposes direct shared-blackboard access helpers:

- `GetBlackboardValue(key, default=None)`
- `SetBlackboardValue(key, value)`
- `ClearBlackboardValue(key)`
- `HasBlackboardValue(key)`

These are useful for:

- UI state that depends on planner/runtime data
- debug reads without importing helper internals
- script-level flags that should live beside wrapper state

### Lifecycle API

Main lifecycle methods:

- `Start()`
- `Stop()`
- `Reset()`
- `Pause(pause=True)`
- `IsStarted()`
- `IsPaused()`

Behavior:

- `Start()` starts ticking the wrapper
- `Stop()` stops and resets runtime state
- `Reset()` resets:
  - root tree
  - planner tree
  - headless HeroAI
  - all service trees
  - blackboard contents

## Planner Trees

The planner is the main user flow.

You can inject it in two ways:

### 1. Set a planner directly

```python
botting_tree.SetPlannerTree(my_planner_tree)
```

Use this when you already built a single `BehaviorTree`.

### 2. Inject named sequence builders

```python
botting_tree.SetNamedPlannerSteps(
    _get_sequence_builders(),
    start_from=selected_start_sequence,
    name="All quests sequence",
)
```

This is the preferred mode for long scripts.

`_get_sequence_builders()` returns a list like:

```python
def _get_sequence_builders():
    return [
        ("Common_001", Common_001_Sequence),
        ("Warrior_001", Warrior_001_Sequence),
    ]
```

Each entry is:

- a step name
- a builder or tree-like object

`BottingTree` converts those steps into one planner sequence internally.

### Planner Sequence Helpers In BottingTree

Planner-related methods:

- `SetNamedPlannerSteps(steps, start_from=None, name="PlannerSequence")`
- `GetNamedPlannerStepNames()`
- `BuildAllSequences(start_from=None, name=None)`
- `RestartFromNamedPlannerStep(step_name, auto_start=True, name=None)`
- `RestartFromSequence(sequence_name, auto_start=True, name=None)`

This is intentionally owned by `BottingTree`, not `RoutinesBT`, because this is wrapper-level planner management.

### Multi-Tree Script Pattern

The wrapper is not limited to one script-global tree.

A script can own multiple named `BottingTree` instances in a registry and tick them all from `main()`.

Typical pattern:

```python
botting_trees: dict[str, BottingTree] = {}

def _ensure_prepare_tree(auto_start: bool = False) -> BottingTree:
    if "Prepare Character" not in botting_trees:
        tree = BottingTree(INI_KEY)
        tree.SetNamedPlannerSteps(get_sequence_builders(MODULE_NAME), name="All quests sequence")
        botting_trees["Prepare Character"] = tree
    tree = botting_trees["Prepare Character"]
    if auto_start:
        tree.Start()
    return tree

def main():
    for tree in botting_trees.values():
        tree.tick()
```

This is the preferred pattern when a UI has multiple independent buttons that should launch unrelated flows.

### Planner Terminal Behavior

When the planner returns terminal state:

- `SUCCESS`:
  - logs `Planner tree completed.`
  - stops the wrapper
- `FAILURE`:
  - logs `Planner tree failed.`
  - stops the wrapper

The planner is therefore a bounded flow, not an always-on service.

## Upkeepers / Service Trees

Upkeepers are independent parallel trees that run beside the planner.

This is the BT equivalent of the older coroutine-based upkeeper model.

Public API:

- `SetServiceTrees(steps)`
- `AddServiceTree(name, subtree_or_builder)`
- `ClearServiceTrees()`
- `GetServiceTreeNames()`

Convenience aliases:

- `SetUpkeepTrees(steps)`
- `AddUpkeepTree(name, subtree_or_builder)`
- `ClearUpkeepTrees()`
- `GetUpkeepTreeNames()`

Example:

```python
botting_tree.SetUpkeepTrees([
    ("OutpostImpService", lambda: RoutinesBT.Upkeepers.OutpostImpService(
        target_bag=1,
        slot=0,
        log=False,
    )),
    ("ExplorableImpService", lambda: RoutinesBT.Upkeepers.ExplorableImpService(
        log=False,
    )),
])
```

### Service Tree Behavior

Service trees are meant to be persistent watchers or maintenance routines.

If a service returns:

- `SUCCESS`
- `FAILURE`

`BottingTree` resets that service tree and keeps the wrapper alive.

This makes service trees suitable for:

- outpost maintenance
- imp handling
- one-shot watchers that may need to run again later
- future town/explorable maintenance routines

## Shared Blackboard

All branches run against the same wrapper blackboard.

This is how HeroAI, planner logic, and movement cooperate.

Examples of wrapper blackboard values:

- `COMBAT_ACTIVE`
- `LOOTING_ACTIVE`
- `PAUSE_MOVEMENT`
- `HEROAI_STATUS`
- `PLANNER_STATUS`
- `PLANNER_OWNER`

Movement helpers also publish telemetry into the same blackboard.

## Headless HeroAI Integration

`BottingTree` owns a `HeroAIHeadlessTree`.

The wrapper ticks HeroAI as a service branch and reads its state back into the blackboard.

Current wrapper behavior:

- HeroAI is gated on map readiness
- HeroAI combat state is exposed
- HeroAI looting state is exposed
- planner movement can pause while HeroAI owns combat or looting

Important point:

- planner logic is not halted just because HeroAI is active
- instead, movement helpers react to blackboard pause flags

This avoids losing planner context during combat or looting.

### HeroAI Toggle Trees

`BottingTree` exposes reusable BT helpers that request HeroAI enable/disable through the wrapper blackboard.

Helpers:

- `BottingTree.EnableHeroAITree(reset_runtime=True)`
- `BottingTree.DisableHeroAITree(reset_runtime=True)`
- `BottingTree.ToggleHeroAITree(reset_runtime=True)`

These return `BehaviorTree` instances and are meant to be used directly inside planner sequences.

This is useful for scripted special cases where a planner temporarily needs to own combat behavior itself, then hand control back to headless HeroAI.

## RoutinesBT Overview

`BehaviourTrees.py` exposes the helper namespace `BT`.

In scripts this is normally imported as `RoutinesBT`.

Main helper groups:

- `RoutinesBT.Player`
- `RoutinesBT.Map`
- `RoutinesBT.Items`
- `RoutinesBT.Agents`

These helpers return `BehaviorTree` instances and are meant to be used directly inside planner sequences or upkeep trees.

Some routines are built by composing smaller helpers internally, but the main user-facing emphasis is on the grouped helper surfaces such as player, map, items, and agents.
- `MoveTargetInteractAndDialog(...)`
- `MoveTargetInteractAndAutomaticDialog(...)`

These are direct-access helpers. They take real routine parameters, not prebuilt subtree arguments.

Example:

```python
RoutinesBT.Agents.MoveTargetInteractAndAutomaticDialog(
    x=9954.21,
    y=-472.19,
    button_number=0,
    log=False,
)
```

## Player Helpers

`RoutinesBT.Player` contains user-facing actions and movement.

Examples:

- `Wait(duration_ms, log=False)`
- `PrintMessageToConsole(source, message)`
- `LogMessageToBlackboard(source, message, ...)`
- `LogMessage(source, message, ...)`
- `SendAutomaticDialog(button_number, log=False)`
- `SendDialog(dialog_id, log=False)`
- `SendChatCommand(command, log=False)`
- `Resign(log=False)`
- `ChangeTarget(agent_id, log=False)`
- `Move(...)`

### Player.Wait

`RoutinesBT.Player.Wait(...)` is a real BT helper.

It wraps:

- optional start logging
- `BehaviorTree.WaitForTimeNode`

Example:

```python
RoutinesBT.Player.Wait(duration_ms=250, log=False)
```

### Player.LogMessage

`RoutinesBT.Player.LogMessage(...)` is the preferred script-facing logging helper.

It can:

- print to console
- write to the shared blackboard log history
- do both at once

Current blackboard log keys are fixed:

- `last_log_message`
- `last_log_message_data`
- `blackboard_log_history`

`to_console` can be either:

- a boolean
- a callable returning a boolean

Passing a callable is useful for UI-driven runtime toggles, because already-instanced trees will read the current value when they execute instead of using a stale value captured at construction time.

### Player.Move

`RoutinesBT.Player.Move(...)` is the main movement subtree.

Current design:

- autopath builds per execution
- state is local to the move runtime
- path progress is tracked per waypoint
- timeout is per waypoint, not per whole route
- map transition is watched in parallel
- pause/resume is built into the movement runtime

Important current behavior:

- normal timeout is per waypoint
- after any pause, recovery to the same waypoint gets `3x` timeout
- this applies to:
  - combat pauses
  - looting pauses
  - casting pauses
  - external pause flag
  - other movement pause conditions in the routine

Movement always writes telemetry to the blackboard.

Published fields include:

- `move_state`
- `move_reason`
- `move_target`
- `move_path_index`
- `move_path_count`
- `move_path_points`
- `move_current_waypoint`
- `move_current_waypoint_index`
- `move_last_move_point`
- `move_resume_recovery_active`

Movement failure always logs even when `log=False`.

### Player.MoveDirect

`RoutinesBT.Player.MoveDirect(...)` reuses the exact same movement runtime as `Move(...)`, but skips autopath generation and consumes a caller-supplied list of waypoints.

Use it when:

- the script already knows the exact point list to walk
- you want the normal pause/recovery/timeout/stall behavior
- you do not want autopath generation for that segment

Example:

```python
RoutinesBT.Player.MoveDirect(
    path_points=[
        (-6316.87, -6808.10),
        (-4833.97, -12199.93),
        (-3464.73, -13135.62),
    ],
    log=False,
)
```

## Agent Helpers

`RoutinesBT.Agents` contains target-acquisition helpers.

Examples include:

- `TargetNearestNPC(...)`
- name/model lookup helpers
- `ClearEnemiesInArea(...)`

The agent-name path is now based on synchronous lookup, not the old async request/wait pattern.

Current reusable lookup/composition patterns also include model-based helpers such as:

- `TargetAgentByModelID(...)`
- `MoveAndTargetByModelID(...)`
- `MoveTargetInteractAndAutomaticDialogByModelID(...)`

These are useful when a script wants to reuse existing move/target/dialog composition but resolve the target from a model ID first.

## Map Helpers

`RoutinesBT.Map` contains map and travel helpers.

Examples:

- `TravelToOutpost(...)`
- `TravelToRegion(...)`
- `WaitforMapLoad(...)`

These are useful when a planner explicitly needs to travel or wait for a destination map before continuing.

## Item Helpers

`RoutinesBT.Items` currently contains the item and imp flows that used to live in the coroutine layer.

Examples:

- `SpawnBonusItems(...)`
- `DestroyItem(...)`
- `DestroyBonusItems(...)`
- `MoveModelToBagSlot(...)`
- `SpawnAndDestroyBonusItems(...)`
- `Upkeepers.SpawnImp(...)`
- `Upkeepers.OutpostImpService(...)`
- `Upkeepers.ExplorableImpService(...)`

### SpawnImp

`Upkeepers.SpawnImp(...)` implements the current `/bonus` imp flow:

1. issue `/bonus`
2. wait for inventory settle
3. destroy unwanted bonus items
4. preserve the imp stone
5. move the imp stone into the requested bag/slot

### OutpostImpService

`Upkeepers.OutpostImpService(...)` is the outpost-side upkeep.

Behavior:

- resets when map context becomes invalid or loading
- processes each ready outpost map once
- if imp stone is already present, it idles
- if missing, it runs `Upkeepers.SpawnImp(...)`
- after the map is processed, it idles until map change

Important implementation detail:

If a `SpawnImp` subtree is already active, the service keeps ticking that subtree until it returns terminal. It does not abandon the subtree just because the imp stone appeared in inventory partway through the process.

### ExplorableImpService

`Upkeepers.ExplorableImpService(...)` is the explorable-side upkeep.

Behavior:

- only runs in ready explorable maps
- only applies below level 20
- requires the imp stone in inventory
- does nothing if the imp is already active
- does nothing while the summoning cooldown effect is active
- attempts to use the imp stone when allowed

This lets outposts manage imp inventory and explorables manage imp upkeep.

## BehaviorTree Details That Matter

There are a few framework details script authors need to know.

### Canonical NodeState

The canonical BT state is `BehaviorTree.NodeState`.

The framework normalizes tick results to that enum.

Non-state values are not valid tree results.

### ActionNode Aftercast Behavior

`BehaviorTree.ActionNode` does not immediately emit `SUCCESS` or `FAILURE` after the action completes.

Instead:

- the action function runs
- if it returns `RUNNING`, the node returns `RUNNING`
- if it returns `SUCCESS` or `FAILURE`, the node enters aftercast
- while aftercast is active, the node still returns `RUNNING`
- only after aftercast finishes does the node emit terminal state

This matters when designing helpers:

- use `ActionNode` for action + aftercast semantics
- use immediate-return logic carefully when a terminal state must propagate without an extra delayed tick

### SubtreeNode Runtime Behavior

`BehaviorTree.SubtreeNode` builds its subtree lazily from a factory.

Important reset behavior:

- when reset, it resets the created subtree
- then discards it

That means dynamic subtree factories get a fresh subtree on the next execution.

This is important for:

- movement helpers
- reusable planner steps
- dynamic runtime-dependent subtrees

## Path Overlay Support

`BottingTree` exposes movement overlay data and drawing.

### Read move state

```python
move_data = botting_tree.GetMoveData()
```

Returns:

- `state`
- `reason`
- `target`
- `path_points`
- `path_index`
- `path_count`
- `current_waypoint`
- `current_waypoint_index`
- `last_move_point`
- `resume_recovery_active`

### Draw active route

```python
botting_tree.DrawMovePath(
    draw_labels=False,
    path_thickness=2.0,
    waypoint_radius=15.0,
    current_waypoint_radius=20.0,
)
```

Current drawing behavior:

- only draws when move state is `running` or `paused`
- does not draw stale finished paths
- does not draw already reached nodes
- only draws visible points using camera FOV checks
- uses `Color` and `ColorPalette`

This is intended for overlay use in scripts such as `Presearing Dominator.py`.

## Minimal Script Pattern

The simplest integration pattern is:

```python
from Py4GWCoreLib import *
from Py4GWCoreLib.BottingTree import BottingTree
from Py4GWCoreLib.routines_src.BehaviourTrees import BT as RoutinesBT

INI_KEY = "MyScript"
botting_tree = None

def MySequence() -> BehaviorTree:
    return RoutinesBT.Player.Move(x=1000.0, y=2000.0, log=False)

def _get_sequence_builders():
    return [
        ("MySequence", MySequence),
    ]

def main():
    global botting_tree
    if botting_tree is None:
        botting_tree = BottingTree(INI_KEY)
        botting_tree.SetNamedPlannerSteps(
            _get_sequence_builders(),
            name="MainSequence",
        )
    botting_tree.tick()
```

## Recommended Long-Script Pattern

For longer scripts, use named sequence builders plus optional upkeep trees.

Pattern:

```python
def _get_sequence_builders():
    return [
        ("Common_001", Common_001_Sequence),
        ("Warrior_001", Warrior_001_Sequence),
        ("Ranger_001", Ranger_001_Sequence),
    ]

botting_tree = BottingTree(INI_KEY)

botting_tree.SetUpkeepTrees([
    ("OutpostImpService", lambda: RoutinesBT.Upkeepers.OutpostImpService(
        target_bag=1,
        slot=0,
        log=False,
    )),
    ("ExplorableImpService", lambda: RoutinesBT.Upkeepers.ExplorableImpService(
        log=False,
    )),
])

botting_tree.SetNamedPlannerSteps(
    _get_sequence_builders(),
    start_from=selected_start_sequence,
    name="All quests sequence",
)
```

Advantages:

- sequence restart is easy
- script organization scales cleanly
- upkeepers stay independent of planner logic
- planner steps remain readable and testable

## Current Reference Scripts

Good reference points in the repo:

- [Totem Axe BT.py](../../../Widgets/Automation/Bots/Farmers/Weapons/Green_Unique/Axe/Totem%20Axe%20BT.py)
  - additive BT port of the adjacent FSM farmer; the original remains available
  - one repeating named planner step, with headless HeroAI, multibox party setup,
    looting, inventory-handler policy, and the controller's wipe recovery
  - `update()` ticks the controller; `main()` renders its standard UI

- `C:\Users\Apo\Py4GW_python_files\Presearing Dominator.py` (legacy parity reference)
  - long-form planner
  - named sequence restart
  - upkeepers
  - path overlay drawing

- `C:\Users\Apo\Py4GW_python_files\Absolute Pre-Searing.py` (legacy parity reference)
  - multi-tree registry pattern
  - button-triggered tree instancing
  - blackboard-backed UI log panel
  - runtime console-log toggle via `LogMessage(..., to_console=lambda: ...)`

- `C:\Users\Apo\Py4GW_python_files\botting_tree_template.py` (legacy parity reference)
  - minimal wrapper setup

- [HeroAI_ParallelTree_Example.py](../../../HeroAI_ParallelTree_Example.py)
  - parallel planner usage
  - movement test flow

## Totem Axe Farmer Port Verification

Status: current; startup and end-of-run failures reported on 2026-11-25;
latest corrections are offline-verified, not runtime-verified.
Authority: the adjacent `Totem Axe.py` route and current `BottingTree`,
`RoutinesBT`, and ApoSource wrapper implementations.

The BT port preserves all 45 ordered waypoints, map transitions, four bridge
waits, and party-only pixel stacking. It explicitly selects Normal Mode and
regroups the multibox party at the start of each cycle. Both normal repetition
and wipe recovery enter through travel to Ventari's Refuge, rather than
resuming outpost coordinates in an explorable. This intentionally replaces the
FSM callback's jump-to-loop recovery. No native or shared-memory protocol was
changed; existing Messaging commands handle stacking and resigning.

The initial port used `BT.CreateParty(multibox_invite=True)`, which adds an
unconditional `Party.LeaveParty()` after kicking the other accounts. This was
an unintended behavior change from the FSM farmer's default kick-only setup.
Three client crash reports (`py4gw-20261125-114402`, `114457`, and `114658`)
under `D:\Guild Wars\crashes` show the farmer's update callback entering
`BTParty.LeaveParty`, then `Party.LeaveParty`, with an access violation at
`Gw.exe` address `0x00565285`. The injection log records the corresponding
crashes and subsequent injections. The user confirmed that Start kicked the
other accounts before the crash. The 11:46:58 report predates the corrected
script's 11:47:38 write time.

The first correction removed `CreateParty` from this farmer and composed the
existing kick, travel, summon, four-second settle, and invite BT routines,
matching the FSM setup sequence. No changes were made to the shared party
helpers or DLL. The failure path is verified by the reports; the reason the
native leave operation faults internally remains unresolved. This correction
removes the newly introduced operation, and is not a general repair of the
native `LeaveParty` API.

The user's `D:\GWBOTS\PyReforged\log25.txt` records a 10-second
`WaitSharedDispatch` timeout at 12:23:19, then a named-step restart and repeated
15-second `KickAllAccountsSequential` timeouts. The user observed that the run
had reached the end of the route without resigning. The 10-second timeout
matches this script's pixel-stack acknowledgement wait; its resign timeout
was 30 seconds, and the log contains no `Resign initiated` entry. The first
correction still placed kicking before travel, so a route failure restarted
party setup inside The Falls.

The latest correction dispatches pixel-stack messages without waiting for
acknowledgements, retaining the original farmer's fixed bridge waits. Every
cycle now travels to Ventari's Refuge and verifies an outpost before any
kick/summon/invite work. It also enables `Listeners.AutoReturnOnDefeat`, as
the working Voltaic Spear and dungeon BT scripts do. This listener owns return
after planned resign: `BT.Resign` suppresses wipe recovery while waiting for
the destination map, and the planner itself pauses once the party is defeated.
End-of-route, resign dispatch, and successful-return diagnostics are enabled.
The log also contains HeroAI `FrameCache` errors; their relationship to the
dispatch timeout is unresolved, and the shared cache was not changed.

Verification performed: strict Pyright (zero errors/warnings), syntax checking,
and an offline builder harness comparing the complete waypoint order against
the FSM source. The harness also checked portal IDs, waits, Normal Mode,
resign destination, pixel-stack recipient filtering, and single-controller
frame ownership. Black was unavailable and installation from the configured
package source failed; only line-length and trailing-whitespace checks ran.
After the startup correction, strict Pyright passed again. An offline harness
executed two reset cycles using the actual `BehaviorTree` nodes with game
actions replaced by test doubles. Both cycles completed the corrected
kick/travel/summon/wait/invite sequence without `CreateParty` or `LeaveParty`,
and all 45 route points still matched the FSM source. These checks do not
establish native action safety or a successful injected-client run.
After the end-of-run correction, strict Pyright passed again. The offline
real-node harness verified that a failed outpost travel from The Falls never
reaches a kick; two successful cycles dispatched four stack commands without
acknowledgement waits, then reached resign and outpost return before the next
party reset. The game actions and return listener were test doubles. All 45
route points and the original fixed settle waits were preserved.

### Outpost-transition crash investigation

Status: observed crash; native lifetime diagnosis inferred, unresolved.

Four clients (`D:\Guild Wars`, `D:\GW`, `D:\GW3`, and `D:\GW4`) wrote
`py4gw-20261125-124126` crash reports at 12:41:26. Injection logs show the
corresponding access violations immediately after a map-transition reset.
GW6 and GW8 logs show resets at 12:41:25 without matching new crash reports;
this establishes only the reports found, not the number of survivors.
The four original GW reports agree on the fault address `0x572DD85C`, DLL
base `0x57260000`, and native call chain. The wrapper JSON classifies the
later GW crash-handler breakpoint; the original GW text records `c0000005`.
No minidumps were generated.

The failing DLL RVA is `0x7D85C`, inside a routine starting at `0x7D850`.
The captured instruction reads `[edi+0x14]`; in each report this is exactly
the unreadable address. The caller at RVA `0x257630` checks two pointers,
computes the length of a UTF-16 string, and calls through a jump thunk at
RVA `0x1596` to the failing string-assignment routine. The captured output
text is an Infinite Identification Kit name on the leader and Identification
Kit names on the other three clients. These observations strongly support
an async item-name decode writing into an invalid destination string.

The available native reference at
`D:\GWBOTS\Py4GWNative\Py4GW_Reforged_Native` contains a compatible hazard:
`PyItem::RequestName` in `src/GW/item/item_bindings.cpp` captures a local
`std::wstring temp_name` by reference for a queued async decode, then can
return after a one-second timeout. `CallbackCopyWstring` in
`src/GW/ui/ui_methods.cpp` subsequently calls `output->assign(value)` without
owning that destination. A late callback after the local string dies is the
leading explanation, not a proven source-level attribution for the deployed
build. The DLL CodeView identity is
`fefe5c7b-fe24-4ecc-9d98-a9d8af83e350`, age 36; the available native PDB is
`d1dda655-dfc9-4e40-8cfd-4e162e0f1a62`, age 1, so it cannot reliably symbolize
this DLL. Exact request ownership and the deployed source revision remain
unresolved.

The native checkout was subsequently fetched and fast-forwarded from
`ba51f6e` to `origin/main` at
`82e4746a3d85b1c62f2b6997a61a2575333c4f3e` (2026-11-24). It is now on
`main`, with no commits ahead or behind. The existing local edit in
`src/listeners/skip_campaign_prompt_listener.cpp` and untracked build folders
were preserved. The old untracked native DLL was preserved as
`Py4GW.dll.before-pull-20261125` before accepting upstream's tracked DLL.
The Python runtime repository's deployed DLL was not replaced.

Upstream's tracked DLL and the deployed crashing DLL have the same SHA-256:
`89d84afb148a152d3b8132bde6e1811f17d0150cee290bc4b8986eceaa175b89`.
The latest source still contains the captured temporary-string reference,
one-second timeout, and raw-pointer callback assignment described above.
This supplies a release-matching binary baseline in the updated checkout,
although the available PDB still does not match and a reproducible build
provenance link has not been established. No native repair was implemented,
built, deployed, or injected as part of the checkout update.

A subsequent explicitly requested repair changed the native item binding to
use a callback-owned encoded-name request, synchronize cache results, and
remove the detached worker/stack-string destination. The Win32 RelWithDebInfo
build passed, as did an x86 AddressSanitizer harness exercising delayed,
synchronous, timed-out, duplicate, and out-of-order callbacks and concurrent
result reads with mocked game boundaries. The native record is
`D:\GWBOTS\Py4GWNative\Py4GW_Reforged_Native\docs\item-name-lifetime-fix.md`.
Its build snapshot is `.artifacts/item-name-fix-20261125/` in that checkout.
The DLL and PDB identities match (GUID
`d1dda655-dfc9-4e40-8cfd-4e162e0f1a62`, age 2). The candidate DLL SHA-256 is
`53cb00b795edf9a1baf6d60eede391103f3c1439d5d52da784921925b39d9a59`.
The deployed Python-repository DLL remains the release binary. No live
injection or transition validation has been performed for the candidate.

The faulting thread holds no active Python state. Last-callback metadata
varies between Travel On Character Load and HeroAI and is not proof that
either caused the fault. No additional farmer, native, listener, or runtime
settings changes were made during the initial crash-log investigation. Further live farm
runs should wait for the native lifetime problem to be resolved against the
matching build; offline route checks cannot validate that repair.

Once the native issue is resolved, validate the port on the party leader with
Messaging enabled on every participating account. Check party assembly,
movement through both bridges, loot pauses, full-party resign and return,
another complete cycle, shrine revival, and unrecoverable party defeat. Start
only one version of the farmer at a time. The existing BT movement timeout and
recovery policy applies; the FSM template's unlimited movement timeout is not
ported as a separate scheduler policy.

### Candidate run: log26 errors

The user's `D:\GWBOTS\PyReforged\log26.txt` spans startup at 13:36:49 through
an exception at 13:39:32 on 2026-11-25. The deployed DLL hash matches the
item-name repair candidate. The log does not cover the final outpost return
and does not establish that the original crash is resolved.

Two startup messages report failed `FrameSetSize` and `FrameSetPosition`
resolution in `Py4GWCoreLib/native_src/methods/ButtonMethods.py`. Both direct
setters check function validity before calling, and native-button creation
skips unresolved size/position operations. These affect button geometry;
the log does not show them causing the combat exception.

The 13:39:32 traceback runs through the farmer's update callback, headless
HeroAI, the Ray of Judgment build, and Smite Condition's ally selection. Its
terminal failure is `FrameCache.get_or_create` reading a missing cache key for
`Checks.Agents.IsConditioned(16)` at `FrameCache.py:54`.
The owning cache populates and then reads the same shared dictionary without
synchronizing against its per-frame clear callback. That clear callback uses
the default Draw context while the farmer ticks from Update context.

A controlled two-thread offline execution of the actual `FrameCache` source
reproduced this `KeyError` by resetting the cache immediately before its final
dictionary read. Native callback registration was stubbed; the source cache
logic was unchanged. This verifies the race is possible and fits the log;
it does not capture the actual live interleaving. The earlier log25 also
contains FrameCache errors, before the item-name DLL repair. No cache, build,
UI-scanner, or farmer code was changed in this log-review step.

The subsequent requested repair changes FrameCache to keep a dictionary
snapshot per lookup and replace the active dictionary on reset. Hits return
from that snapshot; late factories publish only into their original frame.
Deterministic hit/reset and miss/reset tests, None/factory-error/key-shape
checks, and 8000 lookups concurrent with reset passed. No lock is held across
a factory or native call.

Button geometry now uses the existing native dialog-host rectangle setter,
with an additive local-rectangle getter to preserve position or dimensions
during partial updates. The two stale import-time geometry scans were removed.
The UI API stub was updated. Strict Pyright passed on all three changed
Python/stub files; the Win32 DLL build and native getter AddressSanitizer
checks passed. Black remains unavailable. The newer DLL/PDB snapshot is
`D:\GWBOTS\Py4GWNative\Py4GW_Reforged_Native\.artifacts\framecache-button-fix-20261125`;
its native record is `docs/button-geometry-fix.md`. The snapshot retains the
item-name repair and the pre-existing local campaign-prompt listener change.
No live injection/drawing check was performed and the deployed DLL was not
replaced. Partial geometry requires this newer getter; restart clients after
installing the matching DLL/PDB so the core Python modules also reload.

## Practical Guidance

Use `BottingTree` for:

- planner ownership
- sequence management
- restart-from-step
- HeroAI coordination
- service/upkeep execution
- path visualization

Use `RoutinesBT` for:

- the actual behavior trees your planner or upkeep needs to run

Keep this separation:

- `BottingTree` manages execution and orchestration
- `RoutinesBT` provides reusable tree logic
- `ApoSource` wrappers provide optional script-local naming and argument adaptation
- the script provides named steps and user-facing flow

## Where New Helpers Belong

When adding new helper behavior, place it in the highest-value layer that still keeps responsibilities clean.

- Add it to `BehaviorTree` only if you are creating a new generic tree primitive or execution semantic.
- Add it to `RoutinesBT` if the behavior is a reusable gameplay subtree that other scripts could reasonably share.
- Add it to `ApoSource` wrappers if the behavior is mostly a naming, parameter-shaping, or script-local facade over one or more existing `RoutinesBT` helpers.
- Add it to a script module if it is specific to one authored quest flow, planner sequence, or UI interaction and would be misleading as a shared helper.
- Change `BottingTree` only when the runtime itself needs new orchestration behavior such as planner ownership, restart behavior, shared blackboard policy, service-tree handling, or HeroAI/runtime coordination.

A useful rule of thumb:

- if it returns a reusable subtree for many scripts, prefer `RoutinesBT`
- if it makes one script family nicer to author, prefer `ApoSource` wrappers
- if it changes how trees are scheduled or supervised, prefer `BottingTree`

## Relation To The Older Botting Wrappers

The project also contains the older `Py4GWCoreLib.Botting.BottingClass` stack with `subclases_src` wrapper namespaces such as `Move`, `Wait`, `States`, and `Events`.

Those wrappers are conceptually similar to `ApoSource/ApoBottingLib/wrappers.py` in one important way:

- both are user-facing facades that make authored automation code easier to read and write

But they target different runtimes:

- `BottingClass` wrappers schedule FSM and coroutine work into the classic bot runtime
- `ApoSource` BT wrappers return `BehaviorTree` subtrees meant to be composed into `BottingTree` planner/service flows

So `ApoSource` wrappers should be understood as the BT-stack analog of a scripting facade, not as another orchestration runtime.

## Summary

The current stack is designed so that a script can:

- register named planner sequences once
- register upkeep/service trees once
- let HeroAI run continuously
- pause planner movement when HeroAI owns the moment
- restart from a specific sequence when needed
- draw the live movement path for debugging or overlays

That is the intended model for future botting scripts built on this wrapper.

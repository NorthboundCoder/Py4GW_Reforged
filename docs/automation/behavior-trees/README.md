# Behavior-Tree Documentation Map

This folder contains behavior-tree authoring, runtime, and metadata-discovery
guidance. It is separate from gameplay-specific bot records and from the
agent-workflow research documents.

## Authority and status

- `legendary-guardian-bt-plan.md` records confirmed single-account/multibox
  requirements, the current modular source review, initial nine-mission
  scope, the initial four-Prophecies implementation, runtime failure evidence,
  corrections and offline verification. Live mission verification is pending.
  GNW has a user-reported successful run. The 2026-11-30 consolidation adds
  reference-derived GNW retreat/gate/bonus recovery and Fort escort, artillery,
  bundle and boss handling, with offline regressions under `tests/automation/`.
  The saved `Replay completed missions (testing)` option allows GNW testing
  after rewards have already been earned, independently of failure retries.
  Guardian's Settings window groups those controls under Core Settings and
  opt-in leader-inventory consets, Compass and Rations under Cons. Exploration
  items are attempted once per mission entry; infinite versions are preferred.
  The repeated Fort Release Lever client hang is attributed to a native
  item-name GIL/queue deadlock; its focused DLL repair is deployed and awaits
  fresh injection and client validation. The route is unchanged by that repair.
  Remaining mission edge cases await live checks. The user reports Fort Ranik success
  after the native repair. Surmia's 2026-12-01 Path 1 empty-autopath failure is
  addressed by following its existing route points directly. The user reports
  mission success; its ending now pauses for cinematics and interrupts remaining
  recipe actions at the destination while retaining reward verification.
  The ending correction and remaining mission edge cases await live checks.
  Nolani now has bounded named Pramas/tome/pedestal/spirit handling, fresh bonus
  evidence, direct routes, a cinematic handoff, Rurik escort guards and a guarded
  ending. Its 58-case offline suite passes; live Nolani verification is pending.
- `bottingtree-and-bt-routines-guide.md` describes the current relationship
  between `BehaviorTree`, `RoutinesBT`, `BottingTree`, and `ApoSource` wrappers.
  It also records the additive Totem Axe farmer port, startup and end-of-run
  failures and corrections, the native item-name decode crash investigation,
  offline verification, and outstanding client checks.
- `behavior-tree-metadata-preparation-guide.md` records the metadata contract
  prepared for discovery/configurator tooling without redesigning runtime
  execution.
- `bot-factory-session-design.md` records the bot-authoring/configurator
  session that builds on the behavior-tree runtime and metadata work; it is a
  design/session record, not a replacement runtime implementation.
- Current source under `Py4GWCoreLib/`, `Sources/`, and active scripts outranks
  examples or historical parity references in the guides.
- The `C:\Users\Apo\Py4GW_python_files` paths in the BottingTree guide are
  legacy parity references, not current source paths.

## Related implementation

- `Py4GWCoreLib/py4gwcorelib_src/BehaviorTree.py` — core node/state/runtime
  semantics.
- `Py4GWCoreLib/routines_src/BehaviourTrees.py` — reusable routine trees.
- `Py4GWCoreLib/BottingTree.py` and `Py4GWCoreLib/botting_tree_src/` —
  orchestration and script-facing control.
- `Sources/ApoSource/` — local wrapper/authoring layer when used by a script.

## Review order

1. Read the runtime guide for ownership and lifecycle.
2. Read the metadata guide for discovery conventions.
3. Inspect the owning source and current script call sites.
4. Verify behavior with focused tree/runtime checks before changing semantics.

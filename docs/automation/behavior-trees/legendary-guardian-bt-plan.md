# Legendary Guardian BT Integration Plan

Status: proposed integration; initial Prophecies implementation offline-verified
Date: 2026-11-27
Scope: initial campaign missions, single-account heroes, leader-invited multibox players
Authority: user requirements, current Py4GW source, local AU3 mission reference

## Work boundary

The user requested documentation review and design before implementation.
No Guardian, recipe, compiler, shared-memory, or external bot implementation
was changed during this investigation. No game actions or external requests
were issued. Existing unrelated dirty files remain untouched.

## Confirmed requirements

- One Legendary Guardian BT runner, reusing the stronger existing modular
  and standalone mission content, with AU3 mechanics as reference.
- Single-account mode: local player plus heroes; no henchmen.
- Multibox mode: the leader uses the existing BT InviteAllAccounts behavior
  for active accounts. No new account picker, ordered list or player-selection
  policy is required. Fill the mission capacity with players, except for
  heroes that the mission requires; mandatory heroes consume party slots.
  This user clarification supersedes the earlier ordered-list proposal.
- Complete missions with bonus/Master's targets in NM and HM, matching the
  intended ZaishenRunner behavior. Do not imply every reference script or
  recipe already proves those targets.
- Configurable retries, default three, then skip the failed mission.
- Wait for disconnected participating accounts in multibox; do not silently replace
  them, continue without them, or charge the wait as a failed mission.
- First stage: four initial Prophecies, two initial Factions, and two or
  three initial Nightfall missions. This plan proposes all three Nightfall
  missions, for nine total. EotN is deferred.
- Optional daily Zaishen pickup/turn-in is deferred. This is not a campaign
  quest-chain progression bot; mission access remains a prerequisite.

## Documentation review and evidence boundary

The docs inventory contains 234 Markdown/text files, 4,727,159 bytes at
inspection. The entire text corpus was searched for BT/modular, party and
multibox, persistence, and mission references. All AI document paths/status
categories were inventoried. This is a corpus survey, not a claim that every
line of all archived research was read.

Detailed reading covered the active AI operating, change-control,
engineering, runtime, and project-context guides; documentation/navigation
and topic maps; modular JSON architecture; relevant BT lifecycle, service,
blackboard and HeroAI guidance; persistence contracts; shared-memory
ownership/layout incident and account-slot stability records. Factory and
metadata records were examined as design/history, not as a second runtime.

Current source outranks records. In particular, project-context still points
to `Sources/modular_bot`, which is absent here. The current modular
architecture record and source establish `Py4GWCoreLib/modular` and
`json/modular` as the active owners. Do not resurrect removed ModularBot,
Phase, registry, or modular_core execution paths.

## Current owners and useful parts

- `Widgets/Automation/Bots/Missions/Legendary Guardian.py`: current Guardian
  entry point, mission menu, and ten Prophecies FSM implementations.
- `Widgets/Automation/modular/Modular Tester.py`: BT recipe browser, step
  timeline/details, progress, pause/resume, route overlay and start-at-step
  debugging. It runs one selected recipe through BTRecipeRunner.
- `Widgets/Automation/modular/Modular Coder.py`: authoring tooling. Preserve
  it as a separate tool rather than embedding an editor into Guardian.
- `Py4GWCoreLib/modular/json_bt_compiler.py`: seven supported JSON node
  families, validation and compilation to routine BTs.
- `Py4GWCoreLib/modular/runner.py`: recipe-group compilation and named planner
  steps owned/ticked through BottingTree. Existing terminal failure stops
  execution; it is not yet the requested retry/skip scheduler.
- `Py4GWCoreLib/BottingTree.py` and `botting_tree_src`: planner/services,
  headless HeroAI, blackboard, movement pauses and lifecycle ownership.
- `Py4GWCoreLib/routines_src/behaviourtrees_src/party.py`, shared helpers and
  `botting_multibox.py`: existing local/remote party and messaging actions.
  Reuse the leader's existing all-active-account invite/coordination behavior.
- `Sources/ApoSource/ApoBottingLib/wrappers.py`: existing authoring wrappers.
  CreateParty begins with LeaveParty and discovers visible accounts; review
  its teardown/transition behavior before reuse, as with prior Totem failures.
- `Py4GWCoreLib/modular/hero_setup_model.py` and hero setup UI: existing
  account team priorities/configuration for single-account mode.
- `Player.GetMissionsCompleted*`, `GetMissionsBonusCompleted*`, and shared
  MissionDataStruct: candidate completion surfaces. Verify campaign-specific
  reward-bit meaning and current-run evidence before making claims about
  bonus/Master's completion for every participating account.

## Initial mission/source matrix

| Mission | Modular recipe | Other reference | Review needed |
|---|---|---|---|
| The Great Northern Wall | missions/prophecies/the_great_northern_wall.json | existing Guardian FSM | bonus items, escape and correct end condition |
| Fort Ranik | missions/prophecies/fort_ranik.json | Guardian FSM and AU3 | bonus rescue, catapult/item interactions |
| Ruins of Surmia | missions/prophecies/ruins_of_surmia.json | Guardian FSM | bonus escort/waits, torch/fire handling |
| Nolani Academy | missions/prophecies/nolani_academy.json | Guardian FSM | bonus detour, Rurik/doors, map state |
| Minister Cho's Estate | no mission recipe found | AU3 MinisterChosEstate.au3 | protect NPCs, doors and timed Master's target |
| Zen Daijun | no mission recipe found | AU3 ZenDaijun.au3 | protect NPCs, shrine behavior and timed Master's target |
| Chahbek Village | no modular mission recipe found | AU3 ChahbekVillage.au3 | oil/ships and recruit survival; required Koss |
| Jokanur Diggings | missions/nightfall/jokanur_diggings.json | AU3 JokanurDiggings.au3 | recipe marked WiP, tablets/ghosts/escort; required Melonni |
| Blacktide Den | missions/nightfall/blacktide_den.json | AU3 BlacktideDen.au3 | disguise/checkpoint, monitors bonus; required Tahlkora |

This is a source matrix, not an implementation or completion matrix.
Recipes and reference mechanics need step-by-step comparison before choosing
the retained version. For example, the Blacktide recipe specifies
`max_heroes=8`; do not treat recipe hero counts as mission capacity.

Correction to the earlier coverage comparison: its standalone-script census
omitted modular recipes. Current modular missions include 20 Prophecies,
16 Nightfall and 11 EotN JSON files, plus four miscellaneous mission-folder
files. No Factions mission directory was found. Presence and valid vocabulary
do not prove playable or reward-complete coverage.

## Proposed integration and behavior

1. Keep Guardian as the user-facing mission selector/queue and make it own
   one BottingTree execution lifecycle. Compose the current compiler/routine
   surfaces; do not nest independently ticking runners or add a second AI.
   Reuse Tester progress/details/overlay presentation where useful, retaining
   Tester as an independent development tool.
2. Add intentional mission descriptors in the owning modular/mission layer:
   outpost/explorable IDs, actual capacity, required heroes, prerequisites,
   NM/HM target, source/implementation state and completion evidence.
   Descriptors must not infer capacity from recipe max_heroes or title text.
3. Let the leader form the party using existing BT InviteAllAccounts; do not
   introduce ordered account selection. Check actual party readiness and
   mission capacity, including required heroes, before entry. A required
   hero consumes a slot: e.g. a four-slot mission becomes three accounts plus
   its mandatory hero. Confirm access/hero ownership and mode before entry.
   Track actual participating identities for disconnect waits, not as a
   separate user-maintained account list.
4. Own party setup centrally. Single-account mode reserves the required hero
   first, then fills only the remaining capacity from the chosen hero team.
   Multibox mode adds only mandatory heroes. Existing recipe party-load steps
   must be handled through an explicit supported compiler/mission composition
   contract; do not monkey-patch, silently filter arbitrary steps, or load a
   second party halfway through the mission.
5. Use existing shared commands and HeroAI for followers. Validate actual
   party membership and map/instance readiness
   after commands. Command acceptance/acknowledgement alone is insufficient.
   No party teardown, travel retry, or kicking while a client is loading or
   the party is in an explorable. Prior Totem crashes make this a required
   lifecycle constraint, not a cosmetic guard.
6. Add a party/disconnect gate at the owning planner/service boundary. Wait
   for the same account to return and become ready, with a visible reason
   and user Stop control. Distinguish a loading/zeroed map payload from a
   disconnected account; identities remain stable across shared-memory slot
   changes. Waiting must not exhaust mission timers/retry budgets or send
   repeated party commands. Do not freeze the whole client frame loop.
   If return lands in another instance, regroup/restart safely instead of
   claiming it can rejoin a sealed instance or resuming a stale step blindly.
7. Model an attempt as preflight, party preparation, mission entry, execution,
   result verification, safe return/recovery. A terminal tree alone is not
   proof of mission or reward success. Verify the requested result for all
   participating accounts, including previously-completed characters where
   a historic completion bit cannot prove this run succeeded.
8. On mission failure, recover to a settled outpost and create fresh mission
   nodes before retry. A disconnect wait is not a mission failure. When the
   configured retry budget is exhausted, record the reason and skip to the
   next selected mission. Proposal: label the setting explicitly as retries,
   default 3 after the initial attempt (up to 4 total attempts), so UI/logs
   cannot disagree about attempt counting.

Persist Guardian settings with Settings and structured team data with
JsonFactory, respecting account/global scopes. The existing compiler and
Tester use raw reads for static JSON assets; their compatibility with the
documented strict JsonFactory boundary needs resolution at the owning layer
before introducing new persistence paths. Do not copy those raw reads into
new Guardian code or invent a replacement persistence wrapper.

No AU3 recorder, uploader, updater, native DLL or network client is part of
this integration. AU3 supplies mission mechanics/provenance only. No native
ABI/shared-memory layout change is proposed; if a current binding capability
is missing, establish that gap before choosing a responsible-layer change.

## Delivery order and verification

1. Shared runner/preflight/party/retry structure, then validate one simple
   four-player Prophecies mission in both play modes before expanding.
2. Complete the first four Prophecies missions, comparing modular and FSM
   mechanics and proving bonus handling individually.
3. Add the first two Factions missions from inspected AU3 references, with
   explicit escort and Master's success checks.
4. Add Chahbek, Jokanur and Blacktide, proving required-hero slot arithmetic
   and mission-specific interactions in both play modes and difficulties.

The initial missions exercise four-player capacity; later six/eight-player
content is deferred. Test party-capacity accounting for 4/6/8 and mandatory-hero cases
offline now, but do not claim six/eight-player live coverage from this stage.

Focused verification must include strict project Pyright and applicable
format/lint checks on changed Python, existing compiler/runner tests, and
meaningful controlled tests of existing invite integration, attempt counting,
fresh subtree state, disconnect gating and completion classification.
Live injected validation is required for mission entry/bonus, transitions,
human party formation, required heroes, disconnection during load/combat,
outpost return and single-owner HeroAI/follow behavior. No live verification
has been performed in this design stage.

## Offline checks actually run during review

- `python Sources/modular_data/tools/audit_json_bt_vocabulary.py --fail-on-issues`:
  passed; 171 files, 3017 canonical steps, no legacy/unknown/semantic issues.
- `python Sources/modular_data/tools/validate_modular_architecture.py`: passed.
- `python Sources/modular_data/tools/test_json_bt_compiler_contract.py`: passed.

These validate the existing compiler/data structure, not the proposed
Guardian integration or mission behavior. No Python/native implementation
changed, so no implementation Pyright/build result is claimed.

## Initial implementation, 2026-11-27

The user subsequently authorized starting in a new Missions file and expressly
prohibited core/existing-code changes. Added only
`Widgets/Automation/Bots/Missions/Legendary Guardian BT.py`; the existing
Guardian, modular compiler/recipes, wrappers, runtime, messaging and native
DLL source were not edited. Documentation records are updated separately.

The new widget implements the first four Prophecies missions through the
existing modular compiler and BT helpers. It adds selection, NM/HM, solo
hero priorities, leader-driven summon/invite, party readiness, bounded
attempts, disconnect waiting and safe outpost recovery. Three retries means
up to four total attempts. Disconnects and user pauses restart the current
attempt through outpost recovery without charging a retry. It does not
claim to resume a disconnected player inside a sealed mission instance.

Recipe party-load and travel operations are explicitly composed with the
existing public party/travel helpers in the new script. Generic recipe
travel calls LeaveParty, which is unsuitable for this flow. Route and
interaction steps remain in their existing JSON assets. No monkey-patch,
new compiler action, private override, network client or AU3 dependency was
introduced. Actual participation is tracked only for waits/reward checks;
there is no user-maintained ordered account list.

The bounded planner uses SetPlannerTree rather than named-step automatic
restart. Existing Sequence/Selector/Action/Repeater nodes report an outcome
and stay running until the script calls the standard Stop method, preserving
normal lifecycle cleanup. Recipe end plus mission/bonus bit checks for all
participants is required for success. Already-earned targets are skipped;
historic bits alone are not labelled as evidence of a new run.

Verification actually run on the new file:

- Strict Pyright 1.1.414, Windows/Python 3.13 and repository stubs: one file
  analyzed, zero errors/warnings. Tools/configuration were isolated in temp.
- Black check with repository configuration: passed.
- Ruff E/F/I with line length 120 and single-line imports: passed.
- Python byte compilation and new-file whitespace checks: passed.
- Offline scenarios using real BehaviorTree nodes and simulated game/runtime
  bindings: bitmap boundaries, 4/6/8 capacity arithmetic, outpost/leader start
  guards, all four recipe compositions, no generic LeaveParty travel, solo
  versus multibox hero counts, existing summon/invite reuse, terminal cleanup,
  bounded failures, disconnect/reconnect, map-loading distinction, retry
  exhaustion and throttled wipe return: passed.
- Additional pause/reconnect accounting checks distinguish pre-attempt,
  active-attempt and failed-attempt recovery; waits do not manufacture or
  erase attempts: passed.
- Existing compiler-contract and modular-architecture tests: passed.

Live injected mission/bonus and multibox validation remains pending. Factions
and Nightfall implementation, full Tester UI/overlay integration, and later
six/eight-player mission runs remain outstanding. The new UI states this
initial scope explicitly; it does not advertise those jobs as executable.

## Startup crash and script correction, 2026-11-27

Verified runtime evidence: `D:\Guild Wars\crashes\py4gw-20261127-114501`
contains the JSON access-violation record, native stack and Python trace.
The record identifies Guardian's Update callback. Python frames begin at
`Party.Heroes.KickAllHeroes`, called by BTParty.LoadParty; the native stack
contains `GW::party::kick_all_heroes -> kick_hero` and faults in Gw.exe.
The client injection log shows a subsequent initialization at 11:45:11.

The new script requested `LoadParty(clear_existing=True)` unconditionally,
including multibox's empty hero list. The existing helper always calls
KickAllHeroes for that flag, even when the list is empty. This introduced an
unnecessary native operation and is the verified triggering call. It is
another party-management crash, but not Totem's exact LeaveParty operation;
the older 20261125-114658 Python trace starts at Party.LeaveParty instead.
Neither trace alone proves that the two native faults share a root cause.

Corrected only the new Guardian script: do not call LoadParty at all for an
empty hero list; for nonempty lists use its existing clear_existing=False
option. Existing heroes are preserved. Preflight waits when more heroes are
present than the mode permits, instead of clearing them. Multibox's initial
four missions therefore require removing any existing heroes manually.
No core, native, wrapper, recipe or existing bot source was changed.

Regression checks executed builder compositions for all four missions in
both modes and verified no clear-all requests, no hero-load call in multibox,
three requested solo heroes with clearing disabled, and the preflight wait
before construction when an extra hero is present. They passed, as did
strict Pyright, Black, Ruff and syntax checking. These tests simulate game
actions. The script no longer requests the observed failing operation;
the native kick API itself is not repaired, and another live run remains
necessary before claiming startup or end-to-end success.

## Summon-flow correction, 2026-11-27

User observation: summon-related messages appeared but follower accounts did
not travel to the leader's outpost, despite unlocked access. No corresponding
new console transcript was supplied or found in the earlier log exports.
The exact live failure boundary therefore remains unverified.

Compared the current Totem Axe farmer and Shards of Orr BT preparation.
Totem explicitly waits for an outpost, kicks existing follower accounts,
summons, settles for four seconds, then invites. Shards configures multibox
and uses CreateParty, which resets membership before its summon/invite flow.
Guardian had omitted the membership reset. This is a verified composition
difference and a plausible contributor, not proof of a native travel defect.
Do not copy Shards' LeaveParty path into Guardian given the earlier crash.

Only the new Guardian code was corrected: wait for a loaded mission outpost
and leader map publication; use the existing KickAllAccounts,
SummonAllAccounts, four-second Player.Wait and InviteAllAccounts helpers.
Verify all participants' published map/region/district/language against the
leader's live outpost before invitation. Setup-stage diagnostics distinguish
waiting for publication, detachment, summoning and verified arrival.
No core, shared-command, Messaging or reference-bot code changed.

Real-node testing also exposed a separate script defect: this runtime's
WaitUntilNode treats boolean False as FAILURE, not RUNNING. Guardian's
leader-publication, account-arrival, full-party and reward waits now return
explicit SUCCESS/RUNNING values. This prevents pending states from exhausting
the mission retry budget immediately. A callback with a keyword-only option
is invoked through a zero-argument lambda to match the node's signature
inspection contract.

Offline verification used real BehaviorTree nodes and the actual
KickAllAccounts, SummonAllAccounts and InviteAllAccounts implementations,
with only game/cache/messaging effects simulated. Passed scenarios: stale
leader publication holds without dispatch; existing members are detached
before three correct instance-addressed travel commands; acknowledged sends
without arrival never invite; wrong district continues waiting; confirmed
arrival plus settlement reaches sequential invites and four players;
no LeaveParty dispatch or hero clearing. Strict Pyright, Black and Ruff
passed. Live teleport/party formation is still pending; these checks do not
establish that follower Messaging is enabled or that native travel succeeds
on the user's current clients.

## Same-map-ID mission-entry gate, 2026-11-27

User verified that summoning and party formation now worked for GNW, but
route movement began with five seconds left on the ten-second entry countdown.
Source confirms the recipe's EnterChallenge delay is 5000 ms. The existing
entry helper then calls WaitforMapLoad, which checks ID, validity, party and
uptimes but not the outpost/explorable distinction. The initial four mission
recipes target IDs also used by their outposts, so an old loaded outpost can
satisfy that check before the countdown finishes.

Corrected only Guardian's entry-step composition: retain the existing entry
operation, then call the existing BT.Map.WaitUntilOnExplorable followed by
BT.Map.WaitforMapLoad for the expected mission ID. Both have 90-second
timeouts to accommodate countdown and loading. Route execution follows those
gates, with distinct waiting/mission-ready status messages. No fixed extra
countdown sleep, custom map implementation or core/recipe edit was added.

Offline regression ran the actual EnterChallenge, WaitUntilOnExplorable,
WaitforMapLoad and BehaviorTree nodes under production Guardian composition
with simulated game state, for all four initial missions. A 12-second
same-ID outpost/countdown period produced no movement and one entry request;
loading, the wrong explorable map, insufficient map uptime and insufficient
player uptime all held the route. Movement occurred once after the correct
explorable instance and readiness/settle checks passed. All 16 checks passed.
Strict Pyright, Black and Ruff also passed. Live mission-entry confirmation
remains pending; follower shared-map data alone cannot prove instance type.

## GNW wreckage/armor correction, 2026-11-27

User observation: only one armor piece collected; at one witnessed stop the
party reached Wreckage without using it, then attempted an item allocated
to another character. Current GNW recipe and old Guardian both use broad
nearest-gadget/item operations. The recipe has four gadget/item pairs after
West Patrol, East Patrol, North Patrol and To Bonfire, with no inventory
proof of armor collection.

References: the local ModelID enum names the four armor models (Cuisse 2113,
Greaves 2114, Crest 2115, Pauldron 2116). The
[mission walkthrough](https://wiki.guildwars.com/wiki/The_Great_Northern_Wall)
describes Crest, Cuisse, Greaves and Pauldron in route order; the
[Wreckage page](https://wiki.guildwars.com/wiki/Wreckage) identifies the four
quest-item drops. Route approach coordinates are taken from the current
recipe endpoints, not invented gadget IDs or offsets. Exact live anchor and
drop behavior remains to be verified.

Only the new Guardian script changes: replace those four pairs at composition
time with named armor-collection subtrees. Verify the expected recipe layout
before replacing it; fail construction if it changes. Resolve a decoded-name
Wreckage within 700 units of that stop's authored approach point, then pass
the observed gadget ID and location to existing
BT.Agents.MoveAndInteractWithGadget. This name check currently expects the
English display name Wreckage; an undecoded/different name does not fall back
to an arbitrary gadget.

Use existing BT.Items.PickupGroundItemByModelID for the exact piece, within
900 units. Its owner filter accepts the local player or unassigned items,
excluding another account's allocation. Require the exact model in the
leader's inventory after pickup; ground-agent disappearance alone is not
success. Already-carried exact pieces can skip their collection subtree.
Require all four distinct models before visiting Kilnn and wait for the
local bonus-completion flag before continuing toward the Charr route.
No generic bonus pickup pairs remain in Guardian's compiled GNW flow.

Offline tests used real BehaviorTree nodes plus the actual gadget interaction
and model/ownership-filtered pickup implementations. All four pieces passed:
delayed name decoding waits; a closer unrelated chest and distant Wreckage
are ignored; the verified Wreckage is interacted with; closer unrelated loot
and a matching item reserved for another player are ignored; the correct
piece reaches inventory. Negative checks rejected a missing distinct model
and disappearance without inventory gain. Already-owned pieces skip cleanly.
Production recipe composition contains four replacements and the all-four/
bonus-turn-in gates; a changed pair layout is rejected. Strict Pyright,
Black, Ruff and syntax checks passed. Game state was simulated, so this does
not establish live GNW bonus success or how armor allocated to a follower
should be recovered if the leader never becomes eligible to pick it up.

## Combat movement and GNW cinematic correction, 2026-11-27

Runtime evidence: the supplied console screenshot shows a Move timeout at
12:37:05 after 15003 ms, path_index=1, target=(-5707, 14442), with
paused_total=0. Guardian then reports North Patrol failed and dispatches
Resign to three recipients and locally. This is an automatic attempt-recovery
resign before the scouting cinematic, not evidence of a client crash. The
user reports combat at that point; the screenshot proves that movement did
not record a pause, but does not establish why HeroAI's combat flag was absent.

Current MoveAndKillPath does not expose the underlying Move timeout or its
nearby-enemy pause option on the initial approach. The Guardian script now
composes public Move / ClearEnemiesInArea / Move helpers for kill routes.
Both moves use the existing nearby-enemy gate, a 500 ms combat-release window
and a 60-second active movement budget. Nearby enemies hold movement and its
timeout even if COMBAT_ACTIVE is false. The enclosing configured attempt
limit remains the bound for an unresolved fight. All four initial mission
recipes construct with this composition; the compiler and recipes are unchanged.

Migration omission: the old Guardian FSM explicitly leaves the scouting
route on cinematic entry, then runs back using FollowPath. The modular JSON
has no corresponding cinematic handoff and marks Return to Start as kill.
Reusing that recipe without comparing these transitions omitted required
GNW behavior in the initial BT implementation.

Guardian now records cinematic entry during Defend the Wall, holds runtime
ticks during GNW cinematics, and excludes their observed duration from the
attempt time limit. A reactive ChoiceNode retires the old scouting movement
after cinematic entry, including when playback ended before the next planner
tick. It requires the observed cinematic and a loaded GNW explorable before
continuing. It respects the user's existing skip setting: no forced skip is
sent. Watching and manual/automatic skipping follow the same continuation.

Return to Start compiles as move with pause_on_combat=False. The owning
BottingTree's public controls disable the leader's combat and looting for
the escape, retaining HeroAI/follower support. Follower combat settings are
not changed. The next attempt/mission creates a fresh runtime. A completed
return to outpost 29 bypasses a captain interaction left pending by the
final cinematic. No core, native/DLL, compiler or JSON changes were made.

Offline regression used the actual Guardian methods, BehaviorTree nodes and
Move execution/timeout watchers with simulated game bindings. A nearby enemy
held movement for 80 seconds with COMBAT_ACTIVE=False and no timeout or move
command; movement completed after the enemy disappeared. A 180-second watched
cinematic and a 0.2-second skipped cinematic held ticks, retired scouting,
waited through loading and started escape once with combat/looting disabled.
Route completion before cinematic entry waited correctly, and the final
outpost bypassed stale captain interaction. Strict Pyright, Black, Ruff and
syntax checks passed. Collision/navmesh and game entities were simulated;
live injected GNW continuation and full-party completion remain unverified.

## Step diagnostics and opening NPC approach, 2026-11-27

The next supplied screenshot shows a 15:15:51 movement timeout near
Captain Calhaan, target approximately (4998, -12106), followed by Guardian's
generic interact 5 failure and normal resign recovery. Current compiler
composition first selects the nearest NPC, moves within 150 units of its
coordinates with default obstacle avoidance, then interacts. Circling due
to that final approach is consistent with the user observation; the precise
live obstacle/avoidance decision is unresolved from the cropped screenshot.

The new Guardian script now logs START and DONE for each compiled step and
the final reward verification, using recipe step numbers, readable labels,
map, position and selected target ID/name. Completion includes elapsed wall
time; failure includes the same context and elapsed time without claiming
step completion. Armor collection logs name the distinct piece and encompass
its pickup. Original recipe numbering is retained, so a combined armor pair
skips the replaced pickup's separate number. These are transition logs, not
per-frame output. DONE reports helper completion; it does not add proof of
game outcomes beyond each step's existing checks.

GNW's opening interaction uses public BT.Agents.TargetAndInteract within
700 units after To Gate, preserving its post-interaction wait. This sends
the game's interaction request without a separate autopath move into the
NPC's collision space. The expected opening recipe position, NPC target
and preceding route are checked before applying the substitution. Other
NPC interactions retain their existing composition.

Offline checks ran the actual NPC selection/interaction helpers and Guardian
opening composition: Calhaan selected, one interaction, no separate movement,
one START and one DONE with target context. A pending step held for 100 ticks
without repeated logs; failure retained its readable step and diagnostics
without emitting DONE. Previous combat/cinematic regressions passed again.
Strict Pyright, Black, Ruff and syntax checks passed. Game bindings were
simulated; Calhaan's live final approach and gate opening remain unverified.

## Latest mixed-run log and Totem comparison, 2026-11-27

The supplied pasted log contains several attempts. In the latest attempt,
15:26:09-15:26:11 shows agent 17 identified as Captain Calhaan, interaction
dispatched and step 5 completed. At 15:26:28, step 6 Through Wall fails:
current_pos=(6101, -10250), destination=(3830, -6054), autopath returns zero
points, no move issued for that leg, then Guardian resigns through normal
attempt recovery. Thus this failure is neither the previous NPC approach
timeout nor a cinematic failure. The zero-point result is verified; its
underlying native/Python pathfinding cause remains unresolved.

Direct source comparison: Totem Axe uses Apo wrappers for Move/MoveDirect.
Its Move delegates to the same core MovePath/Move/AutoPathing surface; it
does not provide special empty-path recovery for ordinary Move. It uses
MoveDirect at authored bridge sections. It also uses a named repeating farm
planner and AutoReturnOnDefeat, unlike Guardian's bounded mission queue and
explicit recovery. Copying that whole lifecycle would change agreed retry
and mission-completion behavior rather than fix this movement failure.

The original Guardian GNW CoordinateList_2 exactly matches the JSON Through
Wall points and is consumed by FollowPath, with no inter-point route
generation. The BT migration added that dependency by treating authored
waypoints as pathfinder destinations. GNW combat routes and the final escape
now supply their authored points through Move.path_points_override, the same
existing runtime entry used by MoveDirect. Combat/enemy gates, bounded active
movement, obstacle avoidance, step logs and cinematic handoff remain in place.
Other missions retain their current autopath composition. A startup log
explicitly identifies GNW authored/direct routing. No core changes were made.

Offline regression uses the exact failing start/destination with an empty
route planner: the real Move executor follows the supplied destination
without calling that planner. Prior combat, cinematic and all-four-mission
construction checks passed. Strict typing, formatting/lint and syntax passed.
Game movement and collision geometry remain simulated; successful live
traversal of the authored legs is not yet established.

Older entries show a separate 12:57:31 Cuisse pickup timeout and 120-second
recovery timeouts. This routing correction does not establish fixes for
those older failures. Gadget identity was resolved, but the log does not
show a successful Cuisse pickup/leader inventory gain. Totem has no quest
Wreckage/armor collection flow to copy for that interaction.

## GNW lever selection correction, 2026-11-27

New runtime log: Through Wall completes at 15:41:51 near (-3649, 4021).
The following generic gadget interaction fails immediately, elapsed=0.0s,
target=0, with no interaction dispatch. Movement had observed gadget 10 as
an obstacle nearby. This proves a pre-interaction failure, not a lever
activation followed by a failed gate. Why the generic selector did not
obtain a target is unresolved; that selector has no candidate diagnostics.

Guardian now replaces only the gadget step immediately following Through
Wall with a named lever subtree. It searches within 700 units of the
authored final approach coordinate, waits up to 30 seconds for decoded
English name Lever and a positive observed gadget ID, then uses public
MoveAndInteractWithGadget with that ID/anchor, local-only, one activation,
and a 30-second interaction timeout. Candidate agent/gadget IDs, names and
anchor distances are logged every five seconds while unresolved. No fallback
to an arbitrary nearest gadget is used. A post-interaction settle wait is
retained. The lever name/anchor remain subject to live verification; helper
completion means dispatch completed, not a new proof that the gate is open.

Offline regression used real BehaviorTree and gadget-helper code: delayed
name decoding waits, a closer Gate and distant Lever are ignored, the
identified local lever is activated exactly once, and missing/undecoded
identity fails at the bounded search timeout without interaction. Diagnostics
are throttled. Direct-route/combat/cinematic and four-mission construction
regressions passed again. Strict Pyright, Black, Ruff and syntax checks
passed. No core, compiler, recipe or DLL change was made.

## Main client GNW loading crash, 2026-11-27 15:45:55

User reports the leader in D:\Guild Wars crashed while loading GNW.
The matching report is
`D:\Guild Wars\crashes\py4gw-20261127-154555\py4gw-20261127-154555.json`.
It records a Guild Wars engine breakpoint, exception 0x80000003, address
0x00287C3B, build 39167, assertion `m_queueFlushing == GR_QUEUES` in
GrDev.cpp:998. The injection log's last map-related entry is 15:45:53;
there is no accompanying Python traceback or actionable crash stack.
Only the JSON sidecar exists; its named stack/gwtext supplementary files
and a dump are absent. Windows CrashDumps contains older Gw dumps, none
matching this event.

The 12:26:26 report from the same main client has the same assertion,
address, game build and last-callback context. Thus this signature predates
the later GNW lever correction. Context says Main.Update[16/17], Travel On
Character Load; it is not a stack and does not establish that callback as
the caller of the failing graphics operation. Native RE notes identify
this assertion with graphics command-queue flush state, but those historical
notes do not identify this crash's caller or prove a specific overlay caused it.

The repository DLL SHA-256 still matches the item-name repair candidate:
53cb00b795edf9a1baf6d60eede391103f3c1439d5d52da784921925b39d9a59.
The new report's truncated module list does not prove which DLL image the
crashing process loaded. This assertion differs from the earlier startup
KickAllHeroes access violation. The current native world-render source has
loaded-map guards; their presence alone cannot establish deployed behavior
or rule out a transition race.

Current native CrashHandler defaults dump generation off and its
ShouldWriteDumpForSource permits panic/seh only, excluding gw_engine.
Merely enabling its dump flag would therefore not capture this engine
assertion. Further attribution needs a matching native stack/dump captured
at the assertion, for example through a debugger. No speculative Guardian,
core, listener, rendering setting or DLL change was made for this report.

## Fort Ranik correction, 2026-11-27

The user subsequently reported GNW worked perfectly. This is a user-reported
successful run; its mode, party composition and native crash attribution are
not established by that statement. The user then requested Fort Ranik be
corrected before further mission testing.

Sources compared: original Legendary Guardian.py FortRanik coordinate lists
and FSM; json/modular/missions/prophecies/fort_ranik.json; current BT helpers;
and D:\GWBOTS\ZaishenRunner\ZaishenRunner\Missions\FortRanik.au3. The AU3
source identifies NPC models Armin 2156, Deeter 2153 and Lormar 2155, bonus
objective 268, repair objectives 265/267/266, Wrecked Catapult gadget 1782,
and first/second trebuchet levers 1790/1791 with their anchors. No AU3 code
is executed or imported. Current native quest bindings independently use
objective.type bit 0x2 for completion; the existing WorldContext accessor
exposes the corresponding mission_objectives list. The widget adds no memory
layout, raw pointer, native binding or core API.

Changes are confined to the new Guardian script and this record:

- Follow all Fort authored routes directly, retaining the original JSON
  coordinates. Use the source's 1200-unit nearby-enemy/fighting radius rather
  than clearing 2500 units around every point.
- Identify each NPC by model and proximity to its authored anchor. Use the
  existing InteractAgent helper for the final game-controlled approach.
  Require Armin's bonus objective to appear, Deeter's bonus objective to
  complete, and Lormar's first repair objective to appear. Four finite talk
  attempts use fresh, bounded objective waits; failure is not treated as
  success or silently skipped as in parts of the AU3 runner.
- Resolve each repair part by its decoded English name, source-catapult
  location and local/unassigned ownership; determine its model through the
  owning ItemCache. Open the specified catapult once using the existing
  gadget helper, then use the existing model-filtered pickup helper.
  Restraining Bolt, Release Lever and Arming Crank must each be acknowledged
  by their own completed objective after returning to Lormar. Pickup-helper
  success alone is not proof of delivery. Unexpected items/foreign allocation
  are ignored; missing named drops generate throttled diagnostics.
- Suspend only the leader's automatic looting from collection through the
  verified delivery. Restore its exact previous value after delivery and on
  stop/recovery. Follower looting settings are not altered.
- Replace each former generic three-gadget sequence with one load and one
  fire activation on its specified lever, separated by 10 seconds. The first
  trebuchet requires all three repair objectives complete before activation.
  Leader-only activation works in both solo and full-player multibox mode.
  The optional AU3 Hard Mode hero-lure optimization is not ported; no lure
  hero is added to a full-player party.
- Hold Fort planner/runtime ticks through watched or skipped cinematics.
  Exclude observed cinematic time from both mission and Fort objective-wait
  budgets. Destination outpost 135 preempts pending Fort steps so a mission
  ending during a route does not run stale movement/interactions there.
  The existing final all-participant mission/bonus checks still decide success.
- Give replaced steps meaningful names and validate their expected recipe
  layout, rejecting duplicates or changed interaction sequences during build.

Offline verification used actual Guardian, BehaviorTree, NPC/gadget/pickup
helpers and timed waits with simulated game bindings. It checked objective
completion bit/invalid-map guards; model/anchor-specific NPC selection;
all three named/owned collections and acknowledged deliveries; missing bonus
acknowledgement failing after four talks; foreign-only drops rejected;
exactly two activations per lever at least 10 seconds apart; no firing before
repair; prior looting restoration on stop, including an originally disabled
state; long watched/quick skipped cinematics; early destination preemption;
and rejection of a changed part sequence. All Fort recipe interactions are
replaced, and all direct route coordinates match the original Guardian.
GNW combat/direct-route/cinematic regressions passed again. Strict Pyright,
Black, Ruff and syntax checks passed on the changed script.

Live validation remains required: NPC/gadget/objective IDs against the running
build, English part-name decoding, actual source drops and delivery, full-party
bonus credit, both load/fire sequences, solo/HM behavior without the optional
lure, and final outpost arrival. The broader native rendering assertion is
not addressed or declared fixed by this Python mission correction. Surmia
and Nolani remain pending their mission-specific corrections.

## GNW and Fort Ranik consolidation, 2026-11-30

Status: implemented; offline-verified, live injected-client validation pending.
Owner: `Widgets/Automation/Bots/Missions/Legendary Guardian BT.py`; route data
remains in the two Prophecies JSON recipes. The active checkout is now
`D:\GWBOTS\PyRefMine\Py4GW_Reforged`, on the user's committed `81af8639`
baseline. Earlier source-path references above are historical provenance.

Compared the updated local `D:\GWBOTS\leggau\ZaishenRunner\Missions` GNW
and Fort Ranik scripts, then consolidated both into the existing BT runner.
No AutoIt runtime, core API, native binding, shared-memory layout, settings
schema, or additional account-selection policy was introduced.

GNW now verifies passage after named Calhaan/lever interactions with up to
four local attempts; joins recorded routes at the nearest waypoint after gate
checks; retries armor collection while accepting an existing matching ground
drop; still requires all four inventory models; and replaces fixed Kilnn
clicks with named, objective-verified hand-in attempts. Historical reward bits
alone no longer satisfy that hand-in. Hard Mode gets the bounded Grawl/gargoyle
wait. Scouting accepts the current scout/run objectives if a cinematic event
falls between frames, cancels the old move order, and bounds the fallback
trigger approach. The recorded retreat replaces the older sparse route, with
an explicit raised-walkway/bridge check, a plane-14 fallback only after detected
northward reversal, a bounded devourer stop, and conditional hero rear guard.
The plane number is recorded AU3 reference data, not a newly inferred memory
layout; its live behavior remains to be verified against this DLL/client.

Fort now guards Armin during the approach and initial talk, fails the attempt
if his death is observed before securing the bonus, and bounds his defence.
Its reactive movement lets existing HeroAI fight, detects distant fights with
no count/health/distance progress for 30 seconds, and stops those foes pinning
the route. The boss is not silently added to the skipped-foe set. Parts retain
name/model/ownership filtering and require held-item evidence before return;
collection is retried locally, existing ground drops are reused, and every
hand-in still requires its own completed objective. The holding check uses the
existing Agent.IsHoldingItem public API, not a new bundle-pointer reader.

The first trebuchet waits eight seconds after repair, makes up to four pulls
with 14-second observation windows, and verifies a substantial enemy-count
reduction in its recorded blast area. With no initial foes, two pulls suffice.
Unverified firing fails the attempt instead of claiming the shot worked. The
second trebuchet uses only an available last hero in HM, waits for a group in
the blast area or a bounded lure timeout, fires, and releases its flag. A full
player party does not gain a hero. Existing user flags are left alone; only
flags created by this mission are released on completion/stop/recovery. The
recorded west-side boss approach and a bounded Torch Spitfur finish replace
the former short final path followed by a map wait.

These checks supplement the existing final destination and all-participant
mission/bonus verification. Compared with AU3, required bonus/shot failures
enter the existing bounded retry/recovery path rather than continuing as if
verified. Surmia and Nolani remain outside this consolidation.

Verification command: `python tests/automation/test_guardian_mission_mechanics.py`.
The harness executes the actual Guardian and BehaviorTree node definitions,
replacing only injected bindings and external action helpers. It makes no
live client calls. Regressions cover gate passage failures, missing current
bonus acknowledgement, missed cinematic events, raised walkway recovery and
its timeout, Armin protection/death, stalled distant fights, repair prerequisites,
shot retry/timing/failure, player-only parties, owned-flag cleanup, verified
pickup versus ground disappearance, completed-part skipping, boss death and
bounded missing-boss waits, and construction of both full recipe planners.
Final verification: all 20 offline regressions passed. Strict Pyright on the
runner and test harness reported zero errors/warnings. Black check passed;
Ruff checks E4/E7/E9/F/B passed using the project configuration. Syntax, both
JSON recipes, unique route names and Git whitespace checks passed. No live
NM/HM or solo/multibox success is claimed by these checks.

Reference SHA-256 (`GreatNorthernWall.au3`): `b9963d956c191f523711365822aa6cdec0305482625d4a764679a428770f4d54`.

Reference SHA-256 (`FortRanik.au3`): `ab69d8f388e1ca257746ca3c8ab905c0261c762b7e328f8efc526ce71fcb5fa1`.

## Fort Ranik visible-part name correction, 2026-11-30

The user's live screenshot shows a ground item labelled `Salvaged Restraining
Bolt` while the runner repeatedly waits for an eligible named drop. The filter
required the shorthand `Restraining Bolt`; the owning ItemCache also preserves
item colour markup in returned names. This explains why a visible part can be
rejected before the pickup helper is called. The original fixture used the same
shorthand and did not reproduce that display-name boundary.

The mission filter now reuses `ImGui.strip_markdown`, normalizes whitespace and
case, and accepts either the exact shorthand or its `Salvaged ` prefix form.
The compatibility rule applies to all three parts; only the Bolt's live label
is established by this screenshot. Source anchor, ownership, positive model ID,
held-item evidence and completed delivery-objective checks remain required.
No ItemCache, decoding, native, or persistence implementation was changed.

The fixture now returns the colour-tagged salvaged Bolt name. Additional
regressions exercise prefixed colour-tagged names for all three parts and
rejection of a foreign allocation. All 22 offline regressions passed; strict
Pyright reports zero errors/warnings on the runner and harness; Black,
focused Ruff E4/E7/E9/F/B, syntax and Git whitespace checks passed. Actual
post-fix pickup and hand-in still require a new live Fort Ranik run.

## Replaying completed missions for testing, 2026-11-30

A live screenshot shows GNW skipped because every participant already holds
mission and bonus credit. Added `Replay completed missions (testing)` beside
Hard Mode. It defaults off and persists as `Run/replay_completed` through the
existing account-scoped Settings document. Enabling it bypasses only the
all-participant historical-reward skip; outpost access, party preparation,
mission execution, current objective checks, final destination, reward-state
verification, failure retries and their budget remain in effect.

The existing `Retries after first attempt` setting still governs failed runs.
Replay does not loop successful missions automatically. Select only GNW and
enable replay to repeat the mission for live validation. Start from an outpost.
For a mission whose rewards were already earned, progress/result text labels
it a replay and explicitly states that reward credit was pre-existing. It
must not present historical reward bits as newly earned credit.

Offline regressions cover the unchanged default skip, completed GNW reaching
a fresh mission build, persistence through Settings, and honest replay result
text. The suite now has 26 cases. Final strict typing, formatting, focused
lint and whitespace results are reported with the change. Live GNW replay
and mission completion still require client testing.

## GNW opening Calhaan approach correction, 2026-11-30

Status: superseded by the NPC-owned approach correction below; retained as history.

The user's live screenshot shows step 5, the opening Calhaan interaction,
while the party moves away. A follow-up inspector reports Calhaan at
(4986.84, -12152.93); the runtime step log's (5265, -12140) is the player
position, approximately 278 units away. The coarse reference NPC anchor
(5008, -12094) is approximately 63 units from the inspected NPC and is used
only for candidate filtering. No 300-unit correction to the NPC anchor is
justified by those two different coordinate owners.

`BT.Player.InteractAgent` acknowledges dispatch and waits only 350 ms; it
does not prove arrival or dialogue completion. The following passage check
could therefore cancel the NPC approach. This is a source-confirmed
sequencing risk consistent with the screenshot, not an observed packet trace.
Opening/ending Calhaan interactions now resolve the model near its coarse
anchor, move directly to the NPC's live coordinates with tolerance 100,
verify actual distance at most 150, explicitly target and interact, and wait
three seconds before checking the effect. Diagnostics distinguish NPC and
player positions and report their separation. The per-instance agent ID is
resolved each attempt; inspector ID 17 is not hard-coded.

The opening passage walk reads the authored Through Wall prefix through the
first gate anchor from the existing JSON recipe rather than duplicating route
coordinates in the widget. Failure to reach Calhaan or pass the gate remains
bounded by local talk retries. No quest-accept/dialog ID was guessed.

Regressions start at the reported player/NPC coordinates, require approach
and target selection before interaction, require three seconds before gate
movement, and reject a simulated successful move when the player never
actually reaches talking distance. The suite contains 28 cases; strict typing,
formatting, focused lint and whitespace checks are reported with the change.
Live opening conversation and passage still require another in-client run.

## Calhaan native interaction approach restored, 2026-11-30

Status: current implementation; live validation pending.
The user reports circling Calhaan after the explicit coordinate approach.
Comparison confirms that the committed `81af8639` BT used
`TargetAndInteract(target_distance=700)` followed by its one-second recipe
wait. Its owning helper targets first and sends a player interaction; it does
not add a coordinate movement or a special HeroAI suspension.

The earlier consolidation changed that sequence, and the subsequent 100-unit
coordinate approach introduced another movement owner beside the NPC click.
The offline move fixture could teleport to an NPC position, so the previous
proximity tests did not establish that walking into a living NPC's collision
area would work in-client. The exact cause of the observed circling is not
claimed proven by those fixtures.

Removed the separate Move-to-Calhaan and its strict 150-unit pre-interaction
requirement. The runner now resolves and targets Calhaan, sends the existing
NPC interaction, passively waits for the game-owned approach, then waits
three seconds before the existing passage/ending check. Matching leggau's
`Msn_TalkToNpcOnce`, the passive wait accepts 180-unit talking distance or a
stationary interaction within 400 units for three seconds. It fails after a
bounded wait if still distant. No coordinate corrections, runtime agent ID,
new dialogue ID, new core wrapper, or guessed quest acceptance is added.
The named-NPC resolution and verified gate-passage retries are retained;
this restores the native-interaction-first behavior, not every detail of the
original nearest-NPC implementation or leggau's distant unsticking fallback.

New regressions assert that NPC interaction is sent from the screenshot's
starting position before any coordinate movement, that a settled interaction
278 units away does not cause coordinate chasing, that a distant unresolved
interaction retries without a gate walk, and that the existing wait precedes
gate movement. The suite has 29 tests. Strict type, format, focused lint,
syntax and whitespace results are reported with this correction. Another
in-client GNW start is needed to confirm the circling has stopped.

## GNW Wreckage anchor regression correction, 2026-11-30

The user's screenshot shows the Crest collection waiting after West Patrol,
with the player at (-10656, 6119). Consolidation changed that route's endpoint
from the previously working (-11310, 6711) to the recorded AU3 route endpoint
(-10768, 6205). The latter is about 790 units from the reference Crest Wreckage
(-11343, 6726), outside the widget's 700-unit gadget search. The builder still
used the route endpoint as its search anchor. AU3 separates its route endpoint
from `g_a_MsnGwPieces` and walks/interacts at the latter. The BT integration
missed that boundary; the offline route-build test did not execute collection
from the newly shortened route endpoint.

ArmorStop now owns the explicit source Wreckage anchor separately from its
route name and item model. The builder uses those four source anchors for
Crest, Cuisse, Greaves and Pauldron. The existing gadget interaction helper
retains final-approach ownership; no expanded global search, guessed model,
NPC coordinate chasing or unrelated route rollback was introduced. Collection
status now logs both the Wreckage search anchor and player position.

A regression constructs the actual GNW planner, executes each of its four
armor collection nodes with the real recorded route and Wreckage anchors,
and checks that the correct source anchor is passed to gadget interaction
and the distinct inventory model is verified. The Crest case reproduces the
reported player position and explicitly checks the old endpoint/anchor gap
exceeds 700. The suite has 30 tests; strict typing, formatting, focused lint
and whitespace results are reported with the correction. Actual post-fix
Wreckage interaction and bonus completion still require live validation.

## GNW North Patrol bridge route correction, 2026-11-30

The user's live screenshot is at North Patrol, after successful Crest/Cuisse
collection and the new Hold before brawl leg. The log puts the party around
(-5338, 8830), under a bridge. The post-cinematic retreat helper has not run
at this point; its plane-14 fallback is not evidence about this different
patrol crossing.

Consolidation replaced the working East/North Patrol coordinates with AU3
recorded waypoints and inserted a hold leg ending near (-5213, 9131). A
recorded 2D waypoint on or near a raised crossing is not interchangeable with
a ground-level destination in our BT movement helper. The screenshot is live
evidence that the substituted route does not work for this runtime. No
particular movement plane for this patrol crossing has been established.

Restored East Patrol and North Patrol coordinates exactly from the committed
`81af8639` BT recipe, which the user reports worked last week. Removed the
added hold route and its HM brawl-wait branch/helper. The known working East
Patrol already takes a different approach through the area before returning
to the Cuisse pickup. Separate Wreckage anchors, pickup verification, Calhaan
native interaction, replay mode and other mission mechanics remain intact.
The retreat bridge routine is not changed by this patrol correction.

Verification compares both restored waypoint arrays with the committed
baseline, parses the recipe, builds the actual GNW planner through the existing
offline regressions, and checks strict types, formatting, focused lint and
whitespace. Ground/bridge layer traversal still needs an in-client run; the
offline bindings do not simulate terrain collision or movement planes.
This correction supersedes the earlier brawl-hold/patrol-route port described
in the consolidation section.

## Guardian Settings and optional consumables, 2026-11-30

**Status:** Implemented and verified offline; injected UI and consumption
still require client validation. Owner: the Guardian widget. No native,
shared-memory, core-library, or mission-route changes belong to this change.

The main window now keeps mission selection, the current core mode summary,
run controls, progress and history. Settings opens a separate window with
Core Settings and Cons tabs. Core Settings contains Hard Mode, multibox,
rerunning completed missions, failure retries, attempt timeout and solo hero
configuration. Existing Run and Missions keys retain their Settings account
owner and defaults. The open/closed window state is session-local. The window
can render while the main window is collapsed; settings are locked during an
active queue. Rendering only edits configuration or requests controller actions.

Cons adds four saved booleans under the Cons section of the same account
settings document: use_consets, use_compass, use_rations, allow_single_use.
All default false. Consets means Essence of Celerity, Grail of Might and Armor
of Salvation together, using the existing consumable_specs("conset") effect
names and BT.Items.UseConsumable effect/inventory checks. The entry pass runs
after the recipe's explorable/map-load checks. A named AddServiceTree service
maintains missing conset effects on a ten-second check interval during normal
route steps, with one-second item aftercasts. It is not registered for recovery
or when consets are disabled. Interactions, held bundles, loading, dead player,
cinematics, GNW scouting and retreat suppress upkeep; stop/verification disable
it as well. Missing items are optional and skipped by the existing helper.

Verified model ownership is enums_src/Model_enums.py: Bird's Eye Compass
38614, Stalker's Ration 38613, infinite Compass 38616 and infinite Ration 38615.
No effect-ID mapping for these four items was established in current owning
source. They are therefore attempted once per mission entry, including a new
retry, with an explicit per-attempt guard against behavior-tree reset/reentry.
Infinite inventory items are preferred. Finite items require allow_single_use
as well as their individual item toggle. There is no guessed effect duration,
cooldown or repeated mid-mission renewal. Dispatch is an attempt, not runtime
proof of an applied effect; an unavailable infinite item is not automatically
followed by spending a finite item. Use this setting with that limit in mind.

These controls use only the running leader's inventory. The existing generic
ConsumableService also dispatches PCon commands to party accounts, so it is
not used here: broadcasting a party-wide conset from every follower would
spend redundant items. Local item helpers remain the consumption owner; the
widget owns selection and scheduling, and does not introduce another shared
consumable protocol. Followers' independently configured consumable automation
is outside this widget's ownership.

The offline suite now has 38 cases. New checks execute the actual
UseConsumable node, current model constants and conset specs against simulated
native bindings: saved options/defaults, infinite preference, finite opt-in,
once-per-entry after node restart, fresh-attempt reset, active-effect checks,
upkeep suspension and renewal, per-attempt service registration, entry-pass
placement, and balanced ImGui scopes with the main window collapsed. The
existing 30 mission regressions remain passing. Strict Pyright, Black,
focused Ruff and whitespace checks accompany this change. No live client was
controlled: visual layout, actual effects, inventory consumption and follower
behavior remain in-client checks. The existing documentation map still links
this record; there are no new or moved documentation paths to index.

## Fort Ranik Release Lever client hang, 2026-11-30

Status: native deadlock identified from the retained frozen process; focused
native binding repair built and verified offline, then deployed after all
clients closed. Fresh injection and client validation remain pending. The mission recipe and Guardian pickup code were not changed.

The repeated freeze occurs during step 16/34, collecting Release Lever.
The console verifies objective 265 was complete, so the previous part was
successfully handed in. At 12:35:54 the gadget helper finds gadget 1782 at
(4460, 14979); this is the last visible message, not the actual blocked frame.
The captured leader PID 30032 is waiting inside PyItemData::RequestName while
holding the Python GIL and waiting for the game-thread queue critical section.
The game thread owns that section and waits for the GIL. Matching age-2 native
symbols and the lock's owner field identify this lock inversion.

The native RequestName binding now releases the GIL during its native-only
method. A controlled old-binding test reaches its bounded timeout; the fixed
binding passes, including ten repeated runs. The Win32 DLL builds and its PDB
identity matches. The earlier AddressSanitizer name-lifetime checks pass too.
Details, provenance, dump location and deployment status are recorded in
D:\GWBOTS\Py4GWNative\Py4GW_Reforged_Native\docs\item-name-lifetime-fix.md.
Its candidate artifacts are .artifacts/item-name-gil-fix-20261130/ in that native
checkout. The matching candidate DLL/PDB was copied into this runtime
checkout after verifying zero Gw processes, with prior files backed up and
post-copy hashes checked. No client was launched; fresh injection and live
validation must revisit this exact second catapult. Offline Guardian
mission tests do not exercise this native lock interaction.

## Surmia empty-autopath failure, 2026-12-01

The user reports a successful Fort Ranik run after deployment of the native
item-name GIL repair. This is user-reported live mission success, not an
automated verification of every difficulty or mission option.

The next screenshot identifies Ruins of Surmia, step 4/28, Path 1, despite
the preceding discussion being about Nolani. At 15:37:48 ClearEnemiesInArea
reports zero enemies around (-3241, -1427). The subsequent Move requests an
autopath to that same point, receives zero points and fails with
autopath_failed. Guardian then resigns/retries through its existing recovery.
The screenshot is evidence of path generation failure after combat, rather
than an uncleared enemy or another native client hang. It does not establish
whether the destination is geometrically reachable from the post-fight spot.

The widget already follows GNW and Fort saved route points through Move's
path_points_override. Its custom combat-route builder left Surmia using
autopath for both approach and post-clear repositioning. Surmia now opts into
the existing direct route mode too. All recipe coordinates, per-waypoint
combat clearing, nearby-enemy pause gates, local movement handling and the
60-second movement budget remain intact. No core movement/navmesh changes,
waypoint skips, AU3 route replacement or Nolani changes were made.

An offline regression builds the actual Surmia planner with a movement boundary
that fails any autopath request, executes Path 1, and verifies the reported
coordinate is retained, the full route order is preserved and movement stays
bounded with combat pauses. All 39 offline tests pass. Strict typing,
formatting, focused lint and whitespace checks accompany the change. These
checks do not simulate game collision, raised crossings, closed gates or
native path following. The exact Surmia section needs a live rerun; its later
bonus/escort mechanics and Nolani remain pending mission-specific review.

## Surmia ending interrupts remaining recipe steps, 2026-12-01

The user reports a successful Surmia run except that steps 26 onward appeared
to continue after mission completion. The screenshot confirms the lever step
25 completed and Path 8 (26/28) began on map 30, then the user stopped it.
It does not itself show the destination transition or later steps executing.
The authored final route remains necessary if the mission has not yet ended.

Unlike Fort's guarded segments, Surmia's route and interactions previously
continued unconditionally. Guardian now wraps every Surmia step after entry
in a reactive destination-outpost check, including its START/DONE logging.
When Nolani Academy outpost (32) loads, the currently running recipe step is
interrupted and subsequent mission actions/map waits are skipped. The guard
requires ready map/player/party state, outpost type and the exact destination;
map ID alone or returning to Surmia outpost does not qualify. Setup and entry
remain outside the guard so starting in Nolani cannot skip the mission.

Surmia now also uses the existing cinematic pause/resume accounting used for
GNW/Fort: no route ticks during playback, and playback is excluded from the
attempt budget. GNW-specific scouting and escape effects remain GNW-only.
Final step 28 intentionally still verifies mission and bonus credit for every
participant at the destination before advancing or reporting success. Path 8
and all recipe coordinates are retained for runs that still require them.

Four additional offline cases cover interruption of an already-running last
route, skipped final map-wait logging, exact destination/type checks, required
reward verification, entry ordering, and cinematic pause/budget handling.
All 43 offline cases pass, with strict typing, formatting, focused lint and
whitespace checks. The injected end-of-mission transition remains a live
verification item. No DLL or native source change is needed for this correction.

## Nolani Academy bounded mission mechanics, 2026-12-01

**Status:** Implemented and verified offline; live mission validation pending.
Owner: Guardian BT, with route metadata in the existing Nolani recipe and a
Watchman Pramas display-name entry in the existing modular target registry.
No native/DLL or unrelated mission-route coordinates were changed.

The user's screenshot shows failure after 0.6 seconds at step 5/18, the generic
NPC interaction after Path 1, near (10747, 1753), with Watchman Pramas visible.
The screenshot establishes that the generic interaction failed; it does not
establish which targeting/movement primitive returned failure. The original
recipe selected the nearest NPC and nearest ground item, without identity,
spawn polling or confirmation of a held bonus bundle.

Gameplay provenance: [Watchman Pramas](https://wiki.guildwars.com/wiki/Watchman_Pramas),
[Tome of the Fallen](https://wiki.guildwars.com/wiki/Tome_of_the_Fallen), and the
[Nolani walkthrough](https://wiki.guildwars.com/wiki/Nolani_Academy) reviewed on
2026-12-01 describe Pramas dropping the tome, its return to the pedestal, then
speaking to the Old Ascalon Spirit and staying nearby until bonus completion.
The legacy FSM at D:\GWBOTS\PyReforged\Py4GW_Reforged\Widgets\Automation\Bots\Missions\Legendary Guardian.py
supplies parity evidence for Path 3 ending on the first cinematic, followed by
Path 4. It does not supply authoritative current native IDs. Its five route
coordinate lists match the retained recipe; they were not replaced.

Implemented sequence:

- Seek Watchman Pramas by exact normalized name near the existing Path 1 end.
  Poll target availability once per second; allow three bounded talk attempts.
  Use the existing native InteractAgent helper for approach, passively wait for
  proximity, and require a named Tome drop before proceeding. No coordinate
  chasing, guessed NPC/model ID, arbitrary dialog ID or nearest-NPC fallback.
- Identify Tome of the Fallen by normalized item name, source area and eligible
  owner. Use its observed model with PickupGroundItemByModelID, then verify a
  held bundle and remember its provenance. Foreign/unrelated drops and an
  unidentified pre-existing held bundle are rejected. The pickup has three
  bounded attempts; disappearance alone is insufficient proof.
- Suspend leader looting during the bundle sequence and restore the exact prior
  setting on verified bonus completion, cancellation or failure. Conset upkeep
  already skips held bundles. No remote loot/consumable command was added.
- Identify the Tome Pedestal at the retained source anchor, require the verified
  held tome, interact and wait for both release of the bundle and appearance of
  Old Ascalon Spirit. The existing registry's encoded target names are reused
  for the pedestal/spirit, with exact decoded-name fallback.
- Speak to the spirit and stay there until fresh completion evidence: exactly
  one objective changes to complete after the delivery snapshot, or the local
  bonus bit changes from false to true. Log the observed objective delta. This
  is phase-specific inferred objective identity, not a verified hardcoded
  Nolani objective ID. Ambiguous/missing objective evidence does not satisfy a
  replay merely because historical credit exists; three dialogue attempts are
  bounded. Final all-participant mission/bonus verification is still required.
- Follow authored points directly through the existing combat route helper.
  Keep bounded movement and nearby-enemy combat pauses. Interrupt Path 3 when
  its rendezvous cinematic is observed, then require that handoff before Path
  4. Remove the redundant same-map-ID wait, which could pass before the scene.
- Pause updates during Nolani cinematics using existing time-budget accounting.
  During Paths 4/5 identify Prince Rurik, prioritize clearing nearby enemies,
  hold if he is lagging, and bound missing/lagging waits to 45 active seconds.
  Detect his death and fail through the existing attempt recovery. This is
  escort/defense scheduling, not automatic healing or proof of HM survivability.
- Reuse the Surmia destination guard for all post-entry Nolani steps: a ready
  destination outpost interrupts the active action and skips leftover steps.
  Startup remains outside it; reward verification remains outside the shortcut.

Recipe names now identify the custom mission mechanics. One redundant map-wait
step was removed, so the widget displays 17 steps including final verification.
The plain modular runner does not acquire Guardian's custom semantics merely
from these descriptive names; this record describes Guardian BT execution.
The registry also needed explicit flat/nested tuple casts to pass strict typing;
its runtime normalization/coercion behavior is preserved. Formatting there was
scoped to the touched normalizer to preserve the existing registry layout.

Verification: 58 offline tests pass, including the previous 43 regressions and
15 Nolani cases covering exact/encoded target matching, native-owned NPC
approach, item ownership/identity, missing targets, held-bundle proof, delivery,
current-run vs historical credit, loot-state restoration, Rurik wait/death/
defense, actual cinematic flagging, bounded handoff waits, guarded ending and
planner wiring. Tests execute the actual Guardian/BehaviorTree nodes against
simulated injected helpers. Strict Pyright reports zero errors/warnings across
the changed Python; Black, focused Ruff and whitespace checks accompany the
change. JSON parsing and route-coordinate comparison with the committed recipe
also verify the data edit. There are no new documentation paths to index.

Runtime limits: the screenshot provides an English client, and Pramas, Rurik
and the tome currently depend on decoded English names because verified IDs or
encoded names for those targets were not found. The old pedestal/spirit
encoded definitions are source provenance, not live proof in this client.
The rendezvous gate requires observing its cinematic; missing it fails boundedly
rather than inferring a phase transition from map ID 32. Live dialogue timing,
objective deltas, physical gate traversal and Rurik survival still need a run.

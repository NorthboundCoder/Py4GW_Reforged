# ZaishenRunner Coverage Compared With Py4GW

Status: current source inventory; not runtime-verified
Date: 2026-11-25
Scope: mission scripts, vanquish routes, bounties, dungeons, and map integration
Authority: local source, registries, dispatcher inspection, and Python AST inspection

Coverage clarification, 2026-11-27: the initial Py4GW mission comparison
below counted standalone scripts and omitted modular JSON recipes. Review
found 20 Prophecies, 16 Nightfall and 11 EotN modular mission recipes;
these are data/implementation candidates, not verified completion counts.
See `behavior-trees/legendary-guardian-bt-plan.md` for the current source
review and proposed integration. The standalone dispatcher findings remain
valid within their narrower scope.

## Sources and limits

External source: `D:\GWBOTS\leggau\ZaishenRunner`, origin
`https://github.com/reggiereg212/ZaishenRunner.git`, local HEAD `58fd934`
(2026-11-24, first community release). Read-only inspection: no fetch, bot
execution, download, attachment, or external source modification.

Py4GW comparison uses the current working tree of
`D:\GWBOTS\PyReforged\Py4GW_Reforged`, including existing local changes.
Counts indicate source implementation/data presence, not runtime success,
bonus parity, build compatibility, or reliable completion. External README
claims are distinguished from implemented support below.

## Story missions

ZaishenRunner's `LegendaryGuardian/app/LG_Data.au3` lists 69 story missions
and nine dungeons. `Missions/Missions.au3` registers and dispatches 54 story
missions; every dispatched function has a definition in the mission sources.
Its `g_s_MsnWorking` lists 45 author-reported live completions. Those reports
were not independently reproduced here; mode-specific success is not proven.

| Campaign | Listed story missions | AU3 scripted | AU3 author-labelled working | Py4GW implementations found |
|---|---|---|---|---|
| Prophecies | 25 | 14 | 9 | 10 in Legendary Guardian |
| Factions | 13 | 13 | 12 | 0 dedicated story implementations found |
| Nightfall | 20 | 19 | 16 | 2 specialised standalone scripts |
| Eye of the North | 11 | 8 | 8 | No equivalent story runner found; dungeon bots counted separately |
| Total | 69 | 54 | 45 | 12 distinct mission implementations, with different workflows |

Py4GW owner: `Widgets/Automation/Bots/Missions/Legendary Guardian.py`.
Its UI has 68 mission radio entries, but its state machines and `main()`
dispatcher implement only the first ten Prophecies missions: The Great
Northern Wall, Fort Ranik, Ruins of Surmia, Nolani Academy, Borlis Pass,
The Frost Gate, Gates of Kryta, D'Alessio Seaboard, Divinity Coast, The Wilds.
Menu entries and stored coordinates do not establish executable coverage.

Additional owners under `Widgets/Automation/Bots/Missions/NightFall/`:
`Tihark Orchard.py` is a dedicated BT Zaishen mission routine;
`Chahbek Village ZM.py` is a specialised reward/reroll routine that includes
character deletion/recreation. It is not a general-purpose Guardian runner.
No such workflow was executed during this inspection.

### Gaps in the AU3 story catalogue

- Prophecies, unscripted: The Great Northern Wall, Ruins of Surmia,
  Nolani Academy, The Frost Gate, D'Alessio Seaboard, The Wilds,
  Bloodstone Fen, Aurora Glade, Riverside Province, Iron Mines of Moladune,
  Thunderhead Keep.
- Nightfall, unscripted: Jennur's Horde.
- EotN, unscripted: The Elusive Golemancer, Destruction's Depths,
  A Time for Heroes.
- Factions: all 13 catalogue entries have scripts.

AU3 scripts not in its working list: Fort Ranik, Gates of Kryta, Sanctum Cay,
Ring of Fire, Hell's Precipice, Minister Cho's Estate, Jokanur Diggings,
Dasha Vestibule, Dzagonur Bastion. These are implemented but author-labelled
untested. Py4GW and AU3 coverage overlap only partly; AU3 is not a strict
superset of the existing Prophecies routines.

## Vanquishes

`Zaishen/app/Zaishen_Data.au3` lists 136 unique vanquish jobs. The shared
`Zaishen/Vanquish` engine and MVR's `app` copy include region route sources.
Do not count both copies as separate coverage.

Py4GW `Sources/aC_Scripts/PyQuishAI_maps` contains 142 Python files:
132 regional route files and ten EotN outpost-unlock routes. The regional
files match 131 distinct names from the AU3 vanquish catalogue after removing
punctuation/case; DeldrimorBowl occurs in two regions. Every regional file
has a nonempty route variable matching its filename.

Five AU3 catalogue areas lack matching PyQuish route files:
Bjora Marches, Grothmar Wardowns, Jaga Moraine, Sacnoth Valley, Sparkfly Swamp.
AU3 also has LionsGate as an auxiliary area file outside that catalogue.

Owners: `Widgets/Automation/Bots/Vanquish/PyQuishAI.py` and its BT variant
consume the PyQuish route directory. These counts do not prove full kills or
correct transit/quest handling. For example, ZenDaijun and BahdokCaverns route
metadata omit top-level `map_id`; the inspected FSM loader uses a default in
that case. This inventory did not establish whether all variants handle
their segmented routes equivalently.

## Bounties and dungeons

The AU3 daily catalogue contains 66 bounty entries; `Zaishen_BountySupported`
supports 38: 27 vanquish-zone plans, two distinct direct-route bosses
(Baubao Wavewrath and Chung, the Attuned), and nine dungeon bosses. Multiple
direct entry routes for Baubao do not add another supported bounty.
The GUI explicitly labels dungeon bounty runs untested.

Its nine dungeon implementations are Arachni's Haunt, Bloodstone Caves,
Bogroot Growths, Cathedral of Flames, Darkrime Delves, Frostmaw's Burrows,
Heart of the Shiverpeaks, Sepulchre of Dragrimmar, Vloxen Excavations.
`Zaishen/Dungeon/Dungeon_Run.au3` and `Missions/DungeonTeams.au3` own their
dispatch and required teams; these are ports credited to Bubbletea.

Py4GW `Sources/ZaishenBounty` has 35 route modules. AST inspection found 34
with a nonempty route variable matching the filename. In
`SlaversExileSelvetarm.py`, exported variables spell `SelveTarm` instead;
the FSM bounty loader uses exact filename-derived `getattr`, so that loader
would obtain empty route/metadata defaults for this module. Source data
exists; this is a naming incompatibility, not proof that the route is absent.

Py4GW also has dedicated dungeon bots for Bogroot Growths, Frostmaw,
Oola's Lab, Shards of Orr and Tunnels of the Forsaken, plus bounty modules
named BloodstoneCaves, CathedralOfFlames and CatacombsOfKathandrax.
Do not count those bounty modules as independently verified full dungeon
farms, or count FSM/BT variants as additional dungeons. Dedicated FoW/UW
sources exist too; AU3's supported bounty list is not equivalent elite-area
coverage. Neither project is a complete dungeon superset of the other.

## How this project uses the linked pathfinder maps

Unlike the bare engine checkout, ZaishenRunner bundles `GWPathfinder.dll`
and an AutoIt C-API caller in `API/Plugins/Pathfinder/Pathfinder_Core.au3`.
`Zaishen/Vanquish/Core/Vanquisher_PathfinderMaps.au3` prepares the data,
including unpacking and renaming through `maps-rename.txt`; extra instance
names can be hard links. Its setup documents choosing the older 2.0.1
archive because of absent archive assets and incomplete 2.0.3 exports.
No release download or binary/source equivalence was tested here.

`Vanquisher_Caravans.au3` lazily initializes the plugin when enabled and
passes live position, plane, instance type and goal to its route interface.
Movement code uses routes for stuck recovery, unreachable foes and joining
recorded routes; formation and direct-bounty code also use pathfinding.
The option defaults off. It supplements authored routes and WalkNet;
maps alone do not encode mission objectives, dialogs, bonuses or combat.
WalkNet contains 354 files in `WalkNet/net` plus recorded zone crossings.

The separately linked map checkout is not automatically selected by its
location. The bot manages maps under its bundled plugin directory.
See `pathfinding-map-data-comparison.md` for the bare engine/data findings;
the filename compatibility issue there is mitigated by this bot's explicit
preparation code, not resolved universally for arbitrary copies of the maps.

## Practical interpretation

The largest content gap for Py4GW is reusable story-mission routines and
daily orchestration across campaigns. Vanquish route-name coverage is already
close. A port would need to translate mission mechanics and lifecycle into
the current Py4GW owners; it would not inherently require replacing Py4GW's
existing pathfinder. Route comparison remains a separate unmeasured question.

To refresh the inventory, inspect the AU3 catalogue, scripted/working lists,
dispatch and function definitions; compare them with actual Py4GW dispatcher
branches and standalone routines. Parse route assignments with AST without
importing Py4GW or executing AutoIt. Compare catalogue names with route
filenames after case/punctuation normalization and inspect mismatches.

## Outbound-data inspection of the installed release, 2026-11-27

This follow-up inspected a different installation:
`D:\GWBOTS\ZaishenRunner\ZaishenRunner`. Its Update.ini records commit
`2ed071c5b936421239d89ea6894fda82d6fc6828`; the local update log reports an
update to that revision on 2026-11-27. This is release metadata, not a Git
verification of every installed file. No bot/updater was launched and no
external requests were made for this inspection. The running installation
was not modified.

Verified automatic outbound mechanism: `API/Plugins/_Plugins.au3` includes
Field Recorder; `_Extend.au3` wires initialization to its hooks, which start
the recorder when attached. `FieldRecorder_Events.au3` calls its uploader
on recorder ticks. `FieldRecorder_Token.au3` contains a nonempty upload
credential and host `gwdat-upload.ig354sell.workers.dev`. The credential is
intentionally not reproduced here.

`FieldRecorder_Upload.au3:131` sends HTTPS PUT requests to that host at
`/upload/<persistent-random-contributor-id>/<recording-filename>`. Payloads
are finished journal JSONL and agent-dump JSON files, with a plugin-build
header. Eligible files must be unchanged for a minute and at most 32 MiB;
the uploader checks for work every 30 seconds while idle. A returned HTTP
201 moves a file into `uploaded`; failures can be retried.

Recorded information includes map/district, timestamps, mode, positions,
movement/combat, NPC text/dialog choices, objectives and quest-log details,
item changes and equipment, and raw game-agent structure snapshots.
Known self/party/mercenary names are replaced with placeholders at file
write. Player chat is filtered by channel and player-typed-text markers;
agent dumps exclude other player agents. These are implemented protections,
not a guarantee against all identifying content. The stable contributor ID
links submissions, and the receiving service necessarily receives normal
connection metadata such as source IP. No explicit account-password/email
upload path was found in the inspected source; bundled native DLL behavior
was not reverse-engineered or certified.

Local corroboration: the resolved Documents folder's `GwAu3 Field Recorder`
contained one 41,862-byte agent dump in `uploaded` and one pending recording
at inspection. The uploaded dump contained 19 agent records, raw snapshots,
and a SelfSelf placeholder. Source behavior plus this artifact supports an
accepted upload, but the shared folder can be used by multiple GwAu3/BotsHub
installations; it does not uniquely attribute the upload to this release.
No packet capture or remote storage inspection was performed.

The README explicitly discloses journal uploads for debugging and documents
opting out by setting `GC_S_FR_UPLOAD_TOKEN` to an empty string. This disables
upload, not local recording, on subsequently started scripts. The token file
is included in Update.manifest: a future differing release can restore it.

The separate `Missions/Update.au3` updater defaults enabled when Auto is
absent (as in this installed Update.ini). It GETs a manifest and changed
objects from `pub-60639db2aaba4099ae5c7aedb1250d37.r2.dev`, checks SHA-256,
replaces release-managed files, and may restart the bot. No gameplay payload
is sent by those updater GETs. Manifest hashes come from the same source;
no independent release-signature verification was found in this updater.
Disable its checkbox or set `[Update] Auto=0` to prevent automatic release
replacement. This is separate from disabling Field Recorder uploads.
GitHub GET/download paths also exist for map data and the bundled GwAu3
updater. The installed `API/Core/config.ini` sets that separate GwAu3 updater
to `Enabled=0`. Code presence alone does not establish that every path ran.

Refresh this finding using the installed source/configuration, recorder
folder counts and payload field names; avoid publishing credentials,
contributor IDs, player names or complete recordings. Server ownership and
server-side retention cannot be established from these local files alone.

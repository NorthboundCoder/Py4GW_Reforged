# Pathfinding Map Data Comparison

Status: current source inspection and local dataset inventory; not runtime-verified.
Date: 2026-11-25
Scope: GwPathfinder map exports compared with Py4GW pathing ownership and coverage.

## GwPathfinder engine follow-up

Source inspected: `D:\GWBOTS\GWPathFinder\GwPathfinder`, origin
`https://github.com/GwAu3-Projects/GwPathfinder.git`, local HEAD `4f3e9f1`
(2026-10-23). This follow-up is source inspection and filename validation,
not a build, executed route test, or live-client integration.

### How it consumes the exports

`src/MapArchiveLoader.cpp` supplies JSON from a directory or RAR/RAR5 archive.
`src/MapDataRegistry.cpp` selects the source. `src/PathfinderCore.cpp` parses
the exported `points`, `vis_graph`, trapezoids, teleports, and travel metadata.
For each single-map request it attaches start/goal points to the existing
graph, searches with AStar, and returns waypoints. Caller-supplied circular
obstacles can block nodes/segments; a clearance weight can favor wider paths.
The engine does not read enemies from Guild Wars or move the player itself.

The current C interface is `FindPathWithObstacles` in
`include/PathfinderAPI.h`. It takes map ID, instance type, start/destination
coordinates and layers, obstacles, simplification spacing, and clearance
weight. Returned allocations must be released with `FreePathResult`.
These are a separate DLL's interfaces, not existing Py4GW Python methods.

`PreSearingWorldGraphViewer.html` additionally implements JavaScript
`buildMapGraph`, `findMapSequence`, and `findMultiMapPath`: it derives map
connections from travel metadata and joins per-map paths. This is viewer
logic, not a cross-map DLL export or automatic game travel. Its graph adds
reverse connections, so actual travel direction/requirements still need
validation before bot use.

### Compatibility with the linked local collection

- Default discovery first tries a developer-specific desktop directory,
  then `maps.rar` and `maps` beside the pathfinder DLL. The separately cloned
  `D:\GWBOTS\GWPathMaps\GwPathfinder-Maps\maps` is not discovered merely
  because it exists. An explicit registry initialization path is treated as
  an archive; individual files can instead be loaded through `LoadMapFromFile`.
- The suffix parser recognizes only `_Outpost.json` and `_Explorable.json`.
  In this collection, 295 and 343 filenames respectively match those suffixes;
  the remaining 388 do not, including 206 `_ExplorableZone.json` files.
  Directory scanning defaults unsupported suffixes to Outpost and overwrites
  earlier entries sharing the same map/instance key. Archive extraction uses
  exact recognized suffixes. Therefore advertised availability is not proof
  that the intended export will be selected or loaded correctly.
- A successful JSON parse is insufficient. `FindPathWithObstacles` returns
  an empty path when either points or visibility graph is empty. The inspected
  `495_GateofMadness_Explorable.json` is valid JSON with 2750 trapezoids but
  lacks both required graph sections. It cannot supply a route as-is.
- The malformed exports recorded below remain separate data problems.
  No automatic repair or safe equivalence between duplicate exports was proven.
- The README/QUICKSTART describe ZIP support and an older simple `FindPath`
  interface. Current source enables RAR/RAR5 and exposes the expanded API above;
  integration must follow the owning source/header rather than those examples.

### Implication for Py4GW

The exports and this engine are complementary: baked graph data plus route
calculation. Py4GW already owns map loading and route calculation through a
different pipeline, described below. Reusing GwPathfinder requires an explicit
adapter or engine integration, validated file selection and graph data, and
caller ownership of movement, obstacle updates, map transitions, and result
lifetimes. No integration or runtime files were changed in this follow-up.
There is no measured speed, route-quality, or stability comparison yet.

## Sources and inspection boundary

External checkout: `D:\GWBOTS\GWPathMaps\GwPathfinder-Maps`, origin
`https://github.com/GwAu3-Projects/GwPathfinder-Maps.git`, local HEAD `93bd3dd`
(2026-11-09). No external fetch, modification, or import was performed.

Py4GW owners:

- `Py4GWCoreLib/Map.py`, `Map.Pathing.GetPathingMaps`.
- `Py4GWCoreLib/native_src/context/MapContext.py`, live pathing snapshots.
- `Py4GWCoreLib/native_src/methods/FfnaMapMethods.py`, arbitrary-map DAT loading
  and its map-ID-to-DAT-file-ID index.
- `Py4GWCoreLib/Pathing.py`, native planner orchestration and NavMesh/AStar fallback.
- `stubs/PyPathing.pyi` and `stubs/PyDatReader.pyi`, native interfaces.

All external file names, sizes, first 4096 bytes, and closing-object checks
were inventoried. Selected payloads were parsed or inspected in detail.
The complete 30 GB dataset was not parsed or topology-validated.
The Py4GW map index was read with AST literal evaluation, without importing
the embedded runtime or requesting game actions.

## External inventory

- 1026 JSON files, 30,302,177,583 bytes (about 30.3 GB).
- Metadata lists 538 distinct map IDs and 479 distinct map names.
- 390 map IDs occur in multiple files; filenames alone do not establish that
  two exports have identical contents or equivalent geometry.
- The tracked Git tree has 983 distinct blobs across the 1026 files. These
  are indexed-content counts, not a hash validation of every working file.
- 1018 files contain a trapezoids section in their headers; eight contain only
  metadata/stats. The map IDs of those eight also appear in geometry-bearing
  exports elsewhere in the dataset.

The Falls export inspected contains `trapezoids`, `triangles`, `points`,
`vis_graph`, `travel_portals`, `npc_travel`, `enter_travel`, `stats`,
`world_map_bounds`, and `game_map_boundaries`, plus map identity metadata.
Its stats report 2805 trapezoids and 89122 triangles/points. Not every file
has all these sections: a parsed Gate of Madness export has trapezoids but
no triangles/points/visibility graph, and its stats report zero trapezoids
despite 2750 actual rows. Section presence and counts require validation.

Twenty-six files do not end with a closing object brace. Three confirmed
JSON parse failures are `415_LionsGate_Explorable.json`,
`191_GrenthsFootprint_Explorable.json`, and `61_TwinSerpentLakes_Explorable.json`;
their contents end inside a row. No attempt was made to repair external data.

## Py4GW equivalents

`Map.Pathing.GetPathingMaps()` reads the current map's pathing layers through
MapContext. With `map_id=...`, it dispatches to FfnaMapMethods, which reads
FFNA data from `Gw.dat` through `PyDatReader.read_file_by_id`. FFNA parsing
provides trapezoid geometry, adjacency, and inter-plane portal information;
the same owner also exposes spawn and travel-portal prop data.

This is comparable walkable-map data, obtained from the game archive/live
client rather than a bundled directory of JSON exports. Arbitrary-map or
offline here means the target map need not be currently loaded: the native
DAT service and actual archive content are still required. It does not mean
these modules are standalone Python tools.

AutoPathing first requests the native `PyPathing.PathPlanner`. On failure it
builds/uses its own cached NavMesh and AStar path, with smoothing options.
The custom NavMesh builds a portal graph from pathing layers. Its optional
pickle serializer stores graph/cost/layer metadata and still needs pathing
geometry supplied when loading; it is not the external export format and
is not used by the normal live load method inspected.

The external files include baked points/triangles/visibility graphs in some
exports. No consumer for that external JSON schema was found in the current
Py4GW pathing owners. Copying the files into Py4GW would not make the existing
loaders use them. A deliberate schema/plane/connectivity adapter would be
needed for reuse, with validation before trusting the exported graph.

## Coverage comparison

The Py4GW FFNA index contains 404 map IDs referencing 250 distinct DAT file
IDs. All 404 occur in the external metadata; 134 external IDs are absent
from that index. This compares declared coverage only, not verified readable
DAT entries or valid external meshes. The live current-map reader is not
restricted to the offline index.

For example, external map 620 (SlaversExileLvl1) is absent from the offline
index; this does not establish that its live mesh cannot be read. The four
Totem Axe route maps are in both sources:

| Map ID | Map | Py4GW DAT file ID |
|---|---|---|
| 139 | Ventari's Refuge | 40798 |
| 44 | Ettin's Back | 40798 |
| 45 | Reed Bog | 40802 |
| 46 | The Falls | 40808 |

Several map IDs sharing a DAT file is intentional in the current index.
There is no evidence from this inspection that importing the external data
would improve this farm's routing. The useful follow-up, if requested, is
to validate a specific export and compare its mesh/connectivity against the
existing loader for that map, rather than introduce a second map system.

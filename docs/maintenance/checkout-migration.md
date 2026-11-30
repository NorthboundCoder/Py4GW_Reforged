# Local Checkout Migration

Status: current migration record; live runtime validation outstanding
Date: 2026-11-30
Scope: transfer existing local development work into the user's fork
Authority: source/destination Git state, SHA-256 comparisons, offline checks

## Active development checkout

Use `D:\GWBOTS\PyRefMine\Py4GW_Reforged` for subsequent development.
The previous workspace is `D:\GWBOTS\PyReforged\Py4GW_Reforged`.
Both started on `main` at `d931a866` (2026-11-24). The destination was clean.
The destination origin is `https://github.com/NorthboundCoder/Py4GW_Reforged.git`.
The migration branch is `codex/migrate-local-work`; no commit or push was made.

## Transfer boundary

Copied 16 modified tracked files and eight untracked Python/Markdown files.
Each destination file was verified against its source SHA-256. This includes
the matching Py4GW.dll, core/cache/UI fixes, shared BT and messaging helpers,
LDoA and dungeon changes, Guardian/Totem/Underworld/Fissure bots, the frame
inspection diagnostic, and supporting documentation. This is a transfer of
existing work, not a new implementation or a claim that those bots are proven.

Settings, launcher profiles, account data, runtime JSON, caches, backups and
PDB symbols were not copied. All 24 destination launcher profile DLL paths
already referenced the intended checkout. The previous workspace was not edited.
The destination's new files use Git intent-to-add so ordinary diffs include
their contents; no file contents are staged for commit.

The native DLL is copied from the previous workspace, not rebuilt here.
Its corresponding local UI stubs and Python consumers are included. Native
source provenance and live rendering behavior require separate verification.
Restart/relaunch clients with this checkout to load the transferred DLL;
already injected clients do not acquire a replacement DLL merely from copying it.

## Verification

- Python 3.13 syntax compilation: passed for all 16 transferred Python/stub files.
- Strict Pyright 1.1.414: 2,579 errors in both original and destination; diagnostics
  match after normalizing checkout paths. The migrated Guardian BT has no
  diagnostics. Existing errors remain unresolved and are not suppressed.
- Black check: 12 of 15 Python files would be reformatted; three pass.
- Ruff check: 370 diagnostics in the transferred Python files.
- Git diff whitespace check: inherited trailing whitespace remains in LDoA.
- No live injected-client, mission, or native build validation was performed.

No formatting or behavioral cleanup was mixed into this migration. The tools
and full diagnostics are in a temporary migration backup directory on the
local machine; the source workspace also retains the original development work.

## Recovery and continuation

Original destination versions and a per-file hash manifest were saved under
`C:\Users\iancc\AppData\Local\Temp\py4gw-migration-20261130-5d1hfn0w`.
The temporary backup is not durable storage; Git history preserves the original
tracked versions, while the previous workspace retains the transferred work.

Open the intended checkout as a Codex project for subsequent chats. This chat
was created against the previous workspace; its project directory was not
changed by the file migration. Review and commit the migration from the new
branch before combining unrelated work. Do not copy account settings or local
credentials into the commit.

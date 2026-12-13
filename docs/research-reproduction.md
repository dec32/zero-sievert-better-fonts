# Research Reproduction

Use this page for reverse-engineering, static text-path audits, controlled sampling experiments, and evidence generation. Research uses `research/.venv/`, `research/requirements.txt`, and managed game copies under ignored `research/.cache/`. Production builds use the root environment.

## Reproduction rules

Every report records the input hash, game and tool versions, algorithm parameters, measurements, observations, and limits. Keep source-font comparisons, merged-font checks, offline raster checks, and runner checks separate. A CSV with no missing glyphs does not establish regional glyph quality; an old font's runtime result does not accept a new recipe.

Raw images, downloads, full game copies, generated source exports, and batch output belong in ignored `research/.cache/`. Evidence files should remain small and reproducible. Preserve historical reports as evidence of their original inputs; update current conclusions in the topic document.

## Workspace and recovery lifecycle

Research drivers use [workspace.py](../research/tools/workspace.py) for owned directories under `research/.cache/runs/`, copy budgets and player recovery. Ordinary runs remove their sandbox on success or failure. Reports and screenshots stay outside `runs/`. Preparation retains a fixture only for its consuming command; a failed preparation is cleaned. The acceptance preparer rejects overwriting a report that still points to an existing fixture. Migration fixtures require `--keep-workspace` for targeted follow-up diagnostics; remove an explicitly retained fixture when that work is complete.

GMLoader's `BackupData` points to the existing original backup, with `AutoDeleteBackup=false`, `AutoGameStart=false`, and `CheckHash=true`. Research does not create another `backup.win`. Compilation-only preparation leaves `data.win` for GMLoader to generate; preservation diagnostics seed a mutable output only when their before/after comparison requires it. Runtime asset copying preserves the sandbox loader configuration, dependencies and patched data. The loader owns only its sandbox output. Shared input hashes are checked when the experiment exits. GMLoader currently opens the original with read/write access even though it reads it; file permissions cannot be made read-only without changing that loader behavior.

Player saves require a separate recovery copy because `backup.win` contains game resources, not player data. One player-state lock prevents overlapping research recovery sessions. A verified capture is restored and checked on every exit, including failures in result collection. Successful restoration removes the backup. Failed restoration retains a protected recovery workspace, reports its path and blocks further player experiments until it is resolved. The drivers still require the normal game to be closed; the lock cannot prevent a user from launching it during a probe.

Copy preflight defaults to 4 GiB per run, 8 GiB across managed runs, and 2 GiB free disk reserve. `RESEARCH_MAX_RUN_BYTES`, `RESEARCH_MAX_TOTAL_BYTES`, and `RESEARCH_MIN_FREE_BYTES` override these byte limits. Estimates include replaced files conservatively. Copies are serialized to avoid racing another copy's budget; a busy copy fails safely. These checks bound copies, not arbitrary writes by third-party programs. Download caches and retained reports are separate from the managed-run budget; reuse them rather than making timestamped full game copies.

```powershell
research/.venv/Scripts/python.exe -m unittest discover -s research/tests -v
research/.venv/Scripts/python.exe research/tools/workspace.py list
research/.venv/Scripts/python.exe research/tools/workspace.py clean 'research/.cache/runs/<finished-run>'
research/.venv/Scripts/python.exe research/tools/workspace.py recover 'research/.cache/runs/<interrupted-run>'
```

`clean` checks ownership and refuses active runs, links and unresolved recovery backups. After a forced termination, close the game and use `recover`: it checks that the recorded experiment process has exited, releases stale locks, restores and verifies player data when present, then removes the workspace. It does not delete arbitrary legacy Temp directories. Retained fixtures abandoned before runtime can be removed with `clean`.

For all disposable build/research caches, run `just clean` from the repository root after stopping other commands. See [cache cleanup](build-install-and-test.md#clear-caches) for preview and protected paths. This also removes old unmanaged study caches; it still refuses active or unresolved recovery state.

## Static text-path audit

Select an original input or matching GMLoader backup and keep generated exports under `research/.cache/`. Use the read-only inspection tools to export source and build the audit:

```powershell
pwsh -NoProfile -File research/tools/inspect_text_sampling.ps1 `
  -OriginalData "$gameDir/backup.win" `
  -LibraryDirectory "$gameDir/mods/lib" `
  -OutputFile research/.cache/resampling-audit/original.json `
  -ExportDirectory research/.cache/resampling-audit/original

research/.venv/Scripts/python.exe research/tools/audit_text_resampling.py `
  --audit research/.cache/resampling-audit/original.json `
  --sources research/.cache/resampling-audit/original `
  --ui-dir "$gameDir/ZS_vanilla/ui" `
  --output research/.cache/resampling-audit/review
```

The audit must report its input hash, parsed roots, UI declarations, surface ancestry, and any failed or unknown structures. Treat a partial export as incomplete.

## Disassembly and evidence generation

Read [bytecode inspection](game-bytecode.md) for table layouts, closure boundaries and diagnosing semantic changes before running another compiler experiment.

```powershell
$env:GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
research/.venv/Scripts/python.exe research/tools/disassemble.py language_resolve_font uiResolveFont
research/.venv/Scripts/python.exe research/tools/disassemble.py __MODS_LanguageCreate gamedata_load
research/.venv/Scripts/python.exe research/tools/build_text_evidence.py
```

The export readers accept `--original` to hash an existing backup in place; they do not require another backup beside the exports. The full text-resolution export uses the GMLoader only in the test copy and writes that copy's `data.win`; it is not a read-only process. Keep the generated export out of Git.

For the newer supplied VM data, the independent reader can compare selected font paths without loading the installed UndertaleModLib or running GMLoader:

```powershell
research/.venv/Scripts/python.exe research/tools/audit_font_rendering_bytecode.py `
  --data 'C:/Program Files (x86)/Steam/steamapps/common/ZERO Sievert/VM/backup.win' `
  --output research/.cache/font-rendering-1.5.0
```

The audit exports selected functions and whole roots, records input/reader hashes and call-site counts, and compares decoded instructions with retained historical disassembly. Check `failures` before interpreting the report. It establishes static VM behavior only; it does not parse the native executable or accept the game's final image.

## VM and native migration probes

The [version migration guide](game-version-migration.md) documents the pinned parser/framework inputs, managed sandbox drivers, CMake invocation and exact verification boundary. These probes use the new VM original or its matching backup, rather than the historical fixed-input acceptance driver.

For a full preservation audit, compare the original backup with the candidate VM data:

```powershell
.venv/Scripts/python.exe tests/support/audit_patch_semantics.py --original 'C:/external/backup.win' --patched 'C:/external/data.win' --output research/.cache/patch-upgrade/semantics.json
```

This reader checks raw instruction headers/operands, variable reference metadata, CODE entries and calling flags without UndertaleModLib. It normalizes only declared font/render-adapter call substitutions. Quest surface and grouped-outline substitutions are accepted only inside their respective named functions. The eleven structural roots are separately checked for retained variable accesses within each function/closure. `--color-alias` permits the explicit integration fixture's equivalent color-name spelling.

For a focused diagnostic, `audit_hud_room_binding.py --data <file> --root gml_GlobalScript_ux_quest_hud --output <report>` distinguishes struct-field writes from engine room writes. The underlying disassembler accepts `ZS_DATA_FILE` to read a backup directly. Targeted source can be exported with `export_gml_roots.ps1`; keep game-source exports in ignored caches.

For text coverage, run `audit_text_coverage.py --original <backup.win> --patched <candidate.win> --output research/.cache/text-coverage`. It inventories direct native text calls (including both color spellings), indirect native text references, font calls, surface operations and known text helpers. Its `render-roots.json` can be passed as the `CodeName` array to the source exporter. Review font ownership, transforms and cache/composition separately; zero remaining direct native calls does not accept final image quality. Current findings are in [rendering path boundaries](text-rendering-paths.md#coverage-and-cache-boundaries).

Prepare the current runtime fixture without launching a game:

```powershell
research/.venv/Scripts/python.exe research/tools/prepare_vm_font_acceptance.py --package dist/better-fonts
```

Preparation only compiles a managed loader/data sandbox. It contains no game executable and accesses no player files. Research-only instrumentation selects a unique copied-profile DB root and disables platform cloud writes, achievements and statistics. Probe functions are imported before their callers. Room loading starts from Step, after the Sharp capture has unwound, rather than while its GUI surface is active.

After the user authorizes a runtime test and closes the game:

```powershell
research/.venv/Scripts/python.exe research/tools/run_vm_font_acceptance.py
```

The runner copies runtime assets and the last Steam user's profile, preserves player-root files, and verifies original save hashes before restoring all original file bytes. It exercises both HUD caches, copied-save loading, normal controller drawing, language switching and a second save/room load. It also captures Sharp on/off density records and images. Results apply to these scenes, not every UI page or an uninstrumented release playthrough.

The cache acceptance stages compare stable HUD capture with the game's cache-off control, then toggle Sharp and record ammunition/needs/quickbar/quest surface dimensions. Registered UI/Catspeak/Katspeak callables are compared and invoked, and a real `cinema_bars` instance displays a mixed Chinese/Latin key prompt. The isolated cinematic sample temporarily hides the ordinary HUD to avoid artificial overlap. Quest refresh selects the same font as the game before measuring; invoking it with an inherited HUD font produces an invalid test card. `--native-hud-cache` changes only the copied runtime's capture-scale selection for a native-resolution control. Probe-only helpers and switches never ship in the production package. Preparation validates the full compiler log, including the known final redirected-ReadKey failure after successful serialization.

To include a known installed companion, pass `--extra-post <companion.csx>` during preparation. It copies a distinct post script into the sandbox and records its hash; it does not overwrite the production entry. The runtime runner uses the prepared copy. Package entry/runtime hashes are recorded so the launched fixture can be matched to the final built source.

The cinematic capture also invokes seven original extraction/title, wheel and co-op drawing helpers after GUI composition, checking that each consumes its border group in one SDF draw and leaves no queued passes. This is a controlled sample in the loaded hub, not a complete raid/extraction or co-op session. The independent co-op counter's pixel-font branch is outside that SDF runtime assertion. Keep the original function calls in the fixture so the probe exercises the scoped bytecode replacements rather than calling the mod's grouping helpers directly.

For desktops that clamp the requested 2560×1440 window, prepare with `--force-sharp-2x` to force only the research copy's capture-factor return to two. This exercises the real 3840×2160 capture/projection/composition path at logical 1920×1080. Record the forced factor and actual window separately; it is not a physical 1440p window test. The [runtime evidence](../research/evidence/vm-font-runtime-2026-12-12.json) retains this distinction.

## Recipe output inspection

Build fonts with the production environment, then inspect the actual regional outputs:

```powershell
research/.venv/Scripts/python.exe research/tools/inspect_recipe_fonts.py `
  --font-dir .cache/font-candidates/kosugi/fonts `
  --game-dir '<matching-game-data-directory>'
```

The inspector verifies output/input hashes including the declared Windows cmap export repair, exact character assignments, shared outlines and advances, fitted advances, sample bounds and optional CSV coverage. Reports and native-size specimens go to `research/.cache/font-inspection/`. These checks do not accept final game pixels. Current selection rationale belongs in [font selection](font-selection.md); new runtime checks use the current VM fixture above.

## Evidence ownership

The authoritative current acceptance scope is [project status](project-status.md). Font-selection rationale belongs in [font selection](font-selection.md); formulas belong in [font metrics](font-metrics.md); implementation behavior belongs in [patching and rendering](font-patching-and-rendering.md); original text paths belong in [text-rendering paths](text-rendering-paths.md).

A research step is complete when the report identifies its exact input and parameters, the generated result is preserved in the appropriate evidence location, and the conclusion states what the experiment does and does not establish.

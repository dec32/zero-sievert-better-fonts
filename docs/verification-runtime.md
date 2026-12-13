# Runtime Verification

Use this page for checks that need a real Windows runner, a matching game copy, GMLoader, or a player-visible result. Select one section according to the changed behavior; completing a probe proves only its stated scope.

## Prepare a sandbox

Prepare a managed fixture under `research/.cache/runs/` using the [workspace lifecycle](research-reproduction.md#workspace-and-recovery-lifecycle). Use the recognized original input for the selected package; the current VM identity is recorded in [migration evidence](../research/evidence/game-layout-2026-12-12.json). The original in [research/inputs.json](../research/inputs.json) is retained for historical static comparisons. Use `loader_sandbox.py --runtime` with the matching installation and current package; its `BackupData` references the existing original without copying another backup. Set `AutoGameStart=false`, `AutoDeleteBackup=false`, and `CheckHash=true`.

The drivers capture `%LOCALAPPDATA%\ZERO_Sievert` through the shared player-state manager, restore and verify file hashes on exit, and retain recovery data only if restoration fails. A local restore does not establish a Steam cloud rollback.

Confirm the running executable path and the new `better-fonts-runtime.log`; a process and an old log alone do not prove that the sandbox ran.

## Choose a runtime check

| Change | Check | Completion evidence |
| --- | --- | --- |
| Language routing, registered callables and font lifecycle | Current VM acceptance fixture | `font-acceptance.json`, language/reload assertions and restored player-file hashes |
| HUD/quest density and cache reuse | Current VM acceptance fixture; prepare with `--native-hud-cache` only for a control | Cache dimensions, logical bounds, density records and captured images |
| Sharp capture composition | Current VM acceptance fixture; `--force-sharp-2x` when needed | Actual window size, forced factor, target density and after-composition screenshots |
| Outlines and fallback/state contracts | VM fixture plus `tests/test_sdf.py` | Actual-helper grouped draws, empty queue and offline state/geometry checks |
| Preserved game logic | Formal serialized/bytecode checks plus copied-save loading | Unchanged instructions, bindings and metadata outside declared substitutions; successful lazy HUD construction |

The current VM acceptance fixture is prepared with `prepare_vm_font_acceptance.py`, which never launches a game. After the user authorizes runtime testing and closes the normal game, `run_vm_font_acceptance.py` copies the runtime/profile, exercises save loading, both HUD-cache regressions, language switching and a second room/save load, and restores player files. Its density records cover Sharp on/off; final Sharp screenshots are captured after composition rather than from the cleared backbuffer during capture. See [research reproduction](research-reproduction.md#vm-and-native-migration-probes) for the optional forced-2× fixture and its limits. Recorded results retain their input/version constraints and do not automatically accept a new game version. For a new visual failure, trace its function and render target with [bytecode inspection](game-bytecode.md) and [text rendering paths](text-rendering-paths.md), then add a focused assertion to the current fixture.

## SC mixed text comparison

Use a saved three-font package for the reference and a freshly built family package for the current branch. Keep the two directories separate. The reference for the [recorded run](../research/evidence/sc-alignment-2026-12-13.json) was the previous release SC asset identified in the [subset comparison](../research/evidence/font-regional-subsets-2026-12-13.json). The two controls are composed from the checked-out recipe and sources. Only the isolated fixture receives the extra profiles.

```powershell
$study = 'research/.cache/sc-alignment'
.venv/Scripts/python.exe tools/build.py --output "$study/feature"
research/.venv/Scripts/python.exe research/tools/prepare_vm_font_acceptance.py --package "$study/feature" --compare-sc dist/better-fonts --output "$study/prepared.json"
```

With runtime authorization and the ordinary game closed, run the isolated menu and measure the saved surfaces.

```powershell
research/.venv/Scripts/python.exe research/tools/run_vm_font_acceptance.py --prepared "$study/prepared.json" --output "$study/captures"
research/.venv/Scripts/python.exe research/tools/report_sc_alignment.py "$study/prepared.json" "$study/captures"
```

This probe cycles through the regular Simplified Chinese language builder and six font slots, saves local surfaces, then exits at the menu. The 2× case doubles the draw scale on a larger surface. It does not force Sharp mode. Each row has four isolated glyphs and one mixed string. The report measures visible bounding boxes at luminance 128 and above. Positive values indicate a probe lower than `中` in logical pixels.

The recorded `probe_sha256` covers the original bytes of [sc_alignment.gml](../research/tools/sc_alignment.gml). To verify it from Git, use LF throughout except for a final CRLF. The fixture reads the probe as text and normalizes line endings before compilation.

## General acceptance rules

Record the game, runner, loader, input hash, language, configuration, scene, output size, change under test, and observed result. Separate static checks, handle checks, measurement checks, and visible-image checks.

A menu screenshot does not accept every UI page. A fixed glyph sample does not accept every language or font size. A successful probe with a test hook does not accept the package until the hook has been removed and the sandbox has been rebuilt.

For rendering changes, cover the relevant dimensions: mixed CJK and Latin text, missing glyph behavior, top/middle/bottom alignment, explicit line spacing, wrapping, scale, rotation, color and alpha, GUI and local surfaces, language switching, and state restoration. Add real NPC, PDA, tooltip, map, or long-text pages when the change reaches those paths.

## Research drivers

The current VM fixture imports the shared error capture hook. Native bootstrap has its own interface log and process observations. A captured engine error, timeout, missing result, or failed restoration is a failed run. A native crash or a hook replaced by the game still requires the console log and timeout evidence; the absence of an error JSON is not success.

The probes write large images and intermediate data to ignored cache directories. Keep only small evidence records that identify inputs, parameters, observations, and limits. Do not copy a probe-generated `data.win` into the normal game installation.

The check is complete when the selected probe has produced its expected result files, the stated assertions pass, the player files have been restored and verified, and the evidence records the exact supported scope.

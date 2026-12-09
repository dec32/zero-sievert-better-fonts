# Runtime Verification

Use this page for checks that need a real Windows runner, a matching game copy, GMLoader, or a player-visible result. Select one section according to the changed behavior; completing a probe proves only its stated scope.

## Prepare a sandbox

Work outside the repository. Use original input whose hash matches [research/inputs.json](../research/inputs.json), copy the matching loader and required game resources, and install the current package. Set `AutoGameStart=false`, `AutoDeleteBackup=false`, and `CheckHash=true`.

Before entering a save or changing settings, back up the complete `%LOCALAPPDATA%\ZERO_Sievert` directory. Record file hashes and restore them after the run. A local restore does not establish a Steam cloud rollback.

Confirm the running executable path and the new `better-fonts-runtime.log`; a process and an old log alone do not prove that the sandbox ran.

## Choose a runtime check

| Change | Check | Completion evidence |
| --- | --- | --- |
| Language routing or generated profiles | `run_text_sampling_probe.py --routing` | `bf-language-result.json`, screenshots, and restored player-file hashes |
| Bitmap density, baseline, filtering, or surface composition | `run_text_sampling_probe.py` | pixel analysis, runtime JSON, and restored player-file hashes |
| Outline behavior | `outline_probe.csx` and `outline_probe.gml` | comparison images, state JSON, and a package without the probe |
| Historical SDF cache behavior | `run_sdf_menu_probe.py --all-text-sdf` | phase timings and screenshots; production must keep ordinary text off SDF |
| AI `.until` rewriting | `run_ai_until_probe.py` | all ten assertions and a rebuilt sandbox without the hook |
| Actual inventory currency layout | `run_text_sampling_probe.py --inventory-currency` | captured `class_ui_text` call, before/after pixels, and restored save files |

## General acceptance rules

Record the game, runner, loader, input hash, language, configuration, scene, output size, change under test, and observed result. Separate static checks, handle checks, measurement checks, and visible-image checks.

A menu screenshot does not accept every UI page. A fixed glyph sample does not accept every language or font size. A successful probe with a test hook does not accept the package until the hook has been removed and the sandbox has been rebuilt.

For rendering changes, cover the relevant dimensions: mixed CJK and Latin text, missing glyph behavior, top/middle/bottom alignment, explicit line spacing, wrapping, scale, rotation, color and alpha, GUI and local surfaces, language switching, and state restoration. Add real NPC, PDA, tooltip, map, or long-text pages when the change reaches those paths.

## Research drivers

The ordinary sampling driver and the SDF and AI drivers use the shared error capture hook. A captured engine error, timeout, missing result, or failed restoration is a failed run. A native crash or a hook replaced by the game still requires the console log and timeout evidence; the absence of an error JSON is not success.

The probes write large images and intermediate data to ignored cache directories. Keep only small evidence records that identify inputs, parameters, observations, and limits. Do not copy a probe-generated `data.win` into the normal game installation.

The check is complete when the selected probe has produced its expected result files, the stated assertions pass, the player files have been restored and verified, and the evidence records the exact supported scope.

# Game 1.5 VM and Native Migration

The tested installation is Steam build `27326069`, Game 1.5.0 / Mod API 5. [Layout](game-layout.md) explains the two distributions and official API limits. The VM port now compiles and reaches the Chinese main menu in an isolated copy. The native investigation has reached runner-interface capture and named function-index lookup, without replacing fonts.

## VM responsibilities

| Component | Required change | Verified result |
| --- | --- | --- |
| GMLoader dependencies | Use UndertaleModLib / Underanalyzer from UMT 0.9.2.0 and matching Magick.NET 14.16.0. | Reads the GameMaker 2026.1 input. The old parser's apparent negative file position masks an OBJT counting failure; 2026.1 removes the older object Managed field. |
| GMLoader execution | Anchor relative paths at the loader directory; await CSX tasks; fail before publication on script errors; validate serialized data and roll back on after-script failure; reject containers without bytecode. | Success and asynchronous post/after failures behave correctly; the native input is rejected unchanged. |
| Better Fonts language patch | Restrict edits to the language-builder function inside its shared code root. | Sibling title-font functions and global initialization remain outside the patch. |
| Better Fonts UI patch | Recognize keyed/ellipsis foreground branches and preserve scroll-surface view/projection restoration. | Six outline roots and three scroll roots pass serialized-output inspection. |
| Better Fonts ordinary calls | Redirect only direct native-call targets in the original instructions. | HUD, quest, AI and co-op code retains its original instructions, bindings and function metadata. |
| Better Fonts preservation checks | Limit source compilation to eleven structural roots; check untouched instructions/metadata, original calling conventions and per-scope variable bindings. | Independent bytecode audits pass on new and historical VM inputs. The previous HUD-only fix was insufficient for the quest cache and has been replaced. |
| Deployment | Put the loader/dependencies in a dedicated subdirectory. The installer follows its INI data/mod paths, stages loader inputs in its configured mods tree and keeps runtime resources beside VM data. | See the installation checks in [project status](project-status.md) for the verified layouts. |

The fork is at `../GMLoader`. Upstream already accepts `GameData`, `BackupData` and `GameExecutable` overrides; the default root filename was not a hardcoded limitation. The dedicated loader layout keeps binaries together; explicit `../VM/` paths select the VM distribution. The Better Fonts installer discovers nearby loader subdirectories, follows the configured VM target and rejects duplicate installations. See [installation behavior](build-install-and-test.md) and the earlier [layout evidence](../research/evidence/gmloader-layout-2026-12-12.json).

The fresh VM input SHA-256 is `23b50da0f238c42267d3892ceac903e5ff5853bfb60f08609c558158049b5165`; its loader xxHash64 is `10221212490675569913`. Keep hash checking enabled. Do not reuse the 1.4.13 backup. Select **Legacy VM** when launching the game through Steam.

## VM verification and reproduction

For recurring parser and field-binding failures, use [bytecode inspection](game-bytecode.md) before recompiling more game roots.

[Recorded evidence](../research/evidence/vm-migration-2026-12-12.json) separates compilation, serialization, runner startup and deployment. The runtime probe created all six font handles and reached the Chinese 1.5.0 main menu with Sharp scaling disabled. It restored all 33 player files by hash. This does not accept inventory, long pages, every profile's visible pixels, raids, or Sharp scaling.

From the Better Fonts repository, with the matching loader already available:

```powershell
just test
```

The integration driver discovers the standalone loader, selects its configured VM data, and copies only loader inputs plus the recognized original backup into a disposable directory. It does not copy or launch the game executable. Both standard and color-alias cases undergo serialized resource checks and an independent semantic audit. Read [GMLoader verification](verification-gmloader.md) for input and output requirements.

The [bytecode preservation evidence](../research/evidence/bytecode-patch-upgrade-2026-12-12.json) records the initial offline upgrade. The subsequent [runtime check](../research/evidence/vm-font-runtime-2026-12-12.json) exercises copied-save loading, both HUD caches, language switching and a second room/save load, and repairs density selection on Sharp capture surfaces. These instrumented scenes do not establish a complete uninstrumented playthrough or all-page visual acceptance; older runner results belong to their recorded package hashes.

## Native entry point

The root executable contains compiled game logic. Updating UMT fixes resource parsing, but cannot make CSX bytecode replacement affect native functions. A native backend must replace runtime behavior separately.

[Bootstrap evidence](../research/evidence/aot-bootstrap-2026-12-12.json) records experiments on an external copy with Aurie 2.0.2. YYToolkit 4.0.1 did not establish a usable interface in the observed run; the first driver missed a restarted child process, so that run alone cannot establish general incompatibility. YYToolkit 5.0.0c failed its runner-interface hook search (`No last_sub_rsp found`). Its release tag currently supplies older SDK source, so the matching experimental SDK commit was pinned explicitly.

A small Aurie module bypassed that search by hooking the actual extension initialization export in `Steamworks_x64.dll`:

```text
?YYExtensionInitialise@@YAXPEBUYYRunnerInterface@@_K@Z
```

The extension receives the engine's real `YYRunnerInterface`. The probe captured 800 bytes, matching the SDK structure size, and delegated to the original function. Built-ins were available immediately; game-script lookup succeeded only later, at module initialization. It resolved font creation/SDF, font selection, text drawing, width/height measurement, shader selection, language construction/switching, outlines, UI text and scroll-box indices.

These are runtime indices, not verified native hook addresses. Full `gml_Script_` names and plain names can resolve differently; never hardcode the measured indices or ASLR addresses. No font was replaced, no drawing hook ran, and the installed native executable and data were unchanged. Player files were restored. This establishes a usable entry point on this build, rather than a completed native font mod.

New runs use the [managed workspace lifecycle](research-reproduction.md#workspace-and-recovery-lifecycle); historical evidence retains its original external paths. The reusable source is in [aot_probe](../research/tools/aot_probe/) and [the bootstrap driver](../research/tools/run_aot_bootstrap_probe.py). It needs MSVC/Windows SDK, Aurie 2.0.2 binaries and SDK, and YYToolkit experimental SDK commit `d5cc0078bfbfd5907884ad3fe0b3c6cbaa1c3f54`. Keep downloaded inputs under `research/.cache/aot-research/`; the driver documents its expected paths. Build with:

```powershell
cmake -S research/tools/aot_probe -B research/.cache/aot-research/build-v5 -G 'Visual Studio 17 2022' -A x64 -DYYTK_SDK_DIR="$PWD/research/.cache/aot-research/YYToolkit-v5/ExamplePlugin/include" -DAURIE_SDK_DIR="$PWD/research/.cache/aot-research/sdk"
cmake --build research/.cache/aot-research/build-v5 --config Release
research/.venv/Scripts/python.exe research/tools/run_aot_bootstrap_probe.py
```

## Native implementation boundary

| Owner | Next implementation |
| --- | --- |
| GMLoader / native framework | Keep the working VM backend. Add an explicit native bootstrap/backend, or adapt YYToolkit to accept the captured extension interface. Resolve callable built-in/script addresses and validate their separate ABIs, RValue ownership and original trampolines after initialization. |
| Better Fonts | Reuse font recipes, coverage, metrics and profile configuration. Replace the CSX/GML runtime installation with native language/font lifecycle hooks, paired drawing and measurement hooks, outline suppression and surface/state handling. Constructor methods and closures require separate attention. |
| Shader/resource integration | Verify appending a shader resource without changing existing resource indices, or implement native graphics integration. Resource-only native `data.win` patching is a candidate, not yet tested; no public dynamic shader creation API was found. |
| Acceptance | Test language switching/reload and font cleanup, all six profiles, GUI Sharp scaling, outlines, long text, scroll surfaces and gameplay pages before claiming parity. |

An official language-pack mod remains a simpler candidate for basic font substitution on both runners. The documented mod-local draw APIs do not provide the global text, measurement, outline and shader interception needed for the current Better Fonts behavior. See [official API coverage](game-layout.md#bundled-official-api-coverage).

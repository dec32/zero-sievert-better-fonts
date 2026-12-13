# Project Status

This page records only evidence-supported acceptance scope. Current font rationale is in [font selection](font-selection.md); configuration and build usage are in [font configuration](font-configuration.md), [font building](font-building.md), and [development build and test](build-install-and-test.md).

## Game 1.5.0 verification

The 2026-12-12 read-only inspection found Steam build `27326069`, whose bundled documentation identifies Game 1.5.0 / Mod API 5. The root distribution has LLVM configuration and no `CODE`, `VARI` or `FUNC` chunks in `data.win`; a separate `VM/` distribution retains bytecode. External vanilla, DLC and documentation trees matched between distributions. See [installed layout](game-layout.md) and [raw evidence](../research/evidence/game-layout-2026-12-12.json).

The current [VM patcher](game-version-migration.md) replaces direct font-call targets in bytecode and recompiles only 11 structural font/rendering roots. Both reported HUD failures came from recompilation changing struct `room` writes into built-in room writes. The new candidate preserves the original instructions in both HUD roots rather than repairing individual fields after recompilation.

The [bytecode upgrade evidence](../research/evidence/bytecode-patch-upgrade-2026-12-12.json) records isolated standard and color-alias compilation on original 1.5.0 VM and historical 1.4.13 data, serialized helper/shader checks, and independent raw-bytecode auditing. On 1.5.0, 3,611 nonstructural roots and 17,141 associated CODE records are preserved except for approved direct callees; all 17,214 original function calling conventions are preserved. Original variable bindings remain within their respective functions in the 11 structural roots. The audit rejects the previously failing output. These are offline guarantees, not gameplay acceptance.

The current regression and source/package identities are recorded in [outline migration evidence](../research/evidence/outline-group-migration-2026-12-12.json); earlier cache-specific measurements remain in [HUD rendering repair evidence](../research/evidence/hud-rendering-repair-2026-12-12.json). Authored bytecode fixtures reject field-owner changes, changed argument counts, changed function flags, function-pointer substitutions and quest/outline adapters outside their allowed scope.

The bytecode/Sharp candidate recorded in [runtime evidence](../research/evidence/vm-font-runtime-2026-12-12.json) passed an instrumented copied-profile VM run: both HUD cache checks, save loading into the hub, actual quest HUD refresh, English/original-language switching and a second save/room load. The original save bytes were unchanged before restoration, and all original player-file bytes were restored afterward. These checks do not accept an uninstrumented release playthrough. The earlier [single-field HUD experiment](../research/evidence/hud-room-binding-2026-12-12.json) established the first failure mechanism; it does not validate the later quest-HUD failure.

Runtime density measurements found and repaired a Sharp capture regression: a 3840×2160 capture at logical 1920×1080 previously used 1× bitmap glyphs; all six profiles now use 2× glyphs and 0.5× draw scale. Ordinary GUI density and the existing 4× SDF source remain active. The desktop clamped the requested window to 1924×1061, so the 2× comparison forces only the research copy's capture-factor return; it is not a physical 1440p/4K window acceptance. Nested scroll pages and every current size still require separate visual review.

The [full text-call inventory](../research/evidence/text-coverage-2026-12-12.json) identified 24 missed British-spelling calls and the ammunition cache bottleneck. The [HUD rendering repair](../research/evidence/hud-rendering-repair-2026-12-12.json) adds both spelling variants, density-aware HUD/quest captures, epoch invalidation, keyed/co-op outline adapters and active UI/Catspeak registration adapters. In copied-save runtime checks at 1280×720, ammunition capture becomes 600×810 (`k=3`), needs capture 336×93, and the quickbar retains its 4× minimum. A forced 2× Sharp capture promotes HUD caches to `k=8` and the quest card from 256×60 to 512×120 while retaining 256 logical pixels of width. Recorded cache-off/native-resolution controls and pixel crops distinguish higher-resolution capture from a successful function redirect. These controlled scenes do not accept every UI page or physical 1440p/4K output.

Runtime checks exercise registered UI/Catspeak/Katspeak text callables, a cinematic key prompt, language switching, copied-save reloading and balanced capture/matrix state. Separate pixel/keycap fonts remain intentional original roles. The unused legacy GML-interface factory is outside this acceptance; forcing it executes original code that fails on missing `is_vec3`.

The [outline migration](../research/evidence/outline-group-migration-2026-12-12.json) covers 30 border/body call sites across eight additional extraction/title, wheel and co-op helpers. Their layout functions retain original bytecode. Seven actual helpers each produce one successful SDF group in an isolated copied-save run, with an empty drawing queue afterward. The sample calls those original helpers on a controlled surface in the hub; a complete raid/extraction sequence and the co-op counter's independent pixel-font branch have not received runtime acceptance. All 127 regressions and both standard/color-alias compilation cases pass on 1.5.0 and historical 1.4.13 data.

The [single-directory installation check](../research/evidence/single-install-2026-12-13.json) ran `just install` on the Steam installation. The configured `GMLoader/mods` tree contains all ten package files and one manifest. The five absolute font paths in the resulting VM data point to that tree. The root game data, VM backup, loader INI and companion mousewheel script retained their original hashes. No game was launched. Font loading and rendering with these paths remain unverified in the runner.

An isolated copy exercised migration from paired manifests, a second installation and removal. The installer removed nine old runtime files and preserved the unrelated fixture. All 157 regressions passed. Standard and color-alias GMLoader runs passed the serialized output and bytecode checks.

The earlier [standalone-loader](../research/evidence/gmloader-discovery-2026-12-12.json) and [installer path](../research/evidence/installer-paths-2026-12-12.json) checks cover the former deployment layout. The [VM migration](../research/evidence/vm-migration-2026-12-12.json) and [layout check](../research/evidence/gmloader-layout-2026-12-12.json) established startup and grouped-loader layout support with an older patcher.

The [native bootstrap experiment](../research/evidence/aot-bootstrap-2026-12-12.json) captured an 800-byte runner interface through an Aurie hook on the Steamworks extension initialization export and resolved target built-in/game-script indices after initialization. YYToolkit 5's own interface search failed on this executable. No native font replacement or target-function detour has been verified; the installed native executable was unchanged.

A separate independent [VM bytecode audit](../research/evidence/font-rendering-1.5.0-2026-12-12.json) inspected 29 selected font/UI functions and roots without the loader. Main font construction, basic UI text and two outline helpers retain the historical decoded instructions. A new optional Sharp scaling GUI composition path is present. See [rendering comparison](text-rendering-paths.md#150-vm-static-comparison); native-code parity and final pixels remain unverified.

## Font family verification

The [2026-12-13 coverage check](../research/evidence/font-coverage-2026-12-13.json) covers the recorded input hashes and the 1.5.0 VM loader fixture. The five default builds match the candidate files byte for byte. Every retained mapping matches its full build in decomposed outline and horizontal metrics. Shared LGC assignments agree across outputs. All five profiles have identical six logical sizes, ascent, baseline shifts and logical line heights. SC increases the largest explicit baseline step from 73 to 75.

All 14 locally discovered CSVs and the game menu labels passed coverage checks. Every font has visible outlines for the four Better Translation language labels in the shared coverage file. The check does not cover Better Translation's separate CSVs.

The normal build reports 26 unavailable IICore characters in SC, 132 in TC and 2 in JP outside required text. GDI privately loaded all files in both modes. The default ZIP matches the package tree. All 156 regressions and both isolated GMLoader cases passed, including serialized output and semantic checks.

The [SC mixed text probe](../research/evidence/sc-alignment-2026-12-13.json) reproduced a placement regression in an instrumented 1.5.0 VM menu. Across six 1× bitmap sizes the visible center of `H` was 2–10 logical pixels below `中` in the family build. It was within 0.5 pixels in the previous SC build and both [experimental controls](font-metrics.md#sc-mixed-text-experiment). The position-only control preserved all 7,422 advances, sample widths and wrapped heights at a 340-pixel width. Its largest explicit line step changed from 75 to 73. Player files were restored. The test covers local surfaces at 1× and transformed 2× only. SDF, other languages and complete game screens remain unverified.

## Supporting evidence

| Area | Evidence and limit | Evidence |
| --- | --- | --- |
| Size and line-frame model | Silver, Noto, and control-font experiments support the calibrated Windows model. Other font inputs still have uncovered rasterization boundaries. | [Baseline metrics](../research/evidence/font-baseline-metrics-2026-12-04.json), [font metrics](font-metrics.md) |
| Bitmap and outline split | Ordinary text and outline caching were checked on older input; new outline and surface paths have offline and compilation checks. Full page acceptance remains open. | [Split record](../research/evidence/outline-only-sdf-2026-12-05.json), [implementation](font-patching-and-rendering.md) |
| Runner error capture | The shared hook captured a Steam initialization error and restored player files by hash. SDF and AI drivers have not independently rerun the error scenario. | [Error capture](../research/evidence/runtime-probe-error-capture-2026-12-06.json) |
| Installation and release structure | Manifest install, repeat uninstall, shared-resource protection, and ZIP/directory equality have automated coverage. Workshop, MO2, and Vortex remain unaccepted end to end. | [Install tests](../tests/test_install.py), [package tests](../tests/test_package.py) |

## Open acceptance

- Broader gameplay/UI combinations beyond the recorded ammunition/needs/quickbar/quest cache and cinematic-prompt scenes.
- Custom shaders/fonts and the unused legacy GML-interface factory; arbitrary external mod scripts.
- Visual acceptance of all six current profile sizes across real UI pages; runtime checks establish handle creation and target-density selection.
- Sharp scaling at physical 1440p/4K output, nested scroll composition, and the full native font backend.
- Full NPC, PDA, tooltip, map, scroll-surface, and long-text pages.
- 4K, other platforms, other mod combinations, and moving cameras.
- In-game typography and wrapping of traditional Chinese translation text.
- Refresh, disable, uninstall, manager, and Workshop end-to-end flows.

Historical runtime reports support only their recorded fonts and inputs. Changing the recipe requires new visual acceptance.

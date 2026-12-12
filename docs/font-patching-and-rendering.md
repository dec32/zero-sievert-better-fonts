# Patch Implementation and Rendering

This document describes the current production contract. Source code and configuration are authoritative: [CSX](../src/better_fonts.csx), [GML](../src/runtime.gml), [the recipe](../recipes/kosugi.toml), and [the language policy](../tools/game/languages.py). Accepted evidence and unsupported inputs are listed in [project status](project-status.md).

## Build and load path

```text
sources.toml + recipe + language policy + original game metrics
  -> tools/build.py
  -> generated package and shader resource
  -> GMLoader imports CSX and runtime GML
  -> language and drawing hooks run from the patched data.win
```

The package loads TTF files with GameMaker `font_add`; the loader does not import the font directory as FONT resources. GMLoader reads a matching backup, runs pre/builtin/post/after scripts, and writes `data.win`. Hash checking remains enabled.

Installation follows the configured data target and independent mod-input/post-script directories. The entry is staged only in `ImportPostCSX`; configuration, runtime GML and shader inputs are staged in `ModsDirectory/BetterFonts/`. Runtime fonts remain beside the game data. Separate resource directories have separate ownership manifests; shared resources use one manifest even if the entry lives elsewhere. The CSX reads inputs through the loader's `modsPath`. See [installation](build-install-and-test.md#build-and-install) for discovery, path selection and removal.

The CSX entry is intentionally single. It imports one runtime global script, recompiles the explicit structural adapters, and redirects ordinary native calls directly in the existing bytecode. Runtime font, layout, sampling, and cache policy live in GML; shader bytecode is built by Python. The loader does not resolve arbitrary `#load` modules, so splitting the player-facing CSX into independent post files would change execution ordering.

## Patch surface

The patch handles two language-construction roots, six outline roots and three scroll-surface roots through structural adapters. Direct font setters, ordinary text and measurement calls use instruction-level callee replacement throughout the game. Unknown fonts, `__uiDefaultFont`, unsupported structures, custom shaders, non-target languages, and invalid outline requests retain their original behavior or fall back.

Language edits are scoped to the named builder function, preserving sibling title-font functions and global initialization in the shared root. Language construction reads generated `languages` and `default` entries. It uses exact language IDs: simplified Chinese maps to SC, Japanese to JP, traditional Chinese to TC, and every other non-empty ID uses the default TC/LGC profile. Empty IDs select no custom configuration.

The runtime preserves CSV, language IDs, display names, logical layout fields, colors, alpha, transforms, and caller state. Font handles are selected only when they belong to the language-font set; an unset helper inherits the caller's font state.

## Bitmap text

Ordinary text and measurement use anti-aliased bitmap fonts. Six layout fonts use the generated `font_sizes`; output-density bitmap copies are created on demand and keyed by rounded density. The cache keeps at most four density groups with at most six profiles each, releases mod-owned copies after language rebuild, and falls back to the layout font when creation fails.

The target pixel scale comes from the actual render target. GUI uses the application output region divided by the logical GUI size; world text keeps a stable four-times source. On 1.5, the loader supplies the existing `gui_sharp_state` getter. When the active target is its capturing surface, font density and pixel alignment use that surface's dimensions divided by its stored logical GUI dimensions. HUD/quest capture adapters register their target and effective matrix scale on a stack; text drawn there follows that capture density. Other local surfaces retain their 1:1 rule, including nested scroll targets. Older games receive no unavailable adapter callbacks and retain their original paths.

A 1:1, unrotated path uses point sampling and aligns the complete line frame to the target pixel grid. Real scaling, rotation, non-equal transforms, custom shaders, and unsupported targets use the original filtering path. Drawing restores the caller's font, alignment, filter, shader, color, and blend state. The [Sharp capture runtime comparison](../research/evidence/vm-font-runtime-2026-12-12.json) records the measured density regression and repair.

Measurement and drawing share the same logical line frame, baseline compensation, wrapping width, and explicit line spacing. The model and formulas are defined in [font metrics](font-metrics.md).

## UI surfaces

The 1.5 UI foreground matcher preserves keyed-text and ellipsis branches when skipping a successful SDF replacement. `PatchUiSurface` adapts `uiClassScrollBox`, `uiClassScrollBoxCredits`, and `uiClassScrollBoxMap`. It uses paired premultiplied-alpha begin/draw helpers, aligns 1:1 composition to the target grid, preserves overall alpha, and restores blend, filter, and shader state. Newer scroll roots restore view/projection matrices before composition; the patch preserves that sequence. Nested surfaces are supported when their write mode matches the supported standard mode. Custom shaders and non-standard blend modes retain the original path.

The 1.5 HUD keeps its original `ux_hud_surf_begin/end/draw/draw_at` functions behind call adapters. Capture scale is at least the original requested scale and the rounded-up target density. This promotes the ammunition/needs caches and preserves the quickbar's existing 4× minimum. The original functions still control layout, translation, matrices, GPU push/pop and PMA blending. A font-generation/density epoch marks a reused HUD cache stale for the next frame. Quest cards invalidate before drawing, use their 1920×1080 design frame for density, retain logical dimensions for the game's size checks, and compensate their larger physical texture at composition. Only six native surface calls inside the named quest drawing function are adapted; icon/sprite construction elsewhere in that root remains untouched. Composition selects point sampling for exact pixel mapping and interpolation for resampling, restoring the caller's filter afterward.

Runtime comparison and limits are recorded in [HUD capture evidence](../research/evidence/hud-rendering-repair-2026-12-12.json). Production keeps caches enabled; cache-off/native-resolution modes exist only as research controls.

## SDF outlines

Only outline entry points use SDF. `bf_try_draw_outline` and `bf_try_draw_ui_outline` share `bf_try_draw_sdf`; one successful call draws the outline and text together and skips the old outline group. The SDF source size is four times the logical layout size and is drawn at `0.25`. Outline distance preserves the caller's logical radius and local scale; radii above the supported texture limit fall back to the original drawing.

Named keyed-run and co-op outline calls also have adapters: supported language fonts enter the SDF renderer once; unsupported fonts/shaders/radii call the preserved original helper. Plain keyed runs retain the bitmap path. The co-op wrapper retains the original helper's final draw color.

Eight additional extraction/title, wheel and co-op helpers use scoped border/body call replacements. The original functions retain their font selection, positions, loops, branches, alignment restoration and return values. Border calls collect drawing arguments; the final body call validates a complete four- or eight-neighbour group and draws it through SDF once. Mismatched geometry, fonts, colors or transforms replay the original passes; unknown fonts and custom shaders draw immediately. This avoids copying each helper's layout into a replacement implementation. The exact entry points and font-role limits are documented in [text rendering paths](text-rendering-paths.md#independent-outline-groups).

The package carries `outline.bin` for the custom HLSL pixel shader. GameMaker still creates the SDF font; the shader reads the distance field, applies derivative-based edge smoothing, and keeps body and outline alpha separate. The wrapper temporarily selects the required filter and restores caller state. The built-in effects path remains unused because its current output does not provide the required outline behavior.

SDF page budgets grow from 1024 up to the required size, capped at 4096 unless the caller already requests a larger page. Larger pages and density copies consume more memory; the budget does not promise that arbitrary text remains resident.

## Compiler compatibility

Call redirection changes only `ValueFunction` on a direct `Call` instruction. The opcode, argument count, value types, stack operations, branches, resource/variable references and instruction order remain intact. Exact native signatures and explicit optional-argument ranges for reviewed game helpers are checked before redirection. Dynamic-call instructions and original function-pointer operands remain untouched. UI native-function registration and Catspeak/Katspeak drawing-preset getters adapt known text callables at the registration boundary; names and unrelated functions/presets remain intact. The helper initializer runs before original initializers so early registrations can use those adapters. Original initializer order relative to other original initializers is preserved. The helper root and the language setter's native font call are excluded from recursive redirection.

Both `color` and `colour` spellings of native text calls map to the same helpers. Instruction comparisons normalize those equivalent direct-call targets through an existing original function resource; pointer values are not normalized or replaced. The independent auditor also rejects any remaining recognized native font calls in original game roots, except the language setter's retained native font selection. [Coverage evidence](../research/evidence/text-coverage-2026-12-12.json) distinguishes this call-level coverage from cached-surface and font-role limits.

Only the eleven named structural roots undergo GML recompilation. The patch snapshots every other root's instruction signatures and complete CODE metadata, and snapshots argument/constructor-related metadata for all original entries. Comparison normalizes only approved callee substitutions. Structural roots additionally retain every original variable-binding count within each named function/closure scope. Unknown boundaries, dropped bindings, incompatible call signatures or unexpected metadata changes abort import.

The independent auditor accepts quest surface calls and grouped-outline calls only inside their respective named functions. Grouped-outline import checks the original function boundary, expected drawing-call count and absence of direct shader/surface/GPU/matrix operations before buffering its drawing calls. These checks are version contracts; unrecognized layouts abort import rather than broadening the replacement scope.

HUD, quest, AI and co-op roots therefore preserve their original struct constructors and field access. This replaces the former `.until` rewrite and HUD-only `room` repair. Both reported room failures came from the broader source round trip: the anonymous struct field named `room` became an engine room write, leaving the intended field absent. The independent full-file audit rejects that older output and verifies the current preservation boundary. See [bytecode preservation evidence](../research/evidence/bytecode-patch-upgrade-2026-12-12.json).

These checks protect the unchanged game logic and the structural adapters' variable/calling conventions. They do not prove the final pixels or every rendering-state interaction. Current runtime acceptance is tracked separately in [project status](project-status.md).

The implementation document is complete when it describes the behavior currently present in source and generated configuration. Historical experiments, path inventories, and acceptance records belong in the linked research and status documents.

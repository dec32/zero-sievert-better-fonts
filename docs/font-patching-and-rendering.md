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

The CSX entry is intentionally single. It validates and queues known roots, shares the redirect and matching machinery, and imports one runtime global script. Runtime font, layout, sampling, and cache policy live in GML; shader bytecode is built by Python. The loader does not resolve arbitrary `#load` modules, so splitting the player-facing CSX into independent post files would change execution ordering.

## Patch surface

The patch handles language construction, known direct font setters, ordinary text and measurement calls, six outline roots, three scroll-surface roots, and the supported AI `.until` access pattern. Unknown fonts, `__uiDefaultFont`, unsupported structures, custom shaders, non-target languages, and invalid outline requests retain their original behavior or fall back.

Language construction reads generated `languages` and `default` entries. It uses exact language IDs: simplified Chinese maps to SC, Japanese to JP, traditional Chinese to TC, and every other non-empty ID uses the default TC/LGC profile. Empty IDs select no custom configuration.

The runtime preserves CSV, language IDs, display names, logical layout fields, colors, alpha, transforms, and caller state. Font handles are selected only when they belong to the language-font set; an unset helper inherits the caller's font state.

## Bitmap text

Ordinary text and measurement use anti-aliased bitmap fonts. Six layout fonts use the generated `font_sizes`; output-density bitmap copies are created on demand and keyed by rounded density. The cache keeps at most four density groups with at most six profiles each, releases mod-owned copies after language rebuild, and falls back to the layout font when creation fails.

The target pixel scale comes from the actual render target. Local UI surfaces use their own pixel size; GUI uses the application output region divided by the logical GUI size; world text keeps a stable four-times source. A 1:1, unrotated path uses point sampling and aligns the complete line frame to the target pixel grid. Real scaling, rotation, non-equal transforms, custom shaders, and unsupported targets use the original filtering path. Drawing restores the caller's font, alignment, filter, shader, color, and blend state.

Measurement and drawing share the same logical line frame, baseline compensation, wrapping width, and explicit line spacing. The model and formulas are defined in [font metrics](font-metrics.md).

## UI surfaces

`PatchUiSurface` adapts `uiClassScrollBox`, `uiClassScrollBoxCredits`, and `uiClassScrollBoxMap`. It uses paired premultiplied-alpha begin/draw helpers, aligns 1:1 composition to the target grid, preserves overall alpha, and restores blend, filter, and shader state. Nested surfaces are supported when their write mode matches the supported standard mode. Custom shaders and non-standard blend modes retain the original path.

## SDF outlines

Only outline entry points use SDF. `bf_try_draw_outline` and `bf_try_draw_ui_outline` share `bf_try_draw_sdf`; one successful call draws the outline and text together and skips the old outline group. The SDF source size is four times the logical layout size and is drawn at `0.25`. Outline distance preserves the caller's logical radius and local scale; radii above the supported texture limit fall back to the original drawing.

The package carries `outline.bin` for the custom HLSL pixel shader. GameMaker still creates the SDF font; the shader reads the distance field, applies derivative-based edge smoothing, and keeps body and outline alpha separate. The wrapper temporarily selects the required filter and restores caller state. The built-in effects path remains unused because its current output does not provide the required outline behavior.

SDF page budgets grow from 1024 up to the required size, capped at 4096 unless the caller already requests a larger page. Larger pages and density copies consume more memory; the budget does not promise that arbitrary text remains resident.

## Compiler compatibility

AI roots can contain debug text, so font integration recompiles non-drawing functions in those roots. The supported `.until` rewrite accepts simple member and array chains and simple assignments. It uses explicit structure access functions instead of the compiler form that converts the string field name to an integer index. Unsupported structure stops the import. The runtime regression is described in [runtime verification](verification-runtime.md).

The implementation document is complete when it describes the behavior currently present in source and generated configuration. Historical experiments, path inventories, and acceptance records belong in the linked research and status documents.

# Project Status

This page records only evidence-supported acceptance scope. Current font rationale is in [font selection](font-selection.md); configuration and build usage are in [font configuration](font-configuration.md), [font building](font-building.md), and [development build and test](build-install-and-test.md).

## Fixed input

| Input | Verified version |
| --- | --- |
| Game | ZERO Sievert 1.4.13 / Mod API 3 |
| Windows runner | 2026.0.0.23 |
| GMLoader | 1.1.0.0, Senjay-id line |
| Original data | SHA-256 and input identity in [inputs.json](../research/inputs.json) |

These conclusions apply to the listed input only. They do not extend to another game version, platform, or arbitrary mod combination. Historical evidence remains tied to its recorded font and input.

## Accepted scope

The 2026-12-09 build and coverage report records three routed regional fonts, no missing glyphs in the original 13 CSV files, 893 distinct modern Korean syllables used by the original Korean CSV, and 90 offline regression checks. The Korean result does not cover arbitrary Korean text; coverage does not establish regional glyph review.

| Area | Supported evidence and limits | Evidence |
| --- | --- | --- |
| Font and language entries | The recipe produces SC, TC, and JP outputs with explicit language entries and a TC/LGC default. | [TOML build integration](../research/evidence/toml-font-builder-integration-2026-12-06.json) |
| Glyph coverage and regional forms | Current routed CSVs have no missing glyphs; regional base glyphs and widths were preserved in recorded checks. Overlay coverage is not regional visual approval. | [Current build](../research/evidence/nanumsquareround-build-2026-12-09.json), [recipe check](../research/evidence/kosugi-toml-build-2026-12-06.json) |
| Font construction | Uniform transforms, output metrics, and recorded offline raster comparisons passed for the tested inputs. | [Recipe check](../research/evidence/kosugi-toml-build-2026-12-06.json) |
| Windows font loading | Full and subset SC, TC, and JP exports load through GDI after BMP cmap repair. Full-font outlines, component references, advances, Unicode mappings, and 18 offline raster samples per region were preserved. The 103-check regression run passed with one Node-dependent check skipped; both isolated GMLoader flows passed. This does not accept full game pages. | [Windows cmap check](../research/evidence/windows-font-cmap-compatibility-2026-12-09.json) |
| Inventory currency alignment | The isolated runner captured the real `class_ui_text` path; the new bitmap origin rule aligned the six digits. The adjacent ₽ remains an independent sprite. | [Inventory path](../research/evidence/inventory-currency-path-2026-12-07.json), [raster origin](../research/evidence/currency-raster-origin-2026-12-07.json) |
| Build and package | The recorded regression and rendering-host checks passed for the package; the repaired runtime has not yet been deployed to the normal game directory. | [Raster origin](../research/evidence/currency-raster-origin-2026-12-07.json) |
| GMLoader integration | The repair package passed isolated standard and color-alias compilation and serialized-output inspection. | [Inventory path](../research/evidence/inventory-currency-path-2026-12-07.json), [isolated compile](../research/evidence/currency-raster-origin-2026-12-07.json) |

## Supporting evidence

| Area | Evidence and limit | Evidence |
| --- | --- | --- |
| Size and line-frame model | Silver, Noto, and control-font experiments support the calibrated Windows model. Other font inputs still have uncovered rasterization boundaries. | [Baseline metrics](../research/evidence/font-baseline-metrics-2026-12-04.json), [font metrics](font-metrics.md) |
| Source glyph attribution | Recorded older SC and Western inputs showed differences originating in source glyphs. This does not accept the current recipe in the runner. | [Simplified Chinese diagnosis](../research/evidence/glyph-baseline-diagnosis-2026-12-06.json), [English diagnosis](../research/evidence/glyph-baseline-diagnosis-tc-lgc-2026-12-06.json) |
| Bitmap and outline split | Ordinary text and outline caching were checked on older input; new outline and surface paths have offline and compilation checks. Full page acceptance remains open. | [Split record](../research/evidence/outline-only-sdf-2026-12-05.json), [implementation](font-patching-and-rendering.md) |
| Runner error capture | The shared hook captured a Steam initialization error and restored player files by hash. SDF and AI drivers have not independently rerun the error scenario. | [Error capture](../research/evidence/runtime-probe-error-capture-2026-12-06.json) |
| Installation and release structure | Manifest install, repeat uninstall, shared-resource protection, and ZIP/directory equality have automated coverage. Workshop, MO2, and Vortex remain unaccepted end to end. | [Install tests](../tests/test_install.py), [package tests](../tests/test_package.py) |

## Open acceptance

- All six current profile sizes in the real runner.
- Full NPC, PDA, tooltip, map, scroll-surface, and long-text pages.
- 4K, other platforms, other mod combinations, and moving cameras.
- Actual traditional Chinese translation text.
- Refresh, disable, uninstall, manager, and Workshop end-to-end flows.

Historical runtime reports support only their recorded fonts and inputs. Changing the recipe requires new visual acceptance.

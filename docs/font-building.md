# Font Recipes and Builds

Font inputs are declared in [sources.toml](../sources.toml). Composition is declared by TOML recipes in [recipes/](../recipes/); the production recipe is [kosugi.toml](../recipes/kosugi.toml). Selection rationale is in [font selection](font-selection.md), language routing is in [font configuration](font-configuration.md), and release subsetting is in [font subsetting](font-subsetting.md).

## Tool responsibilities

- `tools/fontbuild/` downloads and prepares sources, applies overlays, builds recipe outputs, validates glyphs and exports reports.
- `tools/game/` locates the game, applies language policy, computes metrics, builds the shader, and handles GMLoader integration.
- `tools/preview/` renders offline specimens and candidate comparisons.

Production build and tests use the root `.venv/` and `requirements.txt`. They do not use the research environment.

## Build candidates and packages

```powershell
just setup
.venv/Scripts/python.exe tools/font_candidates.py recipes/kosugi.toml --open
.venv/Scripts/python.exe tools/font_candidates.py "recipes/*.toml" --open
.venv/Scripts/python.exe tools/font_candidates.py "recipes/*.toml" --preview-only --open
.venv/Scripts/python.exe tools/build.py --recipe recipes/kosugi.toml
```

A single candidate output contains `fonts/` and `preview/`. Multiple recipes also produce `compare/`. Candidate directories are tool-managed: a failed build keeps the previous complete result and never treats hand-written files as inputs.

A production recipe must define exactly `sc`, `tc`, and `jp`. One source may serve more than one label, and the release package copies duplicate outputs only once when possible. Korean and Western glyphs are overlays rather than independent production regions.

Font export ensures a complete Windows BMP `cmap` format 4 alongside supplementary-plane mappings. If merge fragmentation makes format 4 exceed its 16-bit size limit, export reorders internal glyph IDs by Unicode, using FontTools to update layout coverage and glyph references. It preserves outlines, advances, Unicode mappings, variation sequences, and regional ownership. Compatible inputs remain byte-for-byte copies. The candidate `build.json` records whether a map was rebuilt and glyph IDs reordered.

On Windows, package construction requires GDI `AddFontResourceExW` to load every staged font privately before replacing the previous package. The validation fonts are immediately unloaded; they are not installed into the user's font collection. FontTools parsing and FreeType rendering alone do not establish Windows GDI compatibility. Native loading does not establish full in-game rendering acceptance.

## Recipe model

The recipe names a base source and applies overlays in order. Later layers win. `missing` fills only absent glyphs; `replace` replaces existing glyphs. The supported selectors are `all`, `hangul`, `western`, and Unicode ranges. `fit` supports `none`, `han`, `hangul`, `cap-height`, or an explicit source/target probe pair. `scale`, `shift_em`, and `targets` provide controlled adjustments.

The `western` selector includes mapped Latin, Greek, Cyrillic, common symbols, combining marks, and mapped private-use helpers, while excluding East Asian punctuation. A layer receives one uniform transform; the builder does not correct individual glyphs. It synchronizes outlines, advance widths, and OpenType positioning, removes donor hinting, and normalizes UPM. CFF inputs may be converted to TrueType when merging requires it.

Sources may use `path` or `url`, archive `member`, collection `face`, variable `axes`, `truetype`, `upem`, and `drop_hints`. Recipe-relative paths resolve from the recipe directory; source-table paths resolve from the repository root.

## Cache and reports

Downloads, intermediate fonts, merge caches, and detailed reports live in ignored `.cache/fonts/`. Cache fingerprints include inputs, rules, processing code, and FontTools version. A recipe rename or specimen-only change does not invalidate a merge cache; processing-code changes do.

The default candidate is `.cache/font-candidates/kosugi/`. Its `build.json` records output paths, construction data, and local validation reports. Those reports are not portable delivery interfaces. The release package contains fonts and runtime resources, not development reports.

```powershell
research/.venv/Scripts/python.exe research/tools/inspect_merged_fonts.py --font-dir .cache/font-candidates/kosugi/fonts
research/.venv/Scripts/python.exe research/tools/inspect_kosugi_build.py
```

These checks inspect real outputs, CSV coverage, metrics, and offline specimens. They do not accept complete game pages or runtime rendering; see [project status](project-status.md).

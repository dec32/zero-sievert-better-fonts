# Font Recipes and Builds

Font inputs are declared in [recipes/shared/sources.toml](../recipes/shared/sources.toml). Composition is declared by TOML recipes in [recipes/](../recipes/); the production recipe is [kosugi.toml](../recipes/kosugi.toml). Selection rationale is in [font selection](font-selection.md), language routing is in [font configuration](font-configuration.md), and release subsetting is in [font subsetting](font-subsetting.md).

## Tool responsibilities

- `tools/fontbuild/` downloads and prepares sources, plans character ownership, builds recipe outputs, validates glyphs and exports reports.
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

Keep family recipes directly in `recipes/` and shared inputs in `recipes/shared/` so that `recipes/*.toml` matches only recipes. A single candidate output contains `fonts/` and `preview/`. Multiple recipes also produce `compare/`. Candidate directories are tool-managed: a failed build keeps the previous complete result and never treats hand-written files as inputs.

Family previews and packages both use the selected game's reference font and routed text. Set `GAME_DIR` or pass `--game-dir`. Default previews show the relevant regional sample alongside the same shared samples. Explicit `[specimen]` texts are shown verbatim. `--preview-only` redraws previously built files.

Font export ensures a complete Windows BMP `cmap` format 4 alongside supplementary-plane mappings. If merge fragmentation makes format 4 exceed its 16-bit size limit, export reorders internal glyph IDs by Unicode, using FontTools to update layout coverage and glyph references. It preserves outlines, advances, Unicode mappings, variation sequences, and regional ownership. Compatible files pass through this final export step unchanged. The candidate `build.json` records whether a map was rebuilt and glyph IDs reordered.

On Windows, package construction requires GDI `AddFontResourceExW` to load every staged font privately before replacing the previous package. The validation fonts are immediately unloaded; they are not installed into the user's font collection. FontTools parsing and FreeType rendering alone do not establish Windows GDI compatibility. Native loading does not establish full in-game rendering acceptance.

## Recipe model

The [family design notes](font-family-design.md) explain the mixed-script measurements and the proposed changes to calibration and coverage. The following settings describe the current builder.

Family recipes use the [shared source catalog](../recipes/shared/sources.toml) and [shared coverage](../recipes/shared/coverage.toml) automatically. A typical recipe only selects fonts and fallback order.

```toml
lgc = "latin_face"
fallback = ["tc", "jp", "kr", "sc"]

[variants]
sc = "simplified_face"
tc = "traditional_face"
jp = "japanese_face"
kr = "korean_face"
```

The `lgc` key selects the source for the shared `[lgc]` coverage and the standalone `lgc.ttf` output. The generated runtime JSON uses `default` for the language routing rule.

For an experiment with a different repertoire, set `coverage = "shared/custom.toml"` above `[variants]`. An explicit path resolves relative to the recipe. Omitting it always selects the repository’s shared coverage, even for external recipes.

Copy the recipe under another name to compare a different combination. Change the alias for a role once. Every reference in the optional ordered `fallback` array follows that role. Unknown roles, duplicate roles and unknown source names fail before downloads. Several roles may use the same source. The builder visits a source at most once in each search. Standalone `fonts` and `overlays` specimens remain available for offline font-tool tests only.

The builder resolves character ownership before extracting disjoint subsets. It measures the complete sources against Silver, fits each source by character category and merges the assigned glyphs once per output. Each static TTF uses the LGC source's horizontal line metrics. See [calibration](font-metrics.md) and [coverage](font-subsetting.md) for the exact rules.

Sources may use `path` or `url`, archive `member`, collection `face`, variable `axes`, `truetype`, `upem`, and `drop_hints`. Local paths resolve relative to the TOML file declaring them. For shared sources the base directory is `recipes/shared/`.

## Cache and reports

Downloads, intermediate fonts, merge caches, and detailed reports live in ignored `.cache/fonts/`. Cache fingerprints include inputs, rules, processing code, and FontTools version. A recipe rename or specimen-only change does not invalidate a merge cache; processing-code changes do.

The default candidate is `.cache/font-candidates/kosugi/`. Package builds stage separate copies under `.cache/package-fonts/<recipe>/release/` or `full/`. Each output directory’s `build.json` records output paths, construction data, and local validation reports. Those reports are not portable delivery interfaces. The release package contains fonts and runtime resources, not development reports.

```powershell
research/.venv/Scripts/python.exe research/tools/inspect_recipe_fonts.py --font-dir .cache/font-candidates/kosugi/fonts
```

These checks inspect real outputs, CSV coverage, metrics, and offline specimens. They do not accept complete game pages or runtime rendering; see [project status](project-status.md).

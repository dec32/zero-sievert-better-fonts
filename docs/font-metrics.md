# Font Metrics, Baselines, and Standardized Configuration

This page defines the offline metric model used by the configuration generator. Current acceptance limits are in [project status](project-status.md); runtime drawing behavior is in [patch implementation](font-patching-and-rendering.md).

## Metric targets

The game maps many embedded roles to six external font profiles. A replacement should preserve the proportions of:

- CJK ink-box height and advance width;
- Latin cap height and x-height;
- digit `0` advance;
- Latin descender and baseline relationship.

The model uses normalized OpenType and outline measurements rather than the embedded FONT `EmSize`.

| Probe | Meaning |
| --- | --- |
| `H` | Latin cap height |
| `x` | Latin x-height |
| `0` | digit advance |
| `g` | descender and baseline relationship |
| `水` | CJK advance and outline |
| `BASE.icfb` / `BASE.icft` | declared CJK ink-box bounds |

CJK mode requires all five probe characters. LGC mode requires `H`, `x`, `0`, and `g`. Missing required probes stop generation.

If BASE ICF data is present, the builder uses it. Otherwise it estimates CJK bounds from the fixed set `水中日月田国木永人大小`, records which valid glyphs were used, and measures `水` separately.

## Size calculation

For each font:

```text
metric_em = metric_in_font_units / unitsPerEm
candidate_size = reference_size × reference_metric_em / custom_metric_em
```

The production size is a weighted geometric mean. CJK mode weights CJK ink-box height `.35`, `水` advance `.25`, `H` `.15`, `x` `.10`, `0` `.10`, and `g` `.05`. LGC mode weights cap height `.35`, x-height `.30`, digit advance `.20`, and descender `.15`.

The six reference sizes come from the original English `languages.json` entry. The continuous result is passed directly to `font_add`; it is not rounded to an integer or quarter-pixel. The runtime's returned size is used when calculating the final drawing scale.

## Baseline and line height

The builder selects OS/2 typo metrics when `USE_TYPO_METRICS` is set; otherwise it selects hhea metrics. The calibrated Windows file-font model is:

```text
factor = requested_size × 96 / 72 / unitsPerEm
baseline_px = ceil(selected_ascent × factor)
native_line_height = floor((ascent + descent + lineGap) × factor + 0.5)
baseline_shift = reference_baseline_px - custom_baseline_px
virtual_line_height = max(reference_native_line_height, safe_ink_height)
```

The 96/72 factor is an observed Windows GameMaker file-font model, not a universal platform guarantee. Do not round the converted em size before calculating the baseline.

`font_offset.x/y` remains the original layout anchor. `font_vertical.baseline_shift` compensates for the replacement font and is applied once. Explicit `linebreak_height` remains a logical baseline step. If a font's safe ink envelope exceeds the reference step, the generator expands it to prevent overlap; original line placement is then no longer guaranteed.

The safe ink height uses the measured outline envelope. LGC mode uses available Latin accented and descender glyphs; CJK mode also uses the CJK envelope. This does not guarantee every combining sequence.

## Drawing and measurement

The eight ordinary drawing wrappers and measurement wrappers must use the same logical line frame, baseline, line spacing, wrapping width, and final-line behavior. Transformed drawing applies baseline compensation with the caller's vertical scale and rotation. `string_height_ext` includes the native final cell, so measurement replaces that cell with the reference logical frame.

The implementation uses native layout sizes for ordinary bitmap text and four-times logical sizes for SDF outlines. Density copies and SDF scale are runtime behavior, not parallel configuration arrays.

## Diagnose a baseline complaint

First compare the same original text at the same logical origin and font slot. Check selected OS/2 versus hhea metrics, the measured native line cell and the caller's explicit line spacing before changing the size formula. The numeric regression fixture in `tests/fixtures/font-baseline-metrics.json` is extracted from the retained [Windows calibration](../research/evidence/font-baseline-metrics-2026-12-04.json); it tests the observed model, not the current recipe's final pixels.

A glyph outline's lower bound, its thresholded raster bounding box and its line baseline are different measurements. An ink threshold can remove a thin bottom row without moving the glyph. Compare source outlines and advances at a shared baseline before adding any per-character correction. For a one-pixel mismatch that depends on a fractional origin, inspect final target-pixel alignment and filtering instead; [currency-origin evidence](../research/evidence/currency-raster-origin-2026-12-07.json) records this distinction. Record the render target and scale, since a correct font can still be downsampled by a HUD cache.

## Boundaries

A common baseline does not make every glyph's visible bottom equal. Overshoot, descenders, and internal glyph design can move individual outlines relative to the cell. A source-font comparison, an integer FreeType specimen, or a CSV coverage result cannot accept final runtime placement.

Historical experiments with older SC and Western inputs remain evidence for those inputs only. New recipes require new output inspection and runtime checks. Use [font selection](font-selection.md) for the current rationale and [runtime verification](verification-runtime.md) for the applicable probes.

# Font Metrics, Baselines, and Standardized Configuration

This page defines the offline metric model used by the configuration generator. Current acceptance limits are in [project status](project-status.md); runtime drawing behavior is in [patch implementation](font-patching-and-rendering.md).

## Shared family coordinates

The English entry in the selected game's `languages.json` supplies Silver and the six logical reference sizes. The [family builder](../tools/fontbuild/family.py) measures complete source fonts before subsetting. Every output uses the LGC source's units per em, hhea line metrics, OS/2 typo metrics and metric-selection flag.

First compute the LGC size ratio `L` as the weighted geometric mean of Silver's normalized measurements divided by the LGC source's measurements. Weights are .35 for the top of `H`, .30 for the top of `x`, .20 for the advance of `0` and .15 for the descender of `g`. Nonpositive measurement pairs are skipped and the remaining weights are normalized. The LGC source must supply all four characters. Its own LGC geometry stays at native scale. Supplemental LGC sources align to its `H` bounds, or use only UPM normalization if they lack `H`.

## Regional fitting

The Han sample is `水中日月田国木永人大小`. The Hangul sample is `가나다라마바사아자차카타파하`. Each source and Silver use the same sample. The measurements are the union of ink bounds and the median advance in original font units. For a regional donor without the requested sample, such as a punctuation source, the other regional sample is used when complete. Unmeasurable regional sources fail calibration.

```text
units = lgc_upem / (silver_upem × L)
scale = units × (silver_height / source_height)^(35/60)
              × (silver_advance / source_advance)^(25/60)
shift_y = silver_ink_center × units - source_ink_center × scale
```

Apply the same transform to every assigned glyph in the source/category pair. Kana, Bopomofo and regional punctuation follow their regional layer. The builder scales advances and positioning, translates anchors, removes incompatible hinting and recomputes Windows clipping bounds from fitted outlines. No per-character alignment or sequential fitting against another merged font is involved.

## Game profiles

The generator measures the four shared LGC probes in each final TTF and applies the same size calculation to all six reference sizes. The result is continuous. The runtime uses the size returned by `font_add` when determining drawing scale. CJK-specific profile estimation remains available for standalone metric comparisons, outside this package path.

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

Safe ink height includes each finished font’s full vertical bounding box and the measured probe bounds. A tall regional glyph can expand an explicit line step in that output alone. This does not guarantee every combining sequence.

## Drawing and measurement

The eight ordinary drawing wrappers and measurement wrappers must use the same logical line frame, baseline, line spacing, wrapping width, and final-line behavior. Transformed drawing applies baseline compensation with the caller's vertical scale and rotation. `string_height_ext` includes the native final cell, so measurement replaces that cell with the reference logical frame.

The implementation uses native layout sizes for ordinary bitmap text and four-times logical sizes for SDF outlines. Density copies and SDF scale are runtime behavior, not parallel configuration arrays.

## Diagnose a baseline complaint

First compare the same original text at the same logical origin and font slot. Check selected OS/2 versus hhea metrics, the measured native line cell and the caller's explicit line spacing before changing the size formula. The numeric regression fixture in `tests/fixtures/font-baseline-metrics.json` is extracted from the retained [Windows calibration](../research/evidence/font-baseline-metrics-2026-12-04.json); it tests the observed model, not the current recipe's final pixels.

A glyph outline's lower bound, its thresholded raster bounding box and its line baseline are different measurements. An ink threshold can remove a thin bottom row without moving the glyph. Compare source outlines and advances at a shared baseline before adding any per-character correction. For a one-pixel mismatch that depends on a fractional origin, inspect final target-pixel alignment and filtering instead; [currency-origin evidence](../research/evidence/currency-raster-origin-2026-12-07.json) records this distinction. Record the render target and scale, since a correct font can still be downsampled by a HUD cache.

## Boundaries

A common baseline does not make every glyph's visible bottom equal. Overshoot, descenders, and internal glyph design can move individual outlines relative to the cell. A source-font comparison, an integer FreeType specimen, or a CSV coverage result cannot accept final runtime placement.

Historical experiments with older SC and Western inputs remain evidence for those inputs only. New recipes require new output inspection and runtime checks. Use [font selection](font-selection.md) for the current rationale and [runtime verification](verification-runtime.md) for the applicable probes.

## SC mixed text experiment

The [VM comparison](../research/evidence/sc-alignment-2026-12-13.json) isolates placement within a line. The older SC composition fitted the Western layer to the SC source's own `H`. Its `中` and `H` outline centers were 350.5 and 341 in 1,000 units per em. The family builder places the Han sample at Silver's center while leaving the Latin layer at native size. In this SC build the two centers are 505.5 and 324.5. Moving the whole line with `baseline_shift` preserves that difference.

The position control kept the production Han scale and advances. It used the SC source's native relationship between Han and capital letters to set the primary layer's center. With `C` denoting the midpoint of the vertical ink bounds and `h` their height, the test used

```text
r = h(LGC H) / h(SC H)
target = C(LGC H) + r × (C(SC Han) − C(SC H))
shift_y = target − scale × C(SC Han)
```

For these inputs that changes the primary Han translation from +126.96 to −45.16 units. Those values depend on the fonts. The proportion control also set the Han scale to `r`, recovering the old ratio of Han to capital height but changing 5,976 advances. Neither control changes production behavior. The test leaves fallback donors untouched and does not establish their alignment.

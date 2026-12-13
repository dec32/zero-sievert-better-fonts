# Regional font subsets and mixed-script alignment

The `regional-font-subset` branch builds five fonts. **Resume with experiment B, fitting each regional source to the LGC capital H.** The production builder still fits regional glyphs to Silver. The alignment experiments only run in a research copy.

## What works today

The [recipe](../recipes/kosugi.toml) selects a shared Latin, Greek and Cyrillic (LGC) source, four regional sources and an ordered list of fallback roles. Each output combines the shared repertoire with its own required text. Regional outputs also include their own repertoire. Fallback fills gaps using the selected roles without repeating source names. The [source catalog](../recipes/shared/sources.toml) describes how to obtain each face.

The builder collects language names from the game. The [coverage file](../recipes/shared/coverage.toml) adds explicit menu labels for Better Translation through `[required].shared` so that all five fonts can display them even when the mod is absent at build time. The [coverage rules](font-subsetting.md) also protect routed game text. Review unexpected translation characters at the source before adding permanent exceptions.

## Why the alignment needs to change

The previous three-font build fitted the Western layer to each regional face's own H. This preserved the relationship between capitals and Han glyphs in the regional design. The five-font build retains the LGC outlines but places Han glyphs at Silver's ink center. In mixed Simplified Chinese text, capitals and digits consequently look too low. Moving the whole line cannot change the distance between glyphs on that line.

The [VM measurements](../research/evidence/sc-alignment-2026-12-13.json) compare four cases at six sizes. The center gap below uses visible bounding boxes for H and 中 on a 1× surface. The last column uses the same mixed sample at a wrapping width of 340 logical pixels.

| Case | H below 中 at slot 3 | H below 中 at slot 6 | Sample width at slot 3 | Wrapped height at slot 3 |
| --- | ---: | ---: | ---: | ---: |
| Previous three-font build | 0 px | 0.5 px | 375 px | 54 px |
| Current family build | 2.5 px | 10 px | 363 px | 54 px |
| A · Adjust Han position only | 0 px | 0.5 px | 363 px | 54 px |
| B · Fit the regional H to the LGC H | 0 px | 0 px | 339 px | 27 px |

A preserves all 7,422 advances. B also recovers the earlier Han-to-capital height ratio of about 1.29, down from 1.49. That is why B is the preferred direction. It changes 5,976 advances, so wrapping needs review. The earlier build and B share proportions but differ in absolute size.

## Selected model, pending implementation

Keep Silver as the reference for game sizes and line layout. Keep the LGC face in its native coordinates. Measure the bottom and top of H in each complete source before subsetting. Map each donor's H to the LGC H with one uniform transform.

```text
scale   = (lgc_top - lgc_bottom) / (donor_top - donor_bottom)
shift_y = lgc_bottom - scale * donor_bottom
```

Apply this scale to outlines, advances and positioning. Apply the vertical shift to outlines and anchors. A source should keep the same transform wherever it contributes glyphs. Avoid per-character corrections and recipe-specific offsets.

The [SC comparison](font-metrics.md#sc-mixed-text-experiment) changed only the primary SC layer. Before replacing the [production calibration](../tools/fontbuild/family.py), decide how to handle donors without a usable H and check whether each regional face's Latin design is a reliable anchor. Verify fallback glyphs, punctuation, clipping, line spacing, wrapping and SDF outlines across SC, TC, JP and KR. Start with the [reproduction steps](verification-runtime.md#sc-mixed-text-comparison). Preserve the original Silver-based control when changing the builder.

## Recipe simplification, pending implementation

Keep font choices and fallback order visible to people trying different combinations. Keep acquisition details such as archive members, collection faces and variable axes in the shared source catalog. A display name could come from font metadata when omitted.

Move stable coverage rules into the builder. These include Unicode data pins, scripts, blocks, partial ranges, regional IICore membership, punctuation and Hangul filtering. Preserve the selected character sets during the move. IICore supplies ideographs only. Keep extra required text editable in a proposed `recipes/shared/required.toml`, with `shared` for all outputs and optional per-output keys. The existing coverage file and its override still work on this branch.

## Deferred Greek and Cyrillic source overrides

Some Latin faces lack Greek or Cyrillic coverage or have unsuitable designs. If that becomes a priority, consider optional source overrides within LGC. An explicit choice would take precedence even when the Latin face contains the glyph. Omitted scripts could use the Latin face. Digits and common punctuation would stay with Latin by default.

Latin H (U+0048), Greek Η (U+0397) and Cyrillic Н (U+041D) are candidate anchors to test. Mixed combining marks, missing glyph priority and the recipe syntax remain open. This extension is independent of the regional alignment work.

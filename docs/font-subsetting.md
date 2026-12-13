# Family coverage and character ownership

Every [family recipe](../recipes/kosugi.toml) uses the [shared coverage file](../recipes/shared/coverage.toml) unless it specifies a different `coverage` path relative to the recipe. Coverage describes which characters to request. The recipe selects the sources and their priority. The builder resolves the entire assignment before extracting or fitting outlines.

## Coverage

Each output includes the common `[lgc]` repertoire. A regional output adds its own `[variants.sc]`, `[variants.tc]`, `[variants.jp]` or `[variants.kr]` repertoire. There is no inheritance of another output's game text.

Each section takes the union of these selectors, then applies its own filters.

- `scripts` matches Unicode Script values among available source mappings. Supported values are Latn, Grek, Cyrl, Bopo, Hira, Kana and Hang.
- `ranges` selects available mappings in inclusive intervals such as `U+3000-303F` or a single code point. Explicit ranges cover shared punctuation such as the Japanese middle dot and prolonged sound mark. Invalid ranges and surrogates fail validation.
- `iicore` selects all members of one [kIICore](https://www.unicode.org/reports/tr38/#kIICore) source letter G, T, H, J, K, M or P. Sources overlap. The builder verifies the HTTPS Unihan archive against the SHA-256 under `[data.iicore]` and reads `Unihan_IRGSources.txt`.
- `hangul = "ksx1001"` limits modern precomposed syllables to the 2,350 two-byte EUC-KR mappings. The default `"all"` retains every available syllable. `exclude` removes explicit ranges, for example archaic Jamo.

## Source priority

Common characters use `lgc` followed by the sources named by the ordered fallback roles. Regional characters use the current variant followed by those same roles. The first source mapping wins. A variant's explicit coverage takes precedence on overlaps such as fullwidth Latin letters. The four LGC probes always come from the LGC source. A fallback cannot add arbitrary characters outside the selected coverage.

A missing ordinary character is recorded when requested by IICore or present in the catalog of participating faces but unavailable in the applicable chain. The builder does not enumerate entire Unicode blocks as missing. Successful fallback does not certify regional orthography.

## Required text

Each output also needs every menu `display_name`, its own routed CSV text and its [metric probes](font-metrics.md). The game metadata takes precedence for CSV routing. Extra CSVs are classified by language directory, using the [runtime language policy](font-configuration.md). Unicode control characters are excluded from this requirement. Game text can restore excluded characters. Missing CSVs do not shrink the ordinary repertoire.

For required characters outside the ordinary sets, the script and punctuation ranges determine the category. After the preferred chain, the builder can try the other chain for that output. An unresolved required code point fails the build. The builder checks non-whitespace, non-format required glyphs for contours and separately checks menu labels for visible outlines.

## Verification

```powershell
.venv/Scripts/python.exe tools/build.py --no-subset
```

This diagnostic includes all reachable mappings for each output while preserving assignment priority, fitting and required-text checks. It uses a separate package font directory. Both modes preserve composite and layout closure and variation sequences, check the exact merged Unicode map, repair Windows BMP mappings as needed and require native loading on Windows.

The ignored `.cache/fonts/family/` reports list the assigned points per source and category, transforms, required points, unavailable points and input/output hashes. The cache also accounts for code, FontTools, the reference font and the coverage policy. Reports are excluded from releases. See [verification scope](project-status.md).

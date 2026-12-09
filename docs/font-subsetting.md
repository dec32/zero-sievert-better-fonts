# Font Subsetting

Production builds apply the `[subset]` policy in the selected [recipe](../recipes/) after all overlays and merges. Subsetting starts from each finished font's complete Unicode coverage and applies the declared repertoires and exclusion ranges. It never treats the original game's vocabulary as the coverage limit.

## Policy

The production policy is declared in [the production recipe](../recipes/kosugi.toml). Unified Han ideographs are limited to the IICore common-use repertoire, with game-specific exceptions. Modern Hangul syllables use KS X 1001. Modern Jamo, kana, Western scripts, punctuation, symbols, whitespace, compatibility ideographs, and other mapped characters remain outside these repertoire filters; explicit exclusion ranges remove archaic Jamo.

All mapped characters found in the selected game's original language CSVs, language display names, and metric probes are protected even when an exclusion would remove them. Protection is shared across regions. It supplements general-purpose coverage; it does not replace it or add glyphs missing from the full recipe output. Missing CSVs do not narrow coverage or disable the range policy.

Recipes without `[subset]` retain full coverage. A generic recipe can declare:

```toml
fonts = { sc = "regional_sc", tc = "regional_tc", jp = "regional_jp" }

[subset]
hangul = "ksx1001"
exclude = ["U+A960-A97F", "U+D7B0-D7FF"]
```

`exclude` accepts inclusive Unicode ranges or single code points. Surrogates, reversed ranges, unknown fields, and invalid policies fail validation.

`hangul = "all"` leaves modern precomposed Hangul syllables outside the exclusion rules. `hangul = "ksx1001"` additionally removes modern syllables outside the 2,350 two-byte EUC-KR mappings in KS X 1001, except protected game characters. Python's eight-byte EUC-KR fallback sequences do not count as KS X 1001 mappings. This setting reduces coverage of valid modern Korean words and names; it is not a list of impossible syllables. Unicode represents all 11,172 modern syllable combinations; see the [Unicode Korean FAQ](https://www.unicode.org/faq/korean.html).

## Han repertoire and precedent

Other projects use defined character lists rather than assuming that every ideograph in the basic Unicode block is common. [lxgw-wenkai-subset](https://github.com/airinghost/lxgw-wenkai-subset) offers a GB2312 repertoire of 6,763 Han characters; [TTF-Min](https://github.com/ZaneL1u/TTF-Min) uses the 8,105-character General Standard Chinese Characters table. These primarily target simplified Chinese. [CYanHeiHK](https://github.com/greatdou/CYanHeiHK) uses IICore as a basis for its subset, then applies its own regional filtering and additions.

This project uses the complete IICore repertoire, not CYanHeiHK's modified list. IICore contains 9,810 common-use CJK unified ideographs across East Asian regions; see the [Unicode definition](https://unicode.org/glossary/#iicore). The same list applies to SC, TC, and JP to keep cross-language common text available while preserving each font's existing regional glyph design. A font can only retain members it already covers. Rare basic-block Han can be removed, and common extension-block Han can be retained. IICore is a standard repertoire, not a guarantee for every word, name, or mod.

`han = "iicore"` reads the `kIICore` property from `Unihan_IRGSources.txt` in a versioned Unihan ZIP. `[subset.iicore]` in the recipe pins its HTTPS `url` and `sha256`. A missing declaration, hash mismatch, or missing property data fails the build. The archive remains in the ignored font download cache; the build does not require the research environment. `han = "all"` or an omitted `han` disables the Han repertoire filter. Explicit `exclude` ranges still apply.

Mods may use any retained character, including characters absent from the original game. A mod using excluded rare characters still needs an expanded policy or full coverage:

```powershell
.venv/Scripts/python.exe tools/build.py --no-subset
```

`--no-subset` keeps the complete recipe outputs through the same profile and package pipeline.

## Verification and reports

The subsetter retains OpenType layout features, composite glyph closure, and variation sequences for retained characters. It verifies the resulting Unicode mapping against the requested set before publishing the font and restores the complete Windows BMP `cmap` format 4 when needed. Shared source outputs with the same coverage remain shared. Package construction also checks native GDI loading on Windows; see [font building](font-building.md).

The ignored `.cache/fonts/subset/` cache is keyed by font contents, retained code points, policy (including the data pin), processing code, and FontTools version. Cached output hashes are checked before reuse. Each `subset.json` records the exact removed code points and characters, retained count, and font hashes. Build output prints each font's size and removal count. Reports remain outside the release package.

Recipe fitting runs against complete sources. Package profiles are calculated from the subset outputs, with metric probes protected. CSV coverage, offline metrics, package validation, and actual runner rendering remain separate checks.

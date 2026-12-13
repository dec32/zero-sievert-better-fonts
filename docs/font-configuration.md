# Font Sources and Generated Configuration

Fonts are built from the [TOML recipe](../recipes/kosugi.toml). This page defines language routing, generated package layout, and configuration semantics. Selection rationale is in [font selection](font-selection.md); build behavior is in [font building](font-building.md).

Output labels follow the [Noto CJK font naming convention](https://github.com/notofonts/noto-cjk): SC, TC, JP, and KR. LGC denotes Latin, Greek, and Cyrillic coverage, as in [DejaVu LGC](https://github.com/dejavu-fonts/dejavu-fonts). These are font-product labels, not a uniform set of ISO language codes; the game language ID for the KR output remains `korean`.

## Language routing

| Game language ID | Font file |
| --- | --- |
| `chinese_simplified` | SC |
| `japanese` | JP |
| `chinese_traditional` | TC |
| `korean` | KR |
| Any other non-empty ID | LGC |

The Python policy in [languages.py](../tools/game/languages.py) and the runtime use these exact matches. Empty IDs select no custom configuration. Non-official IDs are not inferred by prefixes, suffixes, regular expressions, or translation aliases.

All outputs use the same LGC size calculation. The builder has already calibrated the Han and Hangul geometry against the game's reference. It checks the safe line spacing of each finished file separately.

## Generated package

```text
dist/better-fonts/
└── mods/
    ├── csx/post/better_fonts.csx
    └── BetterFonts/
        ├── VERSION
        ├── runtime.gml
        ├── font-config.json
        ├── outline.bin
        └── fonts/
            ├── sc.ttf
            ├── tc.ttf
            ├── jp.ttf
            ├── kr.ttf
            └── lgc.ttf
```

`font-config.json` has two top-level fields:

- `languages`: explicit entries for `chinese_simplified`, `chinese_traditional`, `japanese`, and `korean`;
- `default`: the standalone LGC font with the LGC profile for every other non-empty ID.

Each profile contains only the fields used by the game:

- `font`: package-relative font path;
- `font_sizes`: six continuous logical sizes;
- `font_offset`: original x/y anchors and explicit line-break spacing;
- `font_vertical`: baseline shift and logical line height;
- `font_ascent`: the calibrated ascent factor;
- `antialias`: font creation and drawing behavior.

The builder computes these values from the finished fonts and the original English Silver reference. Do not edit generated JSON by hand. The model and formulas are in [font metrics](font-metrics.md).

## Commands

```powershell
just setup
.venv/Scripts/python.exe tools/font_candidates.py recipes/kosugi.toml
.venv/Scripts/python.exe tools/build.py
```

The builder reads original language and font data from the game location. Use `--game-dir` or `GAME_DIR` to select it. Candidate specimens use the root build environment and do not start the game.

For an isolated profile check:

```powershell
.venv/Scripts/python.exe tools/generate_font_config.py --language-id korean --output .cache/korean-profile.json
```

The output is diagnostic. It does not modify source declarations or the release configuration.

## Boundaries

The builder embeds the selected glyphs, including [required text](font-subsetting.md), in each file. Runtime code only chooses the file and its generated profile. Changing a recipe requires rebuilding the package.

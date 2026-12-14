# Font Sources and Generated Configuration

Fonts are built from the [TOML recipe](../recipes/kosugi.toml). This page defines language routing, generated package layout, and configuration semantics. Selection rationale is in [font selection](font-selection.md); build behavior is in [font building](font-building.md).

## Language routing

| Game language ID | Font file | Metric profile |
| --- | --- | --- |
| `chinese_simplified` | SC | CJK |
| `japanese` | JP | CJK |
| `chinese_traditional` | TC | CJK |
| Any other non-empty ID, including `korean` | TC | LGC |

The Python policy in [languages.py](../tools/game/languages.py) and the runtime use these exact matches. Empty IDs select no custom configuration. Non-official IDs are not inferred by prefixes, suffixes, regular expressions, or translation aliases.

TC remains an independent regional base. Korean glyphs are merged as a normal overlay and Korean uses the default TC/LGC profile. A font containing traditional characters does not establish a traditional regional design, and a successful glyph lookup does not establish regional glyph review.

## Generated package

```text
dist/better-fonts/
└── mods/
    ├── csx/post/better_fonts.csx
    └── BetterFonts/
        ├── runtime.gml
        ├── font-config.json
        ├── outline.bin
        ├── VERSION
        └── fonts/
            ├── sc.ttf
            ├── tc.ttf
            └── jp.ttf
```

This is the development payload. The player ZIP wraps this tree in `VM/` so it can be merged into the game installation folder, placing the mod under `VM/mods/`. Font paths in the generated configuration remain relative to the VM directory; the CSX resolves them through the loader's configured mods directory during compilation.

`font-config.json` has two top-level fields:

- `languages`: explicit entries for `chinese_simplified`, `chinese_traditional`, and `japanese`;
- `default`: the TC font with the LGC profile for every other non-empty ID.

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

The builder reads original language and font data from the game location. Use `--game-dir` or `GAME_DIR` to select it. Candidate specimens use the research environment and do not start the game.

For an isolated profile check:

```powershell
.venv/Scripts/python.exe tools/generate_font_config.py --language-id korean --output .cache/korean-profile.json
```

The output is diagnostic. It does not modify source declarations or the release configuration.

## Boundaries

The current recipe combines regional bases, missing-glyph layers, Korean, and Western overlays before recalculating six profiles from the finished outputs. Each input layer receives one uniform transform. Runtime auto-scaling, runtime font collection selection, and independent project dependencies are not implemented.

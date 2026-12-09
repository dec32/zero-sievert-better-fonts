# Font Subsetting

Production builds subset the finished SC, TC, and JP fonts after all recipe overlays and merges have completed. The subset is built from the original language CSVs in the selected game directory.

## Default character sets

- SC uses `chinese_simplified.csv`.
- JP uses `japanese.csv`.
- TC is the default font, so it uses every other language CSV, including Korean and the Western languages.
- All regions retain printable ASCII, the standard metric probes, digits, and common punctuation.

The subsetter keeps the OpenType layout tables and FontTools glyph closure. It verifies that every requested character remains mapped after subsetting. The generated subset cache is keyed by the source font, character set, and FontTools version.

The default policy is appropriate for the recorded original game inputs. It does not promise coverage for arbitrary translation mods, user names, dynamic text from other mods, or future game data. Use the full coverage build when those inputs must remain supported:

```powershell
.venv/Scripts/python.exe tools/build.py --no-subset
```

`--no-subset` keeps the complete recipe outputs while using the same profile and package pipeline.

The subset policy is intentionally applied after merging. Recipe fitting and regional ownership therefore run against the complete source outputs, while the runtime package receives only the selected glyphs. Coverage checks and the subset report are generated during the build; the report is kept in the ignored font cache rather than the release package.

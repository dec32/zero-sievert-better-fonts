# Font Selection

This page records the current selection rationale. Active sources, archive members, axes, and composition order are authoritative in [recipes/shared/sources.toml](../recipes/shared/sources.toml) and [recipes/kosugi.toml](../recipes/kosugi.toml). Other documents describe roles and algorithms without maintaining a second lineup.

## Goal

The target combination uses rounded CJK forms and a more squared Western layer. The mixed text should remain clear at small sizes, with stable baselines, compatible visual weight, and open counters.

## Current inputs

| Role | Source | Reason |
| --- | --- | --- |
| JP | Kosugi Maru | Japanese rounded base |
| TC | jf open Huninn | Independent Taiwan-oriented regional base |
| SC | ChillRoundF | Simplified Chinese expansion and revisions |
| KR | NanumSquareRound | Rounded sans glyphs with the required current coverage |
| LGC | Play | Squared letterforms and readable text rhythm |

The exact versions and download paths are defined by the source table. Family relationships and repository names are context, not proof that two files have identical coverage or design.

## Selection boundaries

The project previously tested rounded modifications of Source Han Sans and found problems in terminals, frame-like forms, balance, and optical weight. That history explains the direction; it does not determine the current recipe.

The builder fits each source once per character category. It does not move every glyph independently or guarantee that all regional forms have been reviewed. A cmap entry does not guarantee a non-empty or visually suitable glyph. Coverage and runtime acceptance are recorded in [project status](project-status.md).

TC retains its own regional design. Play supplies the shared coordinate system. The fallback list refers to roles so that replacing a source updates all uses. The SC role at the end covers required simplified characters including “华” and “简” that the other current sources lack.

## Output inspection

```powershell
research/.venv/Scripts/python.exe research/tools/inspect_recipe_fonts.py --font-dir .cache/font-candidates/kosugi/fonts
```

Reports and native-size FreeType specimens are written to ignored `research/.cache/font-inspection/`. Source comparison, merged-output inspection, coverage, baseline measurements, and full game acceptance are separate checks. See [research reproduction](research-reproduction.md) and [project status](project-status.md).

# Font Selection

This page records the current selection rationale. Active sources, archive members, axes, and composition order are authoritative in [sources.toml](../sources.toml) and [recipes/kosugi.toml](../recipes/kosugi.toml). Other documents describe roles and algorithms without maintaining a second lineup.

## Goal

The target combination uses rounded CJK forms and a more squared Western layer. The mixed text should remain clear at small sizes, with stable baselines, compatible visual weight, and open counters.

## Current inputs

| Role | Source | Reason |
| --- | --- | --- |
| JP | Kosugi Maru | Japanese rounded base |
| TC | jf open Huninn | Independent Taiwan-oriented regional base |
| SC | ChillRoundF | Simplified Chinese expansion and revisions |
| Korean overlay | NanumSquareRound | Rounded sans glyphs with the required current coverage |
| Western overlay | Play | Squared letterforms and readable text rhythm |

The exact versions and download paths are defined by the source table. Family relationships and repository names are context, not proof that two files have identical coverage or design.

## Selection boundaries

The project previously tested rounded modifications of Source Han Sans and found problems in terminals, frame-like forms, balance, and optical weight. That history explains the direction; it does not determine the current recipe.

The recipe applies one uniform transform to each layer. It does not move every glyph independently or guarantee that all regional forms have been reviewed. A cmap entry does not guarantee a non-empty or visually suitable glyph. Coverage and runtime acceptance are recorded in [project status](project-status.md).

TC must remain an independent regional base. Korean and Western glyphs are overlays and are fitted during the build. Font selection remains separate from runtime patching and metric calculation.

## Offline comparison

```powershell
research/.venv/Scripts/python.exe research/tools/select_kosugi_companions.py
research/.venv/Scripts/python.exe research/tools/inspect_kosugi_build.py
```

Specimens use offline FreeType and are written to ignored `research/.cache/specimens/`. Source comparison, merged-output inspection, coverage, baseline measurements, and full game acceptance are separate checks. See [research reproduction](research-reproduction.md) and [project status](project-status.md).

# Research Reproduction

Use this page for reverse-engineering, static text-path audits, controlled sampling experiments, and evidence generation. Research uses `research/.venv/`, `research/requirements.txt`, and a game copy outside the repository. Production builds use the root environment.

## Reproduction rules

Every report records the input hash, game and tool versions, algorithm parameters, measurements, observations, and limits. Keep source-font comparisons, merged-font checks, offline raster checks, and runner checks separate. A CSV with no missing glyphs does not establish regional glyph quality; an old font's runtime result does not accept a new recipe.

Raw images, downloads, full game copies, generated source exports, and batch output belong in ignored `research/.cache/` or outside the repository. Evidence files should remain small and reproducible. Preserve historical reports as evidence of their original inputs; update current conclusions in the topic document.

## Static text-path audit

Prepare an original sandbox and set `ZS_GAME_DIR` to it. Use the read-only inspection tools to export source and build the audit:

```powershell
pwsh -NoProfile -File research/tools/inspect_text_sampling.ps1 `
  -OriginalData "$gameDir/backup.win" `
  -LibraryDirectory "$gameDir/mods/lib" `
  -OutputFile .cache/resampling-audit/original.json `
  -ExportDirectory .cache/resampling-audit/original

research/.venv/Scripts/python.exe research/tools/audit_text_resampling.py `
  --audit .cache/resampling-audit/original.json `
  --sources .cache/resampling-audit/original `
  --ui-dir "$gameDir/ZS_vanilla/ui" `
  --output .cache/resampling-audit/review
```

The audit must report its input hash, parsed roots, UI declarations, surface ancestry, and any failed or unknown structures. Treat a partial export as incomplete.

## Disassembly and evidence generation

```powershell
$env:ZS_GAME_DIR = 'D:\SteamLibrary\steamapps\common\ZERO Sievert'
research/.venv/Scripts/python.exe research/tools/disassemble.py language_resolve_font uiResolveFont
research/.venv/Scripts/python.exe research/tools/disassemble.py __MODS_LanguageCreate gamedata_load
research/.venv/Scripts/python.exe research/tools/build_text_evidence.py
```

The full text-resolution export uses the GMLoader only in the test copy and writes that copy's `data.win`; it is not a read-only process. Keep the generated export out of Git.

## Font and sampling experiments

Build the current package before running a probe. Use independent output directories for languages and experiments. Examples:

```powershell
research/.venv/Scripts/python.exe research/tools/run_text_sampling_probe.py `
  --isolated-dir 'C:/external/zero-sievert' `
  --output .cache/text-sampling-chinese `
  --language-id chinese_simplified

research/.venv/Scripts/python.exe research/tools/analyze_text_sampling.py .cache/text-sampling-chinese

research/.venv/Scripts/python.exe research/tools/run_text_sampling_probe.py `
  --isolated-dir 'C:/external/zero-sievert' `
  --output research/.cache/glyph-baselines `
  --glyph-baselines

research/.venv/Scripts/python.exe research/tools/analyze_glyph_baselines.py `
  research/.cache/glyph-baselines --evidence research/evidence
```

Use `--font` only for a sandbox candidate comparison. Keep candidate conversion analysis separate from runtime sampling analysis. Do not use menu timing as a complete performance acceptance or as proof that all pages use the same font path.

## Evidence ownership

The authoritative current acceptance scope is [project status](project-status.md). Font-selection rationale belongs in [font selection](font-selection.md); formulas belong in [font metrics](font-metrics.md); implementation behavior belongs in [patching and rendering](font-patching-and-rendering.md); original text paths belong in [text-rendering paths](text-rendering-paths.md).

A research step is complete when the report identifies its exact input and parameters, the generated result is preserved in the appropriate evidence location, and the conclusion states what the experiment does and does not establish.

# Research Sources and Evidence

## Directory boundaries

`research/` contains font selection, metrics, rendering validation, and reverse-engineering work. Reusable research code belongs in `research/tools/`; measurements and logs that support conclusions belong in `research/evidence/`; upstream snapshots belong in `research/sources/`.

Downloads, dependencies, images, full exports, and batch output belong in ignored `research/.cache/` or outside the repository. The research environment is `research/.venv/`, rebuilt from `research/requirements.txt` and `research/justfile`. Production tools use the root environment.

Evidence files should remain small. Images and specimens stay in ignored cache directories. Historical reports retain their original inputs and meaning.

## How to write and read reports

Every report records input identity, versions, parameters, measurement method, observations, and limits. Keep source-font comparison, merged-output inspection, offline rasterization, and runner behavior distinct. CSV coverage does not establish regional design; an old font's runtime result does not accept a new recipe.

Current conclusions belong in the relevant topic document. [Project status](project-status.md) records only evidence-supported acceptance scope. Replace obsolete conclusions instead of appending a revision history or old plan. Git records ordinary document history.

## Game and tool inputs

[inputs.json](../research/inputs.json) records original game data, user-supplied font input identities, and local tool versions. Reverse-engineering and runtime results must match the original SHA-256 recorded by the report. Do not store a full game copy or complete mod package in the repository.

Reproduction commands are in [research reproduction](research-reproduction.md). Runtime probes are in [runtime verification](verification-runtime.md).

## Upstream snapshots

| Source | Purpose | Fixed revision |
| --- | --- | --- |
| [GMLoader](https://github.com/Senjay-id/GMLoader) | CSX/GML patching, recompilation, backup, and hash flow | `b1ec3471b7467852382694fbdaed32f1021286cc` |
| [GMLoader Wiki](https://github.com/Senjay-id/GMLoader/wiki) | User, developer, and ZERO Sievert guides | `5a7f3b1bad02b796567a5bb0c6c2a0cb5dafc2ec` |
| [UndertaleModTool font scripts](https://github.com/UnderminersTeam/UndertaleModTool) | Font atlas, glyph, and import formats | `d73b2cbe89675cc197033f5572c5eb635e67089a` |

Acquisition details are stored in the `SOURCE.md` file for each snapshot. The snapshots are not claims about upstream current versions. Third-party binaries and dependencies stay out of Git.

Font source identity and current selection belong to [font selection](font-selection.md) and [the recipe](../recipes/kosugi.toml).

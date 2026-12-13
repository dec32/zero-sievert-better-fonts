# Regional Font Storage and Loading

## Current package

The release contains five static TTF files. The LGC definition supplies the common geometry and each regional output adds its own repertoire. All five files are built independently from the [family recipe](../recipes/kosugi.toml) and include the language menu labels. A routed exception in the standalone LGC file does not propagate to other files. See [font configuration](font-configuration.md) for runtime selection.

A character existing in a font does not establish a regional glyph design, and fallback coverage does not establish regional review.

## Format and interface boundary

| Format or feature | Capability | Current boundary |
| --- | --- | --- |
| Static TTF/OTF | Explicit regional file selection | Supported and used |
| TTC/OTC | Shared table storage | Requires a caller that can select a collection member |
| OpenType `locl` | Language-dependent substitutions | Requires a shaping engine that receives language information |
| Variable font | Axis-selected instances | Requires explicit axis support |

GameMaker `font_add` exposes a file path, size, bold/italic flags, and character range. It does not expose collection-member selection, shaping language, or design-axis selection. The build therefore prepares ordinary static files and lets the language policy choose the file.

## Optimization boundary

A TTC shares identical tables; it does not automatically deduplicate rebuilt glyph outlines. Measure current assets and the actual loading interface before proposing shared-glyph storage. The project has no regional unpack cache, shared-glyph rebuild, or compressed runtime loading.

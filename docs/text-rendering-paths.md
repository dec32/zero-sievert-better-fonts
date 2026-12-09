# Original Text Rendering Paths

This document records the original game's text paths for the fixed input in [research/inputs.json](../research/inputs.json). It is a reference for tracing a visible string back to its font, GUI space, transform, and render target. Runtime acceptance belongs in [project status](project-status.md); current patch behavior belongs in [patch implementation](font-patching-and-rendering.md).

## Font roles and language handles

The original data contains 16 embedded FONT resources. The language system creates six external handles and maps 15 font roles to them; `__uiDefaultFont` remains separate.

| Profile | Original roles | Request size |
| --- | --- | ---: |
| 0 | `font_quest`, `font_munro_8px`, `font_credits_small` | 13 |
| 1 | `font_name_speaker`, `font_minuscolo_16px`, `font_credits_big` | 15 |
| 2 | `font_main_menu`, `font_munro_12px` | 18 |
| 3 | `font_munro_24`, `font_death_screen` | 27 |
| 4 | `font_munro_32px`, `font_quest_32px`, `font_credits_32px` | 36 |
| 5 | `font_munro_64px`, `font_credits_64px` | 68 |

`language_set_font(n)` selects a dynamic handle; `draw_set_font_language` also updates the language offset. UI text, text boxes, buttons, and tooltips usually resolve a role before measuring or drawing and restore the previous font afterward. Some controller, logo, and installer paths select embedded fonts directly.

The static evidence is recorded in [font-resolution.txt](../research/evidence/font-resolution.txt), [text-language-and-rendering.txt](../research/evidence/text-language-and-rendering.txt), [text-paths.tsv](../research/evidence/text-paths.tsv), and [ui-font-refs.tsv](../research/evidence/ui-font-refs.tsv).

## Coordinate spaces

| Path | Coordinate space | Typical behavior |
| --- | --- | --- |
| Menus, settings, saves, pause, inventory, PDA, tooltip, and modal UI | 1920×1080 GUI or UI host | Text and icons have separate paths; local content may enter a scroll surface |
| NPC markers, interaction prompts, HUD, loading tips, train text, and toasts | 480×270 GUI | Some calls add local scale or outline distance |
| NPC bark, reload text, damage numbers, and world debug text | World coordinates | Camera and application surface determine final output scale |
| Scroll boxes, credits, and map text | Local surface inside a UI host | Surface size comes from the control, not a fixed full-screen size |
| Prologue and legacy helpers without a GUI setter | Inherited or unresolved | Requires runtime confirmation |

A GUI size is a virtual coordinate range, not a font texture size or a promise that all content is rendered through a fixed surface. World text follows the dynamic application surface and camera. Trace the last font setter, transform, target surface, and blend/filter state instead of inferring them from resource names.

## Text and sprites

The inventory currency number is ordinary `UiText` and enters the language-font path. The adjacent `s_roubles_8x8` is an independent sprite; it is outside font selection, measurement, and text drawing. The same boundary applies to icons, meters, backgrounds, and controller glyphs. A sprite that represents a symbol requires a sprite or draw-path change.

The fixed input contains no second confirmed case where a readable label is entirely replaced by a sprite. This conclusion does not cover dynamically loaded mods, newer game data, or resources outside the audited exports.

## Original pixel evidence

The fixed original input disables font anti-aliasing for the embedded fonts and uses Munro/Munro Small for most roles; `font_main_menu` uses Arial Black. The English and simplified Chinese Silver inputs are identical in the recorded version. The `H`, `x`, `0`, `g`, and `水` probes support the pixel-font interpretation, but do not prove that every character and resolution is pixel aligned.

The static audit covered 3,284 original CODE roots, 174 direct text calls, 24 surface roots, and the recorded UI declarations. These are source and call-site counts, not visible screen counts. Dynamic calls, other mods, and runtime viewport changes remain outside the static conclusion.

## Evidence and limits

Use [research reproduction](research-reproduction.md) for the audit commands and sampling probes. Use [font metrics](font-metrics.md) for baseline and line-height formulas. Use [project status](project-status.md) for the current accepted scope.

This document is complete when a text path can be classified by its original font role and coordinate/render-target path, with unresolved dynamic cases explicitly marked as unresolved.

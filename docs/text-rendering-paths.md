# Original Text Rendering Paths

The historical sections below record the original game's text paths for the fixed input in [research/inputs.json](../research/inputs.json). The [1.5.0 comparison](#150-vm-static-comparison) separately covers the newer supplied VM distribution. This is a reference for tracing a visible string back to its font, GUI space, transform, and render target. Runtime acceptance belongs in [project status](project-status.md); current patch behavior belongs in [patch implementation](font-patching-and-rendering.md).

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

## 1.5.0 VM static comparison

The 2026-12-12 [bytecode audit](../research/evidence/font-rendering-1.5.0-2026-12-12.json) inspected 29 selected functions/roots from Steam build `27326069`'s `VM/data.win` (SHA-256 `23b50da0f238c42267d3892ceac903e5ff5853bfb60f08609c558158049b5165`). It uses the independent reader in [disassemble.py](../research/tools/disassemble.py), avoiding the installed loader's deserialization failure. This is static VM evidence, not native executable disassembly or runtime rendering acceptance.

### Font and drawing paths retained

- `gamedata_build_languages` has exactly the same decoded instruction sequence as the historical input, after excluding the header's file address and whitespace. It still disables font AA and creates six configured-size bitmap handles. The six English sizes remain 13, 15, 18, 27, 36 and 68. Language switching retains that font construction and adds an API 5 language-loaded callback.
- `uiClassText` also has an identical decoded sequence. It uses the existing language font, fixed offsets and line heights, draws through `draw_text_ext`, and computes center coordinates without target-pixel rounding in that class. Equal local instructions do not prove that every callee or referenced resource is unchanged.
- `scr_draw_text_outlined` and `_ext` have identical decoded instructions, including eight shifted outline draws plus the body draw. They have not been replaced by a single-pass SDF outline.
- `class_ui_text` still uses four shifted copies for its outline, with distance `4 * outlineThickness`, and ordinary bitmap text for the body. Its keyed-label and ellipsis dispatches are separate paths.
- The three scroll classes still render children into transparent local surfaces and composite with `draw_surface`. No direct GPU blend/filter or shader calls occur in those three bodies. Inherited state and the new outer GUI composition must be evaluated separately.

There are also changed/new routes: separate title font handles use sizes 48 and 36 with AA disabled; input prompts use shared key-layout helpers but still dispatch outlined text to the old outline helper. The co-op HUD's text helper likewise draws eight neighbouring outline copies in a loop before its body. The old NPC-above-character helper now calls the standard outline helper instead of its previous two text draws.

### New Sharp scaling path

The new `gui_sharp` root and its GUI begin/end object events add a real change outside the font helpers. The Display settings include `sharp_scaling` (Chinese label: 锐利缩放), defined with default `false`. This is the code default, not the player's saved setting.

For positive 16:9 logical GUI dimensions, the helper calculates:

```text
scale = min(window_width / 1920, window_height / 1080)
```

Near-integer scales bypass the path, as does a disabled setting. Otherwise `factor = max(1, ceil(scale))`. The GUI is captured into a `1920*factor` by `1080*factor` surface with separate color/alpha blending, then composited once with texture filtering enabled. The code preserves GPU state and resets/restores the active shader around composition. `gui_set_size` updates the projection while capturing and warns about direct GUI-size changes that bypass it.

For a 2560×1440 window, this means a 3840×2160 intermediate surface followed by reduction to the window; for 1280×720, the intermediate is 1920×1080. At 1920×1080 or 3840×2160 the near-integer test skips this additional path. These are calculations from the code, not measured screenshots.

This targets fractional scaling of pixel-art menus/HUD as a whole. It does not regenerate language-font glyphs at output density, change the repeated outline algorithm, or establish correct composition inside every nested scroll surface. World text is outside this GUI capture's documented scope. The new option can improve a different part of the image while the older bitmap-font limitations remain.

### Coverage and cache boundaries

The [coverage investigation](../research/evidence/text-coverage-2026-12-12.json) scans all 3,622 original VM roots and identifies 259 roots with direct text calls, native text references, font dependencies, surface operations or known text helpers. Targeted source exports cover those 259 roots; this is a static inventory, not visual acceptance of 259 screens.

The original has 220 direct native text calls, including 24 British `colour` variants in six roots. The earlier call redirection missed those variants. `cinema_bars_draw` uses a 480×270 GUI and `ui_key_prompt_draw` with `outline: false`; its label reaches `draw_text_transformed_colour`, explaining a concrete unredirected cinematic-prompt path. The logo-screen continue prompt also uses the key-prompt helper. General keyed labels, fixed-color helpers, co-op icons/downed-player labels and wheel text share these variants. Current source redirects both spellings to the same helpers; serialized candidate inspection finds no remaining original native text calls in original roots. This is call coverage, not universal pixel quality.

The original ammunition counter has a separate low-resolution bottleneck: `obj_controller` calls `ux_hud_ammo_count_draw`, which selects language slot 0 and calls the outlined-text helper at logical y=260. When the HUD is stable, `ux_hud_surf_begin(_ac, 200, 270)` requests default `k=1`, and later frames reuse the cached surface. Transient animations can draw through the uncached path. Higher-resolution font input cannot preserve detail after rasterization into that fixed-resolution target. Current adapters promote this capture, retain cache reuse, and track the effective matrix scale; see [HUD rendering repair](../research/evidence/hud-rendering-repair-2026-12-12.json).

Related paths and current boundaries:

- The original needs HUD requests a 112×31 cache at `k=1`; quickbar caching explicitly requests `k=4`. Capture adapters promote these as needed and expose the effective matrix scale to font rasterization.
- Quest cards use a 1920×1080 design scale and composite through `_hud_k`. Their adapter now follows target density while preserving logical card bounds; motion and cached paths still need scene-specific acceptance.
- Title fonts, the co-op bold font and failed-start-page font remain separate roles. In the inspected bundled language data, English has a separate title font while simplified Chinese/Japanese do not.
- In 1.5, `ui_key_width` and `ui_key_draw` measure low-resolution keyboard labels through `__ui_key_world_text_w`. The game selects `font_key_cap` for that measurement, the final centering measurement and the fixed-color draw. When the UI unit exceeds one, Better Fonts uses the menu language role for those operations at reciprocal unit scale. The original code still sets the minimum width, adds 24 design units of padding, stretches the background and draws hold progress. The vertical anchor sits two design units above the cap midpoint before applying the menu font's language offset and baseline correction. Menu labels and controller icons keep their own paths.
- Five UI/Catspeak roots hold 40 native text references outside direct calls. Original pointer operands remain unchanged. Active UI native registration and drawing-preset getters now return registered font wrappers; runtime checks exercise UI, Catspeak and Katspeak callables. The legacy `__katspeak_get_gml_interface` factory has no direct callers in this input and still contains 20 native text references. A forced research invocation fails in its original VM code on missing `is_vec3`; the mod neither initializes nor rewrites this legacy factory.
- Keyed-text and co-op helpers have their own repeated-offset outlines. Named call adapters route supported outlined runs to SDF, retaining the original helper as fallback. Independent extraction/title and wheel helpers require the scoped group handling described below.
- Unsupported/custom-shader paths retain their original behavior; sprite/video content is outside text-call interception.

HUD adapters account for capture scale, transforms, composition and invalidation on density/language changes. They replace call targets without recompiling the entire HUD or globally disabling its caches. Current acceptance limits are tracked in [project status](project-status.md).

### Independent outline groups

Redirecting ordinary text calls improves each individual draw, but leaves a helper's repeated-offset outline intact. The 1.5.0 extraction flow uses `exit_text_outlined` in `exit_screen_haul`, with eight border draws followed by its body. Its radius follows the requested local scale, including four-pixel offsets at scale four. The following additional helpers bypass the standard outline entry point:

| Original function | Border geometry | Static drawing sites |
| --- | --- | ---: |
| `exit_text_outlined` | Eight neighbours in a loop | 2 |
| `end_big`, `end_big_pop` | Eight neighbours in a loop, separate body | 2 each |
| `ux_wheel_num` | Eight neighbours in a loop | 2 |
| `death_card_title` | Eight neighbours in a loop | 2 |
| `__down_t`, `coop_ui_text_ol` | Four cardinal neighbours | 5 each |
| `coop_count_ring` | Two alternative four-neighbour groups | 10 |

Current source replaces these 30 call sites inside the eight named functions, preserving their original instructions and layout calculations. A supported group becomes one SDF draw at its body call. The co-op counter's independent ASCII bold font remains outside the six language handles and retains its original pixel treatment; a scoped call replacement does not imply that every font branch uses SDF. Title-font ownership likewise depends on language and the helper's font selection.

Single displaced shadows, such as boss-bar and item-count shadows, remain separate draws. They are not four/eight-neighbour outline groups. Custom shaders, unsupported fonts or invalid groups also retain multipass fallback. [Outline migration evidence](../research/evidence/outline-group-migration-2026-12-12.json) records actual-helper runtime checks and their controlled-scene limits.

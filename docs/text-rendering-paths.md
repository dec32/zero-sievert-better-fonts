# Text rendering in ZERO Sievert 1.5.0 VM

The game can select an embedded font even when the active language provides a replacement. The caller decides whether to resolve the font. To trace a label, follow the font used for measurement, the font selected at the draw, and the surface that receives the pixels. A cached label can stay blurry even when both operations use the correct language font.

This guide covers the original `VM/data.win` from Steam build `27326069`, depot `1782121`, manifest `5026752691418931828`. The [game layout](game-layout.md) identifies the separate native distribution. The [patch implementation](font-patching-and-rendering.md) describes Better Fonts, and [project status](project-status.md) records runtime verification.

## Font selection

The FONT table contains 17 embedded assets. The language system maps 15 of them to six entries in `global.language_fonts`. The other two are `__uiDefaultFont` and `font_key_cap`. The [builder audit](../research/evidence/font-rendering-1.5.0-2026-12-12.json) shows that `gamedata_build_languages` disables font anti-aliasing and creates bitmap fonts at the configured sizes. The sizes below are the original English requests.

| Slot | Embedded roles accepted by `language_resolve_font` | Size |
| --- | --- | ---: |
| 0 | `font_quest`, `font_munro_8px`, `font_credits_small` | 13 |
| 1 | `font_name_speaker`, `font_minuscolo_16px`, `font_credits_big` | 15 |
| 2 | `font_main_menu`, `font_munro_12px` | 18 |
| 3 | `font_munro_24`, `font_death_screen` | 27 |
| 4 | `font_munro_32px`, `font_quest_32px`, `font_credits_32px` | 36 |
| 5 | `font_munro_64px`, `font_credits_64px` | 68 |

### Which function changes the active font?

| Entry point | Effect |
| --- | --- |
| `language_resolve_font(role)` | Looks up a role name or embedded asset and returns a handle. The caller still has to select it. |
| `language_set_font(slot)` | Reads the handle from `global.language_fonts` and passes it to `draw_set_font_language`. The default slot is 1. |
| `draw_set_font_language(handle)` | Calls native `draw_set_font` with the supplied value, then searches the language and title arrays for a matching handle. A match updates `global.language_font_offset`. |
| `draw_set_font(value)` | Selects the supplied font directly. It performs no language lookup or offset update. |

The order inside `draw_set_font_language` matters. Passing an embedded asset directly selects that asset. If neither array contains it, the previous offset remains in effect. Likewise, restoring a saved handle with the native setter alone can leave the offset from the intervening draw.

The strings `font_title` and `font_title_small` go to `language_title_font` before ordinary role lookup. The title path supports separate 48 and 36 size requests and its own offsets. The bundled English data defines a title font. Simplified Chinese and Japanese lack that separate definition. Check the returned handle before attributing a title to one of the six slots.

### Direct selections that bypass language resolution

The [complete setter inventory](../research/evidence/font-resolution-2026-12-15.json) contains 50 direct calls to native `draw_set_font`. One is the implementation of `draw_set_font_language` itself. Better Fonts leaves that call intact and redirects the other 49.

| Argument reaching the native setter | Sites | Interpretation |
| --- | ---: | --- |
| Embedded role with a language mapping | 13 | At least one branch passes the asset directly. |
| `font_key_cap` | 2 | Dedicated keyboard label measurement and drawing. |
| Computed value | 34 | Includes saved handles, array entries, arguments and local variables. Determine their values from the caller. |

The 13 mapped selections occur in these roots. Counts refer to instructions, so a single site can run many times or only on a fallback branch.

| CODE root or event | Role | Slot | Sites |
| --- | --- | ---: | ---: |
| `obj_controller` Draw 64 | `font_quest` | 0 | 1 |
| `ux_wheel` | `font_munro_8px` | 0 | 2 |
| `end_shell` | `font_credits_big` | 1 | 3 |
| `obj_logo_screen` Draw 64 | `font_main_menu` | 2 | 2 |
| `menu_home` | `font_main_menu` | 2 | 1 |
| `coop_modapi`, `coop_style`, `mods_api5_net` | `font_munro_24` | 3 | 1 + 1 + 2 |

For example, `ux_wheel` selects the small embedded font before `string_width`. Correcting only the final draw would leave the width calculation unchanged. The logo event uses the embedded menu font for transformed text. The menu fallback and an ASCII branch in `end_shell` illustrate why the count alone cannot establish how many localized labels are affected.

[The CSX redirect](../src/better_fonts.csx) sends these calls to [`bf_draw_set_font`](../src/runtime.gml). Once the language state and profile are available, the wrapper resolves recognized roles and selects valid results through the language setter. It also passes existing language handles through that setter to restore offsets. Unknown fonts retain the native selection.

## Measurement and drawing

| Visible element | Path to inspect | What determines layout |
| --- | --- | --- |
| UI paragraph | `uiClassText` → `draw_text_ext` | Existing language font, offsets, line height and wrap width. Centering can produce fractional coordinates. |
| UI label | `class_ui_text` | Check keyed text and ellipsis branches before following the ordinary foreground draw. |
| Trade amount | `inv_kit_trade_head` → `inv_money_text` → width and draw calls | `menu_text_width` measures the formatted amount and `__menu_text` draws it. The adjacent `s_roubles_8x8` goes through `draw_sprite_ext`. |
| Cinematic prompt | `cinema_bars_draw` → `ui_key_prompt_draw` | The unoutlined label reaches `draw_text_transformed_colour` in a 480×270 GUI. The logo continue prompt also uses the prompt helper. |
| Keyboard keycap | `ui_key_width`, `ui_key_draw` → `__ui_key_world_text_w` | Trace the width returned to the caller, the centering measurement and the fixed-color draw together. |
| HUD counter | `obj_controller` → `ux_hud_ammo_count_draw` | Slot 0, outlined text at logical y = 260. Check whether the frame draws live text or reuses a surface. |

The world keycap path uses `font_key_cap` as a marker. At UI units above one, Better Fonts resolves `font_munro_24` (slot 3) and uses reciprocal unit scaling for measurement and drawing. The game retains the minimum width, 24 design units of padding, stretched background and hold progress. The vertical anchor is two design units above the midpoint before font offsets and baseline correction. Menu labels and controller icons follow separate branches. The [keycap probe](../research/evidence/keycap-layout-2026-12-13.json) compares returned widths at units 1 and 4.

### Independent outline groups

The original `scr_draw_text_outlined` and `_ext` draw eight displaced copies and a body. The ordinary `class_ui_text` outline uses four copies at a distance of `4 * outlineThickness`. Keyed runs and co-op HUD text have separate helpers. A search limited to the standard outline scripts misses the following groups.

| Function | Border geometry | Static text calls |
| --- | --- | ---: |
| `exit_text_outlined` | Eight neighbours in a loop | 2 |
| `end_big`, `end_big_pop` | Eight neighbours in a loop | 2 each |
| `ux_wheel_num` | Eight neighbours in a loop | 2 |
| `death_card_title` | Eight neighbours in a loop | 2 |
| `__down_t`, `coop_ui_text_ol` | Four cardinal neighbours | 5 each |
| `coop_count_ring` | Two alternative four-neighbour groups | 10 |

A loop can execute one border instruction eight times before the body. In `exit_screen_haul`, for example, `exit_text_outlined` scales its radius with the text, reaching four pixels at scale four. Better Fonts adapts the 30 instructions above so a supported group can draw once with SDF. The co-op counter's separate ASCII bold font, custom shaders and unsupported groups retain their original passes. Single displaced shadows on boss bars and item counts remain separate draws. See the [outline probes](../research/evidence/outline-group-migration-2026-12-12.json).

## Render targets and scaling

Start at the draw and work outward through each active surface. The logical GUI dimensions describe coordinates. The surface dimensions and transform determine how many pixels are available when the glyph is first drawn. Later filtering affects those pixels at composition.

### Local surfaces and HUD caches

| Target | Original capture | What to check |
| --- | --- | --- |
| Ammunition counter | 200×270 at default `k=1` | Stable frames reuse the cache. Animation can take an uncached path. |
| Needs HUD | 112×31 at `k=1` | Inspect the effective capture scale before final composition. |
| Quickbar | Explicit `k=4` | Preserve the requested minimum when comparing densities. |
| Quest cards | 1920×1080 design frame, composited through `_hud_k` | Distinguish logical card bounds from physical texture size. |
| Scroll boxes, credits and map | Transparent surfaces sized by the control | Follow child draws, view/projection restoration and the final `draw_surface`. Check inherited blend and filter state. |

A higher-resolution font cannot recover detail already lost in a small cache. Compare a freshly drawn frame with a reused one after changing language or output density. The [HUD investigation](../research/evidence/hud-rendering-repair-2026-12-12.json) covers capture scale, composition and invalidation. World-space text follows the camera and application surface outside the GUI capture described below.

### Sharp scaling

The controller and cinematic bars switch between 480×270 and 1920×1080 within their drawing code. Follow the active `gui_set_size` at the label. During Sharp capture this helper also updates the projection.

The Display setting `sharp_scaling` (锐利缩放) defaults to false in code. For positive 16:9 logical GUI dimensions, `gui_sharp` computes the smaller of `window_width / 1920` and `window_height / 1080`. Disabled and near-integer scales skip the extra capture. Otherwise the factor is the ceiling of that scale, with a minimum of one.

| Window | Intermediate GUI surface predicted by the code when enabled |
| --- | --- |
| 1280×720 | 1920×1080 |
| 1920×1080 | Bypassed |
| 2560×1440 | 3840×2160 |
| 3840×2160 | Bypassed |

The GUI begin/end events capture with separate color and alpha blending, then composite once with filtering enabled and restore GPU and shader state. This outer pass neither regenerates language glyphs nor changes the resolution of an existing child cache. Compare the [static calculations](../research/evidence/font-rendering-1.5.0-2026-12-12.json) with the [runtime capture measurements](../research/evidence/vm-font-runtime-2026-12-12.json).

## Coverage and cache boundaries

The [VM inventory](../research/evidence/text-coverage-2026-12-12.json) scanned 3,622 CODE roots and selected 259 for inspection. It counted 220 direct native text draws, including 24 British `colour` variants across six roots. These counts are separate from the 50 font setters. The serialized patch audit found no remaining direct native text draws in original roots.

Five UI and Catspeak roots also store 40 native text references. Trace the callable returned by registration or a preset getter when there is no direct call. The legacy `__katspeak_get_gml_interface` factory accounts for 20 references and has no direct caller in this build. A forced invocation failed on missing `is_vec3`. Pointer presence alone cannot establish that a visible label uses that path.

To investigate a new label, use [bytecode inspection](game-bytecode.md) to locate the setter and both text operations. Record the active target and any cached surface, then compare the final composite using [runtime verification](verification-runtime.md). See [font metrics](font-metrics.md) for baseline calculations and [research reproduction](research-reproduction.md) for audit commands.

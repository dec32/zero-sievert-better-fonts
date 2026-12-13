// The CSX reads generated JSON and calls this initializer during script setup.
function bf_initialize(_config, _sharp_state_getter = undefined, _adapters = undefined) {
    global.better_fonts_config = _config;
    global.better_fonts_sharp_state_getter = _sharp_state_getter;
    global.better_fonts_outline_fonts = array_create(6, -1);
    global.better_fonts_bitmap_banks = [];
    global.better_fonts_adapters = _adapters;
    global.better_fonts_targets = [];
    global.better_fonts_quest_surfaces = [];
    global.better_fonts_generation = 0;
    global.better_fonts_outline_passes = [];
    global.better_fonts_outline_groups = {sdf: 0, fallback: 0};
}

function bf_settings() {
    if (!variable_global_exists("better_fonts_config")) return undefined;
    if (!variable_global_exists("language_current")) return undefined;
    return bf_profile_for(global.language_current);
}

// Exact game language IDs only. Other IDs take the TC/Latin default.
function bf_profile_for(_language) {
    if (_language == "") return undefined;
    var _config = global.better_fonts_config;
    if (variable_struct_exists(_config.languages, _language))
        return variable_struct_get(_config.languages, _language);
    return variable_struct_get(_config, "default");
}

// Font construction and runtime diagnostics.
function bf_log(_message) {
    var _log = file_text_open_append("better-fonts-runtime.log");
    if (_log < 0) return;
    file_text_write_string(_log, date_datetime_string(date_current_datetime()) + " " + _message);
    file_text_writeln(_log);
    file_text_close(_log);
}

function bf_report_fonts() {
    global.better_fonts_generation++;
    bf_release_bitmap_fonts();
    bf_release_outline_fonts();
    var _bf = bf_settings();
    if (is_undefined(_bf)) return;
    var _language = global.language_current;
    var _entry = variable_struct_get(global.language_data.languages, _language);
    var _fonts = [];
    for (var _i = 0; _i < array_length(global.language_fonts); _i++) {
        var _font = global.language_fonts[_i];
        array_push(_fonts, {handle: _font, exists: font_exists(_font),
            name: font_get_fontname(_font), size: font_get_size(_font)});
    }
    bf_log("built " + json_stringify({language: _language,
        path: _entry.font, file_exists: file_exists(_entry.font),
        sizes: _bf.font_sizes, vertical: _bf.font_vertical, fonts: _fonts}));
}

function bf_release_bitmap_bank(_bank) {
    for (var _i = 0; _i < array_length(_bank.fonts); _i++) {
        var _entry = _bank.fonts[_i];
        if (!is_undefined(_entry) && font_exists(_entry.font)) font_delete(_entry.font);
    }
}

function bf_release_bitmap_fonts() {
    var _banks = global.better_fonts_bitmap_banks;
    for (var _i = 0; _i < array_length(_banks); _i++) bf_release_bitmap_bank(_banks[_i]);
    global.better_fonts_bitmap_banks = [];
}

// Pixel scale of the current UI target. GUI follows the application output
// region, which can differ from the window's client height or include bars.
// World drawing has a camera transform and deliberately stays outside this rule.
function bf_target_scale() {
    var _target = surface_get_target();
    if (_target == application_surface) return undefined;
    if (_target != -1) {
        var _targets = global.better_fonts_targets;
        for (var _i = array_length(_targets) - 1; _i >= 0; _i--) {
            if (_targets[_i].target == _target) return [_targets[_i].density, _targets[_i].density];
        }
        // Sharp scaling projects logical GUI coordinates into a larger surface.
        // Ordinary local UI surfaces still use their own 1:1 coordinates.
        var _getter = global.better_fonts_sharp_state_getter;
        if (!is_undefined(_getter)) {
            var _sharp = _getter();
            if (_sharp.capturing && _target == _sharp.surf && _sharp.gui_w > 0 && _sharp.gui_h > 0) {
                return [surface_get_width(_target) / _sharp.gui_w,
                    surface_get_height(_target) / _sharp.gui_h];
            }
        }
        return [1, 1];
    }
    // Use the actual target, so UI delegated through a User Event still follows
    // the same pixel grid as its Draw GUI caller.
    var _area = application_get_position();
    return [(_area[2] - _area[0]) / display_get_gui_width(),
        (_area[3] - _area[1]) / display_get_gui_height()];
}

// One sampler policy for glyphs and UI composites. Point sampling retains the
// rasterizer's AA at native pixel size. Bitmap origins are snapped separately.
// Keep interpolation for resizes, rotation and camera-dependent world drawing.
function bf_texfilter(_xscale, _yscale, _angle) {
    var _target = bf_target_scale();
    if (is_undefined(_target) || _angle != 0) return true;
    // Accommodate font_get_size's float precision, not a real target resize.
    return round(abs(_xscale) * _target[0] * 65536) != 65536
        || round(abs(_yscale) * _target[1] * 65536) != 65536;
}

// GUI and local targets rasterize at their output density. Camera-dependent
// world text keeps a stable 4x source instead of rebuilding during zooms.
function bf_bitmap_density(_xscale = 1, _yscale = 1) {
    var _scale = bf_target_scale();
    if (is_undefined(_scale)) return 4 * max(abs(_xscale), abs(_yscale));
    return max(_scale[0] * abs(_xscale), _scale[1] * abs(_yscale));
}

function bf_bitmap_font(_slot, _xscale, _yscale) {
    var _bf = bf_settings();
    var _layout = _bf.font_vertical[_slot];
    var _density = bf_bitmap_density(_xscale, _yscale);
    var _key = round(_density * 1024);
    var _fallback = {font: draw_get_font(), scale: 1,
        baseline_shift: _layout.baseline_shift};
    if (_density <= 0 || _key == 1024) return _fallback;
    var _banks = global.better_fonts_bitmap_banks;
    var _bank = undefined;
    for (var _i = 0; _i < array_length(_banks); _i++) {
        var _candidate = _banks[_i];
        if (_candidate.key == _key) { _bank = _candidate; break; }
    }
    if (is_undefined(_bank)) {
        if (array_length(_banks) >= 4) {
            bf_release_bitmap_bank(_banks[0]);
            array_delete(_banks, 0, 1);
        }
        _bank = {key: _key, density: _density, fonts: array_create(6, undefined)};
        array_push(_banks, _bank);
        global.better_fonts_bitmap_banks = _banks;
    }
    var _entry = _bank.fonts[_slot];
    if (!is_undefined(_entry) && font_exists(_entry.font)) return _entry;
    var _size = _bf.font_sizes[_slot] * _density;
    var _aa = font_add_get_enable_aa();
    font_add_enable_aa(true);
    var _font = bf_font_add(_bf.font, _size, false, false, 32, 9467);
    font_add_enable_aa(_aa);
    if (_font == -1 || !font_exists(_font)) return _fallback;
    // Use the runner's actual (float) size when compensating the native baseline.
    var _actual = font_get_size(_font);
    var _scale = _bf.font_sizes[_slot] / _actual;
    var _baseline = _layout.baseline_shift
        + ceil(_bf.font_ascent * _bf.font_sizes[_slot]);
    _entry = {font: _font, scale: _scale,
        baseline_shift: _baseline - ceil(_bf.font_ascent * _actual) * _scale};
    _bank.fonts[_slot] = _entry;
    return _entry;
}

function bf_apply_font_config() {
    if (!variable_global_exists("better_fonts_config")) return;
    if (!variable_global_exists("language_data")) return;
    if (!is_struct(global.language_data)) return;
    if (!variable_struct_exists(global.language_data, "languages")) return;
    var _languages = global.language_data.languages;
    var _ids = variable_struct_get_names(_languages);
    for (var _i = 0; _i < array_length(_ids); _i++) {
        var _profile = bf_profile_for(_ids[_i]);
        if (!is_undefined(_profile)) bf_apply_language_config(_languages, _ids[_i], _profile);
    }
}

function bf_apply_language_config(_languages, _language, _bf) {
    var _entry = variable_struct_get(_languages, _language);
    if (!file_exists(_bf.font)) {
        show_debug_message("[better-fonts] Missing font: " + _bf.font);
        bf_log("missing font: " + _bf.font);
        return;
    }
    // Compare values, not struct/array identity. Invalidate the build cache only
    // when this entry changes; the original builder owns font_delete/font_add.
    var _changed = (_entry.font != _bf.font)
        || (json_stringify(_entry.font_sizes) != json_stringify(_bf.font_sizes))
        || (json_stringify(_entry.font_offset) != json_stringify(_bf.font_offset));
    if (_changed) {
        _entry.font = _bf.font;
        _entry.font_sizes = _bf.font_sizes;
        _entry.font_offset = _bf.font_offset;
        global.languages_last_compiled = "";
        bf_log("configured " + _language + " -> " + _bf.font);
    }
}

function bf_antialias() {
    var _bf = bf_settings();
    return !is_undefined(_bf) && _bf.antialias;
}

// Shared bitmap/SDF page budget; callers preserve a larger native setting.
function bf_font_page_size(_size) {
    var _page_size = 1024;
    while (_page_size < _size * 16 && _page_size < 4096) _page_size *= 2;
    return _page_size;
}

function bf_font_add(_name, _size, _bold, _italic, _first, _last) {
    var _old_page_size = font_texture_page_size;
    var _bf = bf_settings();
    if (!is_undefined(_bf) && _bf.antialias && _name == _bf.font) {
        // Large bitmap glyphs also need room for a UI page's CJK working set.
        // Avoid regenerating the page's glyph working set on every draw.
        var _page_size = bf_font_page_size(_size);
        font_texture_page_size = max(_old_page_size, _page_size);
    }
    var _font = font_add(_name, _size, _bold, _italic, _first, _last);
    font_texture_page_size = _old_page_size;
    return _font;
}

// Scrollbox children output straight alpha. Accumulate them into a premultiplied
// surface, then composite without multiplying their RGB by coverage a second time.
// The same write mode is accepted for nested scrollboxes.
function bf_ui_surface_begin() {
    if (!bf_antialias() || shader_current() != -1 || !gpu_get_blendenable()) return undefined;
    var _blend = gpu_get_blendmode_ext_sepalpha();
    if (_blend[0] != bm_src_alpha || _blend[1] != bm_inv_src_alpha
        || (_blend[2] != bm_src_alpha && _blend[2] != bm_one)
        || _blend[3] != bm_inv_src_alpha) return undefined;
    var _state = {blend: _blend, filter: gpu_get_texfilter()};
    gpu_set_blendmode_ext_sepalpha(bm_src_alpha, bm_inv_src_alpha, bm_one, bm_inv_src_alpha);
    return _state;
}

function bf_ui_surface_draw(_surface, _x, _y, _state) {
    if (is_undefined(_state)) {
        draw_surface(_surface, _x, _y);
        return;
    }
    gpu_set_blendmode_ext_sepalpha(bm_one, bm_inv_src_alpha, bm_one, bm_inv_src_alpha);
    var _filter = bf_texfilter(1, 1, 0);
    gpu_set_texfilter(_filter);
    if (!_filter) {
        // Avoid half-texel tie rounding across a non-power-of-two surface.
        // Snap the raster's origin, without changing layout or hit-test bounds.
        var _scale = bf_target_scale();
        _x = round(_x * _scale[0]) / _scale[0];
        _y = round(_y * _scale[1]) / _scale[1];
    }
    // Native draw_surface ignores draw colour but applies draw alpha. For PMA,
    // apply that opacity to both RGB and alpha, including nested/animated content.
    var _alpha = draw_get_alpha();
    var _tint = make_color_rgb(255 * _alpha, 255 * _alpha, 255 * _alpha);
    draw_surface_ext(_surface, _x, _y, 1, 1, 0, _tint, _alpha);
    gpu_set_texfilter(_state.filter);
    gpu_set_blendmode_ext_sepalpha(_state.blend);
}

// Resolve direct font selections and restore language font offsets.
function bf_draw_set_font(_font) {
    // Bootstrap / other languages / unknown fonts retain the native behavior.
    // This function's own native call must never be redirected by the CSX patch.
    draw_set_font(_font);
    if (!variable_global_exists("language_current")) return;
    var _bf = bf_settings();
    if (is_undefined(_bf)) return;
    if (!variable_global_exists("language_fonts")) return;
    if (!variable_global_exists("language_font_offset_array")) return;

    // Existing dynamic handles include fonts saved with draw_get_font(). Pass
    // those through the original setter too, so restoring a handle restores
    // the language offset used by the game's other text helpers.
    for (var _i = 0; _i < array_length(global.language_fonts); _i++) {
        if (_font == global.language_fonts[_i] && font_exists(_font)) {
            draw_set_font_language(_font);
            return;
        }
    }

    // Resolve only the roles the game explicitly maps. __uiDefaultFont and
    // third-party fonts intentionally keep their existing font handles.
    switch (_font) {
        case font_credits_32px:
        case font_credits_64px:
        case font_credits_big:
        case font_credits_small:
        case font_death_screen:
        case font_main_menu:
        case font_minuscolo_16px:
        case font_munro_12px:
        case font_munro_24:
        case font_munro_32px:
        case font_munro_64px:
        case font_munro_8px:
        case font_name_speaker:
        case font_quest:
        case font_quest_32px:
            var _resolved = language_resolve_font(_font);
            if (!is_undefined(_resolved) && font_exists(_resolved)) {
                draw_set_font_language(_resolved);
            }
            break;
    }
}

// Keep high-resolution font rasterization transparent to game layout.
function bf_font_index(_font) {
    if (!variable_global_exists("language_fonts")) return -1;
    for (var _i = 0; _i < array_length(global.language_fonts); _i++) {
        if (_font == global.language_fonts[_i] && font_exists(_font)) return _i;
    }
    return -1;
}

function bf_text_slot() {
    if (!variable_global_exists("language_current")) return -1;
    if (is_undefined(bf_settings())) return -1;
    return bf_font_index(draw_get_font());
}

function bf_text_extent(_value, _scale) {
    return (_value < 0) ? _value : _value / _scale;
}

function bf_text_sep(_sep, _slot) {
    var _bf = bf_settings();
    return (_sep < 0) ? _bf.font_vertical[_slot].line_height : _sep;
}

// Only outlined text uses these SDF handles. Language-owned bitmap fonts
// measure layout and provide unsupported-shader fallback. Ordinary text may
// select a native-sized bitmap copy for the current output density.
// Discard lazy copies whenever the language builder completes.
function bf_release_outline_fonts() {
    for (var _i = 0; _i < array_length(global.better_fonts_outline_fonts); _i++) {
        var _font = global.better_fonts_outline_fonts[_i];
        if (_font != -1 && font_exists(_font)) font_delete(_font);
        global.better_fonts_outline_fonts[_i] = -1;
    }
}

function bf_outline_font(_slot) {
    var _font = global.better_fonts_outline_fonts[_slot];
    if (_font != -1 && font_exists(_font)) return _font;
    var _bf = bf_settings();
    var _raster_size = _bf.font_sizes[_slot] * 4;
    var _aa = font_add_get_enable_aa();
    font_add_enable_aa(_bf.antialias);
    // SDF cache misses regenerate expensive distance fields. The default 1024
    // page thrashed on larger CJK labels in the all-SDF menu experiment.
    // Budget a power-of-two page by raster size, without changing GUI/layout.
    var _old_page_size = font_texture_page_size;
    var _page_size = bf_font_page_size(_raster_size);
    font_texture_page_size = max(_old_page_size, _page_size);
    _font = font_add(_bf.font, _raster_size, false, false, 32, 9467);
    font_texture_page_size = _old_page_size;
    font_add_enable_aa(_aa);
    if (_font == -1 || !font_exists(_font)) return -1;
    font_enable_sdf(_font, true);
    font_sdf_spread(_font, 8);
    global.better_fonts_outline_fonts[_slot] = _font;
    return _font;
}

// Coordinates already include the caller's language offsets. This SDF draw
// implementation is shared by the outline entry points.
function bf_try_draw_sdf(_x, _y, _text, _sep, _width, _xscale, _yscale, _angle,
        _c1, _c2, _c3, _c4, _alpha, _outline_color, _outline_alpha, _radius) {
    var _slot = bf_text_slot();
    if (_slot < 0 || _xscale == 0 || _yscale == 0) return false;
    if (!shader_is_compiled(shd_better_fonts_outline)) return false;
    // Preserve custom caller shaders (including their clipping/color behavior).
    if (shader_current() != -1) return false;
    var _bf = bf_settings();
    var _scale = 0.25;
    var _distance = abs(_radius / (_xscale * _scale));
    // Leave space for the antialiased edge; unsupported radii use the original.
    if (_distance > 31) return false;
    var _font = bf_outline_font(_slot);
    if (_font == -1) return false;
    if (font_get_sdf_spread(_font) < _distance + 1)
        font_sdf_spread(_font, ceil(_distance + 1));
    var _oldfont = draw_get_font();
    static _u_core = shader_get_uniform(shd_better_fonts_outline, "bf_core");
    static _u_border = shader_get_uniform(shd_better_fonts_outline, "bf_border");
    static _u_distance = shader_get_uniform(shd_better_fonts_outline, "bf_distance");
    var _filter = gpu_get_texfilter();
    gpu_set_texfilter(true);
    shader_set(shd_better_fonts_outline);
    // Native vertex colours preserve all four gradient corners and core alpha.
    // Border colour/alpha are independent of those vertex colours.
    shader_set_uniform_f(_u_core, 1, 1, 1, 1);
    shader_set_uniform_f(_u_border,
        color_get_red(_outline_color) / 255, color_get_green(_outline_color) / 255,
        color_get_blue(_outline_color) / 255, _outline_alpha);
    shader_set_uniform_f(_u_distance,
        _distance, font_get_sdf_spread(_font), 0, 0);
    draw_set_font(_font);
    var _baseline = _bf.font_vertical[_slot].baseline_shift
        + ceil(_bf.font_ascent * _bf.font_sizes[_slot]);
    var _shift = (_baseline - ceil(_bf.font_ascent * _bf.font_sizes[_slot] * 4) * _scale) * _yscale;
    draw_text_ext_transformed_color(_x + _shift * dsin(_angle), _y + _shift * dcos(_angle),
        _text, bf_text_sep(_sep, _slot) * 4, bf_text_extent(_width, _scale),
        _xscale * _scale, _yscale * _scale, _angle, _c1, _c2, _c3, _c4, _alpha);
    draw_set_font(_oldfont);
    shader_reset();
    gpu_set_texfilter(_filter);
    return true;
}

function bf_try_draw_outline(_x, _y, _text, _color, _outline_color, _s, _o,
        _alpha, _outline_alpha) {
    return bf_try_draw_sdf(_x, _y, _text, -1, -1, _s, _s, 0,
        _color, _color, _color, _color, _alpha, _outline_color, _outline_alpha, _o);
}

// UiText uses the untransformed ext API's last-cell alignment convention.
function bf_try_draw_ui_outline(_x, _y, _text, _sep, _width, _color, _alpha, _radius) {
    var _slot = bf_text_slot();
    if (_slot < 0) return false;
    if (_sep >= 0)
        _y += (_sep - bf_settings().font_vertical[_slot].line_height) * draw_get_valign() * 0.5;
    return bf_try_draw_sdf(_x, _y, _text, _sep, _width, 1, 1, 0,
        _color, _color, _color, _color, _alpha, c_black, _alpha, _radius);
}

// Explicit sep also controls the native renderer's valign box, including the
// last line (unlike string_height_ext's measured last cell). Giving every draw
// variant the reference sep preserves top/middle/bottom alignment together.
// The baseline shift is local to the text, so rotate/scale it with the text.
function bf_draw_text_ext_transformed_color(_x, _y, _text, _sep, _width,
        _xscale, _yscale, _angle, _c1, _c2, _c3, _c4, _alpha) {
    var _slot = bf_text_slot();
    if (_slot < 0) {
        draw_text_ext_transformed_color(_x, _y, _text, _sep, _width,
            _xscale, _yscale, _angle, _c1, _c2, _c3, _c4, _alpha);
        return;
    }
    var _bf = bf_settings();
    var _layout = _bf.font_vertical[_slot];
    var _filter = gpu_get_texfilter();
    var _sample = _bf.antialias && shader_current() == -1;
    var _oldfont = draw_get_font();
    var _render = _sample ? bf_bitmap_font(_slot, _xscale, _yscale)
        : {font: _oldfont, scale: 1, baseline_shift: _layout.baseline_shift};
    var _scale = _render.scale;
    var _shift = _render.baseline_shift * _yscale;
    var _draw_y = _y + _shift * dcos(_angle);
    var _native_sep = ((_sep < 0) ? _layout.line_height : _sep) / _scale;
    var _native_width = bf_text_extent(_width, _scale);
    var _valign = draw_get_valign();
    draw_set_font(_render.font);
    if (_sample) {
        var _linear = bf_texfilter(_xscale * _scale, _yscale * _scale, _angle);
        gpu_set_texfilter(_linear);
        if (!_linear) {
            // At half-pixel origins, point sampling can choose opposite atlas
            // rows for different glyphs. Rebase valign before snapping the
            // shared top origin; rounding the alignment anchor alone is wrong
            // for odd-height centered text and wrapped/multiline blocks.
            if (_valign != 0) {
                var _height = string_height_ext(_text, _native_sep, _native_width)
                    - string_height("M") + _native_sep;
                _draw_y -= _height * _yscale * _scale * _valign * 0.5;
                draw_set_valign(0);
            }
            var _target = bf_target_scale();
            _draw_y = round(_draw_y * _target[1]) / _target[1];
        }
    }
    draw_text_ext_transformed_color(_x + _shift * dsin(_angle), _draw_y,
        _text, _native_sep, _native_width,
        _xscale * _scale, _yscale * _scale, _angle, _c1, _c2, _c3, _c4, _alpha);
    draw_set_valign(_valign);
    draw_set_font(_oldfont);
    gpu_set_texfilter(_filter);
}

function bf_draw_text(_x, _y, _text) {
    if (bf_text_slot() < 0) { draw_text(_x, _y, _text); return; }
    var _color = draw_get_color();
    bf_draw_text_ext_transformed_color(_x, _y, _text, -1, -1, 1, 1, 0,
        _color, _color, _color, _color, draw_get_alpha());
}

function bf_draw_text_ext(_x, _y, _text, _sep, _width) {
    var _slot = bf_text_slot();
    if (_slot < 0) { draw_text_ext(_x, _y, _text, _sep, _width); return; }
    // The untransformed, uncolored ext API aligns its last font cell, whereas
    // the transformed/color renderer aligns one full sep for every line.
    if (_sep >= 0)
        _y += (_sep - bf_settings().font_vertical[_slot].line_height) * draw_get_valign() * 0.5;
    var _color = draw_get_color();
    bf_draw_text_ext_transformed_color(_x, _y, _text, _sep, _width, 1, 1, 0,
        _color, _color, _color, _color, draw_get_alpha());
}

function bf_draw_text_color(_x, _y, _text, _c1, _c2, _c3, _c4, _alpha) {
    if (bf_text_slot() < 0) {
        draw_text_color(_x, _y, _text, _c1, _c2, _c3, _c4, _alpha); return;
    }
    bf_draw_text_ext_transformed_color(_x, _y, _text, -1, -1, 1, 1, 0,
        _c1, _c2, _c3, _c4, _alpha);
}

function bf_draw_text_ext_color(_x, _y, _text, _sep, _width, _c1, _c2, _c3, _c4, _alpha) {
    bf_draw_text_ext_transformed_color(_x, _y, _text, _sep, _width, 1, 1, 0,
        _c1, _c2, _c3, _c4, _alpha);
}

function bf_draw_text_transformed(_x, _y, _text, _xscale, _yscale, _angle) {
    if (bf_text_slot() < 0) {
        draw_text_transformed(_x, _y, _text, _xscale, _yscale, _angle); return;
    }
    var _color = draw_get_color();
    bf_draw_text_ext_transformed_color(_x, _y, _text, -1, -1, _xscale, _yscale, _angle,
        _color, _color, _color, _color, draw_get_alpha());
}

// The world keycap path selects a dedicated pixel font for both its width
// queries and draw_text_colour_fixed. Keep that handle as the caller's marker.
function bf_world_keycap() {
    static _key = asset_get_index("font_key_cap");
    if (_key == -1 || draw_get_font() != _key || is_undefined(bf_settings())) return undefined;
    var _api = global.better_fonts_adapters;
    if (is_undefined(_api) || is_undefined(_api.key_unit) || is_undefined(_api.key_height)
        || !variable_global_exists("language_fonts") || array_length(global.language_fonts) < 3
        || is_undefined(global.language_fonts[2])) return undefined;
    var _unit = _api.key_unit();
    if (_unit <= 1) return undefined;
    var _font = language_resolve_font(font_munro_24);
    var _slot = bf_font_index(_font);
    if (_slot < 0) return undefined;
    // The menu centers at 18 in a 40-unit cap, above the lower bevel.
    var _profile = bf_settings();
    var _line = _profile.font_vertical[_slot].line_height;
    var _center = _api.key_height() / 2 - 2 + _profile.font_offset[_slot].y;
    return {font: _font, scale: 1 / _unit, top: (_center - _line / 2) / _unit};
}

function bf_draw_text_transformed_color(_x, _y, _text, _xscale, _yscale, _angle,
        _c1, _c2, _c3, _c4, _alpha) {
    if (bf_text_slot() < 0) {
        var _key = bf_world_keycap();
        if (!is_undefined(_key)) {
            var _previous = draw_get_font();
            draw_set_font(_key.font);
            bf_draw_text_ext_transformed_color(_x, _y + _key.top, _text, -1, -1,
                _xscale * _key.scale, _yscale * _key.scale, _angle, _c1, _c2, _c3, _c4, _alpha);
            draw_set_font(_previous);
            return;
        }
        draw_text_transformed_color(_x, _y, _text, _xscale, _yscale, _angle,
            _c1, _c2, _c3, _c4, _alpha); return;
    }
    bf_draw_text_ext_transformed_color(_x, _y, _text, -1, -1, _xscale, _yscale, _angle,
        _c1, _c2, _c3, _c4, _alpha);
}

function bf_draw_text_ext_transformed(_x, _y, _text, _sep, _width,
        _xscale, _yscale, _angle) {
    if (bf_text_slot() < 0) {
        draw_text_ext_transformed(_x, _y, _text, _sep, _width, _xscale, _yscale, _angle); return;
    }
    var _color = draw_get_color();
    bf_draw_text_ext_transformed_color(_x, _y, _text, _sep, _width, _xscale, _yscale, _angle,
        _color, _color, _color, _color, draw_get_alpha());
}

// Capture adapters retain the original HUD functions, including sprite layout,
// matrices and PMA composition. Only capture density and cache epochs are added.
// Reviewed multipass helpers keep their original layout code. Border call sites
// queue their draws; the body call either renders one SDF group or replays the
// exact original passes. Unknown fonts/custom shaders retain immediate drawing.
function bf_outline_border(_x, _y, _text, _xs, _ys, _angle, _c1, _c2, _c3, _c4, _alpha) {
    if (bf_text_slot() < 0 || shader_current() != -1) {
        bf_draw_text_transformed_color(_x, _y, _text, _xs, _ys, _angle, _c1, _c2, _c3, _c4, _alpha);
        return;
    }
    array_push(global.better_fonts_outline_passes, {px: _x, py: _y, text: _text, xs: _xs, ys: _ys,
        angle: _angle, c1: _c1, c2: _c2, c3: _c3, c4: _c4, alpha: _alpha,
        font: draw_get_font(), ha: draw_get_halign(), va: draw_get_valign()});
}

function bf_outline_body(_x, _y, _text, _xs, _ys, _angle, _c1, _c2, _c3, _c4, _alpha) {
    var _passes = global.better_fonts_outline_passes;
    global.better_fonts_outline_passes = [];
    var _count = array_length(_passes);
    var _font = draw_get_font();
    var _ha = draw_get_halign();
    var _va = draw_get_valign();
    var _radius = 0;
    var _valid = (_count == 4 || _count == 8) && _angle == 0;
    for (var _i = 0; _i < _count; _i++) {
        var _p = _passes[_i];
        _radius = max(_radius, max(abs(_p.px - _x), abs(_p.py - _y)));
    }
    var _seen = 0;
    for (var _i = 0; _i < _count && _valid; _i++) {
        var _p = _passes[_i];
        if (_radius <= 0 || _p.font != _font || _p.ha != _ha || _p.va != _va || _p.text != _text
            || _p.xs != _xs || _p.ys != _ys || _p.angle != _angle
            || _p.c1 != _passes[0].c1 || _p.c2 != _p.c1 || _p.c3 != _p.c1 || _p.c4 != _p.c1
            || _p.alpha != _passes[0].alpha) { _valid = false; break; }
        var _dx = (_p.px - _x) / _radius;
        var _dy = (_p.py - _y) / _radius;
        var _ix = round(_dx);
        var _iy = round(_dy);
        if (abs(_dx - _ix) > 0.00001 || abs(_dy - _iy) > 0.00001
            || (_ix == 0 && _iy == 0) || (_count == 4 && _ix != 0 && _iy != 0)) {
            _valid = false; break;
        }
        var _bit = 1 << ((_iy + 1) * 3 + _ix + 1);
        if ((_seen & _bit) != 0) { _valid = false; break; }
        _seen |= _bit;
    }
    if (_valid && bf_try_draw_sdf(_x, _y, _text, -1, -1, _xs, _ys, _angle,
        _c1, _c2, _c3, _c4, _alpha, _passes[0].c1, _passes[0].alpha, _radius)) {
        global.better_fonts_outline_groups.sdf++;
        return;
    }
    if (_count > 0) global.better_fonts_outline_groups.fallback++;
    for (var _i = 0; _i < _count; _i++) {
        var _p = _passes[_i];
        draw_set_font(_p.font); draw_set_halign(_p.ha); draw_set_valign(_p.va);
        bf_draw_text_transformed_color(_p.px, _p.py, _p.text, _p.xs, _p.ys, _p.angle,
            _p.c1, _p.c2, _p.c3, _p.c4, _p.alpha);
    }
    draw_set_font(_font); draw_set_halign(_ha); draw_set_valign(_va);
    bf_draw_text_transformed_color(_x, _y, _text, _xs, _ys, _angle, _c1, _c2, _c3, _c4, _alpha);
}

function bf_outline_border_fixed(_x, _y, _text, _c1, _c2, _c3, _c4, _alpha) {
    bf_outline_border(_x, _y, _text, 1, 1, 0, _c1, _c2, _c3, _c4, _alpha);
}

function bf_outline_body_fixed(_x, _y, _text, _c1, _c2, _c3, _c4, _alpha) {
    bf_outline_body(_x, _y, _text, 1, 1, 0, _c1, _c2, _c3, _c4, _alpha);
}

function bf_capture_density() {
    var _scale = bf_target_scale();
    return !bf_antialias() || is_undefined(_scale) ? 1 : max(1, ceil(max(_scale[0], _scale[1])));
}

function bf_cache_epoch(_cache, _density, _field) {
    var _key = string(_density) + ":" + string(global.better_fonts_generation);
    if (!variable_struct_exists(_cache, "__bf_epoch") || _cache.__bf_epoch != _key) {
        variable_struct_set(_cache, _field, -1);
        _cache.__bf_epoch = _key;
    }
}

function bf_ux_hud_surf_begin(_cache, _w, _h, _base = 1, _x = 0, _y = 0) {
    var _density = bf_capture_density();
    var _k = max(_base, _density);
    var _call = global.better_fonts_adapters.hud_begin;
    _call(_cache, _w, _h, _k, _x, _y);
    // Epoch changes invalidate a cache on the next frame; do not overwrite the
    // game's version field here, because its caller publishes that field.
    _cache.__bf_epoch = string(_density) + ":" + string(global.better_fonts_generation);
    array_push(global.better_fonts_targets, {target: _cache.surf, density: _k});
}

function bf_ux_hud_surf_end(_cache) {
    var _call = global.better_fonts_adapters.hud_end;
    _call(_cache);
    array_pop(global.better_fonts_targets);
}

function bf_ux_hud_surf_draw(_cache) {
    bf_cache_epoch(_cache, bf_capture_density(), "ver");
    var _call = global.better_fonts_adapters.hud_draw;
    var _filter = gpu_get_texfilter();
    if (bf_antialias() && shader_current() == -1) gpu_set_texfilter(bf_texfilter(1 / _cache.k, 1 / _cache.k, 0));
    _call(_cache);
    gpu_set_texfilter(_filter);
}

function bf_ux_hud_surf_draw_at(_cache, _x, _y) {
    bf_cache_epoch(_cache, bf_capture_density(), "ver");
    var _call = global.better_fonts_adapters.hud_draw_at;
    var _filter = gpu_get_texfilter();
    if (bf_antialias() && shader_current() == -1) gpu_set_texfilter(bf_texfilter(1 / _cache.k, 1 / _cache.k, 0));
    _call(_cache, _x, _y);
    gpu_set_texfilter(_filter);
}

// Quest cards use a 1920x1080 design frame even when the outer HUD is 480x270.
function bf_quest_density() {
    var _scale = bf_target_scale();
    if (!bf_antialias() || is_undefined(_scale)) return 1;
    return max(1, ceil(max(_scale[0] * display_get_gui_width() / 1920,
        _scale[1] * display_get_gui_height() / 1080)));
}

function bf_ux_quest_hud_draw(_clock = undefined) {
    var _get = global.better_fonts_adapters.quest_event;
    bf_cache_epoch(_get(), bf_quest_density(), "surf_ver");
    var _call = global.better_fonts_adapters.quest_draw;
    _call(_clock);
}

function bf_quest_surface(_surface) {
    var _surfaces = global.better_fonts_quest_surfaces;
    for (var _i = 0; _i < array_length(_surfaces); _i++) {
        if (_surfaces[_i].target == _surface) return _surfaces[_i];
    }
    return undefined;
}

function bf_quest_surface_create(_w, _h) {
    var _k = bf_quest_density();
    var _surface = surface_create(ceil(_w * _k), ceil(_h * _k));
    if (_surface == -1) return _surface;
    var _surfaces = global.better_fonts_quest_surfaces;
    // Keep only live records and replace any reused surface ID.
    for (var _i = array_length(_surfaces) - 1; _i >= 0; _i--) {
        if (!surface_exists(_surfaces[_i].target) || _surfaces[_i].target == _surface) array_delete(_surfaces, _i, 1);
    }
    array_push(_surfaces, {target: _surface, density: _k, logical_w: _w, logical_h: _h});
    global.better_fonts_quest_surfaces = _surfaces;
    return _surface;
}

function bf_quest_surface_get_width(_surface) {
    var _record = bf_quest_surface(_surface);
    if (!is_undefined(_record) && _record.density != bf_quest_density()) return -1;
    return is_undefined(_record) ? surface_get_width(_surface) : _record.logical_w;
}

function bf_quest_surface_get_height(_surface) {
    var _record = bf_quest_surface(_surface);
    if (!is_undefined(_record) && _record.density != bf_quest_density()) return -1;
    return is_undefined(_record) ? surface_get_height(_surface) : _record.logical_h;
}

function bf_quest_surface_set_target(_surface) {
    var _result = surface_set_target(_surface);
    var _record = bf_quest_surface(_surface);
    if (_result && !is_undefined(_record)) {
        _record.world = matrix_get(matrix_world);
        matrix_set(matrix_world, matrix_multiply(_record.world,
            matrix_build(0, 0, 0, 0, 0, 0, _record.density, _record.density, 1)));
        array_push(global.better_fonts_targets, _record);
    }
    return _result;
}

function bf_quest_surface_reset_target() {
    var _record = bf_quest_surface(surface_get_target());
    if (!is_undefined(_record)) {
        matrix_set(matrix_world, _record.world);
        array_pop(global.better_fonts_targets);
    }
    return surface_reset_target();
}

function bf_quest_draw_surface_ext(_surface, _x, _y, _xs, _ys, _angle, _color, _alpha) {
    var _record = bf_quest_surface(_surface);
    var _k = is_undefined(_record) ? 1 : _record.density;
    var _filter = gpu_get_texfilter();
    if (!is_undefined(_record) && bf_antialias() && shader_current() == -1)
        gpu_set_texfilter(bf_texfilter(_xs / _k, _ys / _k, _angle));
    draw_surface_ext(_surface, _x, _y, _xs / _k, _ys / _k, _angle, _color, _alpha);
    gpu_set_texfilter(_filter);
}

function bf___ui_keyed_run(_x, _y, _text, _color, _border, _radius, _alpha, _ox, _oy, _scale) {
    if (!is_undefined(_border) && _radius > 0
        && bf_try_draw_sdf(_x + _ox, _y + _oy, _text, -1, -1, _scale, _scale, 0,
            _color, _color, _color, _color, _alpha, _border, _alpha, _radius)) return;
    var _call = global.better_fonts_adapters.keyed_run;
    _call(_x, _y, _text, _color, _border, _radius, _alpha, _ox, _oy, _scale);
}

function bf___coop_hud_text(_x, _y, _text, _color, _scale = 1) {
    var _alpha = draw_get_alpha();
    if (bf_try_draw_outline(_x, _y, _text, _color, c_black, _scale, abs(_scale), _alpha, _alpha)) {
        draw_set_color(_color);
        return;
    }
    var _call = global.better_fonts_adapters.coop_text;
    _call(_x, _y, _text, _color, _scale);
}

// Intercept registration, not CallV/function-pointer encodings. Each bridge
// still creates and invokes its original kind of callable.
function bf_callable(_fn) {
    if (_fn == draw_set_font) return bf_draw_set_font;
    if (_fn == draw_text) return bf_draw_text;
    if (_fn == draw_text_ext) return bf_draw_text_ext;
    if (_fn == draw_text_color || _fn == draw_text_colour) return bf_draw_text_color;
    if (_fn == draw_text_ext_color || _fn == draw_text_ext_colour) return bf_draw_text_ext_color;
    if (_fn == draw_text_transformed) return bf_draw_text_transformed;
    if (_fn == draw_text_transformed_color || _fn == draw_text_transformed_colour) return bf_draw_text_transformed_color;
    if (_fn == draw_text_ext_transformed) return bf_draw_text_ext_transformed;
    if (_fn == draw_text_ext_transformed_color || _fn == draw_text_ext_transformed_colour) return bf_draw_text_ext_transformed_color;
    if (_fn == string_width) return bf_string_width;
    if (_fn == string_width_ext) return bf_string_width_ext;
    if (_fn == string_height) return bf_string_height;
    if (_fn == string_height_ext) return bf_string_height_ext;
    return _fn;
}

function bf_uiAddNativeFunction(_fn, _name = undefined) {
    var _call = global.better_fonts_adapters.ui_native;
    _call(bf_callable(_fn), is_undefined(_name) ? script_get_name(_fn) : _name);
}

function bf___catspeak_preset_draw(_env) {
    var _call = global.better_fonts_adapters.catspeak_draw;
    _call(_env);
    bf_bind_draw_preset(_env, false);
}

function bf___catspeak_preset_get(_key) {
    var _call = global.better_fonts_adapters.catspeak_get;
    var _preset = _call(_key);
    return _preset == global.better_fonts_adapters.catspeak_draw ? bf___catspeak_preset_draw : _preset;
}

function bf___katspeak_preset_get(_key) {
    var _call = global.better_fonts_adapters.katspeak_get;
    var _preset = _call(_key);
    return _preset == global.better_fonts_adapters.katspeak_draw ? bf___katspeak_preset_draw : _preset;
}

function bf___katspeak_preset_draw(_env) {
    var _call = global.better_fonts_adapters.katspeak_draw;
    _call(_env);
    bf_bind_draw_preset(_env, true);
}

function bf_bind_draw_preset(_env, _katspeak) {
    var _names = ["draw_text", "draw_text_ext", "draw_text_transformed", "draw_text_ext_transformed",
        "draw_text_transformed_color", "draw_text_ext_transformed_color",
        "draw_text_transformed_colour", "draw_text_ext_transformed_colour"];
    var _functions = [bf_draw_text, bf_draw_text_ext, bf_draw_text_transformed, bf_draw_text_ext_transformed,
        bf_draw_text_transformed_color, bf_draw_text_ext_transformed_color,
        bf_draw_text_transformed_color, bf_draw_text_ext_transformed_color];
    for (var _i = 0; _i < array_length(_names); _i++) {
        if (_katspeak) _env.exposeFunction(_names[_i], _functions[_i]);
        else _env.addFunction(_names[_i], _functions[_i]);
    }
    if (_katspeak) _env.exposeFunction("draw_set_font", bf_draw_set_font);
}

function bf_string_width(_text) {
    var _key = bf_world_keycap();
    if (!is_undefined(_key)) {
        var _previous = draw_get_font();
        draw_set_font(_key.font);
        var _width = string_width(_text) * _key.scale;
        draw_set_font(_previous);
        return _width;
    }
    return string_width(_text);
}

function bf_string_width_ext(_text, _sep, _width) {
    var _slot = bf_text_slot();
    if (_slot < 0) return string_width_ext(_text, _sep, _width);
    return string_width_ext(_text, bf_text_sep(_sep, _slot), _width);
}

function bf_string_height(_text) {
    if (bf_text_slot() < 0) return string_height(_text);
    return bf_string_height_ext(_text, -1, -1);
}

function bf_string_height_ext(_text, _sep, _width) {
    var _slot = bf_text_slot();
    if (_slot < 0) return string_height_ext(_text, _sep, _width);
    var _bf = bf_settings();
    var _height = string_height_ext(_text, bf_text_sep(_sep, _slot), _width);
    if (_height <= 0) return _height;
    // Explicit sep controls baseline advance; the final line contributes one
    // padded native cell. Replace that last cell in measurement as well as valign.
    return _height + _bf.font_vertical[_slot].line_height - string_height("M");
}

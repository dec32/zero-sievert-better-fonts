// The CSX reads generated JSON and calls this initializer during script setup.
function bf_initialize(_profiles) {
    global.better_fonts_profiles = _profiles;
    global.better_fonts_matches = {};
    global.better_fonts_outline_fonts = array_create(6, -1);
}

function bf_settings() {
    if (!variable_global_exists("better_fonts_profiles")) return undefined;
    if (!variable_global_exists("language_current")) return undefined;
    return bf_profile_for(global.language_current);
}

// Generated DFA tables support language IDs registered after the mod starts.
function bf_rule_matches(_matcher, _language) {
    var _state = 0;
    for (var _i = 1; _i <= string_length(_language); _i++) {
        var _ch = ord(string_char_at(_language, _i));
        var _row = _matcher.transitions[_state];
        var _next = -1;
        for (var _j = 0; _j < array_length(_row); _j++) {
            var _edge = _row[_j];
            if (_ch >= _edge[0] && _ch <= _edge[1]) { _next = _edge[2]; break; }
        }
        if (_next < 0) return false;
        _state = _next;
    }
    return _matcher.accept[_state];
}

function bf_profile_for(_language) {
    if (_language == "") return undefined;
    if (variable_struct_exists(global.better_fonts_matches, _language))
        return variable_struct_get(global.better_fonts_matches, _language);
    var _profiles = global.better_fonts_profiles;
    var _rules = variable_struct_get_names(_profiles);
    var _found = undefined;
    var _hits = [];
    for (var _i = 0; _i < array_length(_rules); _i++) {
        var _profile = variable_struct_get(_profiles, _rules[_i]);
        if (_profile.matcher.exact != "" && _profile.matcher.exact == _language) { _found = _profile; break; }
        if (bf_rule_matches(_profile.matcher, _language)) {
            _found = _profile;
            array_push(_hits, _rules[_i]);
        }
    }
    if (array_length(_hits) > 1 && (is_undefined(_found) || _found.matcher.exact != _language)) {
        bf_log("ambiguous language rules: " + json_stringify({language: _language, rules: _hits}));
        _found = undefined;
    }
    variable_struct_set(global.better_fonts_matches, _language, _found);
    return _found;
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
    bf_log("built " + json_stringify({language: _language, target: _bf.language_id,
        path: _entry.font, file_exists: file_exists(_entry.font),
        logical_sizes: _bf.font_sizes, raster_sizes: _bf.font_raster_sizes,
        scales: _bf.font_scale, vertical: _bf.font_vertical, fonts: _fonts}));
}

function bf_apply_font_config() {
    if (!variable_global_exists("better_fonts_profiles")) return;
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
        || (json_stringify(_entry.font_sizes) != json_stringify(_bf.font_raster_sizes))
        || (json_stringify(_entry.font_offset) != json_stringify(_bf.font_offset));
    if (_changed) {
        _entry.font = _bf.font;
        _entry.font_sizes = _bf.font_raster_sizes;
        _entry.font_offset = _bf.font_offset;
        global.languages_last_compiled = "";
        bf_log("configured " + _language + " via " + _bf.language_id + " -> " + _bf.font);
    }
}

function bf_antialias() {
    var _bf = bf_settings();
    return !is_undefined(_bf) && _bf.antialias;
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

function bf_text_scale() {
    var _slot = bf_text_slot();
    return (_slot < 0) ? 1 : bf_settings().font_scale[_slot];
}

function bf_text_extent(_value, _scale) {
    return (_value < 0) ? _value : _value / _scale;
}

function bf_text_sep(_sep, _slot) {
    var _bf = bf_settings();
    return ((_sep < 0) ? _bf.font_vertical[_slot].line_height : _sep)
        / _bf.font_scale[_slot];
}

// All supported text draws use these SDF handles. Keep the language-owned
// bitmap handles for layout measurement and custom-shader/unsupported fallback.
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
    var _aa = font_add_get_enable_aa();
    font_add_enable_aa(_bf.antialias);
    // SDF cache misses regenerate expensive distance fields. The default 1024
    // page thrashes on the menu's larger CJK labels at our 4x raster sizes.
    // Budget a power-of-two page by raster size, without changing GUI/layout.
    var _old_page_size = font_texture_page_size;
    var _page_size = 1024;
    while (_page_size < _bf.font_raster_sizes[_slot] * 16 && _page_size < 4096)
        _page_size *= 2;
    font_texture_page_size = max(_old_page_size, _page_size);
    _font = font_add(_bf.font, _bf.font_raster_sizes[_slot], false, false, 32, 9467);
    font_texture_page_size = _old_page_size;
    font_add_enable_aa(_aa);
    if (_font == -1 || !font_exists(_font)) return -1;
    font_enable_sdf(_font, true);
    font_sdf_spread(_font, 8);
    global.better_fonts_outline_fonts[_slot] = _font;
    return _font;
}

// Coordinates already include the caller's language offsets. This is the only
// SDF draw implementation: ordinary text uses radius zero, outlines add a border.
function bf_try_draw_sdf(_x, _y, _text, _sep, _width, _xscale, _yscale, _angle,
        _c1, _c2, _c3, _c4, _alpha, _outline_color, _outline_alpha, _radius) {
    var _slot = bf_text_slot();
    if (_slot < 0 || _xscale == 0 || _yscale == 0) return false;
    if (!shader_is_compiled(shd_better_fonts_outline)) return false;
    // Preserve custom caller shaders (including their clipping/color behavior).
    if (shader_current() != -1) return false;
    var _bf = bf_settings();
    var _scale = _bf.font_scale[_slot];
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
    var _shift = _bf.font_vertical[_slot].baseline_shift * _yscale;
    draw_text_ext_transformed_color(_x + _shift * dsin(_angle), _y + _shift * dcos(_angle),
        _text, bf_text_sep(_sep, _slot), bf_text_extent(_width, _scale),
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
    if (bf_try_draw_sdf(_x, _y, _text, _sep, _width, _xscale, _yscale, _angle,
        _c1, _c2, _c3, _c4, _alpha, c_black, 0, 0)) return;
    var _slot = bf_text_slot();
    if (_slot < 0) {
        draw_text_ext_transformed_color(_x, _y, _text, _sep, _width,
            _xscale, _yscale, _angle, _c1, _c2, _c3, _c4, _alpha);
        return;
    }
    var _bf = bf_settings();
    var _scale = _bf.font_scale[_slot];
    var _layout = _bf.font_vertical[_slot];
    var _shift = _layout.baseline_shift * _yscale;
    draw_text_ext_transformed_color(_x + _shift * dsin(_angle), _y + _shift * dcos(_angle),
        _text, bf_text_sep(_sep, _slot), bf_text_extent(_width, _scale),
        _xscale * _scale, _yscale * _scale, _angle, _c1, _c2, _c3, _c4, _alpha);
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

function bf_draw_text_transformed_color(_x, _y, _text, _xscale, _yscale, _angle,
        _c1, _c2, _c3, _c4, _alpha) {
    if (bf_text_slot() < 0) {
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

function bf_string_width(_text) {
    return string_width(_text) * bf_text_scale();
}

function bf_string_width_ext(_text, _sep, _width) {
    var _slot = bf_text_slot();
    if (_slot < 0) return string_width_ext(_text, _sep, _width);
    var _scale = bf_settings().font_scale[_slot];
    return string_width_ext(_text, bf_text_sep(_sep, _slot), bf_text_extent(_width, _scale)) * _scale;
}

function bf_string_height(_text) {
    if (bf_text_slot() < 0) return string_height(_text);
    return bf_string_height_ext(_text, -1, -1);
}

function bf_string_height_ext(_text, _sep, _width) {
    var _slot = bf_text_slot();
    if (_slot < 0) return string_height_ext(_text, _sep, _width);
    var _bf = bf_settings();
    var _scale = _bf.font_scale[_slot];
    var _height = string_height_ext(_text, bf_text_sep(_sep, _slot), bf_text_extent(_width, _scale));
    if (_height <= 0) return _height;
    // Explicit sep controls baseline advance; the final line contributes one
    // padded native cell. Replace that last cell in measurement as well as valign.
    return _height * _scale + _bf.font_vertical[_slot].line_height - string_height("M") * _scale;
}

// Test-only, loaded by run_text_sampling_probe.py --glyph-baselines.
// Native font calls here are imported after the production patch.
function bf_glyph_write() {
    var _file = file_text_open_write("bf-bitmap-result.json");
    file_text_write_string(_file, json_stringify(global.bf_glyph_report));
    file_text_close(_file);
}

function bf_glyph_capture(_asset, _size) {
    var _font = bf_font_add(_asset.path, _size, false, false, 32, 65535);
    if (_font < 0) throw "font_add failed: " + _asset.path;
    var _surface = surface_create(26 * 128, ceil(string_length(_asset.characters) / 26) * 192);
    surface_set_target(_surface);
    draw_clear_alpha(c_black, 1);
    gpu_set_texfilter(false);
    draw_set_font(_font);
    draw_text(-10000, -10000, "H");
    var _h = font_get_info(_font).glyphs.H;
    var _baseline = _h.h + _h.yoffset;
    var _predicted = ceil(_asset.ascent * font_get_size(_font) * 96 / 72 / _asset.upem);
    for (var _i = 1; _i <= string_length(_asset.characters); _i++) {
        var _char = string_char_at(_asset.characters, _i);
        draw_text(((_i - 1) mod 26) * 128 + 4,
            floor((_i - 1) / 26) * 192 + 128 - _baseline, _char);
    }
    var _info = font_get_info(_font);
    var _glyphs = {};
    for (var _i = 1; _i <= string_length(_asset.characters); _i++) {
        var _char = string_char_at(_asset.characters, _i);
        variable_struct_set(_glyphs, _char, variable_struct_get(_info.glyphs, _char));
    }
    surface_reset_target();
    var _name = "bf-bitmap-glyph-" + _asset.id + "-" + string(_size) + ".png";
    surface_save(_surface, _name);
    surface_free(_surface);
    var _row = {id: _asset.id, requested: _size, actual: font_get_size(_font),
        image: _name, baseline_y: 128, native_baseline: _baseline,
        predicted_baseline: _predicted,
        characters: _asset.characters, glyphs: _glyphs,
        info_ascender: _info.ascender, native_height: string_height("H")};
    font_delete(_font);
    return _row;
}

function bf_glyph_production(_slot, _scale, _sdf, _phase) {
    var _font = global.language_fonts[_slot];
    var _bf = bf_settings();
    var _chars = global.bf_glyph_characters;
    var _surface = surface_create(26 * 128, ceil(string_length(_chars) / 26) * 192);
    surface_set_target(_surface);
    draw_clear_alpha(c_black, 1);
    draw_set_font(_font);
    var _baseline = _bf.font_vertical[_slot].baseline_shift
        + ceil(_bf.font_ascent * _bf.font_sizes[_slot]);
    for (var _i = 1; _i <= string_length(_chars); _i++) {
        var _x = ((_i - 1) mod 26) * 128 + 4 + _phase;
        var _y = floor((_i - 1) / 26) * 192 + 128 - _baseline * _scale + _phase;
        if (_sdf) {
            if (!bf_try_draw_outline(_x, _y, string_char_at(_chars, _i),
                    c_white, c_black, _scale, 0, 1, 0)) throw "SDF glyph probe fell back";
        } else bf_draw_text_transformed(_x, _y, string_char_at(_chars, _i), _scale, _scale, 0);
    }
    surface_reset_target();
    var _name = "bf-bitmap-production-" + string(_slot) + "-" + string(_scale)
        + "-" + string(_sdf) + "-" + string(_phase) + ".png";
    surface_save(_surface, _name);
    surface_free(_surface);
    return {slot: _slot, scale: _scale, characters: _chars, image: _name,
        sdf: _sdf, phase: _phase,
        baseline_y: 128, requested: _bf.font_sizes[_slot],
        render: bf_bitmap_font(_slot, _scale, _scale)};
}

function bf_glyph_phrase(_slot, _mode) {
    var _bf = bf_settings(), _font = global.language_fonts[_slot];
    var _surface = surface_create(1200, 192);
    surface_set_target(_surface);
    draw_clear_alpha(c_black, 1);
    draw_set_font(_font); gpu_set_texfilter(false);
    var _native_baseline = ceil(_bf.font_ascent * _bf.font_sizes[_slot]);
    var _y = 128 - _native_baseline;
    var _text = "返回  回国田日  Hxg  0123456789";
    if (_mode == "native") draw_text(4, _y, _text);
    else if (_mode == "bitmap") bf_draw_text(4, _y - _bf.font_vertical[_slot].baseline_shift, _text);
    else if (!bf_try_draw_outline(4, _y - _bf.font_vertical[_slot].baseline_shift,
            _text, c_white, c_black, 1, 0, 1, 0)) throw "Phrase SDF fallback";
    surface_reset_target();
    var _name = "bf-bitmap-phrase-" + string(_slot) + "-" + _mode + ".png";
    surface_save(_surface, _name);
    surface_free(_surface);
    return {slot: _slot, mode: _mode, image: _name, text: _text, baseline_y: 128};
}

function bf_outline_probe_tick() {
    try {
        if (!variable_global_exists("bf_glyph_frame")) global.bf_glyph_frame = 0;
        global.bf_glyph_frame++;
        if (global.bf_glyph_frame == 1) window_set_size(1920, 1080);
        if (global.bf_glyph_frame == 10) {
            language_set_new_language(global.bf_bitmap_probe_language);
            reload_main_menu();
        }
        if (global.bf_glyph_frame != 30) return;
        global.bf_glyph_report = {rows: [], production: [], phrases: [], completed: false,
            language: global.bf_bitmap_probe_language,
            gui_width: display_get_gui_width(), gui_height: display_get_gui_height()};
        var _oldfont = draw_get_font(), _filter = gpu_get_texfilter();
        var _aa = font_add_get_enable_aa();
        font_add_enable_aa(true);
        draw_set_halign(fa_left); draw_set_valign(fa_top);
        draw_set_color(c_white); draw_set_alpha(1); shader_reset();
        gpu_set_blendmode(bm_normal);
        for (var _a = 0; _a < array_length(global.bf_glyph_assets); _a++) {
            var _asset = global.bf_glyph_assets[_a];
            for (var _s = 0; _s < array_length(global.bf_glyph_sizes); _s++) {
                array_push(global.bf_glyph_report.rows,
                    bf_glyph_capture(_asset, global.bf_glyph_sizes[_s]));
            }
        }
        for (var _slot = 0; _slot < 6; _slot++) {
            for (var _scale = 1; _scale <= 2; _scale++) {
                array_push(global.bf_glyph_report.production,
                    bf_glyph_production(_slot, _scale, false, 0));
                array_push(global.bf_glyph_report.production,
                    bf_glyph_production(_slot, _scale, true, 0));
                array_push(global.bf_glyph_report.production,
                    bf_glyph_production(_slot, _scale, false, 0.5));
            }
            array_push(global.bf_glyph_report.phrases, bf_glyph_phrase(_slot, "native"));
            array_push(global.bf_glyph_report.phrases, bf_glyph_phrase(_slot, "bitmap"));
            array_push(global.bf_glyph_report.phrases, bf_glyph_phrase(_slot, "sdf"));
        }
        draw_set_font(_oldfont); gpu_set_texfilter(_filter);
        font_add_enable_aa(_aa);
        global.bf_glyph_report.completed = true;
        bf_glyph_write();
        game_end();
    } catch (_error) {
        global.bf_glyph_report = {error: _error};
        bf_glyph_write(); game_end();
    }
}

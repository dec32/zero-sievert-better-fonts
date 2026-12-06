// Test-only fixed routing checks; includes two synthetic IDs without alias inference.
function bf_language_probe_write(_name, _data) {
    var _f = file_text_open_write(_name);
    file_text_write_string(_f, json_stringify(_data)); file_text_close(_f);
}

function bf_language_probe_tick() {
    if (!variable_global_exists("bf_language_probe_frame")) {
        global.bf_language_probe_frame = 0;
        global.bf_language_probe_results = [];
        global.bf_language_probe_ids = ["chinese_simplified", "japanese", "korean",
            "chinese_traditional", "english", "russian", "french", "chinese_simplified_modded"];
        // The current official catalog has no traditional-Chinese entry. Clone
        // the vanilla Chinese data only to exercise its exact ID and the default.
        for (var _i = 0; _i < 2; _i++) {
            var _id = (_i == 0) ? "chinese_traditional" : "chinese_simplified_modded";
            if (!variable_struct_exists(global.language_data.languages, _id))
                variable_struct_set(global.language_data.languages, _id,
                    json_parse(json_stringify(global.bf_language_probe_references.chinese_simplified)));
        }
    }
    global.bf_language_probe_frame++;
    var _frame = global.bf_language_probe_frame;
    if (_frame == 10) window_set_size(1920, 1080);
    if (_frame < 30) return;
    var _index = floor((_frame - 30) / 60);
    if (_index >= array_length(global.bf_language_probe_ids)) {
        bf_language_probe_write("bf-language-result.json", {
            samples: global.bf_language_probe_results,
            empty_profile: is_undefined(bf_profile_for("")),
            synthetic_ids: ["chinese_traditional", "chinese_simplified_modded"]});
        game_end();
        return;
    }
    var _phase = (_frame - 30) mod 60;
    if (_phase == 0) {
        language_set_new_language(global.bf_language_probe_ids[_index]);
        reload_main_menu();
    }
    if (_phase > 10) bf_language_probe_panel();
    if (_phase == 35) {
        bf_language_probe_measure();
        screen_save("bf-language-" + global.language_current + ".png");
    }
}

function bf_language_probe_panel() {
    var _font = draw_get_font(), _color = draw_get_color(), _alpha = draw_get_alpha();
    var _ha = draw_get_halign(), _va = draw_get_valign(), _offset = global.language_font_offset;
    var _gw = display_get_gui_width(), _gh = display_get_gui_height();
    display_set_gui_size(480, 270);
    draw_set_color(c_black); draw_set_alpha(0.8); draw_rectangle(0, 215, 480, 270, false);
    draw_set_alpha(1); draw_set_halign(fa_left); draw_set_valign(fa_top);
    language_set_font(0);
    var _sample = variable_struct_exists(global.better_fonts_config.languages, global.language_current)
        ? "零希沃特 水中日月田国 / Hxg / 0123456789"
        : "Il1 0O / Hxg / The quick brown fox / 0123456789";
    scr_draw_text_outlined(5, 225, _sample, c_white, c_black, 1, 1);
    draw_set_font(_font); global.language_font_offset = _offset;
    draw_set_color(_color); draw_set_alpha(_alpha); draw_set_halign(_ha); draw_set_valign(_va);
    display_set_gui_size(_gw, _gh);
}

function bf_language_probe_measure() {
    var _old = draw_get_font();
    var _entry = variable_struct_get(global.language_data.languages, global.language_current);
    var _rows = [];
    for (var _i = 0; _i < 6; _i++) {
        draw_set_font(global.language_fonts[_i]);
        var _bitmap_width = string_width("Hxg0"), _bitmap_height = string_height("Hxg0");
        var _logical_height = bf_string_height("Hxg0");
        draw_text(-10000, -10000, "H");
        var _bitmap_info = font_get_info(draw_get_font());
        var _sdf = bf_outline_font(_i); draw_set_font(_sdf);
        draw_text(-10000, -10000, "H");
        var _sdf_info = font_get_info(_sdf);
        array_push(_rows, {slot: _i, path: font_get_fontname(global.language_fonts[_i]),
            raster_size: font_get_size(global.language_fonts[_i]),
            bitmap_width: _bitmap_width, bitmap_height: _bitmap_height,
            logical_height: _logical_height, sdf_width: string_width("Hxg0"),
            sdf_height: string_height("Hxg0"),
            bitmap_H: _bitmap_info.glyphs.H, sdf_H: _sdf_info.glyphs.H});
    }
    array_push(global.bf_language_probe_results, {language: global.language_current,
        configuration: variable_struct_exists(global.better_fonts_config.languages, global.language_current)
            ? global.language_current : "default", csv: _entry.csv, rows: _rows});
    draw_set_font(_old);
}

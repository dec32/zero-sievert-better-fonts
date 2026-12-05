// Test-only: registers two previously unknown IDs after initial font building.
function bf_language_probe_write(_name, _data) {
    var _f = file_text_open_write(_name);
    file_text_write_string(_f, json_stringify(_data)); file_text_close(_f);
}

function bf_language_probe_tick() {
    if (!variable_global_exists("bf_language_probe_frame")) {
        global.bf_language_probe_frame = 0;
        global.bf_language_probe_results = [];
    }
    global.bf_language_probe_frame++;
    var _frame = global.bf_language_probe_frame;
    if (_frame == 10) window_set_size(1920, 1080);
    if (_frame == 30) {
        var _id = variable_struct_exists(global.language_data.languages, "chinese_simplified_modded")
            ? "chinese_simplified_modded" : "chinese_simplified";
        language_set_new_language(_id); reload_main_menu();
    }
    if (_frame > 40 && _frame < 270) bf_language_probe_panel();
    if (_frame == 60) screen_save("bf-language-chinese.png");
    if (_frame == 65 || _frame == 125 || _frame == 185 || _frame == 245)
        bf_language_probe_measure();
    if (_frame == 80) {
        // These IDs did not exist when bf_initialize or the initial builder ran.
        var _zh = global.bf_language_probe_references.chinese_simplified;
        var _en = global.bf_language_probe_references.english;
        variable_struct_set(global.language_data.languages, "mod_chinese_simplified_runtime_probe", _zh);
        variable_struct_set(global.language_data.languages, "mod_english_runtime_probe", _en);
        variable_struct_set(global.language_data.languages, "english_chinese_simplified",
            json_parse(json_stringify(_en)));
    }
    if (_frame == 90) { language_set_new_language("mod_english_runtime_probe"); reload_main_menu(); }
    if (_frame == 120) screen_save("bf-language-english-mod.png");
    if (_frame == 150) { language_set_new_language("mod_chinese_simplified_runtime_probe"); reload_main_menu(); }
    if (_frame == 180) screen_save("bf-language-chinese-mod.png");
    if (_frame == 210) { language_set_new_language("english"); reload_main_menu(); }
    if (_frame == 240) screen_save("bf-language-english.png");
    if (_frame == 270) { language_set_new_language("french"); reload_main_menu(); }
    if (_frame == 300) {
        var _entry = global.language_data.languages.french;
        bf_language_probe_write("bf-language-result.json", {
            samples: global.bf_language_probe_results,
            unsupported_language: global.language_current,
            unsupported_profile: is_undefined(bf_settings()),
            empty_profile: is_undefined(bf_profile_for("")),
            partial_rule: bf_profile_for("not_english").language_id,
            conflicting_profile: is_undefined(bf_profile_for("english_chinese_simplified")),
            conflicting_cached: variable_struct_exists(global.better_fonts_matches, "english_chinese_simplified"),
            unsupported_font: font_get_fontname(global.language_fonts[0]),
            unsupported_path: _entry.font,
            conflicting_path: global.language_data.languages.english_chinese_simplified.font
        });
    }
    if (_frame == 320) game_end();
}

function bf_language_probe_panel() {
    var _font = draw_get_font(), _color = draw_get_color(), _alpha = draw_get_alpha();
    var _ha = draw_get_halign(), _va = draw_get_valign(), _offset = global.language_font_offset;
    var _gw = display_get_gui_width(), _gh = display_get_gui_height();
    display_set_gui_size(480, 270);
    draw_set_color(c_black); draw_set_alpha(0.8); draw_rectangle(0, 215, 480, 270, false);
    draw_set_alpha(1); draw_set_halign(fa_left); draw_set_valign(fa_top);
    language_set_font(0);
    var _bf = bf_settings();
    var _sample = (_bf.metrics == "lgc")
        ? "Il1 0O / Hxg / The quick brown fox / 0123456789"
        : "零希沃特 水中日月田国 / Hxg / 0123456789";
    scr_draw_text_outlined(5, 225, _sample, c_white, c_black, 1, 1);
    draw_set_font(_font); global.language_font_offset = _offset;
    draw_set_color(_color); draw_set_alpha(_alpha); draw_set_halign(_ha); draw_set_valign(_va);
    display_set_gui_size(_gw, _gh);
}

function bf_language_probe_measure() {
    var _old = draw_get_font();
    var _bf = bf_settings();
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
        rule: _bf.language_id, metrics: _bf.metrics, csv: _entry.csv, rows: _rows});
    draw_set_font(_old);
}

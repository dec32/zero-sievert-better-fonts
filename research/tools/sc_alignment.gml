// Draw through the normal SC language handles on a native 1:1 UI surface.
// No rooms, saves or game progression are needed beyond the title screen.
function bf_acceptance_step() {}
function bf_acceptance_capture() {}

function bf_acceptance_frame() {
    if (string_pos("bf_font_accept_", global.database_savedata_root) != 1)
        throw "Expected an isolated profile";
    var _cases = ["old", "feature", "position", "proportion"];
    global.bf_acceptance_frames++;
    var _frame = global.bf_acceptance_frames;
    if (_frame < 10) return;
    var _idx = (_frame - 10) div 10;
    if (_idx >= array_length(_cases)) {
        var _report = {passed: true, probe_language: global.language_current,
            probe_cases: _cases, probe_cloud_disabled: !platform_cloud_available()};
        var _out = file_text_open_write(global.database_savedata_root + "font-acceptance.json");
        file_text_write_string(_out, json_stringify(_report));
        file_text_close(_out);
        game_end();
        return;
    }
    var _name = _cases[_idx];
    var _cfg = global.better_fonts_config.languages;
    var _profile = variable_struct_get(_cfg, "probe_" + _name);
    if (_frame mod 10 == 0) {
        language_set_new_language("english");
        _cfg.chinese_simplified = _profile;
        language_set_new_language("chinese_simplified");
    }
    if (_frame mod 10 != 8) return;
    bf_acceptance_check_fonts();
    if (global.language_current != "chinese_simplified" || !file_exists(_profile.font)
        || global.language_data.languages.chinese_simplified.font != _profile.font)
        throw "Incorrect SC test profile";
    var _old = draw_get_font();
    var _ha = draw_get_halign();
    var _va = draw_get_valign();
    var _color = draw_get_color();
    var _alpha = draw_get_alpha();
    var _sample = "仓库容量 120 kg  地图 PDA  版本 V1.5  中文 ABC  背包";
    var _widths = [];
    var _wrapped = [];
    draw_set_halign(fa_left);
    draw_set_valign(fa_top);
    draw_set_color(c_white);
    draw_set_alpha(1);
    for (var _k = 1; _k <= 2; _k++) {
        var _surface = surface_create(1920 * _k, 720 * _k);
        surface_set_target(_surface);
        draw_clear_alpha(c_black, 1);
        for (var _slot = 0; _slot < 6; _slot++) {
            draw_set_font(global.language_fonts[_slot]);
            if (bf_text_slot() != _slot) throw "Incorrect font slot";
            var _y = (6 + 120 * _slot) * _k;
            if (_k == 1) {
                bf_draw_text(12, _y, "中");
                bf_draw_text(112, _y, "H");
                bf_draw_text(212, _y, "0");
                bf_draw_text(312, _y, "x");
                bf_draw_text(412, _y, _sample);
                array_push(_widths, bf_string_width(_sample));
                array_push(_wrapped, bf_string_height_ext(_sample, -1, 340));
            } else {
                var _strings = ["中", "H", "0", "x", _sample];
                for (var _j = 0; _j < 5; _j++)
                    bf_draw_text_transformed((12 + 100 * _j) * _k, _y, _strings[_j], _k, _k, 0);
            }
        }
        surface_reset_target();
        surface_save(_surface, global.database_savedata_root + "font-layout-" + _name + "-" + string(_k) + ".png");
        surface_free(_surface);
    }
    var _stats = file_text_open_write(global.database_savedata_root + "font-layout-" + _name + ".json");
    file_text_write_string(_stats, json_stringify({widths: _widths, wrapped_heights: _wrapped}));
    file_text_close(_stats);
    draw_set_font(_old);
    draw_set_halign(_ha);
    draw_set_valign(_va);
    draw_set_color(_color);
    draw_set_alpha(_alpha);
}

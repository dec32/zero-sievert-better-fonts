// Test-only runtime driver. Resumes a save only with ZS_OUTLINE_PROBE_BUNKER=1.
function bf_outline_probe_write(_name, _data) {
    var _f = file_text_open_write(_name);
    file_text_write_string(_f, json_stringify(_data));
    file_text_close(_f);
}

function bf_outline_probe_tick() {
    if (!variable_global_exists("bf_outline_probe_frame")) {
        global.bf_outline_probe_frame = 0;
        var _rules = variable_struct_get_names(global.better_fonts_profiles);
        var _languages = variable_struct_get_names(global.language_data.languages);
        global.bf_outline_probe_language = "";
        for (var _i = 0; _i < array_length(_languages); _i++) {
            var _profile = bf_profile_for(_languages[_i]);
            if (!is_undefined(_profile) && _profile.language_id == _rules[0]) {
                global.bf_outline_probe_language = _languages[_i];
                break;
            }
        }
        if (global.bf_outline_probe_language == "")
            throw "No registered language matches the first font rule";
    }
    global.bf_outline_probe_frame++;
    var _frame = global.bf_outline_probe_frame;
    if (_frame == 10) window_set_size(1920, 1080);
    if (_frame == 30 || _frame == 310) {
        language_set_new_language(global.bf_outline_probe_language);
        reload_main_menu();
    }
    if (_frame > 60 && !is_undefined(bf_settings())) bf_outline_probe_panel();
    if (_frame == 100 || _frame == 350) bf_outline_probe_measure(_frame);
    if (_frame == 120) screen_save("bf-outline-1080.png");
    if (_frame == 130) window_set_size(1280, 720);
    if (_frame == 180) screen_save("bf-outline-720.png");
    if (_frame == 190) window_set_size(2560, 1440);
    if (_frame == 240) screen_save("bf-outline-1440.png");
    if (_frame == 250) {
        global.bf_outline_probe_old_fonts = array_copy_outline_probe();
        language_set_new_language("french");
        reload_main_menu();
    }
    if (_frame == 290) {
        var _oldfont = draw_get_font();
        draw_set_font(global.language_fonts[0]);
        var _released = true;
        for (var _i = 0; _i < 6; _i++)
            _released = _released && !font_exists(global.bf_outline_probe_old_fonts[_i])
                && global.better_fonts_outline_fonts[_i] == -1;
        var _fallback = !bf_try_draw_outline(0, 0, "H", c_white, c_black, 1, 1, 1, 1);
        bf_outline_probe_write("bf-outline-language.json", {
            language: global.language_current, released: _released, fallback: _fallback
        });
        draw_set_font(_oldfont);
    }
    if (_frame == 360) screen_save("bf-outline-roundtrip.png");
    if (_frame == 380) {
        if (global.bf_outline_probe_bunker) {
            bf_release_outline_fonts();
            window_set_size(1920, 1080);
            global.bf_outline_probe_bunker_frames = 0;
            saveslot_resume();
        } else game_end();
    }
}

function bf_outline_probe_bunker_tick() {
    if (!variable_global_exists("bf_outline_probe_bunker_frames")) return;
    global.bf_outline_probe_bunker_frames++;
    if (global.bf_outline_probe_bunker_frames == 180) {
        screen_save("bf-outline-bunker.png");
        var _created = [];
        for (var _i = 0; _i < 6; _i++)
            array_push(_created, global.better_fonts_outline_fonts[_i] != -1);
        bf_outline_probe_write("bf-outline-bunker.json", {
            room_name: room_get_name(room), language: global.language_current, sdf_slots_created: _created
        });
    }
    if (global.bf_outline_probe_bunker_frames == 210) game_end();
}

function array_copy_outline_probe() {
    var _out = [];
    for (var _i = 0; _i < 6; _i++) array_push(_out, global.better_fonts_outline_fonts[_i]);
    return _out;
}

function bf_outline_probe_old(_x, _y, _t, _s, _o, _core, _border, _a, _oa) {
    for (var _dx = -1; _dx <= 1; _dx++) for (var _dy = -1; _dy <= 1; _dy++) {
        if (_dx == 0 && _dy == 0) continue;
        bf_draw_text_transformed_color(_x + _dx * _o, _y + _dy * _o,
            _t, _s, _s, 0, _border, _border, _border, _border, _oa);
    }
    bf_draw_text_transformed_color(_x, _y, _t, _s, _s, 0, _core, _core, _core, _core, _a);
}

function bf_outline_probe_panel() {
    var _font = draw_get_font(), _color = draw_get_color(), _alpha = draw_get_alpha();
    var _ha = draw_get_halign(), _va = draw_get_valign();
    var _gw = display_get_gui_width(), _gh = display_get_gui_height();
    var _offset = global.language_font_offset;
    display_set_gui_size(480, 270);
    global.language_font_offset = {x: 0, y: 0, linebreak_height: 18};
    draw_set_color(make_color_rgb(90, 100, 110)); draw_set_alpha(1);
    draw_rectangle(0, 0, 480, 270, false);
    draw_set_halign(fa_left); draw_set_valign(fa_top);
    draw_set_font(global.language_fonts[0]);
    draw_set_color(c_white);
    bf_draw_text(10, 1, "Original"); bf_draw_text(250, 1, "SDF");
    var _scales = [0.5, 1, 2, 3, 1, 1], _offsets = [0.5, 1, 1, 3, 1, 1];
    var _ys = [23, 45, 80, 135, 193, 230];
    for (var _i = 0; _i < 6; _i++) {
        var _s = _scales[_i], _o = _offsets[_i], _y = _ys[_i];
        var _text = (_i == 3) ? "Hx水" : "Hxg 水田国";
        var _core = (_i == 4) ? c_red : c_white;
        var _border = (_i == 4) ? c_lime : c_black;
        var _a = (_i == 5) ? 0.5 : 1;
        var _oa = (_i == 5) ? 0.25 : 1;
        bf_outline_probe_old(10, _y, _text, _s, _o, _core, _border, _a, _oa);
        if (_i == 5) bf_try_draw_outline(250, _y, _text, _core, _border, _s, _o, _a, _oa);
        else if (_i == 0) scr_draw_text_outlined_ext(250, _y, _text, _core, _border, _s, _o, 1);
        else scr_draw_text_outlined(250, _y, _text, _core, _border, _s, _o);
    }
    global.language_font_offset = _offset;
    display_set_gui_size(_gw, _gh);
    draw_set_font(_font); draw_set_color(_color); draw_set_alpha(_alpha);
    draw_set_halign(_ha); draw_set_valign(_va);
}

function bf_outline_probe_measure(_frame) {
    var _font = draw_get_font(), _color = draw_get_color(), _alpha = draw_get_alpha();
    var _ha = draw_get_halign(), _va = draw_get_valign(), _filter = gpu_get_texfilter();
    var _out = [];
    for (var _i = 0; _i < 6; _i++) {
        draw_set_font(global.language_fonts[_i]);
        var _bitmap_h = string_height("Hxg水"), _bitmap_w = string_width("Hxg水");
        var _sdf = bf_outline_font(_i);
        draw_set_font(_sdf);
        var _sdf_h = string_height("Hxg水"), _sdf_w = string_width("Hxg水");
        draw_set_font(global.language_fonts[_i]);
        draw_set_color(c_yellow); draw_set_alpha(0.7);
        var _before_alpha = draw_get_alpha(); // Runner quantizes draw alpha to 8 bits.
        var _ok = bf_try_draw_outline(-10000, -10000, "Hxg水", c_red, c_lime, 1, 1, 0.5, 0.25);
        var _state = draw_get_font() == global.language_fonts[_i]
            && draw_get_color() == c_yellow && draw_get_alpha() == _before_alpha
            && draw_get_halign() == _ha && draw_get_valign() == _va
            && gpu_get_texfilter() == _filter && shader_current() == -1;
        var _after = {font: draw_get_font() == global.language_fonts[_i], color: draw_get_color(),
            alpha: draw_get_alpha(), halign: draw_get_halign(), valign: draw_get_valign(),
            expected_halign: _ha, expected_valign: _va, filter: gpu_get_texfilter(),
            expected_filter: _filter, shader: shader_current()};
        shader_set(shd_full_alpha);
        var _fallback = !bf_try_draw_outline(-10000, -10000, "H", c_white, c_black, 1, 1, 1, 1)
            && shader_current() == shd_full_alpha;
        shader_reset();
        array_push(_out, {slot: _i, bitmap_h: _bitmap_h, bitmap_w: _bitmap_w,
            sdf_h: _sdf_h, sdf_w: _sdf_w, rendered: _ok, state_restored: _state,
            state_after: _after, custom_shader_fallback: _fallback});
    }
    bf_outline_probe_write("bf-outline-metrics-" + string(_frame) + ".json", _out);
    draw_set_font(_font); draw_set_color(_color); draw_set_alpha(_alpha);
}

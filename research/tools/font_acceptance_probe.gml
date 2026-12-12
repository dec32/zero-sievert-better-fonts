// Research-only copied-save acceptance. Never package with Better Fonts.
global.bf_acceptance_stage = 0;
global.bf_acceptance_frames = 0;
global.bf_acceptance_room_entries = 0;
global.bf_acceptance_capture_label = undefined;
global.bf_acceptance_cache_results = [];
global.bf_acceptance_bridges = false;
global.bf_acceptance_exit_groups = [];

function bf_acceptance_disabled() { return false; }
function bf_acceptance_ignore1(_value) { return false; }
function bf_acceptance_ignore2(_value, _amount = 1) { return false; }
function bf_acceptance_block_cloud(_name, _value) { throw "Acceptance probe blocked a cloud write"; }

function bf_acceptance_start() {
    if (!instance_exists(obj_bf_font_acceptance)) {
        // Stay inside the game's +/-32000 Sharp projection depth range.
        instance_create_depth(0, 0, -10000, obj_bf_font_acceptance);
    }
}

function bf_acceptance_check_fonts() {
    if (array_length(global.language_fonts) != 6) throw "Acceptance probe: six font handles missing";
    for (var _i = 0; _i < 6; _i++) {
        if (!font_exists(global.language_fonts[_i])) throw "Acceptance probe: invalid language font";
    }
}

function bf_acceptance_function_equal(_actual, _expected) {
    return (is_method(_actual) ? method_get_index(_actual) : _actual)
        == (is_method(_expected) ? method_get_index(_expected) : _expected);
}

function bf_acceptance_bridge_checks() {
    bf_uiAddNativeFunction(draw_text, "BFTextProbe");
    var _ui = __uiGlobal().__catspeakEnv.interface;
    if (!bf_acceptance_function_equal(_ui.BFTextProbe, bf_draw_text)) throw "UI text registration bypassed";
    _ui.BFTextProbe(-10000, -10000, "UI bridge");
    var _cats = new CatspeakEnvironment();
    _cats.applyPreset(8);
    if (!bf_acceptance_function_equal(_cats.interface.draw_text, bf_draw_text)) throw "Catspeak draw preset bypassed";
    _cats.interface.draw_text(-10000, -10000, "Catspeak bridge");
    var _kats = new KatspeakEnvironment();
    _kats.applyPreset(7);
    if (!bf_acceptance_function_equal(_kats.getInterface().get("draw_text"), bf_draw_text)) throw "Katspeak draw preset bypassed";
    var _draw = _kats.getInterface().get("draw_text");
    _draw(-10000, -10000, "Katspeak bridge");
    global.bf_acceptance_bridges = true;
}

function bf_acceptance_density(_label) {
    var _target = surface_get_target();
    var _st = gui_sharp_state();
    var _row = {probe_case: _label, probe_gui: [display_get_gui_width(), display_get_gui_height()],
        probe_window: [window_get_width(), window_get_height()],
        probe_sharp: gui_sharp_enabled(), probe_capturing: _st.capturing,
        probe_density: bf_bitmap_density(), probe_target: _target, probe_fonts: [], probe_sdf_sizes: []};
    if (_target != -1) _row.probe_surface = [surface_get_width(_target), surface_get_height(_target)];
    var _old = draw_get_font();
    for (var _i = 0; _i < 6; _i++) {
        draw_set_font(global.language_fonts[_i]);
        var _font = bf_bitmap_font(_i, 1, 1);
        array_push(_row.probe_fonts, {probe_slot: _i, probe_layout: font_get_size(global.language_fonts[_i]),
            probe_raster: font_get_size(_font.font), probe_scale: _font.scale});
    }
    for (var _i = 0; _i < 6; _i++) {
        var _sdf = global.better_fonts_outline_fonts[_i];
        array_push(_row.probe_sdf_sizes, font_exists(_sdf) ? font_get_size(_sdf) : -1);
    }
    draw_set_font(_old);
    var _file = file_text_open_write(global.database_savedata_root + "font-density-" + _label + ".json");
    file_text_write_string(_file, json_stringify(_row));
    file_text_close(_file);
    screen_save(global.database_savedata_root + "font-density-" + _label + ".png");
    if (_st.capturing) global.bf_acceptance_capture_label = _label;
    if (_target != -1) surface_save(_target, global.database_savedata_root + "font-density-" + _label + "-source.png");
}

function bf_acceptance_capture() {
    if (is_undefined(global.bf_acceptance_capture_label)) return;
    // Draw after the game's GUI composition so later scene draws cannot cover
    // the real extraction/title helpers under test.
    if (global.bf_acceptance_capture_label == "cinema-prompt") bf_acceptance_exit_samples();
    screen_save(global.database_savedata_root + "font-density-" + global.bf_acceptance_capture_label + ".png");
    global.bf_acceptance_capture_label = undefined;
}

function bf_acceptance_cache_record(_label) {
    var _c = ux_hud_cache();
    var _row = {probe_case: _label, probe_generation: global.better_fonts_generation,
        probe_gui: [display_get_gui_width(), display_get_gui_height()], probe_targets_left: array_length(global.better_fonts_targets),
        probe_ammo: [], probe_quick: [], probe_needs: [], probe_quest: []};
    var _cache = _c.ammo;
    if (surface_exists(_cache.surf)) {
        _row.probe_ammo = [surface_get_width(_cache.surf), surface_get_height(_cache.surf), _cache.k];
        surface_save(_cache.surf, global.database_savedata_root + "font-cache-" + _label + "-ammo.png");
    }
    _cache = _c.quick;
    if (surface_exists(_cache.surf)) _row.probe_quick = [surface_get_width(_cache.surf), surface_get_height(_cache.surf), _cache.k];
    _cache = _c.needs;
    if (surface_exists(_cache.surf)) _row.probe_needs = [surface_get_width(_cache.surf), surface_get_height(_cache.surf), _cache.k];
    var _event = __quest_hud_ev();
    if (surface_exists(_event.surf)) _row.probe_quest = [surface_get_width(_event.surf), surface_get_height(_event.surf), bf_quest_surface_get_width(_event.surf)];
    array_push(global.bf_acceptance_cache_results, _row);
    global.bf_acceptance_capture_label = _label;
}

function bf_acceptance_exit_samples() {
    var _gw = display_get_gui_width();
    var _gh = display_get_gui_height();
    var _font = draw_get_font();
    var _ha = draw_get_halign();
    var _va = draw_get_valign();
    var _color = draw_get_color();
    var _alpha = draw_get_alpha();
    var _view = matrix_get(matrix_view);
    var _projection = matrix_get(matrix_projection);
    var _world = matrix_get(matrix_world);
    gui_set_size(1920, 1080);
    var _surface = surface_create(1920, 1080);
    if (!surface_exists(_surface)) throw "Outline sample surface allocation failed";
    surface_set_target(_surface);
    gpu_push_state();
    gpu_set_ztestenable(false); gpu_set_zwriteenable(false);
    gpu_set_cullmode(cull_noculling); gpu_set_colorwriteenable(true, true, true, true);
    matrix_set(matrix_world, matrix_build_identity());
    __gui_sharp_project(1920, 1080);
    draw_clear_alpha(c_black, 1);
    draw_set_alpha(1); draw_set_color(6316128);
    draw_rectangle(160, 240, 1720, 780, false);
    language_set_font(0); draw_set_halign(0); draw_set_valign(0);
    var _checks = [];
    var _before = global.better_fonts_outline_groups.sdf;
    exit_text_outlined(200, 300, "撤离成功 / SURVIVED", c_white, c_black, 4, 1);
    array_push(_checks, {probe_function: "exit_text_outlined", probe_sdf: global.better_fonts_outline_groups.sdf - _before});
    _before = global.better_fonts_outline_groups.sdf;
    end_big(200, 450, "SURVIVED", c_white, 1, 0);
    array_push(_checks, {probe_function: "end_big", probe_sdf: global.better_fonts_outline_groups.sdf - _before});
    _before = global.better_fonts_outline_groups.sdf;
    end_big_pop(200, 520, "SURVIVED", c_white, 1, 0, 16);
    array_push(_checks, {probe_function: "end_big_pop", probe_sdf: global.better_fonts_outline_groups.sdf - _before});
    _before = global.better_fonts_outline_groups.sdf;
    ux_wheel_num(1000, 500, "24/90", c_white, 0, 4, 0);
    array_push(_checks, {probe_function: "ux_wheel_num", probe_sdf: global.better_fonts_outline_groups.sdf - _before});
    _before = global.better_fonts_outline_groups.sdf;
    death_card_title("撤离标题", c_yellow, 680, 1);
    array_push(_checks, {probe_function: "death_card_title", probe_sdf: global.better_fonts_outline_groups.sdf - _before});
    _before = global.better_fonts_outline_groups.sdf;
    __down_t(-10000, -10000, "测试", c_white, 4);
    array_push(_checks, {probe_function: "__down_t", probe_sdf: global.better_fonts_outline_groups.sdf - _before});
    _before = global.better_fonts_outline_groups.sdf;
    coop_ui_text_ol(-10000, -10000, "测试", c_white);
    array_push(_checks, {probe_function: "coop_ui_text_ol", probe_sdf: global.better_fonts_outline_groups.sdf - _before});
    for (var _i = 0; _i < array_length(_checks); _i++) {
        if (_checks[_i].probe_sdf != 1) throw "Outline group was not migrated: " + _checks[_i].probe_function;
    }
    if (array_length(global.better_fonts_outline_passes) != 0) throw "Outline group queue leaked";
    global.bf_acceptance_exit_groups = _checks;
    surface_reset_target();
    surface_save(_surface, global.database_savedata_root + "font-outline-groups.png");
    surface_free(_surface);
    gpu_pop_state();
    matrix_set(matrix_view, _view); matrix_set(matrix_projection, _projection); matrix_set(matrix_world, _world);
    draw_set_font(_font); draw_set_halign(_ha); draw_set_valign(_va);
    draw_set_color(_color); draw_set_alpha(_alpha); gui_set_size(_gw, _gh);
}

function bf_acceptance_samples() {
    var _font = draw_get_font();
    var _color = draw_get_color();
    var _alpha = draw_get_alpha();
    var _ha = draw_get_halign();
    var _va = draw_get_valign();
    draw_set_color(c_black);
    draw_set_alpha(1);
    draw_rectangle(10, 200, 1180, 700, false);
    draw_set_halign(fa_left);
    draw_set_valign(fa_top);
    draw_set_color(c_white);
    for (var _i = 0; _i < 6; _i++) {
        draw_set_font(global.language_fonts[_i]);
        bf_draw_text(30, 220 + 65 * _i, "高清文字测试：库存、任务、地图 ABC 0123456789");
    }
    draw_set_font(global.language_fonts[2]);
    bf_try_draw_ui_outline(500, 650, "描边测试 ABC 012345 中文", -1, 1000, c_white, 1, 2);
    draw_set_font(_font);
    draw_set_color(_color);
    draw_set_alpha(_alpha);
    draw_set_halign(_ha);
    draw_set_valign(_va);
}

function bf_acceptance_frame() {
    if (global.bf_acceptance_stage == -1) return;
    if (global.bf_acceptance_stage == 0) {
        global.bf_acceptance_frames++;
        if (global.bf_acceptance_frames < 3) return;
        if (global.bf_acceptance_frames == 3) {
            window_set_fullscreen(false);
            window_set_size(2560, 1440);
            gui_sharp_state().dev = false;
        }
        bf_acceptance_samples();
        if (global.bf_acceptance_frames == 35) bf_acceptance_bridge_checks();
        if (global.bf_acceptance_frames == 45) {
            bf_acceptance_density("sharp-off");
            gui_sharp_state().dev = true;
        }
        if (global.bf_acceptance_frames < 90) return;
        bf_acceptance_density("sharp-on");
        gui_sharp_state().dev = false;
        if (string_pos("bf_font_accept_", global.database_savedata_root) != 1) {
            throw "Acceptance probe refused to load a non-isolated save";
        }
        var _before = room;
        var _cache = ux_hud_cache();
        ux_hud_dirty();
        if (variable_struct_get(_cache, "room") != -1 || room != _before) {
            throw "Acceptance probe: HUD constructor changed the engine room";
        }
        // The second call exercises the previously missing quest-cache field.
        __quest_hud_moved("bf_acceptance", []);
        __quest_hud_moved("bf_acceptance", []);
        if (global.ux_quest_hud_seen.room != room) throw "Acceptance probe: quest room cache mismatch";
        global.bf_acceptance_language = global.language_current;
        bf_acceptance_check_fonts();
        global.bf_acceptance_stage = -1;
        global.bf_acceptance_frames = 0;
        return;
    }
    if (room != r_hub || !instance_exists(obj_player)) return;
    if (global.bf_acceptance_stage == 2
        && global.bf_acceptance_room_entries <= global.bf_acceptance_first_entries) return;
    global.bf_acceptance_frames++;
    if (global.bf_acceptance_frames == 1) __quest_hud_ev().dirty = true;
    if (global.bf_acceptance_frames == 30) {
        // Run the actual refresh path as well as normal obj_controller GUI drawing.
        var _old_font = draw_get_font();
        draw_set_font_language(language_resolve_font("font_munro_24"));
        __quest_hud_refresh();
        draw_set_font(_old_font);
        bf_acceptance_check_fonts();
    }
    if (global.bf_acceptance_stage == 1) {
        if (global.bf_acceptance_frames == 40) {
            language_set_new_language("english");
            bf_acceptance_check_fonts();
        }
        if (global.bf_acceptance_frames == 80) {
            language_set_new_language(global.bf_acceptance_language);
            bf_acceptance_check_fonts();
        }
        if (global.bf_acceptance_frames >= 120) {
            global.bf_acceptance_first_entries = global.bf_acceptance_room_entries;
            global.bf_acceptance_stage = 2;
            global.bf_acceptance_frames = 0;
            if (!saveslot_load(global.slot_selected)) throw "Acceptance probe: copied save reload failed";
        }
        return;
    }
    // Stable vs uncached uses the same copied save and language. The native HUD
    // switch is a research control only; production keeps its caches enabled.
    if (global.bf_acceptance_frames == 20) {
        gui_sharp_state().dev = false;
        window_set_size(1280, 720);
        __quest_hud_ev().motion = false;
    }
    if (global.bf_acceptance_frames == 50) {
        bf_acceptance_cache_record("cache-stable");
        global.ux_hud_cache_off = true;
    }
    if (global.bf_acceptance_frames == 80) {
        bf_acceptance_cache_record("cache-disabled-control");
        global.ux_hud_cache_off = false;
        gui_sharp_state().dev = true;
    }
    if (global.bf_acceptance_frames == 110) {
        bf_acceptance_cache_record("cache-sharp");
        gui_sharp_state().dev = false;
    }
    if (global.bf_acceptance_frames == 112) {
        global.debug_hide_hud = true;
        cinema_bars_in(0, 40);
        cinema_bars_prompt(ui_key_fixed("Space", -1), "按空格键继续 · 高清提示 ABC 0123");
    }
    if (global.bf_acceptance_frames == 132) global.bf_acceptance_capture_label = "cinema-prompt";
    if (global.bf_acceptance_frames < 140) return;
    cinema_bars_out(0);
    global.debug_hide_hud = false;
    bf_acceptance_check_fonts();
    var _result = {passed: true, probe_room_name: string(room),
        probe_player_count: instance_number(obj_player),
        probe_room_entries: global.bf_acceptance_room_entries,
        probe_language: global.language_current,
        probe_save_isolated: string_pos("bf_font_accept_", global.database_savedata_root) == 1,
        probe_cloud_disabled: !platform_cloud_available(), probe_caches: global.bf_acceptance_cache_results,
        probe_callable_redirected: bf_callable(draw_text) == bf_draw_text,
        probe_targets_left: array_length(global.better_fonts_targets), probe_bridges: global.bf_acceptance_bridges,
        probe_exit_groups: global.bf_acceptance_exit_groups};
    screen_save(global.database_savedata_root + "font-acceptance.png");
    var _file = file_text_open_write(global.database_savedata_root + "font-acceptance.json");
    file_text_write_string(_file, json_stringify(_result));
    file_text_close(_file);
    game_end();
}

function bf_acceptance_step() {
    if (global.bf_acceptance_stage == -1) {
        global.bf_acceptance_stage = 1;
        if (!saveslot_resume()) throw "Acceptance probe: no readable copied save";
    }
}

// Called from the actual menu and controller Draw GUI, never a synthetic UiText.
function bf_inventory_write() {
    var _file = file_text_open_write("bf-bitmap-result.json");
    file_text_write_string(_file, json_stringify(global.bf_inventory_report));
    file_text_close(_file);
}

function bf_inventory_fail(_error) {
    global.bf_inventory_report.error = _error;
    bf_inventory_write();
    game_end();
}

function bf_inventory_menu_tick() {
    try {
        global.bf_inventory_menu_frame++;
        if (global.bf_inventory_menu_frame == 1) window_set_size(1280, 720);
        if (global.bf_inventory_menu_frame == 40) {
            language_set_new_language(global.bf_bitmap_probe_language);
            global.bf_inventory_report.saved_slot = 1;
            if (!saveslot_load(1)) throw "Could not load actual saved slot 1";
        }
    } catch (_error) { bf_inventory_fail(_error); }
}

function bf_inventory_before_draw() {
    try {
        global.bf_inventory_room_frame++;
        if (global.bf_inventory_room_frame == 45) {
            global.bf_inventory_report.room = room_get_name(room);
            global.bf_inventory_report.inventory_open_return = player_action_open_inventory();
        }
    } catch (_error) { bf_inventory_fail(_error); }
}

function bf_inventory_control(_control, _label) {
    var _cy = (_control.__drawTop + _control.__drawBottom) * 0.5;
    global.bf_inventory_money_active = _control.hAlign == "right" && abs(_cy - 992) < 8;
    if (!variable_global_exists("bf_inventory_money_active")
            || !global.bf_inventory_money_active || global.bf_inventory_room_frame < 55) return;
    var _font = draw_get_font();
    global.bf_inventory_control = {
        label: _label, label_is_string: is_string(_label),
        identifier: _control.identifier, role: _control.__font,
        bounds: [_control.__drawLeft, _control.__drawTop, _control.__drawRight, _control.__drawBottom],
        hAlign: _control.hAlign, vAlign: _control.vAlign,
        scale: _control.scale, animScale: _control.animScale,
        font: font_get_fontname(_font), font_size: font_get_size(_font),
        slot: bf_text_slot(), offset: global.language_font_offset,
        target_scale: bf_target_scale(), target: surface_get_target(),
        gui: [display_get_gui_width(), display_get_gui_height()],
        application_area: application_get_position(),
        world_matrix: matrix_get(matrix_world),
        view_matrix: matrix_get(matrix_view), projection_matrix: matrix_get(matrix_projection)
    };
}

// The isolated runtime's native call is replaced with this transparent tap.
function bf_inventory_native_draw(_x, _y, _text, _sep, _width, _xs, _ys, _angle,
        _c1, _c2, _c3, _c4, _alpha) {
    draw_text_ext_transformed_color(_x, _y, _text, _sep, _width, _xs, _ys, _angle,
        _c1, _c2, _c3, _c4, _alpha);
    if (!global.bf_inventory_money_active || global.bf_inventory_room_frame < 55) return;
    var _font = draw_get_font(), _glyphs = {}, _info = font_get_info(_font);
    global.bf_inventory_native_font = _font;
    var _characters = string(_text);
    for (var _i = 1; _i <= string_length(_characters); _i++) {
        var _char = string_char_at(_characters, _i);
        variable_struct_set(_glyphs, _char, variable_struct_get(_info.glyphs, _char));
    }
    if (array_length(global.bf_inventory_report.samples) < 8)
        array_push(global.bf_inventory_report.samples, {
            frame: global.bf_inventory_room_frame, control: global.bf_inventory_control,
            native: {x: _x, y: _y, text: _text, sep: _sep, width: _width,
                xscale: _xs, yscale: _ys, angle: _angle, valign: draw_get_valign(),
                font: font_get_fontname(_font), size: font_get_size(_font),
                filter: gpu_get_texfilter(), shader: shader_current(), glyphs: _glyphs}
        });
}

function bf_inventory_after_draw() {
    try {
        if (global.bf_inventory_room_frame == 60) {
            global.bf_inventory_report.bottom_controls = [];
            bf_inventory_tree(uiLayerGetRoot("inventory layer"), global.bf_inventory_report.bottom_controls);
            screen_save("bf-bitmap-inventory-720.png");
            // Reuse the inventory's already populated font handle and atlas.
            // Only the shared draw origin changes; no font is rebuilt here.
            var _old_font = draw_get_font(), _old_filter = gpu_get_texfilter();
            var _test = surface_create(128, 96);
            surface_set_target(_test);
            draw_clear_alpha(c_black, 1);
            draw_set_font(global.bf_inventory_native_font);
            draw_set_color(c_white); draw_set_alpha(1);
            draw_set_halign(fa_left); draw_set_valign(fa_top); gpu_set_texfilter(false);
            for (var _phase = 0; _phase < 4; _phase++)
                draw_text(4, 4 + _phase * 24 + _phase * 0.25, "581167");
            surface_reset_target();
            surface_save(_test, "bf-bitmap-inventory-same-font.png");
            surface_free(_test);
            var _seps = [27, 27 + 1 / 3, 27 + 2 / 3, 28];
            global.bf_inventory_report.native_sep_cases = _seps;
            _test = surface_create(128, 96);
            surface_set_target(_test);
            draw_clear_alpha(c_black, 1);
            draw_set_valign(fa_middle);
            for (var _case = 0; _case < array_length(_seps); _case++)
                draw_text_ext_transformed_color(4, 18 + _case * 24, "581167",
                    _seps[_case], -1, 1, 1, 0, c_white, c_white, c_white, c_white, 1);
            surface_reset_target();
            surface_save(_test, "bf-bitmap-inventory-native-sep.png");
            surface_free(_test);
            draw_set_valign(fa_top);
            draw_set_font(_old_font); gpu_set_texfilter(_old_filter);
            global.bf_inventory_report.completed = array_length(global.bf_inventory_report.samples) > 0;
            if (!global.bf_inventory_report.completed) throw "Actual inventory currency callback was not captured";
            bf_inventory_write();
            game_end();
        }
    } catch (_error) { bf_inventory_fail(_error); }
}

function bf_inventory_tree(_node, _rows) {
    var _cy = (_node.__drawTop + _node.__drawBottom) * 0.5;
    if (abs(_cy - 992) < 8) {
        var _row = {identifier: _node.identifier, type: string(_node.GetType()),
            bounds: [_node.__drawLeft, _node.__drawTop, _node.__drawRight, _node.__drawBottom],
            size: _node.Get("size")};
        if (variable_struct_exists(_node, "__sprite")) _row.sprite = _node.__sprite;
        array_push(_rows, _row);
    }
    for (var _i = 0; _i < array_length(_node.__children); _i++)
        bf_inventory_tree(_node.__children[_i], _rows);
}

global.bf_inventory_menu_frame = 0;
global.bf_inventory_room_frame = 0;
global.bf_inventory_money_active = false;
global.bf_inventory_report = {samples: [], completed: false, source: "actual inventory_player.ui"};

// Appended only when run_text_sampling_probe.py receives --font.
function bf_conversion_measure(_path, _size) {
    var _old = draw_get_font();
    var _font = font_add(_path, _size, false, false, 32, 9467);
    if (_font < 0) throw "Candidate/control font_add failed: " + _path;
    draw_set_font(_font);
    draw_text(-10000, -10000, "Hxg02水Á");
    var _info = font_get_info(_font);
    var _result = {path: _path, requested: _size, actual: font_get_size(_font),
        height: string_height("H"), height2: string_height("H\nH"),
        width: string_width("Hello Hunters! 0123456789"),
        H: _info.glyphs.H, flat_digit_2: variable_struct_get(_info.glyphs, "2"),
        x: _info.glyphs.x, g: _info.glyphs.g,
        water: variable_struct_get(_info.glyphs, "水"),
        accented_A: variable_struct_get(_info.glyphs, "Á")};
    draw_set_font(_old);
    font_delete(_font);
    return _result;
}

function bf_font_conversion_probe() {
    var _old = draw_get_font(), _aa = font_add_get_enable_aa();
    font_add_enable_aa(true);
    var _bf = bf_settings(), _rows = [];
    bf_bitmap_font_parameters();
    for (var _slot = 0; _slot < 6; _slot++) {
        var _logical = _bf.font_sizes[_slot];
        var _reference = bf_conversion_measure(global.bf_conversion_reference,
            global.bf_conversion_reference_sizes[_slot]);
        for (var _multiple = 1; _multiple <= 4; _multiple *= 2) {
            var _row = bf_conversion_measure(_bf.font, _logical * _multiple);
            _row.slot = _slot; _row.multiple = _multiple;
            _row.reference = _reference;
            array_push(_rows, _row);
        }
        draw_set_font(global.language_fonts[_slot]);
        var _layout = _bf.font_vertical[_slot];
        var _sep = _bf.font_offset[_slot].linebreak_height;
        var _text = bf_bitmap_text();
        global.bf_bitmap_report.layout_checks[_slot].wrapper_height = bf_string_height("H");
        global.bf_bitmap_report.layout_checks[_slot].wrapper_height2 = bf_string_height("H\nH");
        global.bf_bitmap_report.layout_checks[_slot].wrapper_explicit_height2 = bf_string_height_ext("H\nH", _sep, -1);
        global.bf_bitmap_report.layout_checks[_slot].expected_wrapper_height = _layout.line_height;
        global.bf_bitmap_report.layout_checks[_slot].linebreak_height = _sep;
        global.bf_bitmap_report.layout_checks[_slot].wrapped_default = bf_string_height_ext(_text, -1, 120);
        global.bf_bitmap_report.layout_checks[_slot].wrapped_explicit = bf_string_height_ext(_text, _sep, 120);
    }
    var _controls = [];
    for (var _i = 0; _i < array_length(global.bf_conversion_controls); _i++) {
        var _entry = global.bf_conversion_controls[_i];
        var _row = bf_conversion_measure(_entry.path, 33);
        _row.kind = _entry.kind;
        array_push(_controls, _row);
    }
    global.bf_bitmap_report.conversion = {rows: _rows, controls: _controls};
    draw_set_font(_old); font_add_enable_aa(_aa);
}

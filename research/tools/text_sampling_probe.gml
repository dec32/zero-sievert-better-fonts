// Appended by the existing outline probe hook; does not load a player save.
function bf_bitmap_write(_data) {
    var _f = file_text_open_write("bf-bitmap-result.json");
    file_text_write_string(_f, json_stringify(_data));
    file_text_close(_f);
}

function bf_bitmap_pixel(_surface, _x, _y) {
    var _p = surface_getpixel_ext(_surface, _x, _y);
    return [color_get_red(_p), color_get_green(_p), color_get_blue(_p), (_p >> 24) & 255];
}

function bf_bitmap_native(_x, _y, _text, _linear) {
    var _old = gpu_get_texfilter();
    var _oldfont = draw_get_font();
    gpu_set_texfilter(_linear);
    var _slot = bf_text_slot(), _bf = bf_settings();
    var _font = bf_bitmap_probe_large_font(_slot);
    var _scale = 0.25;
    var _baseline = _bf.font_vertical[_slot].baseline_shift
        + ceil(_bf.font_ascent * _bf.font_sizes[_slot]);
    var _shift = _baseline - ceil(_bf.font_ascent * _bf.font_sizes[_slot] * 4) * _scale;
    draw_set_font(_font);
    draw_text_ext_transformed_color(_x, _y + _shift,
        _text, bf_text_sep(-1, _slot) * 4, -1, _scale, _scale, 0,
        c_white, c_white, c_white, c_white, 1);
    draw_set_font(_oldfont);
    gpu_set_texfilter(_old);
}

function bf_bitmap_probe_large_font(_slot) {
    if (!variable_global_exists("bf_probe_large_fonts")) global.bf_probe_large_fonts = array_create(6, -1);
    var _font = global.bf_probe_large_fonts[_slot];
    if (_font != -1 && font_exists(_font)) return _font;
    var _bf = bf_settings();
    font_add_enable_aa(true);
    _font = bf_font_add(_bf.font, _bf.font_sizes[_slot] * 4, false, false, 32, 9467);
    global.bf_probe_large_fonts[_slot] = _font;
    return _font;
}

function bf_bitmap_text() {
    if (global.bf_bitmap_probe_language == "english")
        return "Mission details: smooth small text\nHello Hunters! 0123456789\nCollect supplies and return to the bunker.";
    return "任务详情 阅读体验 斜线曲线\nHello Hunters! 0123456789\n收集物资，返回地堡，与博士交谈。";
}

function bf_bitmap_reference() {
    var _s = surface_create(2400, 720);
    surface_set_target(_s);
    draw_clear_alpha(c_black, 1);
    draw_set_font(bf_bitmap_probe_large_font(4));
    draw_set_halign(fa_left); draw_set_valign(fa_top);
    gpu_set_texfilter(false);
    var _bf = bf_settings();
    var _baseline = _bf.font_vertical[4].baseline_shift + ceil(_bf.font_ascent * _bf.font_sizes[4]);
    draw_text_ext_transformed_color(0, (_baseline - ceil(_bf.font_ascent * _bf.font_sizes[4] * 4) / 4) * 4,
        bf_bitmap_text(),
        bf_text_sep(-1, 4) * 4, -1, 1, 1, 0, c_white, c_white, c_white, c_white, 1);
    surface_reset_target();
    surface_save(_s, "bf-bitmap-reference.png");
    bf_bitmap_native_cascade(_s);
    surface_free(_s);
}

function bf_bitmap_font_parameters() {
    var _oldfont = draw_get_font(), _aa = font_add_get_enable_aa();
    font_add_enable_aa(true);
    var _bf = bf_settings(), _rows = [];
    for (var _slot = 0; _slot < 6; _slot++) {
        var _logical = _bf.font_sizes[_slot];
        draw_set_font(global.language_fonts[_slot]);
        var _reference_width = string_width("Hello Hunters! 0123456789");
        var _sizes = [_logical, floor(_logical), ceil(_logical), _logical * 2 / 3];
        for (var _i = 0; _i < 4; _i++) {
            var _f = font_add(_bf.font, _sizes[_i], false, false, 32, 9467);
            draw_set_font(_f);
            var _info = font_get_info(_f);
            array_push(_rows, {slot: _slot, requested: _sizes[_i], actual: font_get_size(_f),
                reference_width: _reference_width,
                width: string_width("Hello Hunters! 0123456789"), height: string_height("H"),
                info: {ascender: _info.ascender, ascenderOffset: _info.ascenderOffset, size: _info.size}});
            font_delete(_f);
        }
    }
    global.bf_bitmap_report.native_font_parameters = _rows;
    draw_set_font(_oldfont); font_add_enable_aa(_aa);
}

// Outside timed windows: check the native layout surface and preserved SDF sizes.
function bf_bitmap_layout_checks() {
    var _oldfont = draw_get_font(), _filter = gpu_get_texfilter();
    var _bf = bf_settings(), _rows = [];
    var _surface = surface_create(600, 180);
    var _text = bf_bitmap_text();
    for (var _slot = 0; _slot < 6; _slot++) {
        var _font = global.language_fonts[_slot];
        draw_set_font(_font);
        var _width = bf_string_width("Hello Hunters! 0123456789");
        var _height = bf_string_height_ext(_text, -1, 350);
        var _output = bf_bitmap_font(_slot, 1, 1);
        draw_set_font(_output.font);
        var _output_width = string_width("Hello Hunters! 0123456789") * _output.scale;
        draw_set_font(_font);
        surface_set_target(_surface);
        var _local = bf_bitmap_font(_slot, 1, 1);
        bf_draw_text_ext(0, 0, _text, -1, 350);
        var _surface_ok = _local.font == _font && draw_get_font() == _font
            && bf_string_height_ext(_text, -1, 350) == _height;
        surface_reset_target();
        var _sdf = bf_outline_font(_slot);
        var _ok = bf_try_draw_outline(-10000, -10000, "Hxg", c_white, c_black, 1, 1, 1, 1);
        array_push(_rows, {slot: _slot, font_path: font_get_fontname(_font),
            requested_layout_size: _bf.font_sizes[_slot], layout_size: font_get_size(_font),
            layout_width: _width, output_size: font_get_size(_output.font),
            output_width: _output_width, wrapped_height: _height,
            local_surface_layout_consistent: _surface_ok,
            sdf_size: font_get_size(_sdf), expected_sdf_size: _bf.font_sizes[_slot] * 4,
            sdf_rendered: _ok, state_restored: draw_get_font() == _font
                && gpu_get_texfilter() == _filter && shader_current() == -1});
    }
    global.bf_bitmap_report.layout_checks = _rows;
    global.bf_bitmap_report.output = {window_height: window_get_height(),
        gui_height: display_get_gui_height(), density: bf_bitmap_density()};
    surface_free(_surface);
    draw_set_font(_oldfont);
}

// Research only: two aligned half-size bilinear passes, no custom shader.
function bf_bitmap_native_cascade(_source) {
    var _filter = gpu_get_texfilter(), _blend = gpu_get_blendenable();
    var _half = surface_create(1200, 360), _quarter = surface_create(600, 180);
    gpu_set_texfilter(true);
    gpu_set_blendenable(false);
    surface_set_target(_half);
    draw_surface_ext(_source, 0, 0, 0.5, 0.5, 0, c_white, 1);
    surface_reset_target();
    surface_set_target(_quarter);
    draw_surface_ext(_half, 0, 0, 0.5, 0.5, 0, c_white, 1);
    surface_reset_target();
    surface_save(_quarter, "bf-bitmap-native-cascade.png");
    surface_set_target(_quarter);
    draw_surface_ext(_source, 0, 0, 0.25, 0.25, 0, c_white, 1);
    surface_reset_target();
    surface_save(_quarter, "bf-bitmap-native-direct.png");
    // Independent alpha pattern: copying must average RGBA, not blend it again.
    var _alpha_source = surface_create(4, 4), _alpha_half = surface_create(2, 2);
    var _alpha_out = surface_create(1, 1);
    surface_set_target(_alpha_source);
    draw_clear_alpha(c_white, 0.5);
    surface_reset_target();
    surface_set_target(_alpha_half);
    draw_surface_ext(_alpha_source, 0, 0, 0.5, 0.5, 0, c_white, 1);
    surface_reset_target();
    surface_set_target(_alpha_out);
    draw_surface_ext(_alpha_half, 0, 0, 0.5, 0.5, 0, c_white, 1);
    surface_reset_target();
    global.bf_bitmap_report.native_cascade_alpha = bf_bitmap_pixel(_alpha_out, 0, 0);
    global.bf_bitmap_report.native_cascade_shader = shader_current();
    surface_free(_alpha_source); surface_free(_alpha_half); surface_free(_alpha_out);
    surface_free(_half); surface_free(_quarter);
    gpu_set_blendenable(_blend); gpu_set_texfilter(_filter);
}

function bf_bitmap_surface_checks() {
    var _old = gpu_get_blendmode_ext_sepalpha();
    var _color = draw_get_color(), _alpha = draw_get_alpha();
    var _src = surface_create(16, 16), _dest = surface_create(64, 16);
    surface_set_target(_src);
    draw_clear_alpha(c_white, 1);
    surface_reset_target();
    surface_set_target(_dest);
    draw_clear_alpha(c_black, 0);
    gpu_set_blendmode(bm_normal);
    draw_set_color(c_red); draw_set_alpha(0.5);
    draw_surface(_src, 0, 0);
    draw_surface_ext(_src, 16, 0, 1, 1, 0, c_red, 0.5);
    draw_surface_ext(_src, 32, 0, 1, 1, 0, c_white, 1);
    surface_reset_target();
    var _out = {native_surface: bf_bitmap_pixel(_dest, 8, 8),
        explicit_tint: bf_bitmap_pixel(_dest, 24, 8),
        explicit_white: bf_bitmap_pixel(_dest, 40, 8)};
    draw_set_alpha(1);
    var _saved = bf_ui_surface_begin();
    surface_set_target(_src);
    draw_clear_alpha(c_black, 0);
    draw_set_color(c_white); draw_set_alpha(0.5);
    draw_rectangle(0, 0, 16, 16, false);
    surface_reset_target();
    _out.premultiplied_edge = bf_bitmap_pixel(_src, 8, 8);
    surface_set_target(_dest);
    draw_clear_alpha(c_black, 1);
    draw_set_alpha(1);
    bf_ui_surface_draw(_src, 0, 0, _saved);
    // A second source writes the same PMA edge, then group opacity is 0.5.
    _saved = bf_ui_surface_begin();
    draw_set_alpha(0.5);
    bf_ui_surface_draw(_src, 16, 0, _saved);
    surface_reset_target();
    _out.composited_edge = bf_bitmap_pixel(_dest, 8, 8);
    _out.faded_edge = bf_bitmap_pixel(_dest, 24, 8);
    _out.restored_blend = gpu_get_blendmode_ext_sepalpha();
    var _nested = surface_create(16, 16);
    draw_set_alpha(1);
    var _outer = bf_ui_surface_begin();
    surface_set_target(_nested);
    draw_clear_alpha(c_black, 0);
    var _inner = bf_ui_surface_begin();
    bf_ui_surface_draw(_src, 0, 0, _inner);
    surface_reset_target();
    surface_set_target(_dest);
    bf_ui_surface_draw(_nested, 32, 0, _outer);
    surface_reset_target();
    _out.nested_edge = bf_bitmap_pixel(_dest, 40, 8);
    surface_free(_nested);
    gpu_set_blendmode(bm_add);
    _out.custom_blend_fallback = is_undefined(bf_ui_surface_begin());
    gpu_set_blendmode(bm_normal);
    shader_set(shd_better_fonts_outline);
    _out.custom_shader_fallback = is_undefined(bf_ui_surface_begin());
    shader_reset();
    surface_free(_src); surface_free(_dest);
    gpu_set_blendmode_ext_sepalpha(_old);
    draw_set_color(_color); draw_set_alpha(_alpha);
    return _out;
}

function bf_bitmap_panel() {
    display_set_gui_size(1920, 1080);
    draw_clear(c_black);
    draw_set_color(c_white); draw_set_alpha(1);
    draw_set_halign(fa_left); draw_set_valign(fa_top);
    draw_set_font(global.language_fonts[4]);
    var _text = bf_bitmap_text();
    bf_bitmap_native(30, 50, "Nearest", true);
    bf_bitmap_native(660, 50, "Linear", true);
    bf_bitmap_native(1290, 50, "Native bitmap + premultiplied", true);
    // Same text, same baseline, only sampling changes.
    bf_bitmap_native(30, 120, _text, false);
    bf_bitmap_native(660, 120, _text, true);
    bf_draw_text(1290, 120, _text);
    // Reproduce the scrollbox's transparent local surface and its later resize.
    for (var _mode = 0; _mode < 3; _mode++) {
        var _s = surface_create(600, 180);
        surface_set_target(_s);
        draw_clear_alpha(c_black, 0);
        var _saved = undefined;
        if (_mode == 2)
            _saved = bf_ui_surface_begin();
        else gpu_set_blendmode(bm_normal);
        if (_mode == 2) bf_draw_text(0, 0, _text);
        else bf_bitmap_native(0, 0, _text, _mode != 0);
        surface_reset_target();
        var _filter = gpu_get_texfilter();
        gpu_set_texfilter(_mode != 0);
        if (_mode == 2) bf_ui_surface_draw(_s, 30 + _mode * 630, 380, _saved);
        else draw_surface(_s, 30 + _mode * 630, 380);
        gpu_set_blendmode(bm_normal);
        gpu_set_texfilter(_filter);
        surface_free(_s);
    }
}

// Native AA already stores gray edge coverage. Compare whether a second
// bilinear interpolation at fractional local coordinates softens that edge.
function bf_bitmap_sharpness_checks() {
    var _oldfont = draw_get_font(), _filter = gpu_get_texfilter();
    var _blend = gpu_get_blendmode_ext_sepalpha();
    var _font = global.language_fonts[4], _bf = bf_settings();
    var _text = "任务列表 返回地堡 与博士交谈 Hello Hunters!";
    if (global.bf_bitmap_probe_language == "english")
        _text = "Mission list: return to the bunker. Hello Hunters!";
    var _board = surface_create(1800, 900);
    surface_set_target(_board);
    draw_clear_alpha(c_black, 1);
    draw_set_font(_font); draw_set_color(c_white); draw_set_alpha(1);
    draw_set_halign(fa_left); draw_set_valign(fa_top);
    gpu_set_texfilter(false);
    draw_text(20, 5, "Native AA + bilinear");
    draw_text(920, 5, "Native AA + point sampling");
    surface_reset_target();
    for (var _row = 0; _row < 8; _row++) {
        var _phase = (_row mod 4) * 0.25;
        var _composite_phase = (_row >= 4) ? 0.5 : 0;
        for (var _column = 0; _column < 2; _column++) {
            var _s = surface_create(860, 65);
            surface_set_target(_s);
            draw_clear_alpha(c_black, 0);
            gpu_set_blendmode_ext_sepalpha(bm_src_alpha, bm_inv_src_alpha, bm_one, bm_inv_src_alpha);
            gpu_set_texfilter(_column == 0);
            var _raster_y = 2 + _phase + _bf.font_vertical[4].baseline_shift;
            if (_column == 1) _raster_y = round(_raster_y);
            draw_text_ext_transformed_color(2 + _phase, _raster_y,
                _text, _bf.font_vertical[4].line_height, -1, 1, 1, 0,
                c_white, c_white, c_white, c_white, 1);
            surface_reset_target();
            if (_row < 4) {
                surface_save(_s, "bf-bitmap-phase-" + string(_row)
                    + ((_column == 0) ? "-linear.png" : "-point.png"));
                if (_column == 1) {
                    var _production = surface_create(860, 65);
                    surface_set_target(_production);
                    draw_clear_alpha(c_black, 0);
                    bf_draw_text(2 + _phase, 2 + _phase, _text);
                    surface_reset_target();
                    surface_save(_production, "bf-bitmap-phase-" + string(_row) + "-production.png");
                    surface_free(_production);
                }
            }
            surface_set_target(_board);
            gpu_set_blendmode_ext_sepalpha(bm_one, bm_inv_src_alpha, bm_one, bm_inv_src_alpha);
            gpu_set_texfilter(true);
            draw_surface(_s, 20 + _column * 900 + _composite_phase, 70 + _row * 85 + _composite_phase);
            surface_reset_target();
            surface_free(_s);
        }
    }
    surface_save(_board, "bf-bitmap-sharpness.png");
    global.bf_bitmap_report.sharpness_phases = [0, 0.25, 0.5, 0.75];
    surface_free(_board);
    draw_set_font(_oldfont); gpu_set_texfilter(_filter);
    gpu_set_blendmode_ext_sepalpha(_blend);
}

// Audit complete bitmap/SDF -> surface -> nested surface chains independently
// of any particular quest page. Aligned copies are an identity control.
function bf_bitmap_chain_checks() {
    var _font = draw_get_font(), _filter = gpu_get_texfilter();
    var _blend = gpu_get_blendmode_ext_sepalpha();
    draw_set_font(global.language_fonts[4]);
    draw_set_halign(fa_left); draw_set_valign(fa_top);
    draw_set_color(c_white); draw_set_alpha(1);
    var _probe_text = (global.bf_bitmap_probe_language == "english")
        ? "Hxg mission list: return to the bunker. Hello Hunters!"
        : "Hxg 任务列表 返回地堡 Hello Hunters!";
    for (var _kind = 0; _kind < 2; _kind++) {
        var _name = (_kind == 0) ? "bitmap" : "sdf";
        var _source = surface_create(860, 80);
        var _state = bf_ui_surface_begin();
        surface_set_target(_source);
        draw_clear_alpha(c_black, 0);
        if (_kind == 0) bf_draw_text(12.5, 12.5, _probe_text);
        else bf_try_draw_outline(12.5, 12.5, _probe_text, c_white, c_black, 1, 1, 1, 1);
        surface_reset_target();
        gpu_set_blendmode_ext_sepalpha(_state.blend);
        for (var _phase = 0; _phase < 2; _phase++) {
            var _offset = (_phase == 0) ? 0 : 0.5;
            var _prefix = "bf-bitmap-chain-" + _name + "-" + string(_phase) + "-";
            surface_save(_source, _prefix + "0.png");
            var _previous = _source;
            for (var _pass = 1; _pass <= 3; _pass++) {
                var _next = surface_create(860, 80);
                _state = bf_ui_surface_begin();
                surface_set_target(_next);
                draw_clear_alpha(c_black, 0);
                bf_ui_surface_draw(_previous, _offset, _offset, _state);
                surface_reset_target();
                surface_save(_next, _prefix + string(_pass) + ".png");
                if (_previous != _source) surface_free(_previous);
                _previous = _next;
            }
            surface_free(_previous);
        }
        surface_free(_source);
    }
    draw_set_font(_font); gpu_set_texfilter(_filter);
    gpu_set_blendmode_ext_sepalpha(_blend);
}

function bf_bitmap_container_label(_x, _y, _dragging) {
    draw_set_font(global.language_fonts[4]);
    var _text = (global.bf_bitmap_probe_language == "english")
        ? "Mission list: return to the bunker. Hello Hunters!"
        : "任务列表 返回地堡 与博士交谈 Hello Hunters!";
    bf_draw_text(12.5 + _x, 12.5 + _y, _text);
}

// Exercise the three real compiled Draw implementations, not just the helper.
function bf_bitmap_container_checks() {
    var _blend = gpu_get_blendmode_ext_sepalpha(), _filter = gpu_get_texfilter();
    draw_set_color(c_white); draw_set_alpha(1);
    draw_set_halign(fa_left); draw_set_valign(fa_top);
    var _root = uiOpen(__uiClassRoot);
    var _constructors = [uiClassScrollBox, uiClassScrollBoxCredits, uiClassScrollBoxMap];
    var _names = ["base", "credits", "map"];
    var _boxes = [], _rows = [];
    for (var _i = 0; _i < 3; _i++) {
        var _box = uiOpen(_constructors[_i]);
        _box.__localRight = 860;
        _box.__localBottom = 80;
        _box.__visible = false;
        uiClose();
        array_push(_boxes, _box);
    }
    uiClose();
    for (var _i = 0; _i < 3; _i++) {
        var _box = _boxes[_i];
        _box.__children = [{__destroyed: false, __Draw: bf_bitmap_container_label}];
        _box.__Draw(0.5, 0.5, false);
        surface_save(_box.__surface, "bf-bitmap-container-" + _names[_i] + ".png");
        array_push(_rows, {kind: _names[_i], blend_restored: json_stringify(gpu_get_blendmode_ext_sepalpha()) == json_stringify(_blend),
            filter_restored: gpu_get_texfilter() == _filter, shader_restored: shader_current() == -1});
        _box.__children = [];
    }
    _root.Destroy();
    global.bf_bitmap_report.container_checks = _rows;
}

// Same output-size bitmap and geometry on the actual GUI target; only the
// texture sampler differs in the first two columns. SDF is a separate reference.
function bf_bitmap_direct_gui_checks(_suffix = "") {
    var _font = draw_get_font(), _filter = gpu_get_texfilter();
    display_set_gui_size(1920, 1080);
    draw_clear(c_black);
    draw_set_font(global.language_fonts[4]);
    draw_set_halign(fa_left); draw_set_valign(fa_top);
    draw_set_color(c_white); draw_set_alpha(1);
    bf_bitmap_native(30, 20, "GUI wrapper", true);
    bf_bitmap_native(660, 20, "Same font, point sampling", true);
    bf_bitmap_native(1290, 20, "SDF core (no outline)", true);
    var _render = bf_bitmap_font(4, 1, 1);
    for (var _phase = 0; _phase < 4; _phase++) {
        var _x = _phase * 0.25, _y = 100 + _phase * 230 + _x;
        bf_draw_text(30 + _x, _y, bf_bitmap_text());
        draw_set_font(_render.font); gpu_set_texfilter(false);
        draw_text_ext_transformed_color(660 + _x, _y + _render.baseline_shift,
            bf_bitmap_text(), bf_settings().font_vertical[4].line_height / _render.scale,
            -1, _render.scale, _render.scale, 0, c_white, c_white, c_white, c_white, 1);
        draw_set_font(global.language_fonts[4]);
        bf_try_draw_outline(1290 + _x, _y, bf_bitmap_text(), c_white, c_black, 1, 0, 1, 1);
    }
    screen_save("bf-bitmap-direct-gui" + _suffix + ".png");
    // Measure actual GUI-to-backbuffer mapping independently of window_get_height.
    global.bf_bitmap_report.gui_mapping = {window_width: window_get_width(), window_height: window_get_height(),
        gui_width: display_get_gui_width(), gui_height: display_get_gui_height(),
        application_position: application_get_position(), target: surface_get_target()};
    if (_suffix == "") global.bf_bitmap_report.gui_mapping_1080 = global.bf_bitmap_report.gui_mapping;
    else global.bf_bitmap_report.gui_mapping_aspect = global.bf_bitmap_report.gui_mapping;
    draw_clear(c_black);
    var _xs = [100, 100, 600, 1200, 1800, 100];
    var _ys = [100, 600, 100, 100, 100, 1000];
    var _colors = [c_red, c_lime, c_blue, c_aqua, c_yellow, c_fuchsia];
    for (var _i = 0; _i < 6; _i++) {
        draw_set_color(_colors[_i]);
        draw_rectangle(_xs[_i], _ys[_i], _xs[_i] + 2, _ys[_i] + 2, false);
    }
    screen_save("bf-bitmap-gui-mapping" + _suffix + ".png");
    draw_set_color(c_white);
    draw_set_font(_font); gpu_set_texfilter(_filter);
}

function bf_outline_probe_tick() {
    try { bf_bitmap_tick(); }
    catch (_error) { bf_bitmap_write({error: _error}); game_end(); }
}

function bf_bitmap_tick() {
    if (!variable_global_exists("bf_bitmap_frame")) {
        global.bf_bitmap_frame = 0;
        global.bf_bitmap_report = {samples: [], menu: [], language: global.bf_bitmap_probe_language};
        global.bf_bitmap_report.renderer = variable_global_exists("better_fonts_bitmap_banks") ? "native" : "coverage";
        global.bf_bitmap_report.filter_policy = global.bf_bitmap_probe_policy;
    }
    global.bf_bitmap_frame++;
    var _frame = global.bf_bitmap_frame;
    if (_frame == 1) window_set_size(1280, 720);
    if (_frame == 10) {
        language_set_new_language(global.bf_bitmap_probe_language);
        reload_main_menu();
    }
    if (_frame < 30) return;
    if (_frame > 110) {
        if (_frame == 111) window_set_size(1440, 900);
        if (_frame == 125) bf_bitmap_direct_gui_checks("-aspect");
        if (_frame == 126) window_set_size(1920, 1080);
        var _phase = -1;
        if (_frame >= 140 && _frame < 200) _phase = 0;
        if (_frame >= 240 && _frame < 300) _phase = 1;
        if (_frame >= 340 && _frame < 400) _phase = 2;
        if (_frame >= 440 && _frame < 500) _phase = 3;
        if (_phase >= 0) array_push(global.bf_bitmap_report.menu, {
            frame: _frame, phase: _phase, frame_us: delta_time,
            native_allocations: variable_global_exists("bf_native_allocations") ? global.bf_native_allocations : 0,
            draw_us: get_timer() - global.bf_bitmap_menu_start});
        if (_frame == 210 || _frame == 410) global.bf_bitmap_probe_area = true;
        if (_frame == 310) global.bf_bitmap_probe_area = false;
        if (_frame == 510) screen_save("bf-bitmap-menu.png");
        if (_frame == 520) { bf_bitmap_write(global.bf_bitmap_report); game_end(); }
        return;
    }
    if (_frame == 30) {
        global.bf_bitmap_report.native = bf_bitmap_surface_checks();
        global.bf_bitmap_report.filter = gpu_get_texfilter();
        global.bf_bitmap_report.blend = gpu_get_blendmode_ext_sepalpha();
        bf_bitmap_reference();
    }
    var _start = get_timer();
    bf_bitmap_panel();
    array_push(global.bf_bitmap_report.samples, {frame: _frame, draw_us: get_timer() - _start});
    if (_frame == 60) screen_save("bf-bitmap-720.png");
    if (_frame == 70) window_set_size(1920, 1080);
    if (_frame == 100) screen_save("bf-bitmap-1080.png");
    if (_frame == 110) {
        if (global.bf_bitmap_report.renderer == "native") {
            global.bf_bitmap_report.bitmap_banks = global.better_fonts_bitmap_banks;
            global.bf_bitmap_report.native_allocations = global.bf_native_allocations;
        }
        var _bitmap_shader = asset_get_index("shd_better_fonts_bitmap");
        global.bf_bitmap_report.bitmap_shader_compiled = _bitmap_shader >= 0 && shader_is_compiled(_bitmap_shader);
        // Snapshot values before the explicit outline checks create SDF fonts.
        global.bf_bitmap_report.sdf_fonts = [];
        for (var _slot = 0; _slot < 6; _slot++)
            array_push(global.bf_bitmap_report.sdf_fonts, global.better_fonts_outline_fonts[_slot]);
        if (global.bf_bitmap_report.renderer == "native") {
            bf_bitmap_layout_checks();
            bf_bitmap_sharpness_checks();
            bf_bitmap_chain_checks();
            bf_bitmap_container_checks();
            bf_bitmap_direct_gui_checks();
        }
        bf_bitmap_write(global.bf_bitmap_report);
        global.bf_bitmap_probe_area = false;
    }
}

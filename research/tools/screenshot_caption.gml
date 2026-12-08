// Screenshot helper only; use the current language's Better Fonts outline path.
function bf_screenshot_caption_draw() {
    if (!player_exists_local()) return;
    var _player = player_get_local();
    if (!instance_exists(_player)) return;
    var _camera = view_camera[0];
    if (_camera == -1) return;
    var _gui_w = display_get_gui_width(), _gui_h = display_get_gui_height();
    var _font = draw_get_font(), _offset = global.language_font_offset;
    var _halign = draw_get_halign(), _valign = draw_get_valign();
    var _color = draw_get_color(), _alpha = draw_get_alpha();
    display_set_gui_size(480, 270);
    language_set_font(0);
    draw_set_halign(fa_center);
    draw_set_valign(fa_top);
    draw_set_alpha(1);
    var _x = (_player.x - camera_get_view_x(_camera)) * 480 / camera_get_view_width(_camera);
    var _y = (_player.y - camera_get_view_y(_camera)) * 270 / camera_get_view_height(_camera);
    var _lines = ["此れは一行の", "demo текстです"];
    for (var _i = 0; _i < array_length(_lines); _i++)
        scr_draw_text_outlined(_x, _y - 50 + _i * 14, _lines[_i],
            make_color_rgb(245, 239, 220), c_black, 1, 1);
    draw_set_font(_font);
    global.language_font_offset = _offset;
    draw_set_halign(_halign);
    draw_set_valign(_valign);
    draw_set_color(_color);
    draw_set_alpha(_alpha);
    display_set_gui_size(_gui_w, _gui_h);
}

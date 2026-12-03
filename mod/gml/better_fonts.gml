// Font settings are embedded into this helper by tools/build.py.
function bf_settings() {
    return /* SETTINGS */;
}

// A small local diagnostic, written only during language/font construction.
function bf_log(_message) {
    var _log = file_text_open_append("better-fonts-runtime.log");
    if (_log < 0) return;
    file_text_write_string(_log, date_datetime_string(date_current_datetime()) + " " + _message);
    file_text_writeln(_log);
    file_text_close(_log);
}

function bf_report_fonts() {
    var _bf = bf_settings();
    var _language = global.language_current;
    var _entry = variable_struct_get(global.language_data.languages, _language);
    var _fonts = [];
    for (var _i = 0; _i < array_length(global.language_fonts); _i++) {
        var _font = global.language_fonts[_i];
        array_push(_fonts, {handle: _font, exists: font_exists(_font),
            name: font_get_fontname(_font), size: font_get_size(_font)});
    }
    bf_log("built " + json_stringify({language: _language, target: _bf.language_id,
        path: _entry.font, file_exists: file_exists(_entry.font), fonts: _fonts}));
}

function bf_apply_font_config() {
    var _bf = bf_settings();
    if (!variable_global_exists("language_data")) return;
    if (!is_struct(global.language_data)) return;
    if (!variable_struct_exists(global.language_data, "languages")) return;
    var _languages = global.language_data.languages;
    if (!variable_struct_exists(_languages, _bf.language_id)) {
        bf_log("target language not registered: " + _bf.language_id);
        return;
    }
    var _entry = variable_struct_get(_languages, _bf.language_id);
    if (!file_exists(_bf.font)) {
        show_debug_message("[better-fonts] Missing font: " + _bf.font);
        bf_log("missing font: " + _bf.font);
        return;
    }
    // Compare values, not struct/array identity. Invalidate the build cache only
    // when this entry changes; the original builder owns font_delete/font_add.
    var _changed = (_entry.font != _bf.font)
        || (json_stringify(_entry.font_sizes) != json_stringify(_bf.font_sizes))
        || (json_stringify(_entry.font_offset) != json_stringify(_bf.font_offset));
    if (_changed) {
        _entry.font = _bf.font;
        _entry.font_sizes = _bf.font_sizes;
        _entry.font_offset = _bf.font_offset;
        global.languages_last_compiled = "";
        bf_log("configured " + _bf.language_id + " -> " + _bf.font);
    }
}

function bf_antialias() {
    var _bf = bf_settings();
    return (global.language_current == _bf.language_id) && _bf.antialias;
}

function bf_draw_set_font(_font) {
    // Bootstrap / other languages / unknown fonts retain the native behavior.
    // This function's own native call must never be redirected by the CSX patch.
    draw_set_font(_font);
    if (!variable_global_exists("language_current")) return;
    var _bf = bf_settings();
    if (global.language_current != _bf.language_id) return;
    if (!variable_global_exists("language_fonts")) return;
    if (!variable_global_exists("language_font_offset_array")) return;

    // Existing dynamic handles include fonts saved with draw_get_font(). Pass
    // those through the original setter too, so restoring a handle restores
    // the language offset used by the game's other text helpers.
    for (var _i = 0; _i < array_length(global.language_fonts); _i++) {
        if (_font == global.language_fonts[_i] && font_exists(_font)) {
            draw_set_font_language(_font);
            return;
        }
    }

    // Resolve only the roles the game explicitly maps. __uiDefaultFont and
    // third-party fonts intentionally keep their existing font handles.
    switch (_font) {
        case font_credits_32px:
        case font_credits_64px:
        case font_credits_big:
        case font_credits_small:
        case font_death_screen:
        case font_main_menu:
        case font_minuscolo_16px:
        case font_munro_12px:
        case font_munro_24:
        case font_munro_32px:
        case font_munro_64px:
        case font_munro_8px:
        case font_name_speaker:
        case font_quest:
        case font_quest_32px:
            var _resolved = language_resolve_font(_font);
            if (!is_undefined(_resolved) && font_exists(_resolved)) {
                draw_set_font_language(_resolved);
            }
            break;
    }
}

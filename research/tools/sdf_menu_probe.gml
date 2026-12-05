// Test-only: warm up, default / 2048 / default / production cache policy.
function bf_sdf_perf_begin() {
    var p = global.bf_perf;
    p.frame++;
    if (p.frame == 1 && global.language_current != global.bf_perf.language) {
        language_set_new_language(global.bf_perf.language); reload_main_menu();
    }
    if (p.frame == 1 || p.frame == 41 || p.frame == 61 || p.frame == 81 || p.frame == 101) {
        p.page = (p.frame == 1 || p.frame == 61) ? 2048 : ((p.frame == 101) ? -1 : 0);
        bf_release_outline_fonts();
    }
    p.draws = 0; p.draw_us = 0; p.gui1920 = 0; p.gui480 = 0;
    p.counts = array_create(6, 0); p.times = array_create(6, 0);
    p.start = get_timer();
}
function bf_sdf_perf_end() {
    var p = global.bf_perf;
    var elapsed = get_timer() - p.start;
    array_push(p.rows, {frame: p.frame, page: p.page, frame_us: delta_time,
        menu_draw_us: elapsed, sdf_us: p.draw_us, draws: p.draws,
        slot_counts: p.counts, slot_us: p.times,
        gui1920: p.gui1920, gui480: p.gui480,
        end_gui_w: display_get_gui_width(), end_gui_h: display_get_gui_height()});
    if (p.frame mod 20 == 0) {
        var f = file_text_open_write("bf-sdf-perf-result.json");
        file_text_write_string(f, json_stringify({language: global.language_current,
            rows: p.rows, creates: p.creates})); file_text_close(f);
        if (p.frame == 60) screen_save("bf-sdf-perf-baseline.png");
        if (p.frame == 120) { screen_save("bf-sdf-perf-fixed.png"); game_end(); }
    }
}

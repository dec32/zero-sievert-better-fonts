// Test-only. Runs in the menu without loading or modifying a player save.
function bf_ai_until_assert(_condition, _message) {
    if (!_condition) throw _message;
    global.bf_ai_until_checks++;
}

function bf_ai_until_read_write(_e) {
    _e.withdrawal.until = min(_e.withdrawal.until, _e.now + 2);
    _e.previous[0].until = _e.withdrawal.until + 3;
    return [_e.withdrawal.until, _e.previous[0].until,
        _e.withdrawal.until == 12, _e.previous[0].until >= 15];
}

function bf_ai_until_probe_run() {
    if (variable_global_exists("bf_ai_until_done")) return;
    global.bf_ai_until_done = true;
    global.bf_ai_until_checks = 0;
    var _result = { passed: false, checks: 0 };
    try {
        var _e = { now: 10, combat: { blocked_until: 0 }, withdrawal: {},
            knowledge: { valid: true, visible: false }, investigation: { active: false },
            previous: [{}] };
        variable_struct_set(_e.withdrawal, "until", 9);
        variable_struct_set(_e.previous[0], "until", 0);
        var _node = { user_data: _e };
        bf_ai_until_assert(__ai_human_can_search(_node), "search after withdrawal deadline");
        variable_struct_set(_e.withdrawal, "until", 10);
        bf_ai_until_assert(__ai_human_can_search(_node), "search at deadline");
        variable_struct_set(_e.withdrawal, "until", 11);
        bf_ai_until_assert(!__ai_human_can_search(_node), "no search before deadline");
        variable_struct_set(_e.withdrawal, "until", 9);
        _e.combat.blocked_until = 11;
        bf_ai_until_assert(!__ai_human_can_search(_node), "blocked NPC cannot search");
        _e.combat.blocked_until = 0;
        _e.knowledge.valid = false;
        bf_ai_until_assert(!__ai_human_can_search(_node), "invalid knowledge cannot search");
        _e.knowledge.valid = true;
        _e.knowledge.visible = true;
        bf_ai_until_assert(!__ai_human_can_search(_node), "visible target cannot search");
        variable_struct_set(_e.withdrawal, "until", 20);
        var _values = bf_ai_until_read_write(_e);
        bf_ai_until_assert(_values[0] == 12, "nested field read/write");
        bf_ai_until_assert(_values[1] == 15, "indexed struct read/write");
        bf_ai_until_assert(_values[2] && _values[3], "comparisons remain comparisons");
        bf_ai_until_assert(variable_struct_get(_e.withdrawal, "until") == 12
            && variable_struct_get(_e.previous[0], "until") == 15, "writes update original fields");
        _result.passed = true;
    } catch (_error) {
        _result.error = _error;
    }
    _result.checks = global.bf_ai_until_checks;
    var _file = file_text_open_write("bf-ai-until-result.json");
    file_text_write_string(_file, json_stringify(_result));
    file_text_close(_file);
    game_end();
}

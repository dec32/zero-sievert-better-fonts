// Exercise the actual C#-generated branch code with native drawing mocked.
const vm = require('node:vm');
const fs = require('node:fs');
const assert = require('node:assert/strict');
let checks = 0;
for (const { name, output } of JSON.parse(fs.readFileSync(0, 'utf8'))) {
    for (const success of [false, true]) for (const shadow of [false, true])
        for (const wrap of [false, true]) {
            const calls = [], cleanup = [];
            const ctx = {
                dropShadow: shadow, outlineThickness: 1, __wrap: wrap, __wrapWidth: 50,
                __drawLeft: 0, __drawRight: 100, __drawTop: 0, __drawBottom: 40,
                _label: 'wrapped\nlabel', _color: 123, _alpha: 0.6,
                _oldColor: 999, _oldAlpha: 0.4, x: 1, y: 2, sep: 20, width: 50,
                global: { language_font_offset: { x: 3, y: 4, linebreak_height: 20 } },
                draw_shadow: () => calls.push('shadow'),
                draw_text: () => calls.push('bitmap'), draw_text_ext: () => calls.push('bitmap'),
                draw_set_color: x => cleanup.push(['color', x]),
                draw_set_alpha: x => cleanup.push(['alpha', x]), restore_font: () => cleanup.push(['font']),
                bf_try_draw_ui_outline: (...args) => {
                    calls.push('attempt');
                    assert.equal(args[0], 53); assert.equal(args[1], 24);
                    assert.equal(args[2], 'wrapped\nlabel');
                    assert.equal(args[3], name.includes('_action') ? -1 : 20);
                    assert.equal(args[4], name.includes('_action') ? (wrap ? 50 : -1) : 999999);
                    assert.equal(args[7], 4);
                    if (success) calls.push('sdf');
                    return success;
                },
            };
            vm.runInNewContext(output, ctx);
            if (shadow) assert.deepEqual(calls, ['shadow', 'bitmap']);
            else if (success) assert.deepEqual(calls, ['attempt', 'sdf']);
            else assert.deepEqual(calls, ['attempt', ...Array(5).fill('bitmap')]);
            assert.deepEqual(cleanup, [['color', 999], ['alpha', 0.4], ['font']]);
            checks++;
        }
}
process.stdout.write(JSON.stringify({ checks }));

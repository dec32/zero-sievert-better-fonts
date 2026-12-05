// Execute production GML's JavaScript-compatible rendering subset with native
// calls mocked. This checks dispatch/math/state, not GameMaker or GPU output.
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const assert = require('node:assert/strict');
const source = fs.readFileSync(path.join(__dirname, '../../src/runtime.gml'), 'utf8');
let checks = 0;
let state, fonts, draws, uniforms, nextFont, profile;
const ctx = {
    global: {}, c_black: 0, c_white: 0xffffff,
    is_undefined: x => x === undefined,
    array_create: (n, x) => Array(n).fill(x), array_length: a => a.length,
    array_push: (a, x) => a.push(x),
    abs: Math.abs, ceil: Math.ceil, max: Math.max,
    dsin: x => Math.sin(x * Math.PI / 180), dcos: x => Math.cos(x * Math.PI / 180),
    variable_global_exists: k => Object.hasOwn(ctx.global, k),
    font_exists: f => fonts.has(f),
    font_add_get_enable_aa: () => state.aa,
    font_add_enable_aa: x => { state.aa = x; },
    font_add: (...args) => { const f = nextFont++; fonts.set(f, { args, spread: 8, page: state.page }); return f; },
    font_delete: f => fonts.delete(f),
    font_enable_sdf: (f, enabled) => { fonts.get(f).sdf = enabled; },
    font_sdf_spread: (f, spread) => { fonts.get(f).spread = spread; },
    font_get_sdf_spread: f => fonts.get(f).spread,
    shader_is_compiled: () => state.compiled,
    shader_current: () => state.shader,
    shader_get_uniform: (_, name) => name,
    shader_set_uniform_f: (name, ...values) => { uniforms[name] = values; },
    shader_set: x => { state.shader = x; }, shader_reset: () => { state.shader = -1; },
    gpu_get_texfilter: () => state.filter, gpu_set_texfilter: x => { state.filter = x; },
    draw_get_font: () => state.font, draw_set_font: x => { state.font = x; },
    draw_get_color: () => state.color, draw_get_alpha: () => state.alpha,
    draw_get_valign: () => state.valign,
    color_get_red: c => c & 255, color_get_green: c => (c >>> 8) & 255,
    color_get_blue: c => (c >>> 16) & 255,
    string_width: () => 100, string_width_ext: () => 100,
    string_height: () => 80, string_height_ext: () => 80,
    shd_better_fonts_outline: 9,
};
Object.defineProperty(ctx, 'font_texture_page_size', {
    get: () => state.page, set: value => { state.page = value; },
});
for (const name of ['draw_text', 'draw_text_ext', 'draw_text_color', 'draw_text_ext_color',
    'draw_text_transformed', 'draw_text_transformed_color', 'draw_text_ext_transformed',
    'draw_text_ext_transformed_color']) {
    ctx[name] = (...args) => draws.push({ name, args, state: { ...state } });
}
// GML static locals only cache uniform IDs in this rendering subset. Replacing
// their declaration keeps the same values while allowing Node to parse it.
vm.createContext(ctx);
vm.runInContext(source.replace(/\bstatic\s+/g, 'var '), ctx);
ctx.bf_settings = () => profile;
function reset() {
    state = { font: 100, color: 0x123456, alpha: 0.6, valign: 2, filter: false,
        shader: -1, aa: false, compiled: true, page: 1024 };
    fonts = new Map(Array.from({ length: 6 }, (_, i) => [100 + i, {}]));
    draws = []; uniforms = {}; nextFont = 200;
    profile = { font: 'test.ttf', antialias: true,
        font_raster_sizes: [32, 36, 44, 68, 92, 172],
        font_scale: Array(6).fill(0.25),
        font_vertical: Array.from({ length: 6 }, () => ({ baseline_shift: -1.75, line_height: 20 })) };
    ctx.bf_initialize({});
    ctx.global.language_current = 'english';
    ctx.global.language_fonts = [100, 101, 102, 103, 104, 105];
}
function check(name, fn) {
    reset();
    try { fn(); checks++; } catch (e) { e.message = name + ': ' + e.message; throw e; }
}
function renderedOnce(before) {
    assert.equal(draws.length, 1);
    assert.equal(draws[0].state.shader, 9);
    assert.equal(draws[0].state.filter, true);
    assert.equal(fonts.get(draws[0].state.font).sdf, true);
    assert.deepEqual(state, before);
}
const corners = [1, 2, 3, 4];
const wrappers = [
    ['bf_draw_text', [10, 20, 'sample']],
    ['bf_draw_text_ext', [10, 20, 'sample', 30, 12]],
    ['bf_draw_text_color', [10, 20, 'sample', ...corners, 0.4]],
    ['bf_draw_text_ext_color', [10, 20, 'sample', 30, 12, ...corners, 0.4]],
    ['bf_draw_text_transformed', [10, 20, 'sample', 2, 3, 90]],
    ['bf_draw_text_transformed_color', [10, 20, 'sample', 2, 3, 90, ...corners, 0.4]],
    ['bf_draw_text_ext_transformed', [10, 20, 'sample', 30, 12, 2, 3, 90]],
    ['bf_draw_text_ext_transformed_color', [10, 20, 'sample', 30, 12, 2, 3, 90, ...corners, 0.4]],
];
for (const [name, args] of wrappers) {
    check(name + ' uses bitmap without creating SDF fonts', () => {
        const before = { ...state }; ctx[name](...args);
        assert.equal(draws.length, 1);
        assert.equal(draws[0].state.font, before.font);
        assert.equal(draws[0].state.shader, -1);
        assert.equal(fonts.size, 6);
        assert.deepEqual(uniforms, {});
        assert.deepEqual(state, before);
        if (name.endsWith('_color')) {
            assert.deepEqual(draws[0].args.slice(8, 12), corners);
            assert.equal(draws[0].args[12], 0.4);
        }
    });
}
check('explicit ext aligns last cell once', () => {
    ctx.bf_draw_text_ext(10, 20, 'two\nlines', 30, 12);
    assert.equal(draws[0].args[1], 28.25);
    assert.equal(draws[0].args[3], 120);
    assert.equal(draws[0].args[4], 48);
});
check('rotation and independent scales preserve baseline', () => {
    ctx.bf_draw_text_transformed(10, 20, 'rotated', 2, 3, 90);
    assert.equal(draws[0].args[0], 4.75);
    assert.equal(draws[0].args[1], 20);
    assert.deepEqual(draws[0].args.slice(5, 8), [0.5, 0.75, 90]);
});
check('default line height and unbounded width', () => {
    ctx.bf_draw_text(10, 20, 'line');
    assert.equal(draws[0].args[3], 80); assert.equal(draws[0].args[4], -1);
});
check('outline core and border alpha stay independent', () => {
    const before = { ...state };
    assert.equal(ctx.bf_try_draw_outline(10, 20, 'line', 0xff0000, 0x00ff00, 2, 2, 0.6, 0.3), true);
    renderedOnce(before);
    assert.equal(draws[0].args[12], 0.6);
    assert.deepEqual(draws[0].args.slice(8, 12), Array(4).fill(0xff0000));
    assert.deepEqual(uniforms.bf_border, [0, 1, 0, 0.3]);
    assert.equal(uniforms.bf_distance[0], 4);
});
check('UI outline preserves ext line layout', () => {
    ctx.bf_try_draw_ui_outline(10, 20, 'two\nlines', 30, 12, 123, 0.7, 4);
    assert.equal(draws[0].args[1], 28.25);
    assert.equal(draws[0].args[3], 120); assert.equal(draws[0].args[4], 48);
    assert.equal(uniforms.bf_distance[0], 16);
});
for (const [name, setup] of [
    ['custom shader', () => { state.shader = 77; }],
    ['shader unavailable', () => { state.compiled = false; }],
    ['unknown font', () => { state.font = 999; }],
    ['unmatched language', () => { profile = undefined; }],
]) {
    check(name + ' falls back without changing state', () => {
        setup(); const before = { ...state };
        ctx.bf_draw_text(10, 20, 'line');
        assert.equal(draws.length, 1); assert.equal(draws[0].state.font, before.font);
        assert.equal(draws[0].state.shader, before.shader); assert.deepEqual(state, before);
    });
}
check('large outline rejects before mutating state', () => {
    const before = { ...state };
    assert.equal(ctx.bf_try_draw_outline(10, 20, 'line', 1, 0, 1, 8, 1, 1), false);
    assert.deepEqual(state, before); assert.equal(draws.length, 0);
});
check('zero scale rejects before mutating state', () => {
    const before = { ...state };
    assert.equal(ctx.bf_try_draw_sdf(0, 0, 'line', -1, -1, 0, 1, 0, 1, 1, 1, 1, 1, 0, 0, 0), false);
    assert.deepEqual(state, before);
});
check('all six slots cache SDF and release on rebuild', () => {
    for (let i = 0; i < 6; i++) { state.font = 100 + i; ctx.bf_try_draw_outline(0, 0, 'line', 1, 0, 1, 1, 1, 1); }
    assert.equal(fonts.size, 12);
    ctx.bf_release_outline_fonts(); assert.equal(fonts.size, 6);
    assert.equal(ctx.global.better_fonts_outline_fonts.every(f => f === -1), true);
    state.font = 100; ctx.bf_try_draw_outline(0, 0, 'line', 1, 0, 1, 1, 1, 1); assert.equal(fonts.size, 7);
});
check('measurement still uses language-owned handles', () => {
    ctx.bf_draw_text(0, 0, 'line');
    assert.equal(state.font, 100); assert.equal(ctx.bf_string_width('line'), 25);
    assert.equal(ctx.bf_string_height('line'), 20);
});
check('SDF creation restores AA and reuses same font', () => {
    ctx.bf_try_draw_outline(0, 0, 'line', 1, 0, 1, 1, 1, 1); ctx.bf_try_draw_outline(0, 0, 'line', 1, 0, 1, 1, 1, 1);
    assert.equal(fonts.size, 7); assert.equal(state.aa, false);
    assert.equal(draws[0].state.font, draws[1].state.font);
});
check('SDF cache budget scales with raster size and restores the caller setting', () => {
    const expected = [1024, 1024, 1024, 2048, 2048, 4096];
    state.page = 512;
    for (let slot = 0; slot < 6; slot++) {
        const font = ctx.bf_outline_font(slot);
        assert.equal(fonts.get(font).page, expected[slot]);
        assert.equal(state.page, 512);
    }
    ctx.bf_release_outline_fonts();
    state.page = 8192;
    assert.equal(fonts.get(ctx.bf_outline_font(0)).page, 8192);
    assert.equal(state.page, 8192);
});
check('failed SDF font allocation restores cache size and AA', () => {
    const original = ctx.font_add;
    const before = { ...state };
    ctx.font_add = () => -1;
    try { assert.equal(ctx.bf_outline_font(4), -1); }
    finally { ctx.font_add = original; }
    assert.deepEqual(state, before);
});
check('long ordinary text remains bitmap after an outline warms the SDF cache', () => {
    ctx.bf_try_draw_outline(0, 0, 'title', 1, 0, 1, 1, 1, 1);
    const outlineFont = draws[0].state.font;
    const longText = Array.from({ length: 500 }, (_, i) => String.fromCharCode(0x4e00 + i)).join('');
    for (let i = 0; i < 10; i++) ctx.bf_draw_text_ext(0, 0, longText, -1, 400);
    assert.equal(fonts.size, 7);
    assert.notEqual(outlineFont, 100);
    assert.equal(draws.slice(1).every(draw => draw.state.font === 100 && draw.state.shader === -1), true);
    assert.equal(ctx.bf_outline_font(0), outlineFont);
});
process.stdout.write(JSON.stringify({ checks }));

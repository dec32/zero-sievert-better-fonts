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
    bm_src_alpha: 5, bm_inv_src_alpha: 6, bm_one: 2, bm_eq_add: 0,
    is_undefined: x => x === undefined,
    asset_get_index: name => name === 'font_key_cap' ? 6 : -1,
    font_munro_24: 10,
    language_resolve_font: f => f === 10 ? ctx.global.language_fonts[3] : -1,
    array_create: (n, x) => Array(n).fill(x), array_length: a => a.length,
    array_push: (a, x) => a.push(x),
    array_pop: a => a.pop(),
    array_delete: (a, index, count) => a.splice(index, count),
    abs: Math.abs, ceil: Math.ceil, max: Math.max, round: Math.round,
    string: String,
    dsin: x => Math.sin(x * Math.PI / 180), dcos: x => Math.cos(x * Math.PI / 180),
    variable_global_exists: k => Object.hasOwn(ctx.global, k),
    variable_struct_get: (s, key) => s[key],
    variable_struct_set: (s, key, value) => { s[key] = value; },
    variable_struct_exists: (s, key) => Object.hasOwn(s, key),
    font_exists: f => fonts.has(f),
    font_get_size: f => fonts.get(f).args[1],
    application_surface: 500, view_camera: [0], ev_draw: 8, event_type: 8, event_number: 64,
    surface_get_target: () => state.target,
    surface_get_width: id => state.surfaces?.get(id)?.[0] ?? state.surfaceWidth ?? 1920,
    surface_get_height: id => state.surfaces?.get(id)?.[1] ?? state.surfaceHeight ?? state.windowHeight,
    surface_create: (w, h) => { const id = state.nextSurface++; state.surfaces.set(id, [w, h]); return id; },
    surface_exists: id => state.surfaces?.has(id) ?? false,
    surface_set_target: id => { state.targetStack.push(state.target); state.target = id; return true; },
    surface_reset_target: () => { state.target = state.targetStack.pop(); return true; },
    matrix_world: 2,
    matrix_get: () => state.world,
    matrix_set: (_, matrix) => { state.world = matrix; },
    matrix_build: (...values) => values,
    matrix_multiply: (world, scale) => ({ world, scale }),
    method: (_, fn) => fn,
    script_get_name: fn => fn.name,
    camera_get_view_height: () => 270,
    window_get_height: () => state.windowHeight,
    application_get_position: () => state.applicationArea ?? [0, 0, state.windowHeight * 16 / 9, state.windowHeight],
    display_get_gui_width: () => state.guiWidth ?? state.guiHeight * 16 / 9,
    display_get_gui_height: () => state.guiHeight,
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
    gpu_get_blendenable: () => state.blending,
    gpu_get_blendmode_ext_sepalpha: () => [...state.blend],
    gpu_set_blendmode_ext_sepalpha: (...args) => { state.blend = Array.isArray(args[0]) ? [...args[0]] : args; },
    draw_get_font: () => state.font, draw_set_font: x => { state.font = x; },
    draw_get_color: () => state.color, draw_get_alpha: () => state.alpha,
    draw_set_color: color => { state.color = color; },
    draw_get_valign: () => state.valign,
    draw_get_halign: () => state.halign,
    draw_set_halign: value => { state.halign = value; },
    draw_set_valign: value => { state.valign = value; },
    color_get_red: c => c & 255, color_get_green: c => (c >>> 8) & 255,
    color_get_blue: c => (c >>> 16) & 255,
    make_color_rgb: (r, g, b) => Math.floor(r) | Math.floor(g) << 8 | Math.floor(b) << 16,
    string_width: () => 100, string_width_ext: () => 100,
    string_height: () => 80, string_height_ext: () => 80,
    shd_better_fonts_outline: 9,
    shd_better_fonts_bitmap: 10,
};
Object.defineProperty(ctx, 'font_texture_page_size', {
    get: () => state.page, set: value => { state.page = value; },
});
for (const name of ['draw_text', 'draw_text_ext', 'draw_text_color', 'draw_text_ext_color',
    'draw_text_colour', 'draw_text_ext_colour', 'draw_text_transformed_colour', 'draw_text_ext_transformed_colour',
    'draw_text_transformed', 'draw_text_transformed_color', 'draw_text_ext_transformed',
    'draw_text_ext_transformed_color', 'draw_surface', 'draw_surface_ext']) {
    ctx[name] = (...args) => draws.push({ name, args, state: { ...state } });
}
// GML static locals only cache uniform IDs in this rendering subset. Replacing
// their declaration keeps the same values while allowing Node to parse it.
vm.createContext(ctx);
vm.runInContext(source.replace(/\bstatic\s+/g, 'var '), ctx);
ctx.bf_settings = () => profile;
function reset() {
    ctx.event_type = 8; ctx.event_number = 64;
    state = { font: 100, color: 0x123456, alpha: 0.6, valign: 2, halign: 0, filter: false,
        shader: -1, aa: false, compiled: true, page: 1024,
        target: -1, windowHeight: 1080, guiHeight: 1080,
        surfaces: new Map(), nextSurface: 700, targetStack: [], world: 'original',
        blending: true, equation: 0, blend: [5, 6, 5, 6] };
    fonts = new Map(Array.from({ length: 6 }, (_, i) => [100 + i, {}]));
    draws = []; uniforms = {}; nextFont = 200;
    profile = { font: 'test.ttf', antialias: true, font_ascent: 1.5,
        font_sizes: [8, 9, 11, 17, 23, 43],
        font_vertical: Array.from({ length: 6 }, () => ({ baseline_shift: -1.75, line_height: 20 })) };
    ctx.bf_initialize({});
    ctx.global.language_current = 'english';
    ctx.global.language_fonts = [100, 101, 102, 103, 104, 105];
}
function check(name, fn) {
    reset();
    try { fn(); checks++; } catch (e) { e.message = name + ': ' + e.message; throw e; }
}
for (const [language, expected] of [
    ['chinese_simplified', 'chinese_simplified'], ['japanese', 'japanese'],
    ['chinese_traditional', 'chinese_traditional'], ['korean', 'default'],
    ['english', 'default'], ['russian', 'default'], ['french', 'default'],
    ['chinese_simplified_modded', 'default'], ['mod_japanese', 'default'],
    ['unknown', 'default'],
]) {
    check('fixed language routing ' + language, () => {
        ctx.bf_initialize({
            languages: Object.fromEntries(['chinese_simplified', 'japanese', 'chinese_traditional']
                .map(id => [id, { id }])),
            default: { id: 'default' },
        });
        assert.equal(ctx.bf_profile_for(language).id, expected);
        assert.equal(ctx.bf_profile_for(''), undefined);
    });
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
        if (name.includes('transformed')) assert.notEqual(draws[0].state.font, before.font);
        else assert.equal(draws[0].state.font, before.font);
        assert.equal(fonts.get(draws[0].state.font).sdf, undefined);
        assert.equal(draws[0].state.shader, -1);
        assert.equal(draws[0].state.filter, name.includes('transformed'));
        assert.equal(fonts.size, name.includes('transformed') ? 7 : 6);
        assert.deepEqual(uniforms, {});
        assert.deepEqual(state, before);
        if (name.endsWith('_color')) {
            assert.deepEqual(draws[0].args.slice(8, 12), corners);
            assert.equal(draws[0].args[12], 0.4);
        }
    });
}
check('bitmap filtering respects custom shader and pixel-font sampling', () => {
    state.shader = 77;
    const before = { ...state };
    ctx.bf_draw_text(0, 0, 'custom');
    assert.equal(draws[0].state.filter, false);
    assert.deepEqual(state, before);
    state.shader = -1; profile.antialias = false;
    ctx.bf_draw_text(0, 0, 'pixel');
    assert.equal(draws[1].state.filter, false);
});
check('bitmap drawing restores an already linear caller', () => {
    state.filter = true;
    const before = { ...state };
    ctx.bf_draw_text(0, 0, 'linear');
    assert.equal(draws[0].state.filter, false);
    assert.deepEqual(state, before);
});
check('native fonts follow GUI pixels and reuse a warmed size', () => {
    state.windowHeight = 720;
    const before = { ...state };
    ctx.bf_draw_text(0, 0, 'native'); ctx.bf_draw_text(0, 0, 'native');
    const font = draws[0].state.font;
    assert.equal(fonts.get(font).args[1], 8 * 2 / 3);
    assert.equal(draws[0].args[5], 1.5);
    assert.equal(draws[1].state.font, font);
    assert.equal(fonts.size, 7);
    assert.deepEqual(state, before);
});
check('ideal fractional sizes reach native bitmap and SDF allocation without quantization', () => {
    const ideal = 8.1711151653032;
    profile.font_sizes[0] = ideal;
    state.windowHeight = 720;
    ctx.bf_draw_text(0, 0, 'fractional');
    const bitmap = fonts.get(draws[0].state.font);
    assert.equal(bitmap.args[1], ideal * (720 / 1080));
    assert.equal(draws[0].args[5], ideal / bitmap.args[1]);
    const outline = ctx.bf_outline_font(0);
    assert.equal(fonts.get(outline).args[1], ideal * 4);
    assert.equal(fonts.get(outline).sdf, true);
});
check('270p GUI uses a high-resolution bitmap and custom surfaces reuse local pixels', () => {
    state.guiHeight = 270;
    ctx.bf_draw_text(0, 0, 'hud');
    assert.equal(fonts.get(draws[0].state.font).args[1], 32);
    assert.equal(fonts.size, 7);
    state.target = 600;
    ctx.bf_draw_text(0, 0, 'surface');
    assert.equal(draws[1].state.font, 100);
    assert.equal(draws[1].args[5], 1);
    assert.equal(draws[1].state.filter, false);
});
check('native local text preserves glyph AA without interpolating it a second time', () => {
    state.target = 600;
    state.filter = true;
    const before = { ...state };
    ctx.bf_draw_text(10.5, 20.25, 'fractional scroll position');
    assert.equal(draws[0].state.filter, false);
    assert.equal(draws[0].state.font, 100);
    assert.equal(draws[0].args[0], 10.5);
    assert.equal(profile.antialias, true);
    assert.deepEqual(state, before);
});
check('native bitmap text snaps its top origin after middle and bottom alignment', () => {
    state.target = 600;
    profile.font_vertical[0].line_height = 21;
    for (const valign of [0, 1, 2]) {
        state.valign = valign;
        const before = { ...state };
        ctx.bf_draw_text(10.5, 20.25, '581167');
        const draw = draws.at(-1);
        assert.equal(draw.state.valign, 0);
        assert.equal(draw.args[0], 10.5);
        assert.equal(draw.args[1], Math.round(20.25 - 1.75 - 21 * valign / 2));
        assert.deepEqual(state, before);
    }
});
check('wrapped bitmap alignment uses all lines before snapping output pixels', () => {
    state.windowHeight = 720;
    state.valign = 1;
    const original = ctx.string_height_ext, before = { ...state };
    ctx.string_height_ext = (_text, sep) => 80 + 2 * sep;
    try {
        ctx.bf_draw_text_ext_transformed_color(10, 20.25, 'three lines', 21, 50,
            1, 1, 0, ...corners, 0.4);
    } finally { ctx.string_height_ext = original; }
    const draw = draws[0], nativeScale = draw.args[6], sep = draw.args[3];
    const render = ctx.bf_bitmap_font(0, 1, 1);
    const origin = 20.25 + render.baseline_shift - 3 * sep * nativeScale / 2;
    assert.equal(draw.state.valign, 0);
    assert.equal(draw.args[1], Math.round(origin * (2 / 3)) / (2 / 3));
    assert.deepEqual(state, before);
});
check('anisotropic and rotated local text still receives linear filtering', () => {
    state.target = 600;
    const before = { ...state };
    ctx.bf_draw_text_transformed(0, 0, 'scaled', 0.5, 1, 0);
    ctx.bf_draw_text_transformed(0, 0, 'rotated', 1, 1, 15);
    assert.equal(draws[0].state.filter, true);
    assert.equal(draws[1].state.filter, true);
    assert.deepEqual(state, before);
});
check('native font cache stays bounded and releases only its owned handles', () => {
    const owned = [];
    for (const height of [720, 900, 1200, 1440, 1600]) {
        state.windowHeight = height;
        ctx.bf_draw_text(0, 0, 'resize');
        owned.push(draws.at(-1).state.font);
    }
    assert.equal(ctx.global.better_fonts_bitmap_banks.length, 4);
    assert.equal(fonts.has(owned[0]), false);
    assert.equal(fonts.size, 10);
    ctx.bf_release_bitmap_fonts();
    assert.equal(fonts.size, 6);
    assert.equal(ctx.global.language_fonts.every(f => fonts.has(f)), true);
});
check('GUI density uses its output rectangle rather than a mismatched client height', () => {
    state.windowHeight = 1061;
    state.applicationArea = [0, 0, 1920, 1080];
    const before = { ...state };
    ctx.bf_draw_text(10.5, 20.5, 'native GUI');
    assert.equal(draws[0].state.font, 100);
    assert.equal(draws[0].state.filter, false);
    assert.equal(fonts.size, 6);
    assert.deepEqual(state, before);
});
check('letterboxed GUI fonts and composites share the application output scale', () => {
    state.windowHeight = 900;
    state.applicationArea = [0, 45, 1440, 855];
    ctx.bf_draw_text(0, 0, 'letterbox');
    assert.equal(fonts.get(draws[0].state.font).args[1], 6);
    assert.equal(draws[0].state.filter, false);
    const saved = ctx.bf_ui_surface_begin();
    ctx.bf_ui_surface_draw(42, 10.5, 20.5, saved);
    assert.equal(draws[1].state.filter, true);
});
check('native UI composites avoid another interpolation at fractional positions', () => {
    state.filter = true;
    const before = { ...state };
    const saved = ctx.bf_ui_surface_begin();
    ctx.bf_ui_surface_draw(42, 10.5, 20.25, saved);
    assert.equal(draws[0].state.filter, false);
    assert.equal(Number.isInteger(draws[0].args[1]), true);
    assert.equal(Number.isInteger(draws[0].args[2]), true);
    assert.ok(Math.abs(draws[0].args[1] - 10.5) <= 0.5);
    assert.ok(Math.abs(draws[0].args[2] - 20.25) <= 0.5);
    assert.deepEqual(state, before);
});
check('a uniform local transform rasterizes once at the native target size', () => {
    state.target = 600;
    ctx.bf_draw_text_transformed(0, 0, 'small native', 0.5, 0.5, 0);
    assert.equal(fonts.get(draws[0].state.font).args[1], 4);
    assert.equal(draws[0].state.filter, false);
});
check('eight 4-pixel offset passes become one SDF body without changing caller state', () => {
    const before = { ...state };
    for (let dx=-1;dx<=1;dx++) for (let dy=-1;dy<=1;dy++) {
        if(dx||dy) ctx.bf_outline_border(100+dx*4,200+dy*4,'exit',4,4,0,0,0,0,0,.3);
    }
    assert.equal(draws.length,0);
    ctx.bf_outline_body(100,200,'exit',4,4,0,123,123,123,123,.6);
    assert.equal(draws.length,1); assert.equal(draws[0].state.shader,ctx.shd_better_fonts_outline);
    assert.equal(ctx.global.better_fonts_outline_groups.sdf,1);
    assert.equal(ctx.global.better_fonts_outline_passes.length,0);
    assert.equal(uniforms.bf_distance[0],4);
    assert.deepEqual(state,before);
});
check('four fixed-colour offsets become SDF and mismatched geometry replays all passes', () => {
    for(const [x,y] of [[-2,0],[2,0],[0,-2],[0,2]]) ctx.bf_outline_border_fixed(x,y,'title',0,0,0,0,1);
    ctx.bf_outline_body_fixed(0,0,'title',255,255,255,255,1);
    assert.equal(draws.length,1); assert.equal(ctx.global.better_fonts_outline_groups.sdf,1);
    draws=[];
    for(const [x,y] of [[-2,0],[2,0],[0,-4],[0,4]]) ctx.bf_outline_border_fixed(x,y,'other',0,0,0,0,1);
    ctx.bf_outline_body_fixed(0,0,'other',255,255,255,255,1);
    assert.equal(draws.length,5); assert.equal(ctx.global.better_fonts_outline_groups.fallback,1);
    assert.equal(ctx.global.better_fonts_outline_passes.length,0);
});
check('custom shaders and no-outline branches retain ordinary drawing', () => {
    state.shader=7;
    for(let dx=-1;dx<=1;dx++) for(let dy=-1;dy<=1;dy++) if(dx||dy) {
        ctx.bf_outline_border(dx,dy,'custom',1,1,0,0,0,0,0,1);
    }
    ctx.bf_outline_body(0,0,'custom',1,1,0,255,255,255,255,1);
    assert.equal(draws.length,9); assert.equal(state.shader,7);
    assert.equal(ctx.global.better_fonts_outline_passes.length,0);
    state.shader=-1;draws=[];
    ctx.bf_outline_body(0,0,'plain',1,1,0,255,255,255,255,1);
    assert.equal(draws.length,1);assert.equal(draws[0].state.shader,-1);
});
check('HUD capture promotes resolution, retains an existing 4x minimum and invalidates epochs', () => {
    state.guiHeight = 270; state.windowHeight = 720;
    const cache = { surf: -1, ver: 7 };
    ctx.global.better_fonts_adapters = {
        hud_begin: (c, w, h, k, x, y) => {
            c.k = k; c.surf = ctx.surface_create(w * k, h * k);
            assert.deepEqual([x, y], [0, 0]); ctx.surface_set_target(c.surf);
        },
        hud_end: () => ctx.surface_reset_target(), hud_draw: () => { assert.equal(state.filter, true); },
    };
    ctx.bf_ux_hud_surf_begin(cache, 200, 270);
    assert.deepEqual(state.surfaces.get(cache.surf), [600, 810]);
    assert.equal(ctx.bf_bitmap_density(), 3);
    ctx.bf_ux_hud_surf_end(cache);
    assert.equal(ctx.global.better_fonts_targets.length, 0);
    assert.equal(state.target, -1);
    ctx.bf_ux_hud_surf_draw(cache); assert.equal(cache.ver, 7);
    assert.equal(state.filter, false);
    ctx.global.better_fonts_generation++;
    ctx.bf_ux_hud_surf_draw(cache); assert.equal(cache.ver, -1);
    ctx.bf_ux_hud_surf_begin(cache, 100, 100, 4);
    assert.equal(cache.k, 4); ctx.bf_ux_hud_surf_end(cache);
    cache.ver = 8; state.windowHeight = 2160;
    ctx.bf_ux_hud_surf_draw(cache); assert.equal(cache.ver, -1);
});
check('quest cards use design density, logical bounds, balanced matrices and compensated composition', () => {
    state.guiHeight = 270; state.windowHeight = 2160;
    assert.equal(ctx.bf_quest_density(), 2);
    const surface = ctx.bf_quest_surface_create(300, 80);
    assert.deepEqual(state.surfaces.get(surface), [600, 160]);
    assert.equal(ctx.bf_quest_surface_get_width(surface), 300);
    assert.equal(ctx.bf_quest_surface_get_height(surface), 80);
    ctx.bf_quest_surface_set_target(surface);
    assert.equal(ctx.bf_bitmap_density(), 2);
    assert.notEqual(state.world, 'original');
    ctx.bf_quest_surface_reset_target();
    assert.equal(state.world, 'original'); assert.equal(state.target, -1);
    assert.equal(ctx.global.better_fonts_targets.length, 0);
    ctx.bf_quest_draw_surface_ext(surface, 10, 20, .25, .25, 0, 123, .5);
    assert.deepEqual(draws[0].args, [surface, 10, 20, .125, .125, 0, 123, .5]);
    assert.equal(draws[0].state.filter, false);
    state.windowHeight = 1080;
    assert.equal(ctx.bf_quest_surface_get_width(surface), -1);
});
check('UI and script registration changes only known text callables and preserves names', () => {
    let registration;
    const untouched = () => {};
    ctx.global.better_fonts_adapters = {
        ui_native: (fn, name) => { registration = {fn, name}; },
        catspeak_draw: () => {}, katspeak_draw: () => {},
    };
    ctx.bf_uiAddNativeFunction(ctx.draw_text, 'DrawText');
    assert.equal(registration.fn, ctx.bf_draw_text); assert.equal(registration.name, 'DrawText');
    ctx.bf_uiAddNativeFunction(untouched, 'Other'); assert.equal(registration.fn, untouched);
    for (const kind of ['catspeak', 'katspeak']) {
        const entries = {};
        const env = { addFunction: (name, fn) => {entries[name] = fn;}, exposeFunction: (name, fn) => {entries[name] = fn;} };
        ctx['bf___' + kind + '_preset_draw'](env);
        assert.equal(entries.draw_text, ctx.bf_draw_text);
        assert.equal(entries.draw_text_transformed_colour, ctx.bf_draw_text_transformed_color);
        const original = ctx.global.better_fonts_adapters[kind + '_draw'];
        ctx.global.better_fonts_adapters[kind + '_get'] = key => key === 'draw' ? original : untouched;
        assert.equal(ctx['bf___' + kind + '_preset_get']('draw'), ctx['bf___' + kind + '_preset_draw']);
        assert.equal(ctx['bf___' + kind + '_preset_get']('other'), untouched);
    }
});
check('Sharp capture rasterizes at its surface density and leaves nested local surfaces native', () => {
    const sharp = { capturing: true, surf: 700, gui_w: 1920, gui_h: 1080 };
    ctx.global.better_fonts_sharp_state_getter = () => sharp;
    state.target = 700; state.surfaceWidth = 3840; state.surfaceHeight = 2160;
    ctx.bf_draw_text(0, 0, 'Sharp 2x');
    assert.equal(fonts.get(draws[0].state.font).args[1], 16);
    assert.equal(draws[0].state.filter, false);
    state.target = 600;
    assert.deepEqual(Array.from(ctx.bf_target_scale()), [1, 1]);
    state.target = 700; sharp.capturing = false;
    assert.deepEqual(Array.from(ctx.bf_target_scale()), [1, 1]);
});
check('270p HUD text follows a smaller output without minifying a fixed 4x glyph', () => {
    state.guiHeight = 270;
    state.windowHeight = 720;
    ctx.bf_draw_text(0, 0, 'HUD');
    assert.equal(fonts.get(draws[0].state.font).args[1], 8 * (720 / 270));
    assert.equal(draws[0].state.filter, false);
});
check('camera-dependent world text keeps stable source size and interpolation', () => {
    ctx.event_number = 0;
    state.target = ctx.application_surface;
    ctx.bf_draw_text(0.5, 0.25, 'world');
    assert.equal(fonts.get(draws[0].state.font).args[1], 32);
    assert.equal(draws[0].state.filter, true);
});
check('raster size and sampler use the same per-axis transform', () => {
    state.applicationArea = [0, 0, 2160, 1080];
    ctx.bf_draw_text_transformed(0, 0, 'native despite GUI stretch', 8 / 9, 1, 0);
    assert.equal(draws[0].state.font, 100);
    assert.equal(draws[0].state.filter, false);
});
check('GUI delegated through another event still uses its actual render target', () => {
    ctx.event_type = 7; ctx.event_number = 10;
    ctx.bf_draw_text(10.5, 20.5, 'delegated UI');
    assert.equal(draws[0].state.font, 100);
    assert.equal(draws[0].state.filter, false);
});
check('application-surface drawing stays camera-dependent regardless of event label', () => {
    state.target = ctx.application_surface;
    ctx.bf_draw_text(10, 20, 'application target');
    assert.equal(fonts.get(draws[0].state.font).args[1], 32);
    assert.equal(draws[0].state.filter, true);
});
check('native bitmap allocation failure preserves the caller and falls back', () => {
    state.windowHeight = 720;
    const before = { ...state }, original = ctx.font_add;
    ctx.font_add = () => -1;
    try { ctx.bf_draw_text(0, 0, 'fallback'); }
    finally { ctx.font_add = original; }
    assert.equal(draws[0].state.font, 100);
    assert.equal(draws[0].state.shader, -1);
    assert.deepEqual(state, before);
});
check('language bitmap allocation preserves arguments and scopes its cache budget', () => {
    const before = { ...state };
    const small = ctx.bf_font_add('test.ttf', 32, false, false, 32, 9467);
    const large = ctx.bf_font_add('test.ttf', 92, false, false, 32, 9467);
    assert.equal(fonts.get(small).page, 1024);
    assert.equal(fonts.get(large).page, 2048);
    assert.equal(fonts.get(large).sdf, undefined);
    assert.deepEqual(fonts.get(large).args, ['test.ttf', 92, false, false, 32, 9467]);
    assert.deepEqual(state, before);
    state.page = 8192;
    assert.equal(fonts.get(ctx.bf_font_add('test.ttf', 92, false, false, 0, 255)).page, 8192);
    assert.equal(state.page, 8192);
});
check('other and pixel fonts keep their native bitmap cache budget', () => {
    assert.equal(fonts.get(ctx.bf_font_add('other.ttf', 172, false, false, 0, 255)).page, 1024);
    profile.antialias = false;
    assert.equal(fonts.get(ctx.bf_font_add('test.ttf', 172, false, false, 0, 255)).page, 1024);
    const before = { ...state }, original = ctx.font_add;
    profile.antialias = true;
    ctx.font_add = () => -1;
    try { assert.equal(ctx.bf_font_add('test.ttf', 172, false, false, 0, 255), -1); }
    finally { ctx.font_add = original; }
    assert.deepEqual(state, before);
});
check('scroll surface preserves edge coverage and applies composite opacity once', () => {
    state.alpha = 0.5;
    const before = { ...state };
    const saved = ctx.bf_ui_surface_begin();
    assert.deepEqual(state.blend, [5, 6, 2, 6]);
    ctx.bf_ui_surface_draw(42, 10, 20, saved);
    const draw = draws[0];
    assert.equal(draw.name, 'draw_surface_ext');
    assert.equal(draw.state.filter, false);
    assert.deepEqual(draw.state.blend, [2, 6, 2, 6]);
    assert.deepEqual(draw.args, [42, 10, 20, 1, 1, 0, 0x7f7f7f, 0.5]);
    assert.deepEqual(state, before);
    // A half-covered white edge keeps alpha=0.5 in the intermediate target.
    // With 0.5 group opacity its contribution is 0.25 (8-bit tint rounding aside).
    const edge = 0.5;
    assert.equal(edge * 1 + 0 * (1 - edge), 0.5);
    assert.equal(edge * draw.args[7], 0.25);
});
check('nested scroll surface restores its parent write blend', () => {
    const before = { ...state };
    const outer = ctx.bf_ui_surface_begin();
    const parent = { ...state };
    const inner = ctx.bf_ui_surface_begin();
    ctx.bf_ui_surface_draw(2, 0, 0, inner);
    assert.deepEqual(state, parent);
    ctx.bf_ui_surface_draw(1, 0, 0, outer);
    assert.deepEqual(state, before);
});
for (const [name, setup] of [
    ['custom shader', () => { state.shader = 77; }],
    ['custom blend', () => { state.blend = [5, 2, 5, 2]; }],
    ['disabled blending', () => { state.blending = false; }],
    ['pixel font', () => { profile.antialias = false; }],
    ['unmatched language', () => { profile = undefined; }],
]) {
    check(name + ' scroll surface keeps native rendering', () => {
        setup(); const before = { ...state };
        const saved = ctx.bf_ui_surface_begin();
        assert.equal(saved, undefined);
        ctx.bf_ui_surface_draw(42, 10, 20, saved);
        assert.equal(draws[0].name, 'draw_surface');
        assert.deepEqual(state, before);
    });
}
check('explicit ext aligns last cell once', () => {
    const original = ctx.string_height_ext;
    ctx.string_height_ext = (_text, sep) => 80 + sep;
    try { ctx.bf_draw_text_ext(10, 20, 'two\nlines', 30, 12); }
    finally { ctx.string_height_ext = original; }
    // Original 28.25 bottom anchor minus the two 30px line steps, snapped.
    assert.equal(draws[0].args[1], -32);
    assert.equal(draws[0].state.valign, 0);
    assert.equal(draws[0].args[3], 30);
    assert.equal(draws[0].args[4], 12);
});
check('rotation and independent scales preserve baseline', () => {
    ctx.bf_draw_text_transformed(10, 20, 'rotated', 2, 3, 90);
    assert.equal(draws[0].args[0], 4.75);
    assert.equal(draws[0].args[1], 20);
    assert.deepEqual(draws[0].args.slice(5, 8), [2 / 3, 1, 90]);
});
check('default line height and unbounded width', () => {
    ctx.bf_draw_text(10, 20, 'line');
    assert.equal(draws[0].args[3], 20); assert.equal(draws[0].args[4], -1);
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
        assert.equal(draws.length, 1);
        assert.equal(draws[0].state.font, before.font);
        assert.equal(draws[0].state.shader, before.shader);
        assert.deepEqual(state, before);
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
check('world keycaps use the menu font at GUI scale for layout and drawing', () => {
    state.font = 6; state.guiHeight = 270; state.valign = 0;
    ctx.global.better_fonts_adapters = { key_unit: () => 4, key_height: () => 48 };
    const width = ctx.string_width;
    profile.font_vertical[3].line_height = 40;
    profile.font_offset = Array.from({length: 6}, () => ({y: 5}));
    ctx.string_width = text => state.font === 103 ? text.length * 10 : 7;
    for (const text of ['E', 'SPACE', 'BACKSPACE']) {
        const w = ctx.bf_string_width(text);
        assert.equal(w, text.length * 10 / 4);
        assert.equal(state.font, 6);
        const cap = Math.max(48, w * 4 + 24) / 4;
        const x = Math.floor((cap - w) / 2);
        ctx.bf_draw_text_transformed_color(x, 0, text, 1, 1, 0, 1, 2, 3, 4, 0.6);
        const draw = draws.at(-1);
        assert.equal(draw.state.font, 103);
        assert.deepEqual(draw.args.slice(5), [0.25, 0.25, 0, 1, 2, 3, 4, 0.6]);
        assert.ok(Math.abs(draw.args[1] - (7 - 1.75) / 4) <= 0.125);
        assert.ok(draw.args[0] + w <= cap - 3);
        assert.equal(state.font, 6);
    }
    ctx.global.better_fonts_adapters.key_unit = () => 1;
    assert.equal(ctx.bf_string_width('SPACE'), 7);
    ctx.global.better_fonts_adapters.key_unit = () => 4;
    ctx.global.language_fonts = [];
    assert.equal(ctx.bf_string_width('SPACE'), 7);
    ctx.string_width = width;
});
check('measurement still uses language-owned handles', () => {
    ctx.bf_draw_text(0, 0, 'line');
    assert.equal(state.font, 100); assert.equal(ctx.bf_string_width('line'), 100);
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
    const bodyFont = draws[1].state.font;
    assert.equal(fonts.get(bodyFont).sdf, undefined);
    assert.equal(draws.slice(1).every(draw => draw.state.font === bodyFont && draw.state.shader === -1), true);
    assert.equal(ctx.bf_outline_font(0), outlineFont);
});
process.stdout.write(JSON.stringify({ checks }));

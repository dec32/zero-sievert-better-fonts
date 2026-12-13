"""Prepare controlled SC geometry variants inside the managed VM fixture only."""
from __future__ import annotations

import csv
import json
import sys
from dataclasses import replace
from pathlib import Path
from statistics import median

import fontTools
from fontTools.ttLib import TTFont

from research_paths import ROOT, sha
from inspect_recipe_fonts import signature
from workspace import copy_file

sys.path.insert(0, str(ROOT))
from tools.fontbuild.compatibility import ensure_windows_cmap, validate_windows_font
from tools.fontbuild.coverage import plan_family, required_text
from tools.fontbuild.family import calibrate, _compose
from tools.fontbuild.overlays import HAN, _bounds
from tools.fontbuild.recipe import load_recipe, obtain_source
from tools.game.profiles import calculate_profile

SC = 'chinese_simplified'
PRIVATE = Path('mods/BetterFonts')


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def geometry(path, profile, han, feature):
    with TTFont(path) as font:
        cmap = font.getBestCmap()
        before = feature.getBestCmap()
        changed = sum(font['hmtx'][cmap[cp]][0] != feature['hmtx'][before[cp]][0]
                      for cp in cmap.keys() & before.keys())
        samples = {text: _bounds(font, text) for text in ('H', '0', 'x', '中', HAN)}
        bounds = [_bounds(font, c) for c in sorted(han) if ord(c) in cmap]

        def height(pair):
            return pair[1] - pair[0]

        def midpoint(pair):
            return sum(pair) / 2

        cap = samples['H']
        offsets = [midpoint(pair) - midpoint(cap) for pair in bounds]
        upem = font['head'].unitsPerEm
        factors = [size * 96 / 72 / upem for size in profile['font_sizes']]
        return dict(sha256=sha(path), upem=upem, y_bounds=samples, csv_unique_han=len(offsets),
                    center_gap_px=[round(f * (midpoint(samples['中']) - midpoint(cap)), 3) for f in factors],
                    median_csv_gap_px=[round(f * median(offsets), 3) for f in factors],
                    height_ratio=height(samples['中']) / height(cap),
                    advance_px_slot3={c: font['hmtx'][cmap[ord(c)]][0] * factors[2] for c in '中H0'},
                    sizes=profile['font_sizes'], ink_bounds=[font['head'].yMin, font['head'].yMax],
                    line_steps=[row['linebreak_height'] for row in profile['font_offset']],
                    line_heights=[row['line_height'] for row in profile['font_vertical']],
                    mapped=len(cmap), same_mapping_set=cmap.keys() == before.keys(),
                    changed_advances_in_common=changed,
                    ascii_matches_feature=all(signature(feature, chr(cp)) == signature(font, chr(cp))
                                              for cp in range(32, 127)))


def prepare_cases(sandbox, game, previous, output):
    config_path = sandbox / PRIVATE / 'font-config.json'
    config = load(config_path)
    current = config['languages'][SC]
    old = load(previous / PRIVATE / 'font-config.json')['languages'][SC]
    old_path = previous / old['font']
    old_copy = PRIVATE / 'fonts/sc_old.ttf'
    copy_file(old_path, sandbox / old_copy)
    config['languages']['probe_old'] = dict(old, font=old_copy.as_posix())
    config['languages']['probe_feature'] = current
    english = load(game / 'ZS_vanilla/gamedata/languages.json')['data']['languages']['english']
    silver = game / english['font']
    recipe = load_recipe(ROOT / 'recipes/kosugi.toml')
    paths = {a: obtain_source(recipe.sources[a], refresh=False) for a in sorted(set(recipe.fonts.values()))}
    maps = {}
    for alias, path in paths.items():
        with TTFont(path) as font:
            maps[alias] = set(font.getBestCmap())
    base, donor = recipe.fonts['lgc'], recipe.fonts['sc']
    plans = plan_family(recipe, maps, required_text(game))
    fits, upem, ratio = calibrate(paths, base, silver, plans)
    with TTFont(paths[base]) as latin, TTFont(paths[donor]) as source:
        low, high = _bounds(latin, 'H')
        bottom, top = _bounds(source, 'H')
        han_center = sum(_bounds(source, HAN)) / 2
    # Express the old donor's native Han/H relationship in the new LGC coordinates.
    natural_scale = (high - low) / (top - bottom)
    natural_shift = low - bottom * natural_scale
    target = han_center * natural_scale + natural_shift
    key = donor, 'han'
    original = fits[key]
    controls = {
        'position': replace(original, shift=target - original.scale * han_center),
        'proportion': replace(original, scale=natural_scale, shift=natural_shift),
    }
    prepared = {}
    for name, fit in controls.items():
        relative = PRIVATE / f'fonts/sc_{name}.ttf'
        path = sandbox / relative
        path.write_bytes(_compose('sc', plans['sc'], paths, prepared, {**fits, key: fit}, upem, base))
        with TTFont(path, recalcTimestamp=False) as font:
            if ensure_windows_cmap(font)['bmp_cmap_rebuilt']:
                font.save(path)
        validate_windows_font(path)
        config['languages']['probe_' + name] = calculate_profile(game, english, path, relative.as_posix(), 'lgc')
    config_path.write_text(json.dumps(config, ensure_ascii=False), encoding='utf-8')
    csv_path, = (game / 'ZS_vanilla/languages' / SC).glob('*.csv')
    with csv_path.open(encoding='utf-8-sig', newline='') as stream:
        han = {c for row in csv.DictReader(stream) for c in (row['Text'] or '') if 0x4E00 <= ord(c) <= 0x9FFF}
    cases = {}
    with TTFont(sandbox / current['font']) as feature:
        for name in ['old', 'feature', *controls]:
            prof = config['languages']['probe_' + name]
            cases[name] = geometry(sandbox / prof['font'], prof, han, feature)
    for name in controls:
        if not cases[name]['same_mapping_set'] or not cases[name]['ascii_matches_feature']:
            raise ValueError(f'Unexpected change to the SC character set or ASCII in {name}')
    if cases['position']['changed_advances_in_common']:
        raise ValueError('Vertical control changed a glyph advance')
    report = dict(fonttools=fontTools.__version__, python=sys.version.split()[0], silver=sha(silver),
                  inputs={a: sha(paths[a]) for a in (base, donor)}, csv=sha(csv_path),
                  reference_slots=english['font_sizes'], lgc_ratio=ratio, cases=cases,
                  fits={name: vars(fit) for name, fit in {'feature': original, **controls}.items()})
    output.parent.mkdir(parents=True, exist_ok=True)
    output.with_suffix('.geometry.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n',
                                                     encoding='utf-8')

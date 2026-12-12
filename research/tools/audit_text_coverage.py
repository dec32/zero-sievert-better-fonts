"""Inventory direct text calls, function references and font/surface dependencies.

Usage: research/.venv/Scripts/python.exe research/tools/audit_text_coverage.py
  --original <backup.win> [--patched <candidate.win>] --output <directory>
Read-only FORM reader; no decompilation, game launch or player-file access.
render-roots.json can feed export_gml_roots.ps1 for targeted source inspection.
Call coverage does not prove font recognition, render-target density or pixels.
"""
import argparse
from bisect import bisect_left
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.game.bytecode import read as read_bytecode

TEXT = ('draw_text', 'draw_text_ext', 'draw_text_color', 'draw_text_ext_color',
        'draw_text_transformed', 'draw_text_transformed_color', 'draw_text_ext_transformed',
        'draw_text_ext_transformed_color')
NAMES = set(TEXT) | {name.replace('color', 'colour') for name in TEXT if 'color' in name}


def inventory(path):
    reader = read_bytecode(path)
    u, refs = reader['u'], reader['refs']
    addresses = sorted(refs)
    rows = []
    for name, start, size, offset in reader['entries']:
        if offset:
            continue
        direct, pointers, fonts, surfaces, helpers = (Counter() for _ in range(5))
        for index in range(bisect_left(addresses, start), bisect_left(addresses, start + size)):
            address = addresses[index]
            target = refs[address]
            op = u(address) >> 24
            if op == 0xd9:
                if target.startswith(('draw_text', 'gml_Script_bf_draw_text')):
                    direct[target] += 1
                elif target.startswith(('font_', 'draw_set_font')) or any(token in target for token in
                        ('language_set_font', 'uiResolveFont', 'language_resolve_font', 'language_title_font')):
                    fonts[target] += 1
                elif target.startswith(('surface_', 'draw_surface')) or 'ux_hud_surf_' in target:
                    surfaces[target] += 1
                elif any(token in target for token in ('draw_text', 'ui_key_prompt_draw', '__ui_keyed_run')):
                    helpers[target] += 1
            elif target in NAMES:
                pointers[target] += 1
        if any((direct, pointers, fonts, surfaces, helpers)):
            rows.append({'root': name, 'direct_text_calls': dict(direct), 'indirect_text_references': dict(pointers),
                         'font_calls': dict(fonts), 'surface_calls': dict(surfaces), 'text_helpers': dict(helpers)})
    totals = Counter()
    for row in rows:
        totals.update(row['direct_text_calls'])
    return {'sha256': hashlib.sha256(reader['data']).hexdigest(), 'total_roots': sum(e[3] == 0 for e in reader['entries']),
        'render_roots': rows, 'direct_text_calls': dict(totals),
        'unclassified_native_text_calls': sorted(name for name in totals if name.startswith('draw_text') and name not in NAMES)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', type=Path, required=True)
    parser.add_argument('--patched', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    original = inventory(args.original)
    report = {'original': original,
              'limits': ['Direct-call interception is not proof of font ownership, raster density, cache quality or visible pixels.',
                         'Dynamic calls, texture/sprite text and external mod code need separate review.']}
    if args.patched:
        patched = report['patched'] = inventory(args.patched)
        original_roots = {row['root'] for row in original['render_roots']}
        report['remaining_original_text_calls'] = [
            {'root': row['root'], 'calls': {name: count for name, count in row['direct_text_calls'].items() if name in NAMES}}
            for row in patched['render_roots'] if row['root'] in original_roots
            and any(name in NAMES for name in row['direct_text_calls'])]
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'inventory.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    (args.output / 'render-roots.json').write_text(json.dumps([row['root'] for row in original['render_roots']], indent=2) + '\n')
    print(json.dumps({'roots': original['total_roots'], 'render_roots': len(original['render_roots']),
                      'direct_calls': original['direct_text_calls'],
                      'remaining_original_text_calls': report.get('remaining_original_text_calls')}))


if __name__ == '__main__':
    main()

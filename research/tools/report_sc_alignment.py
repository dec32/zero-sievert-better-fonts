"""Measure the four isolated SC cases from run_vm_font_acceptance.py output."""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from PIL import Image, __version__ as pillow_version

from research_paths import ROOT, sha
from workspace import output_path


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def measure(path, scale):
    """Report glyph center displacements in logical pixels, positive downward."""
    with Image.open(path) as image:
        if image.size != (1920 * scale, 720 * scale):
            raise ValueError(f'Unexpected test surface dimensions: {path}')
        mask = image.convert('L').point(lambda value: 255 if value >= 128 else 0)
    offsets = {label: [] for label in 'H0x'}
    for slot in range(6):
        top = slot * 120 * scale
        middle = []
        for column in range(4):
            left = column * 100 * scale
            box = mask.crop((left, top, left + 100 * scale, top + 120 * scale)).getbbox()
            if box is None or box[1] == 0 or box[3] == 120 * scale:
                raise ValueError(f'Empty or clipped probe in {path}, slot {slot}, column {column}')
            middle.append((box[1] + box[3]) / (2 * scale))
        for label, center in zip(offsets, middle[1:], strict=True):
            offsets[label].append(center - middle[0])
    return dict(png_sha256=sha(path), below_zhong_px=offsets)


def report(prepared: Path, captures: Path):
    result = read(captures / 'result.json')
    checks = {key: result[key] for key in (
        'passed', 'original_save_bytes_unchanged_before_restore', 'player_files_restored')}
    preparation = read(prepared)
    if preparation['sandbox'] != result['sandbox'] or not preparation['compile_log_validated']:
        raise ValueError('Prepared workspace and VM output must match')
    if not all(checks.values()) or result['runtime']['probe_language'] != 'chinese_simplified':
        raise ValueError('Require a successful, restored SC run')
    geometry = read(prepared.with_suffix('.geometry.json'))
    names = ['old', 'feature', 'position', 'proportion']
    if result['runtime']['probe_cases'] != names or list(geometry['cases']) != names:
        raise ValueError('Unexpected comparison cases')
    rows = {}
    for name in names:
        stem = 'font-layout-' + name
        rows[name] = dict(read(captures / (stem + '.json')),
                          **{f'{k}x': measure(captures / f'{stem}-{k}.png', k) for k in (1, 2)})
    return dict(date=date.today().isoformat(), game='1.5.0 VM', pillow=pillow_version,
                scope='Instrumented SC menu. Ordinary bitmap text on local surfaces at 1x and transformed 2x. '
                      'White on black, luminance >= 128, vertical box midpoint relative to 中. '
                      'Widths and wrapped heights at 340 logical pixels use one mixed line. '
                      'No full page, SDF or other language acceptance.',
                checks=checks, script_sha256=preparation['package_sha256'],
                probe_sha256=sha(ROOT / 'research/tools/sc_alignment.gml'), geometry=geometry, vm=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prepared', type=Path)
    parser.add_argument('captures', type=Path)
    args = parser.parse_args()
    output = output_path(args.captures / 'sc-alignment.json')
    output.write_text(json.dumps(report(args.prepared, args.captures), ensure_ascii=False, indent=2)
                      + '\n', encoding='utf-8')
    print(output)

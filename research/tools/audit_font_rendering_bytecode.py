"""Read-only VM font-path comparison against retained historical disassembly.

Usage: research/.venv/Scripts/python.exe research/tools/audit_font_rendering_bytecode.py
  --data '<existing VM backup.win>' --output research/.cache/font-rendering-1.5.0
Uses the independent bytecode reader; does not load GMLoader or write game data.
"""
import argparse
import contextlib
import hashlib
import io
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.game.bytecode import read as read_bytecode
FUNCTIONS = [
    'gamedata_build_languages', 'language_set_new_language', 'draw_set_font_language',
    'language_title_font', 'uiClassText', 'uiClassTextBoxed', 'uiClassTextButton',
    'class_ui_text', 'class_ui_text_action', 'scr_draw_text_outlined',
    'scr_draw_text_outlined_ext', 'draw_text_outlined_with_control',
    'scr_draw_text_sopra_character', 'uiClassScrollBox', 'uiClassScrollBoxCredits',
    'uiClassScrollBoxMap', '__uiSurfaceCreate', '__coop_hud_text',
    'gui_sharp_enabled', '__gui_sharp_factor', 'gui_sharp_begin', 'gui_sharp_end',
    'gui_set_size', '__settings_define_toggle', 'ui_key_prompt_draw',
]
WHOLE_ROOTS = [
    'gml_GlobalScript_gui_sharp', 'gml_GlobalScript___settings_init',
    'gml_GlobalScript_menu_settings', 'gml_GlobalScript_scr_languages',
]


def digest(value):
    return hashlib.sha256(value).hexdigest()


def normalized(source):
    return [line.strip() for line in source.splitlines()
            if line.strip() and not line.startswith('FUNCTION')]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--data', type=Path, help='Existing original backup or candidate; read in place')
    inputs.add_argument('--game-dir', type=Path, help='Directory containing the intended data.win')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    data_file = args.data.resolve() if args.data else args.game_dir.resolve() / 'data.win'
    reader = read_bytecode(data_file)
    baseline = ROOT / 'research/evidence/text-language-and-rendering.txt'
    old_source = baseline.read_text(encoding='utf-8')
    old = {match.group(1): match.group(0) for match in re.finditer(
        r'^FUNCTION (\S+).*?(?=^FUNCTION |\Z)', old_source, re.MULTILINE | re.DOTALL)}
    report = {
        'input': str(data_file),
        'input_sha256': digest(reader['data']), 'input_bytes': len(reader['data']),
        'method': 'Read-only independent FORM/CODE/reference-chain reader and instruction disassembly; no loader, deserialization library, game launch or GPU observation.',
        'reader_sha256': digest((ROOT / 'tools/game/bytecode.py').read_bytes()),
        'baseline': str(baseline.relative_to(ROOT)), 'baseline_sha256': digest(baseline.read_bytes()),
        'baseline_input_sha256': json.loads((ROOT / 'research/inputs.json').read_text())['data_win']['sha256'],
        'functions': [], 'failures': [],
        'limits': ['New input is VM data only; native executable instructions were not disassembled.',
                   'Old comparison excludes FUNCTION header addresses and whitespace only; unchanged decoded instructions are not a claim that every referenced resource or callee is unchanged.',
                   'No visual, timing, active-player-setting or runtime GPU-state check.'],
    }
    required = {'gml_Script_' + name for name in FUNCTIONS} | set(WHOLE_ROOTS)
    for entry in reader['entries']:
        name = entry[0]
        if name not in required:
            continue
        buffer = io.StringIO()
        try:
            with contextlib.redirect_stdout(buffer):
                reader['disassemble'](entry, whole_root=name in WHOLE_ROOTS)
        except Exception as error:
            report['failures'].append({'name': name, 'error': repr(error)})
            continue
        source = buffer.getvalue()
        path = args.output / (name + '.asm')
        path.write_text(source, encoding='utf-8')
        current = normalized(source)
        item = {'name': name, 'whole_root': name in WHOLE_ROOTS, 'export': str(path),
                'instruction_count': len(current), 'normalized_sha256': digest('\n'.join(current).encode()),
                'call_sites': {call: len(re.findall(r'call\.\w+ ' + re.escape(call) + r' argc=', source))
                               for call in sorted(set(re.findall(r'call\.\w+ (\S+) argc=', source)))}}
        if name in old:
            previous = normalized(old[name])
            item['baseline_instruction_count'] = len(previous)
            item['baseline_normalized_sha256'] = digest('\n'.join(previous).encode())
            item['identical_decoded_instructions'] = previous == current
        report['functions'].append(item)
    missing = required - {item['name'] for item in report['functions']}
    report['failures'].extend({'name': name, 'error': 'missing or failed export'} for name in sorted(missing))
    path = args.output / 'audit.json'
    path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'report': str(path), 'functions': len(report['functions']), 'failures': report['failures']}))
    if report['failures']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()

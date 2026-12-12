"""Verify that nonstructural VM code changes only reviewed rendering call targets.

Usage: .venv/Scripts/python.exe tests/support/audit_patch_semantics.py
  --original <backup.win> --patched <data.win> --output <report.json>
Reads FORM/CODE/FUNC/VARI directly; no decompiler, loader, game or save writes.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.game.bytecode import read as read_bytecode

STRUCTURAL = {
    'gml_GlobalScript_gamedata_build_languages', 'gml_GlobalScript_scr_languages',
    'gml_GlobalScript_scr_draw_text_outlined', 'gml_GlobalScript_scr_draw_text_outlined_ext',
    'gml_Object_obj_npc_draw_text_Draw_0', 'gml_Object_obj_extraction_point_Draw_64',
    'gml_GlobalScript_class_ui_text', 'gml_GlobalScript_class_ui_text_action',
    'gml_GlobalScript_uiClassScrollBox', 'gml_GlobalScript_uiClassScrollBoxCredits',
    'gml_GlobalScript_uiClassScrollBoxMap',
}
NATIVES = ('draw_set_font', 'draw_text', 'draw_text_ext', 'draw_text_color', 'draw_text_ext_color',
           'draw_text_transformed', 'draw_text_transformed_color', 'draw_text_ext_transformed',
           'draw_text_ext_transformed_color', 'string_width', 'string_width_ext',
           'string_height', 'string_height_ext')
REVERSE = {'gml_Script_bf_' + name: name for name in NATIVES}
ADAPTERS = ('ux_hud_surf_begin', 'ux_hud_surf_end', 'ux_hud_surf_draw', 'ux_hud_surf_draw_at',
            'ux_quest_hud_draw', 'uiAddNativeFunction', '__ui_keyed_run', '__coop_hud_text',
            '__catspeak_preset_draw', '__katspeak_preset_draw',
            '__catspeak_preset_get', '__katspeak_preset_get')
REVERSE.update({'gml_Script_bf_' + name: 'gml_Script_' + name for name in ADAPTERS})
QUEST_SURFACES = ('surface_create', 'surface_set_target', 'surface_reset_target',
                  'surface_get_width', 'surface_get_height', 'draw_surface_ext')
REVERSE.update({'gml_Script_bf_quest_' + name: name for name in QUEST_SURFACES})
OUTLINE_FUNCTIONS = {'ux_wheel_num', 'exit_text_outlined', 'death_card_title', 'end_big', 'end_big_pop',
                     '__down_t', 'coop_count_ring', 'coop_ui_text_ol'}
OUTLINE_ROOTS = {'gml_GlobalScript_' + name for name in ('ux_wheel', 'exit_screen_haul', 'coop_death_card',
                  'end_shell', 'coop_down', 'coop_icons', 'coop_style')}
OUTLINE_HELPERS = {'gml_Script_bf_outline_' + name for name in ('border', 'body', 'border_fixed', 'body_fixed')}
REVERSE.update({'gml_Script_bf_outline_' + name: 'draw_text_transformed_color' for name in ('border', 'body')})
REVERSE.update({'gml_Script_bf_outline_' + name: 'gml_Script_draw_text_colour_fixed' for name in ('border_fixed', 'body_fixed')})
ALIASES = {name.replace('color', 'colour'): name for name in NATIVES if 'color' in name}


def read(path, color_alias=False):
    d = read_bytecode(path)
    data, u, refs = (d[key] for key in ('data', 'u', 'refs'))
    variable_refs = {}
    variables = d['chunks'][b'VARI']
    for record in range(variables + 20, variables + 8 + u(variables + 4) - 19, 20):
        address = u(record + 16)
        for _ in range(u(record + 12)):
            variable_refs[address] = (d['signed'](u(record + 4), 32), d['signed'](u(record + 8), 32))
            address += u(address + 4) & 0x07ffffff
    roots = {e[0]: e for e in d['entries'] if e[3] == 0}
    owners = {}
    for name, entry in roots.items():
        if entry[1] not in owners or entry[2] > roots[owners[entry[1]]][2]:
            owners[entry[1]] = name
    metadata = {}
    co = d['chunks'][b'CODE']
    for index, entry in enumerate(d['entries']):
        record = u(co + 12 + index * 4)
        owner = entry[0] if entry[3] == 0 else owners[entry[1]]
        metadata[entry[0]] = (owner, entry[2], u(record + 8), entry[3])
    signatures, bindings, redirects, natives = {}, {}, {}, {}
    for name, entry in roots.items():
        address, end = entry[1], entry[1] + entry[2]
        instructions, accesses, calls, remaining = [], Counter(), Counter(), Counter()
        scopes = []
        if name in STRUCTURAL or name in OUTLINE_ROOTS or name == 'gml_GlobalScript_ux_quest_hud':
            for child in d['entries']:
                if child[1] != entry[1] or child[3] == 0:
                    continue
                start = entry[1] + child[3]
                skip = u(start - 4)
                if skip >> 24 != 0xb6:
                    raise ValueError('Unknown structural function boundary: ' + child[0])
                stop = start - 4 + d['signed'](skip & 0x7fffff, 23) * 4
                if not start < stop <= end:
                    raise ValueError('Invalid structural function boundary: ' + child[0])
                scopes.append((start, stop, child[0]))
            scopes.sort(key=lambda scope: scope[1] - scope[0])
        while address < end:
            word = u(address)
            op, type_ = word >> 24, (word >> 16) & 15
            if op not in d['ops']:
                raise ValueError(f'Unknown opcode {op:#x} in {name} at {address:#x}')
            size = 4
            if op in (0xc0, 0xc1, 0xc2, 0xc3, 0x84):
                size = 4 if type_ == 15 else 12 if type_ in (0, 3) else 8
            elif op == 0x45:
                size = 4 if type_ == 15 else 8
            elif op == 0xd9 or op == 0xff and type_ == 2:
                size = 8
            operand = data[address + 4:address + size].hex()
            if size == 8 and address in refs:
                symbol = refs[address]
                if color_alias and symbol == 'draw_set_colour':
                    symbol = 'draw_set_color'
                if op == 0xd9:
                    symbol = ALIASES.get(symbol, symbol)
                    if symbol in NATIVES:
                        remaining[symbol] += 1
                scope = next((scope[2] for scope in scopes if scope[0] <= address < scope[1]), name)
                scoped_surface = symbol.startswith('gml_Script_bf_quest_') and symbol in REVERSE
                scope_allowed = not scoped_surface or scope == 'gml_Script_ux_quest_hud_draw'
                if symbol in OUTLINE_HELPERS:
                    scope_allowed = scope in {'gml_Script_' + fn for fn in OUTLINE_FUNCTIONS}
                if op == 0xd9 and symbol in REVERSE and scope_allowed:
                    calls[symbol] += 1
                    symbol = REVERSE[symbol]
                operand = (symbol, u(address + 4) & 0xf8000000, variable_refs.get(address))
                if address in variable_refs:
                    owner = next((scope[2] for scope in scopes if scope[0] <= address < scope[1]), name)
                    accesses[(owner, op, word & 0xffff, symbol, u(address + 4) & 0xf8000000,
                              variable_refs[address][0])] += 1
            elif size == 8 and op in (0xc0, 0xc1, 0xc2, 0xc3) and type_ == 6:
                operand = d['strings'][u(address + 4)]
            instructions.append((word, operand))
            address += size
        if address != end:
            raise ValueError('Instruction boundary mismatch: ' + name)
        signatures[name] = instructions
        bindings[name] = accesses
        redirects[name] = calls
        natives[name] = remaining
    return {'sha256': hashlib.sha256(data).hexdigest(), 'signatures': signatures,
            'metadata': metadata, 'bindings': bindings, 'redirects': redirects, 'natives': natives}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', type=Path, required=True)
    parser.add_argument('--patched', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--color-alias', action='store_true', help='accept the explicit color-name alias fixture')
    args = parser.parse_args()
    before, after = read(args.original, args.color_alias), read(args.patched, args.color_alias)
    redirects = Counter()
    for name in before['signatures']:
        redirects.update(after['redirects'].get(name, {}))
    failures, preserved, structural = [], [], []
    if not redirects:
        failures.append('No game font-call redirections found')
    for name, instructions in before['signatures'].items():
        remaining = after['natives'].get(name, Counter()).copy()
        if name == 'gml_GlobalScript_scr_languages':
            remaining.pop('draw_set_font', None)
        if remaining:
            failures.append('Unredirected font calls: ' + name + ': ' + str(dict(remaining)))
        if name in STRUCTURAL:
            missing = before['bindings'][name] - after['bindings'].get(name, Counter())
            structural.append({'root': name, 'missing_bindings': [(str(key), count) for key, count in missing.items()]})
            if missing:
                failures.append('Lost structural variable bindings: ' + name)
        elif instructions != after['signatures'].get(name):
            failures.append('Non-font instructions changed: ' + name)
        else:
            preserved.append(name)
    checked_metadata = 0
    checked_calling_conventions = 0
    for name, metadata in before['metadata'].items():
        checked_calling_conventions += 1
        if name not in after['metadata'] or metadata[2] >> 16 != after['metadata'][name][2] >> 16:
            failures.append('Original function argument/constructor flags changed: ' + name)
        if metadata[0] not in STRUCTURAL:
            checked_metadata += 1
            if metadata != after['metadata'].get(name):
                failures.append('Untouched function metadata changed: ' + name)
    report = {'original_sha256': before['sha256'], 'patched_sha256': after['sha256'],
              'preserved_roots': len(preserved), 'preserved_function_metadata': checked_metadata,
              'preserved_calling_conventions': checked_calling_conventions,
              'structural_roots': structural, 'redirected_calls': dict(redirects),
              'failures': failures, 'passed': not failures,
              'limits': ['Structural roots are checked for retained variable bindings; their intentional drawing changes require runtime acceptance.',
                         'This is bytecode and metadata evidence, not complete gameplay or pixel acceptance.']}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report))
    if failures:
        raise SystemExit(1)


if __name__ == '__main__':
    main()

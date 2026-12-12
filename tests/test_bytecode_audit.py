"""Independent raw-bytecode audit rejects semantic mutations, using authored data."""
import json
import io
import os
from contextlib import redirect_stdout
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.game.bytecode import read


def fixture(callee='draw_text', *, owner=-1, argc=3, function_args=0, pointer=False):
    """Minimal FORM tables for an authored root with one field write and one call."""
    data = bytearray(b'FORM\0\0\0\0')
    labels = {}
    strings = ['gml_GlobalScript_fixture', 'room', callee]
    start = len(data)
    body = bytearray(struct.pack('<I', len(strings)) + bytes(4 * len(strings)))
    for index, value in enumerate(strings):
        offset = start + 8 + len(body)
        struct.pack_into('<I', body, 4 + index * 4, offset)
        encoded = value.encode()
        body.extend(struct.pack('<I', len(encoded)) + encoded + b'\0')
        labels[value] = offset + 4
    data.extend(b'STRG' + struct.pack('<I', len(body)) + body)
    functions = len(data)
    body = struct.pack('<IIII', 1, labels[callee], 1, 0)
    data.extend(b'FUNC' + struct.pack('<I', len(body)) + body)
    variables = len(data)
    body = struct.pack('<III', 1, 1, 0) + struct.pack('<IiiII', labels['room'], -1, -6, 1, 0)
    data.extend(b'VARI' + struct.pack('<I', len(body)) + body)
    code = len(data)
    entry = code + 16
    instructions = entry + 20
    call = 0xc0020000 if pointer else 0xd9020000 | argc
    bytecode = struct.pack('<IIIII', 0x45550000 | (owner & 0xffff), 0, call, 0, 0x9d020000)
    body = struct.pack('<II', 1, entry) + struct.pack('<IIIII', labels[strings[0]], len(bytecode),
                                                                function_args << 16, 8, 0) + bytecode
    data.extend(b'CODE' + struct.pack('<I', len(body)) + body)
    struct.pack_into('<I', data, functions + 20, instructions + 8 + 4)
    struct.pack_into('<I', data, variables + 36, instructions)
    struct.pack_into('<I', data, 4, len(data) - 8)
    return data


class BytecodeAuditTests(unittest.TestCase):
    def test_reader_views_remain_independent_without_environment_mutation(self):
        with tempfile.TemporaryDirectory(prefix='bf-reader-fixture-') as temp:
            original, patched = (Path(temp) / name for name in ('original.win', 'patched.win'))
            original.write_bytes(fixture())
            patched.write_bytes(fixture('gml_Script_bf_draw_text'))
            with patch.dict(os.environ, {'ZS_DATA_FILE': 'untouched-input'}):
                first, second = read(original), read(patched)
                self.assertEqual(os.environ['ZS_DATA_FILE'], 'untouched-input')
            self.assertIn('draw_text', first['refs'].values())
            self.assertIn('gml_Script_bf_draw_text', second['refs'].values())
            output = io.StringIO()
            with redirect_stdout(output):
                first['disassemble'](first['entries'][0], whole_root=True)
            self.assertIn('draw_text argc=3', output.getvalue())
            self.assertNotIn('gml_Script_bf_draw_text', output.getvalue())

    def check(self, before, after):
        with tempfile.TemporaryDirectory(prefix='bf-audit-fixture-') as temp:
            directory = Path(temp)
            original, patched, report = (directory / name for name in ('original.win', 'patched.win', 'report.json'))
            original.write_bytes(before)
            patched.write_bytes(after)
            result = subprocess.run([sys.executable, str(ROOT / 'tests/support/audit_patch_semantics.py'),
                                     '--original', str(original), '--patched', str(patched), '--output', str(report)],
                                    capture_output=True, text=True, timeout=20)
            self.assertTrue(report.exists(), result.stdout + result.stderr)
            return result.returncode, json.loads(report.read_text())

    def test_only_named_direct_callee_substitution_is_allowed(self):
        code, report = self.check(fixture(), fixture('gml_Script_bf_draw_text'))
        self.assertEqual(code, 0, report)
        self.assertTrue(report['passed'])
        self.assertEqual(report['preserved_roots'], 1)

    def test_struct_field_rebound_to_engine_room_is_rejected(self):
        code, report = self.check(fixture(), fixture('gml_Script_bf_draw_text', owner=-6))
        self.assertNotEqual(code, 0)
        self.assertTrue(any('Non-font instructions changed' in item for item in report['failures']))

    def test_british_colour_direct_calls_use_the_same_helper_but_pointers_stay_unchanged(self):
        for native in ('draw_text_colour', 'draw_text_ext_colour', 'draw_text_transformed_colour',
                       'draw_text_ext_transformed_colour'):
            helper = 'gml_Script_bf_' + native.replace('colour', 'color')
            with self.subTest(native=native):
                code, report = self.check(fixture(native), fixture(helper))
                self.assertEqual(code, 0, report)
                code, report = self.check(fixture(native, pointer=True), fixture(helper, pointer=True))
                self.assertNotEqual(code, 0)

    def test_argument_stack_or_function_flags_changes_are_rejected(self):
        for change in ({'argc': 4}, {'function_args': 1}):
            with self.subTest(change=change):
                code, report = self.check(fixture(), fixture('gml_Script_bf_draw_text', **change))
                self.assertNotEqual(code, 0)
                self.assertTrue(report['failures'])

    def test_function_pointer_substitution_is_not_a_direct_call(self):
        code, report = self.check(fixture(pointer=True), fixture('gml_Script_bf_draw_text', pointer=True))
        self.assertNotEqual(code, 0)
        self.assertTrue(any('Non-font instructions changed' in item for item in report['failures']))

    def test_unmodified_input_is_not_mistaken_for_a_font_patch(self):
        code, report = self.check(fixture(), fixture())
        self.assertNotEqual(code, 0)
        self.assertIn('No game font-call redirections found', report['failures'])
        self.assertTrue(any('Unredirected font calls' in item for item in report['failures']))

    def test_quest_surface_adapter_is_not_allowed_in_an_unrelated_root(self):
        code, report = self.check(fixture('surface_create', argc=2),
                                  fixture('gml_Script_bf_quest_surface_create', argc=2))
        self.assertNotEqual(code, 0)
        self.assertTrue(any('Non-font instructions changed' in item for item in report['failures']))

    def test_outline_group_adapter_is_not_allowed_in_an_unrelated_root(self):
        code, report = self.check(fixture('draw_text_transformed_color', argc=11),
                                  fixture('gml_Script_bf_outline_body', argc=11))
        self.assertNotEqual(code, 0)
        self.assertTrue(any('Non-font instructions changed' in item for item in report['failures']))


if __name__ == '__main__':
    unittest.main()

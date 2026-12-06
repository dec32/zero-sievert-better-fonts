"""The loader gate must reject script failures even when serialization succeeds."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from check_gmloader import isolated_config, prepare
from tools.game.gmloader import run_gmloader, validate_log, without_autostart

SUCCESS = "\n".join([
    "[INF] Attempting to execute 'better_fonts.csx'",
    "[INF] [better-fonts] patched 6 SDF outline roots",
    "[INF] Finished executing 'better_fonts.csx'",
    "[INF] All good.",
    "[INF] Game Data has been recompiled",
])


class GmloaderGateTests(unittest.TestCase):
    def test_sandbox_preserves_decompiler_definitions_from_loader_distribution(self):
        with tempfile.TemporaryDirectory(prefix='bf-loader-definitions-') as temp:
            root = Path(temp)
            game, package, sandbox = (root / name for name in ('game', 'package', 'sandbox'))
            sandbox.mkdir()
            files = {
                'GMLoader.exe': 'loader',
                'GMLoader.ini': '\n'.join(f'{key}={value}' for key, value in {
                    'AutoGameStart': 'true', 'AutoDeleteBackup': 'true', 'CheckHash': 'true',
                    'ConvertMode': 'false', 'ProcessIsolatedMods': 'false',
                    'GameExecutable': 'ZERO Sievert.exe', 'GameData': 'data.win', 'BackupData': 'backup.win',
                    'ModsDirectory': 'mods', 'ImportPreCSX': 'mods/csx/pre',
                    'ImportBuiltinCSX': 'mods/csx/builtin', 'ImportPostCSX': 'mods/csx/post',
                    'ImportAfterCSX': 'mods/csx/after',
                }.items()),
                'GameSpecificData/Underanalyzer/gamemaker.json': '{"colour": "typed fixture"}',
                'GameSpecificData/Definitions/game.json': '{"game": "fixture"}',
                'mods/lib/compiler.dll': 'compiler',
                'mods/csx/builtin/import.csx': 'builtin',
                'mods/csx/after/SanityCheck.csx': 'sanity',
                'mods/code/gml_GlobalScript_trace_error.gml': 'trace',
                'mods/code/gml_GlobalScript___SplatError.gml': 'splat',
                'mods/config/code_patch/1_Skip mods check.yaml': 'config',
                'backup.win': 'original data',
                'ZERO Sievert.exe': 'must not be copied',
            }
            for relative, content in files.items():
                file = game / relative
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(content)
            entry = package / 'mods/csx/post/better_fonts.csx'
            entry.parent.mkdir(parents=True)
            entry.write_text('package')
            prepare(game, package, sandbox, game / 'backup.win')
            for relative in ('GameSpecificData/Underanalyzer/gamemaker.json',
                             'GameSpecificData/Definitions/game.json'):
                self.assertEqual((sandbox / relative).read_bytes(), (game / relative).read_bytes())
            self.assertFalse((sandbox / 'ZERO Sievert.exe').exists())
            self.assertEqual((sandbox / 'data.win').read_text(), 'original data')

    def test_script_exception_cannot_be_hidden_by_sanity_check(self):
        failure = SUCCESS.replace("[INF] Finished executing 'better_fonts.csx'",
                                  "[ERR] System.InvalidOperationException: extraction countdown outline not found")
        with self.assertRaises(RuntimeError):
            validate_log(failure, 0)

    def test_success_and_known_redirected_readkey_exit(self):
        validate_log(SUCCESS, 0)
        validate_log(SUCCESS + "\n[INF] Press any key to close...\n"
                     "[ERR] Cannot read keys when either input or output is redirected\n"
                     "at System.ConsolePal.ReadKey(Boolean intercept)", 1)

    def test_only_readkey_exit_is_allowed_after_success(self):
        for log, code in ((SUCCESS, 1), (SUCCESS + "\nPress any key to close\n[ERR] unrelated failure", 0),
                          (SUCCESS.replace("6 SDF", "3 SDF"), 0), (SUCCESS + SUCCESS, 0)):
            with self.subTest(log=log, code=code), self.assertRaises(RuntimeError):
                validate_log(log, code)

    def test_patch_error_before_readkey_is_not_ignored(self):
        with self.assertRaises(RuntimeError):
            validate_log(SUCCESS + "\n[ERR] broken shader\nPress any key to close\n"
                         "Cannot read keys when either\nat System.ConsolePal.ReadKey", 1)
        with self.assertRaises(RuntimeError):
            validate_log(SUCCESS + "\nPress any key to close\n[ERR] Cannot read keys when either\n"
                         "at System.ConsolePal.ReadKey\n[ERR] unrelated failure", 1)

    def test_config_disables_launch_and_keeps_all_paths_local(self):
        values = {"AutoGameStart": "true", "AutoDeleteBackup": "true", "CheckHash": "false",
                  "ConvertMode": "true", "ProcessIsolatedMods": "true", "GameExecutable": "game.exe",
                  "GameData": "data.win", "BackupData": "backup.win", "ModsDirectory": "mods",
                  "ImportPreCSX": "mods/csx/pre", "ImportBuiltinCSX": "mods/csx/builtin",
                  "ImportPostCSX": "mods/csx/post", "ImportAfterCSX": "mods/csx/after"}
        source = "\n".join(f"{key}={value}" for key, value in values.items())
        config = isolated_config(source)
        self.assertIn("AutoGameStart=false", config)
        self.assertIn("CheckHash=true", config)
        self.assertIn("GameExecutable=__game_launch_disabled__.exe", config)
        for path in ("C:/outside", "../outside", "%TEMP%/outside", "C:relative"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                isolated_config(source + "\nExportOutputPath=" + path)
        with self.assertRaises(ValueError):
            isolated_config(source + "\nAutoGameStart=true")

    def test_auto_start_edit_preserves_encoding_comments_and_other_settings(self):
        source = b'\xef\xbb\xbfAutoGameStart = true ; keep comment\r\nCheckHash=true\r\n'
        self.assertEqual(without_autostart(source), source.replace(b'= true', b'= false'))
        self.assertEqual(without_autostart(b'AutoGameStart=false\n'), b'AutoGameStart=false\n')
        for invalid in (b'', b'AutoGameStart=invalid\n', b'AutoGameStart=false\nAutoGameStart=true\n'):
            with self.subTest(config=invalid), self.assertRaises(ValueError):
                without_autostart(invalid)

    def test_runner_uses_game_directory_and_restores_ini_on_all_outcomes(self):
        with tempfile.TemporaryDirectory(prefix='bf-loader-run-') as temp:
            game = Path(temp).resolve()
            (game / 'GMLoader.exe').write_bytes(b'fixture')
            ini = game / 'GMLoader.ini'
            original = b'AutoGameStart=true\r\nCheckHash=true\r\n'
            for outcome in ('success', 'script-error', 'timeout'):
                with self.subTest(outcome=outcome):
                    ini.write_bytes(original)

                    def execute(command, outcome=outcome, **kwargs):
                        self.assertEqual(command, [str(game / 'GMLoader.exe')])
                        self.assertEqual(kwargs['cwd'], game)
                        self.assertEqual(kwargs['stdin'], subprocess.DEVNULL)
                        self.assertIn(b'AutoGameStart=false', ini.read_bytes())
                        if outcome == 'timeout':
                            raise subprocess.TimeoutExpired(command, 60)
                        output = SUCCESS if outcome == 'success' else SUCCESS + '\n[ERR] broken patch'
                        return SimpleNamespace(stdout=output, stderr='', returncode=0)

                    with patch('tools.game.gmloader.subprocess.run', side_effect=execute):
                        if outcome == 'success':
                            self.assertIn('Finished executing', run_gmloader(game))
                        else:
                            with self.assertRaises((RuntimeError, subprocess.TimeoutExpired)):
                                run_gmloader(game)
                    self.assertEqual(ini.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()

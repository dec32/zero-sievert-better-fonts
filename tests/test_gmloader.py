"""The loader gate must reject script failures even when serialization succeeds."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from check_gmloader import isolated_config, prepare
from tools.game.gmloader import (
    installation_game_directory, loader_directory, locate_loader, mod_installation_paths,
    preflight_gmloader, run_gmloader, validate_log, without_autostart,
)

SUCCESS = "\n".join([
    "[INF] Attempting to execute 'better_fonts.csx'",
    "[INF] [better-fonts] patched 6 SDF outline roots",
    "[INF] Finished executing 'better_fonts.csx'",
    "[INF] All good.",
    "[INF] Game Data has been recompiled",
])


class GmloaderGateTests(unittest.TestCase):
    def test_recursive_discovery_and_explicit_choice_of_multiple_loaders(self):
        with tempfile.TemporaryDirectory(prefix='bf-recursive-loader-') as temp:
            game = Path(temp).resolve()
            vm = game / 'VM'
            vm.mkdir()
            (vm / 'data.win').write_bytes(b'vm')
            nested = game / 'tools/patching/GMLoader'
            nested.mkdir(parents=True)
            (nested / 'GMLoader.exe').write_bytes(b'fixture')
            (nested / 'GMLoader.ini').write_text('AutoGameStart=false\nGameData=../../../VM/data.win\n')
            self.assertEqual(loader_directory(vm), nested)
            self.assertEqual(installation_game_directory(vm), vm)
            other = game / 'other'
            other.mkdir()
            (other / 'GMLoader.exe').write_bytes(b'fixture')
            (other / 'GMLoader.ini').write_text('AutoGameStart=false\nGameData=../VM/data.win\n')
            with self.assertRaisesRegex(ValueError, '--loader-dir'):
                loader_directory(game)
            selected, loader = locate_loader(str(game), str(nested))
            self.assertEqual(installation_game_directory(selected, loader), vm)

    def test_relative_mods_and_post_paths_can_be_independent(self):
        with tempfile.TemporaryDirectory(prefix='bf-input-paths-') as temp:
            root = Path(temp).resolve()
            game, loader = root / 'game', root / 'loader'
            game.mkdir()
            loader.mkdir()
            (loader / 'GMLoader.ini').write_text('AutoGameStart=false\nGameData=../game/data.win\n'
                                                'ModsDirectory=../assets\nImportPostCSX=../scripts/post\n')
            inputs = mod_installation_paths(game, loader)
            self.assertEqual(inputs.mods, root / 'assets')
            self.assertEqual(inputs.post, root / 'scripts/post')
            self.assertEqual(installation_game_directory(game, loader, require_data=False), game)

    def test_timestamped_error_and_warning_logs_cannot_hide_patch_failures(self):
        for log in (SUCCESS + '\n[12:34:56 ERR] failed', SUCCESS + '\n[12:34:56 WRN] skipped'):
            with self.subTest(log=log), self.assertRaises(RuntimeError):
                validate_log(log, 0)

    def test_custom_loader_subdirectory_selects_vm_data_and_separate_mod_inputs(self):
        with tempfile.TemporaryDirectory(prefix='bf-loader-discovery-') as temp:
            root = Path(temp).resolve()
            game, loader = root / 'VM', root / 'mod-tools'
            game.mkdir()
            loader.mkdir()
            (root / 'data.win').write_bytes(b'native')
            (game / 'data.win').write_bytes(b'vm')
            (loader / 'GMLoader.exe').write_bytes(b'fixture')
            ini = loader / 'GMLoader.ini'
            config = 'AutoGameStart=false\nGameData=../VM/data.win\nModsDirectory=mods\nImportPostCSX=mods/csx/post\n'
            ini.write_text(config)
            self.assertEqual(loader_directory(root), loader)
            self.assertEqual(installation_game_directory(root), game)
            self.assertEqual(installation_game_directory(game), game)
            self.assertEqual(mod_installation_paths(game).mods, loader / 'mods')
            preflight_gmloader(game)
            ini.write_text(config.replace('ModsDirectory=mods', 'ModsDirectory=../VM/mods')
                           .replace('ImportPostCSX=mods/', 'ImportPostCSX=../VM/mods/'))
            self.assertEqual(mod_installation_paths(game).mods, game / 'mods')
            ini.write_text(config.replace('GameData=../VM/data.win', 'GameData=../../outside/data.win'))
            with self.assertRaisesRegex(ValueError, 'selected game'):
                installation_game_directory(root)

    def test_empty_inputs_disabled_post_and_duplicate_settings_are_rejected(self):
        with tempfile.TemporaryDirectory(prefix='bf-loader-mod-paths-') as temp:
            game = Path(temp).resolve()
            (game / 'GMLoader.exe').write_bytes(b'fixture')
            ini = game / 'GMLoader.ini'
            for config in ('ModsDirectory=\n', 'ImportPostCSX=\n', 'CompilePostCSX=false\n',
                           'GameData=data.win\nGameData=other.win\n'):
                ini.write_text('AutoGameStart=false\n' + config)
                with self.subTest(config=config), self.assertRaises(ValueError):
                    preflight_gmloader(game)

    def test_subdirectory_loader_runs_and_ambiguous_installations_fail(self):
        with tempfile.TemporaryDirectory(prefix='bf-loader-subdirectory-') as temp:
            root = Path(temp).resolve()
            game = root / 'VM'
            game.mkdir()
            loader = root / 'GMLoader'
            loader.mkdir()
            (loader / 'GMLoader.exe').write_bytes(b'fixture')
            ini = loader / 'GMLoader.ini'
            original = b'AutoGameStart=true\r\nGameData=../VM/data.win\r\n'
            ini.write_bytes(original)
            with patch('tools.game.gmloader.subprocess.run', return_value=SimpleNamespace(
                    stdout=SUCCESS, stderr='', returncode=0)) as execute:
                run_gmloader(game)
            self.assertEqual(execute.call_args.args[0], [str(loader / 'GMLoader.exe')])
            self.assertEqual(execute.call_args.kwargs['cwd'], loader)
            self.assertEqual(ini.read_bytes(), original)
            with self.assertRaisesRegex(ValueError, 'use --game-dir'):
                preflight_gmloader(root)
            (game / 'GMLoader.exe').write_bytes(b'old fixture')
            (game / 'GMLoader.ini').write_bytes(b'AutoGameStart=false\n')
            with self.assertRaisesRegex(ValueError, 'Multiple GMLoader'):
                loader_directory(game)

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
        for message in ("recompiled", "written, you can now launch the modded data through the game executable."):
            with self.subTest(message=message):
                log = SUCCESS.replace("recompiled", message)
                validate_log(log, 0)
                validate_log(log + "\n[INF] Press any key to close...\n"
                             "[ERR] Cannot read keys when either input or output is redirected\n"
                             "at System.ConsolePal.ReadKey(Boolean intercept)", 1)

    def test_requires_exactly_one_data_write_before_prompt(self):
        incomplete = SUCCESS.rsplit("\n", 1)[0]
        written = "\n[INF] Game Data has been written"
        for log in (incomplete, incomplete + "\nPress any key to close" + written,
                    SUCCESS + written, incomplete + written * 2):
            with self.subTest(log=log), self.assertRaisesRegex(RuntimeError, "data write"):
                validate_log(log, 0)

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

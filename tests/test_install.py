"""Install/uninstall safety and recovery checks using disposable game folders."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import install
from tools import deployment
from tools import uninstall as uninstall_cli
class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="better-fonts-install-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.game = self.root / "game"
        self.game.mkdir()
        self.put(self.game, "data.win", "untouched original data")
        self.put(self.game, "GMLoader.exe", "fixture")
        self.put(self.game, "GMLoader.ini", "AutoGameStart=false\nGameData=data.win\n")
        self.package = self.root / "package"
        self.font = deployment.PRIVATE + "/fonts/old.ttf"
        self.make_package(self.font)

    def put(self, base, relative, content="test"):
        path = base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def make_package(self, font):
        self.put(self.package, deployment.ENTRY,
                 '// [better-fonts] gml_GlobalScript_better_fonts')
        self.put(self.package, deployment.PRIVATE + "/runtime.gml")
        self.put(self.package, deployment.PRIVATE + "/outline.bin")
        self.put(self.package, deployment.PRIVATE + "/font-config.json",
                 json.dumps({"languages": {"chinese_simplified": {"font": font}}, "default": {"font": font}}))
        self.put(self.package, font)

    def test_version_is_installed_owned_and_removed_with_the_mod(self):
        relative = deployment.PRIVATE + "/VERSION"
        self.put(self.package, relative, "1.0.0-dev.20261212+zs1.5.0\n")
        existing = self.put(self.game, "VERSION", "another tool's metadata")
        install.install(self.game, self.package)
        manifest = json.loads((self.game / deployment.MANIFEST).read_text())
        self.assertIn(relative, manifest["files"])
        self.assertEqual((self.game / relative).read_text(), "1.0.0-dev.20261212+zs1.5.0\n")
        deployment.uninstall(self.game)
        self.assertFalse((self.game / relative).exists())
        self.assertEqual(existing.read_text(), "another tool's metadata")

    def test_command_preflights_loader_then_installs_and_compiles(self):
        events = []
        def compiling(game, loader):
            self.assertEqual(json.loads((game / deployment.MANIFEST).read_text())["state"], "installing")
            self.assertTrue((game / self.font).exists())
            events.append('compile')

        with patch.object(sys, 'argv', ['install.py']), \
             patch('tools.install.locate_loader', return_value=(self.game, self.game)), \
             patch('tools.install.PACKAGE', self.package), \
             patch('tools.install.preflight_gmloader', side_effect=lambda game, loader: events.append('preflight')), \
             patch('tools.install.run_gmloader', side_effect=compiling), \
             patch('builtins.print'):
            install.main()
        self.assertEqual(events, ['preflight', 'compile'])
        self.assertEqual(json.loads((self.game / deployment.MANIFEST).read_text())["state"], "complete")

    def test_command_does_not_install_when_loader_is_missing(self):
        with patch.object(sys, 'argv', ['install.py']), \
             patch('tools.install.locate_loader', return_value=(self.game, self.game)), \
             patch('tools.install.PACKAGE', self.package), \
             patch('tools.install.preflight_gmloader', side_effect=ValueError('GMLoader is missing')), \
             patch('tools.install.install') as deploy, patch('tools.install.run_gmloader') as compile_game, \
             patch('sys.stderr'):
            with self.assertRaises(SystemExit) as error:
                install.main()
        self.assertEqual(error.exception.code, 1)
        deploy.assert_not_called()
        compile_game.assert_not_called()

    def test_command_reports_loader_failure(self):
        with patch.object(sys, 'argv', ['install.py']), \
             patch('tools.install.locate_loader', return_value=(self.game, self.game)), \
             patch('tools.install.PACKAGE', self.package), \
             patch('tools.install.preflight_gmloader'), patch('tools.install.PACKAGE', self.package), \
             patch('tools.install.run_gmloader', side_effect=RuntimeError('script failed')), \
             patch('builtins.print'), patch('sys.stderr'):
            with self.assertRaises(SystemExit) as error:
                install.main()
        self.assertEqual(error.exception.code, 1)
        self.assertFalse((self.game / deployment.MANIFEST).exists())
        self.assertFalse((self.game / self.font).exists())

    def test_upgrade_removes_previous_paths_and_uninstall_is_repeatable(self):
        other = self.put(self.game, "mods/csx/post/other.csx", "other mod")
        untracked = self.put(self.game, deployment.PRIVATE + "/user-note.txt", "keep")
        install.install(self.game, self.package)
        manifest = self.game / deployment.MANIFEST
        self.assertEqual(json.loads(manifest.read_text())["state"], "complete")
        (self.package / self.font).unlink()
        replacement = deployment.PRIVATE + "/fonts/new.ttf"
        self.make_package(replacement)
        install.install(self.game, self.package)
        self.assertFalse((self.game / self.font).exists())
        self.assertTrue((self.game / replacement).exists())
        (self.game / replacement).unlink()  # Missing installed files are normal.
        self.assertEqual(deployment.uninstall(self.game), 4)
        self.assertEqual(deployment.uninstall(self.game), 0)
        self.assertEqual(other.read_text(), "other mod")
        self.assertEqual(untracked.read_text(), "keep")
        self.assertEqual((self.game / "data.win").read_text(), "untouched original data")
        self.assertTrue(other.parent.is_dir())

    def configured_loader(self, mods, post):
        loader = self.root / 'standalone loader'
        self.put(loader, 'GMLoader.exe', 'fixture')
        self.put(loader, 'GMLoader.ini', '\n'.join((
            'AutoGameStart=true', 'GameData=' + (self.game / 'data.win').as_posix(),
            'ModsDirectory=' + mods.as_posix(), 'ImportPostCSX=' + post.as_posix(),
        )))
        return loader

    def split_installation(self, game, paths):
        # Reproduce the old v2 pair without keeping a split deployment API.
        for dest in (deployment.installation_paths(game), paths):
            names = []
            for file in self.package.rglob('*'):
                relative = file.relative_to(self.package).as_posix()
                if not file.is_file():
                    continue
                if dest == paths and '/fonts/' in relative or dest != paths and relative == deployment.ENTRY:
                    continue
                self.put(deployment.checked_path(dest, relative).parent, file.name, file.read_text())
                names.append(relative)
            deployment.write_manifest(dest, names, "complete")
        manifest = deployment.checked_path(paths, deployment.MANIFEST)
        record = json.loads(manifest.read_text())
        record['runtime_directory'] = os.path.relpath(game, paths.mods)
        manifest.write_text(json.dumps(record))

    def test_standalone_install_and_uninstall_follow_independent_inputs_without_steam(self):
        mods, post = self.root / 'shared assets', self.root / 'scripts/post'
        loader = self.configured_loader(mods, post)
        companion = self.put(post, 'better_mousewheel.csx', 'keep companion')
        ini = loader / 'GMLoader.ini'
        original = ini.read_bytes()
        from test_gmloader import SUCCESS

        def execute(command, **kwargs):
            self.assertEqual(command, [str(loader / 'GMLoader.exe')])
            self.assertEqual(kwargs['cwd'], loader)
            self.assertIn('AutoGameStart=false', ini.read_text())
            self.assertTrue((post / 'better_fonts.csx').is_file())
            self.assertTrue((mods / 'BetterFonts/fonts/old.ttf').is_file())
            self.assertFalse((self.game / 'mods').exists())
            return SimpleNamespace(stdout=SUCCESS, stderr='', returncode=0)

        with patch.dict(os.environ, {'GAME_DIR': ''}), \
             patch.object(sys, 'argv', ['install.py', '--loader-dir', str(loader)]), \
             patch('tools.install.PACKAGE', self.package), \
             patch('tools.game.gmloader.game_directory', side_effect=AssertionError('Steam not needed')), \
             patch('tools.game.gmloader.subprocess.run', side_effect=execute), patch('builtins.print'):
            install.main()
        self.assertEqual(ini.read_bytes(), original)
        self.assertFalse((self.game / deployment.ENTRY).exists())
        record = json.loads((mods / 'BetterFonts/install-manifest.json').read_text())
        self.assertIn(self.font, record['files'])
        self.assertIn(deployment.ENTRY, record['files'])
        self.assertNotIn('runtime_directory', record)
        (loader / 'GMLoader.exe').unlink()
        (self.game / 'data.win').unlink()
        with patch.dict(os.environ, {'GAME_DIR': ''}), \
             patch.object(sys, 'argv', ['uninstall.py', '--loader-dir', str(loader)]), \
             patch('builtins.print'):
            uninstall_cli.main()
            uninstall_cli.main()
        self.assertFalse((post / 'better_fonts.csx').exists())
        self.assertFalse((self.game / self.font).exists())
        self.assertFalse((mods / 'BetterFonts/install-manifest.json').exists())
        self.assertEqual(companion.read_text(), 'keep companion')

    def test_shared_runtime_mods_and_separate_post_keep_one_complete_manifest(self):
        mods, post = self.game / 'mods', self.root / 'scripts/post'
        loader = self.configured_loader(mods, post)
        with patch.dict(os.environ, {'GAME_DIR': ''}), \
             patch.object(sys, 'argv', ['install.py', '--loader-dir', str(loader)]), \
             patch('tools.install.PACKAGE', self.package), patch('tools.install.run_gmloader'), \
             patch('builtins.print'):
            install.main()
        record = json.loads((self.game / deployment.MANIFEST).read_text())
        self.assertIn(self.font, record['files'])
        self.assertIn(deployment.ENTRY, record['files'])
        self.assertFalse((self.game / deployment.ENTRY).exists())
        with patch.dict(os.environ, {'GAME_DIR': ''}), \
             patch.object(sys, 'argv', ['uninstall.py', '--loader-dir', str(loader)]), patch('builtins.print'):
            uninstall_cli.main()
        self.assertFalse((post / 'better_fonts.csx').exists())
        self.assertFalse((self.game / self.font).exists())

    def test_changed_post_config_or_damaged_runtime_manifest_stops_all_deletion(self):
        mods, post = self.root / 'shared assets', self.root / 'scripts/post'
        paths = deployment.InstallationPaths(mods, post)
        loader = self.configured_loader(mods, post)
        self.split_installation(self.game, paths)
        ini = loader / 'GMLoader.ini'
        original = ini.read_text()
        for broken in ('post-config', 'runtime-manifest'):
            with self.subTest(broken=broken):
                if broken == 'post-config':
                    ini.write_text(original.replace(post.as_posix(), (self.root / 'elsewhere').as_posix()))
                else:
                    ini.write_text(original)
                    (self.game / deployment.MANIFEST).write_text('{damaged')
                with patch.dict(os.environ, {'GAME_DIR': ''}), \
                     patch.object(sys, 'argv', ['uninstall.py', '--loader-dir', str(loader)]), \
                     patch('sys.stderr'), self.assertRaises(SystemExit):
                    uninstall_cli.main()
                self.assertTrue((post / 'better_fonts.csx').is_file())
                self.assertTrue((self.game / self.font).is_file())

    def test_linked_custom_post_is_rejected_before_deploying_runtime(self):
        actual = self.root / 'actual post'
        actual.mkdir()
        linked = self.root / 'linked post'
        try:
            os.symlink(actual, linked, target_is_directory=True)
        except OSError as error:
            self.skipTest(f'Symlinks unavailable: {error}')
        loader = self.configured_loader(self.root / 'shared assets', linked)
        with patch.dict(os.environ, {'GAME_DIR': ''}), \
             patch.object(sys, 'argv', ['install.py', '--loader-dir', str(loader)]), \
             patch('tools.install.PACKAGE', self.package), patch('tools.install.run_gmloader') as compile_game, \
             patch('sys.stderr'), patch('builtins.print'), self.assertRaises(SystemExit):
            install.main()
        compile_game.assert_not_called()
        self.assertFalse((self.game / self.font).exists())
        self.assertFalse((actual / 'better_fonts.csx').exists())

    def test_separate_loader_inputs_and_runtime_resources_are_both_uninstallable(self):
        loader = self.game / 'mod-tools'
        self.put(loader, 'GMLoader.exe', 'fixture')
        self.put(loader, 'GMLoader.ini', 'AutoGameStart=false\nGameData=../data.win\n')
        other = self.put(loader, 'mods/csx/post/other.csx', 'other mod')
        self.split_installation(self.game, deployment.installation_paths(loader))
        self.assertTrue((self.game / self.font).is_file())
        self.assertFalse((loader / self.font).exists())
        self.assertTrue((loader / deployment.ENTRY).is_file())
        with patch.object(sys, 'argv', ['uninstall.py', '--game-dir', str(self.game), '--loader-dir', str(loader)]), patch('builtins.print'):
            uninstall_cli.main()
        self.assertFalse((loader / deployment.ENTRY).exists())
        self.assertFalse((self.game / self.font).exists())
        self.assertEqual(other.read_text(), 'other mod')
        self.assertTrue((loader / 'GMLoader.exe').exists())

    def test_separate_loader_conflict_is_detected_before_replacing_runtime(self):
        install.install(self.game, self.package)
        loader = self.game / 'mod-tools'
        (self.game / 'GMLoader.exe').unlink()
        self.put(loader, 'GMLoader.exe', 'fixture')
        self.put(loader, 'GMLoader.ini', 'AutoGameStart=false\nGameData=../data.win\n')
        self.put(loader, deployment.ENTRY, 'untracked user file')
        with patch.object(sys, 'argv', ['install.py', '--game-dir', str(self.game)]), \
             patch('tools.install.PACKAGE', self.package), \
             patch('tools.install.run_gmloader') as compile_game, patch('sys.stderr'), patch('builtins.print'):
            with self.assertRaises(SystemExit) as error:
                install.main()
        self.assertEqual(error.exception.code, 1)
        compile_game.assert_not_called()
        self.assertEqual((loader / deployment.ENTRY).read_text(), 'untracked user file')
        self.assertTrue((self.game / self.font).is_file())

    def test_upgrade_migrates_only_the_paired_runtime_after_success(self):
        loader = self.game / 'GMLoader'
        vm = self.game / 'VM'
        self.put(vm, 'data.win', 'original')
        self.put(loader, 'GMLoader.exe')
        self.put(loader, 'GMLoader.ini', 'AutoGameStart=false\nGameData=../VM/data.win\nModsDirectory=mods\n')
        self.split_installation(vm, deployment.installation_paths(loader))
        previous = (loader / deployment.MANIFEST).read_bytes()
        note = self.put(vm, deployment.PRIVATE + '/note.txt', 'keep')
        self.put(self.package, deployment.PRIVATE + '/runtime.gml', 'updated')
        with patch.object(sys, 'argv', ['install.py', '--game-dir', str(self.game), '--loader-dir', str(loader)]), \
             patch('tools.install.PACKAGE', self.package), patch('tools.install.run_gmloader') as compile_game, \
             patch('sys.stderr'), patch('builtins.print'):
            compile_game.side_effect = RuntimeError('compiler failed')
            with self.assertRaises(SystemExit):
                install.main()
            self.assertEqual((loader / deployment.MANIFEST).read_bytes(), previous)
            self.assertEqual((loader / deployment.PRIVATE / 'runtime.gml').read_text(), 'test')
            self.assertTrue((vm / self.font).exists())
            self.assertFalse((loader / self.font).exists())
            compile_game.side_effect = None
            install.main()
            self.assertFalse((vm / deployment.MANIFEST).exists())
            self.assertFalse((vm / self.font).exists())
            self.assertTrue((loader / self.font).exists())
            self.assertEqual(note.read_text(), 'keep')
            # Once migrated, even an unrelated manifest beside GameData is off limits.
            independent = self.put(vm, deployment.MANIFEST, 'unrelated')
            install.main()
            with patch.object(sys, 'argv', ['uninstall.py', '--game-dir', str(self.game), '--loader-dir', str(loader)]):
                uninstall_cli.main()
            self.assertEqual(independent.read_text(), 'unrelated')
            self.assertFalse((loader / deployment.PRIVATE).exists())

    def test_vm_and_loader_manifests_remain_uninstallable_after_moving_game(self):
        vm, loader = self.game / 'VM', self.game / 'mod-tools'
        self.put(vm, 'data.win', 'original vm')
        # The loader executable may have been removed; ownership alone is enough.
        loader.mkdir(exist_ok=True)
        self.split_installation(vm, deployment.installation_paths(loader))
        (self.game / 'GMLoader.ini').unlink()
        (self.game / 'GMLoader.exe').unlink()
        moved = self.root / 'moved'
        self.assertTrue(self.game.resolve().is_relative_to(self.root))
        self.assertTrue(moved.resolve().is_relative_to(self.root))
        self.game.rename(moved)
        with patch.object(sys, 'argv', ['uninstall.py', '--game-dir', str(moved)]), patch('builtins.print'):
            uninstall_cli.main()
        self.assertFalse((moved / 'VM' / self.font).exists())
        self.assertFalse((moved / 'mod-tools' / deployment.ENTRY).exists())
        self.assertEqual((moved / 'VM/data.win').read_text(), 'original vm')

    def test_incomplete_package_does_not_remove_previous_installation(self):
        install.install(self.game, self.package)
        (self.package / self.font).unlink()
        with self.assertRaisesRegex(ValueError, "missing a configured font"):
            install.install(self.game, self.package)
        self.assertTrue((self.game / self.font).is_file())
        self.assertTrue((self.game / deployment.MANIFEST).is_file())

    def test_missing_default_does_not_remove_previous_installation(self):
        install.install(self.game, self.package)
        self.put(self.package, deployment.PRIVATE + "/font-config.json",
                 json.dumps({"languages": {"chinese_simplified": {"font": self.font}}}))
        with self.assertRaisesRegex(ValueError, "default font configuration"):
            install.install(self.game, self.package)
        self.assertTrue((self.game / self.font).is_file())
        self.assertEqual(json.loads((self.game / deployment.MANIFEST).read_text())["state"], "complete")

    def test_uninstall_without_manifest_includes_default_font(self):
        default_font = deployment.PRIVATE + "/fonts/default.ttf"
        self.put(self.package, default_font)
        self.put(self.package, deployment.PRIVATE + "/font-config.json", json.dumps({
            "languages": {"chinese_simplified": {"font": self.font}},
            "default": {"font": default_font},
        }))
        install.install(self.game, self.package)
        (self.game / deployment.MANIFEST).unlink()
        self.assertEqual(deployment.uninstall(self.game), 6)
        self.assertFalse((self.game / default_font).exists())
        self.assertFalse((self.game / self.font).exists())

    def test_old_directory_upgrade_with_and_without_manifest(self):
        for recorded in (True, False):
            with self.subTest(manifest=recorded):
                game = self.root / ("recorded" if recorded else "unrecorded")
                old = deployment.OLD_PRIVATE
                self.put(game, "data.win", "original data")
                entry = self.put(game, deployment.ENTRY,
                                 '// [better-fonts] gml_GlobalScript_better_fonts')
                self.put(game, old + "/runtime.gml",
                         "function bf_settings() {}\nfunction bf_apply_font_config() {}")
                self.put(game, old + "/outline.bin")
                self.put(game, old + "/font-config.json", json.dumps(
                    {"languages": {"test": {"font": old + "/fonts/old.ttf"}}}))
                self.put(game, old + "/fonts/old.ttf")
                note = self.put(game, old + "/user-note.txt", "keep")
                if recorded:
                    self.put(game, old + "/install-manifest.json", json.dumps({
                        "schema_version": 1, "state": "complete",
                        "files": [deployment.ENTRY, old + "/runtime.gml", old + "/outline.bin",
                                  old + "/font-config.json", old + "/fonts/old.ttf"]}))
                self.assertEqual(install.install(game, self.package), 5)
                self.assertTrue(entry.exists())
                self.assertTrue((game / self.font).exists())
                for relative in ("runtime.gml", "outline.bin", "font-config.json",
                                 "fonts/old.ttf", "install-manifest.json"):
                    self.assertFalse((game / old / relative).exists())
                self.assertEqual(note.read_text(), "keep")
                self.assertEqual(deployment.uninstall(game), 5)
                self.assertEqual((game / "data.win").read_text(), "original data")

    def test_missing_shader_does_not_remove_previous_installation(self):
        install.install(self.game, self.package)
        for shader in ("outline.bin",):
            with self.subTest(shader=shader):
                source = self.package / deployment.PRIVATE / shader
                content = source.read_bytes()
                source.unlink()
                with self.assertRaisesRegex(ValueError, "incomplete"):
                    install.install(self.game, self.package)
                self.assertTrue((self.game / self.font).is_file())
                self.assertTrue((self.game / deployment.PRIVATE / shader).is_file())
                source.write_bytes(content)

    def test_native_font_upgrade_removes_obsolete_bitmap_shader(self):
        obsolete = self.put(self.package, deployment.PRIVATE + "/bitmap.bin")
        install.install(self.game, self.package)
        obsolete.unlink()
        install.install(self.game, self.package)
        self.assertFalse((self.game / deployment.PRIVATE / "bitmap.bin").exists())
        self.assertTrue((self.game / deployment.PRIVATE / "outline.bin").is_file())

    def test_untracked_collision_is_not_overwritten(self):
        target = self.put(self.game, self.font, "unowned")
        with self.assertRaisesRegex(ValueError, "untracked file"):
            install.install(self.game, self.package)
        self.assertEqual(target.read_text(), "unowned")
        self.assertFalse((self.game / deployment.MANIFEST).exists())

    def test_copy_failure_cleans_partial_installation(self):
        actual_copy = shutil.copy2
        calls = 0

        def fail_after_one(source, target):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("simulated copy failure")
            return actual_copy(source, target)

        with patch("tools.install.shutil.copy2", side_effect=fail_after_one):
            with self.assertRaisesRegex(OSError, "simulated copy failure"):
                install.install(self.game, self.package)
        self.assertFalse((self.game / deployment.MANIFEST).exists())
        self.assertFalse((self.game / deployment.ENTRY).exists())
        self.assertFalse((self.game / deployment.PRIVATE).exists())

    def test_pending_installation_from_crash_can_be_removed(self):
        files = [deployment.ENTRY, self.font]
        deployment.write_manifest(self.game, files, "installing")
        self.put(self.game, deployment.ENTRY)
        self.assertEqual(deployment.uninstall(self.game), 1)
        self.assertFalse((self.game / deployment.MANIFEST).exists())

    def test_interrupted_manifest_write_leaves_no_untracked_temporary_file(self):
        self.put(self.game, deployment.PENDING, '{"unfinished')
        self.assertEqual(deployment.uninstall(self.game), 0)
        self.assertFalse((self.game / deployment.PRIVATE).exists())

    def test_missing_loader_fallback_recovers_nested_interrupted_installation(self):
        (self.game / 'GMLoader.ini').unlink()
        (self.game / 'GMLoader.exe').unlink()
        nested = self.game / 'tools/patching/assets'
        pending = self.put(nested, 'BetterFonts/install-manifest.json.tmp', '{unfinished')
        other = self.put(nested, 'other-mod/user-note.txt', 'keep')
        with patch.object(sys, 'argv', ['uninstall.py', '--game-dir', str(self.game)]), patch('builtins.print'):
            uninstall_cli.main()
        self.assertFalse(pending.exists())
        self.assertEqual(other.read_text(), 'keep')

    def test_permission_failure_keeps_manifest_for_retry(self):
        install.install(self.game, self.package)
        actual_unlink = Path.unlink

        def deny_font(path, *args, **kwargs):
            if path == self.game / self.font:
                raise PermissionError("file is busy")
            return actual_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", deny_font):
            with self.assertRaises(PermissionError):
                deployment.uninstall(self.game)
        self.assertTrue((self.game / deployment.MANIFEST).is_file())
        deployment.uninstall(self.game)
        self.assertFalse((self.game / self.font).exists())

    def test_failed_uninstall_stops_install_before_copying(self):
        install.install(self.game, self.package)
        with patch("tools.install.uninstall", side_effect=PermissionError("file is busy")), \
             patch("tools.install.shutil.copy2") as copy:
            with self.assertRaises(PermissionError):
                install.install(self.game, self.package)
        copy.assert_not_called()

    def test_original_embedded_layout_only_removes_known_shared_files(self):
        self.put(self.game, deployment.ENTRY,
                 '// [better-fonts] gml_GlobalScript_better_fonts mods/fonts/NotoSansSC-Regular.ttf')
        self.put(self.game, deployment.LEGACY_FONT)
        self.put(self.game, deployment.LEGACY_LICENSE)
        other = self.put(self.game, "mods/fonts/other.ttf", "keep")
        self.assertEqual(deployment.uninstall(self.game), 3)
        self.assertEqual(other.read_text(), "keep")

    def test_damaged_or_unsafe_manifest_fails_before_any_deletion(self):
        installed = self.put(self.game, deployment.ENTRY, "keep")
        for files in ([deployment.ENTRY, "data.win"],
                      [deployment.ENTRY, "mods/BetterFonts/../../data.win"],
                      [deployment.ENTRY, "mods/BetterFonts/file:stream"],
                      [deployment.ENTRY, deployment.MANIFEST]):
            with self.subTest(files=files):
                self.put(self.game, deployment.MANIFEST, json.dumps(
                    {"schema_version": 1, "state": "complete", "files": files}))
                with self.assertRaises(ValueError):
                    deployment.uninstall(self.game)
                self.assertEqual(installed.read_text(), "keep")
        self.put(self.game, deployment.MANIFEST, "{unfinished")
        with self.assertRaises(ValueError):
            install.install(self.game, self.package)
        self.assertEqual(installed.read_text(), "keep")

    def test_linked_private_directory_is_rejected(self):
        outside = self.root / "other-mod"
        outside.mkdir()
        sentinel = self.put(outside, "runtime.gml", "keep")
        link = self.game / deployment.PRIVATE
        link.parent.mkdir(exist_ok=True)
        try:
            os.symlink(outside, link, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Symlinks unavailable: {error}")
        try:
            with self.assertRaisesRegex(ValueError, "link"):
                install.install(self.game, self.package)
            with self.assertRaisesRegex(ValueError, "link"):
                deployment.uninstall(self.game)
            self.assertEqual(sentinel.read_text(), "keep")
        finally:
            link.unlink()

    def test_legacy_layout_migration_preserves_unrelated_files(self):
        for source in self.package.rglob("*"):
            if source.is_file() and source.name not in ("outline.bin", "bitmap.bin"):
                self.put(self.game, source.relative_to(self.package), source.read_text())
        self.put(self.game, deployment.PRIVATE + "/font-config.json",
                 json.dumps({"languages": {"old": {"font": self.font}}}))
        other = self.put(self.game, deployment.PRIVATE + "/fonts/unrelated.ttf", "keep")
        license_file = self.put(self.game, deployment.PRIVATE + "/fonts/OFL.txt")
        self.assertEqual(deployment.uninstall(self.game), 5)
        self.assertFalse(license_file.exists())
        self.assertEqual(other.read_text(), "keep")
        self.assertEqual(deployment.uninstall(self.game), 0)

    def test_legacy_layout_with_missing_entry_can_still_be_recognized(self):
        for source in self.package.rglob("*"):
            if (source.is_file() and source.name not in ("outline.bin", "bitmap.bin")
                    and source.relative_to(self.package).as_posix() != deployment.ENTRY):
                self.put(self.game, source.relative_to(self.package), source.read_text())
        self.put(self.game, deployment.PRIVATE + "/runtime.gml",
                 "function bf_settings() {}\nfunction bf_apply_font_config() {}")
        self.assertEqual(deployment.uninstall(self.game), 3)
        self.assertFalse((self.game / deployment.PRIVATE).exists())


if __name__ == "__main__":
    unittest.main()

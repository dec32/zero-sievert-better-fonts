"""Install/uninstall safety and recovery checks using disposable game folders."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import install
from tools import uninstall
class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="better-fonts-install-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.game = self.root / "game"
        self.game.mkdir()
        self.put(self.game, "data.win", "untouched original data")
        self.package = self.root / "package"
        self.font = uninstall.PRIVATE + "/fonts/old.ttf"
        self.make_package(self.font)

    def put(self, base, relative, content="test"):
        path = base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def make_package(self, font):
        self.put(self.package, uninstall.ENTRY,
                 '// [better-fonts] gml_GlobalScript_better_fonts')
        self.put(self.package, uninstall.PRIVATE + "/runtime.gml")
        self.put(self.package, uninstall.PRIVATE + "/outline.bin")
        self.put(self.package, uninstall.PRIVATE + "/font-config.json",
                 json.dumps({"languages": {"chinese_simplified": {"font": font}}, "default": {"font": font}}))
        self.put(self.package, font)

    def test_command_preflights_loader_then_installs_and_compiles(self):
        events = []
        with patch.object(sys, 'argv', ['install.py']), \
             patch('tools.install.game_directory', return_value=self.game), \
             patch('tools.install.preflight_gmloader', side_effect=lambda game: events.append('preflight')), \
             patch('tools.install.install', side_effect=lambda game: events.append('install') or 6), \
             patch('tools.install.run_gmloader', side_effect=lambda game: events.append('compile')), \
             patch('builtins.print'):
            install.main()
        self.assertEqual(events, ['preflight', 'install', 'compile'])

    def test_command_does_not_install_when_loader_is_missing(self):
        with patch.object(sys, 'argv', ['install.py']), \
             patch('tools.install.game_directory', return_value=self.game), \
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
             patch('tools.install.game_directory', return_value=self.game), \
             patch('tools.install.preflight_gmloader'), patch('tools.install.install', return_value=6), \
             patch('tools.install.run_gmloader', side_effect=RuntimeError('script failed')), \
             patch('builtins.print'), patch('sys.stderr'):
            with self.assertRaises(SystemExit) as error:
                install.main()
        self.assertEqual(error.exception.code, 1)

    def test_upgrade_removes_previous_paths_and_uninstall_is_repeatable(self):
        other = self.put(self.game, "mods/csx/post/other.csx", "other mod")
        untracked = self.put(self.game, uninstall.PRIVATE + "/user-note.txt", "keep")
        install.install(self.game, self.package)
        manifest = self.game / uninstall.MANIFEST
        self.assertEqual(json.loads(manifest.read_text())["state"], "complete")
        (self.package / self.font).unlink()
        replacement = uninstall.PRIVATE + "/fonts/new.ttf"
        self.make_package(replacement)
        install.install(self.game, self.package)
        self.assertFalse((self.game / self.font).exists())
        self.assertTrue((self.game / replacement).exists())
        (self.game / replacement).unlink()  # Missing installed files are normal.
        self.assertEqual(uninstall.uninstall(self.game), 4)
        self.assertEqual(uninstall.uninstall(self.game), 0)
        self.assertEqual(other.read_text(), "other mod")
        self.assertEqual(untracked.read_text(), "keep")
        self.assertEqual((self.game / "data.win").read_text(), "untouched original data")
        self.assertTrue(other.parent.is_dir())

    def test_incomplete_package_does_not_remove_previous_installation(self):
        install.install(self.game, self.package)
        (self.package / self.font).unlink()
        with self.assertRaisesRegex(ValueError, "missing a configured font"):
            install.install(self.game, self.package)
        self.assertTrue((self.game / self.font).is_file())
        self.assertTrue((self.game / uninstall.MANIFEST).is_file())

    def test_missing_default_does_not_remove_previous_installation(self):
        install.install(self.game, self.package)
        self.put(self.package, uninstall.PRIVATE + "/font-config.json",
                 json.dumps({"languages": {"chinese_simplified": {"font": self.font}}}))
        with self.assertRaisesRegex(ValueError, "default font configuration"):
            install.install(self.game, self.package)
        self.assertTrue((self.game / self.font).is_file())
        self.assertEqual(json.loads((self.game / uninstall.MANIFEST).read_text())["state"], "complete")

    def test_uninstall_without_manifest_includes_default_font(self):
        default_font = uninstall.PRIVATE + "/fonts/default.ttf"
        self.put(self.package, default_font)
        self.put(self.package, uninstall.PRIVATE + "/font-config.json", json.dumps({
            "languages": {"chinese_simplified": {"font": self.font}},
            "default": {"font": default_font},
        }))
        install.install(self.game, self.package)
        (self.game / uninstall.MANIFEST).unlink()
        self.assertEqual(uninstall.uninstall(self.game), 6)
        self.assertFalse((self.game / default_font).exists())
        self.assertFalse((self.game / self.font).exists())

    def test_package_instructions_do_not_own_game_root_files(self):
        self.put(self.package, "INSTALL.md", "package instructions")
        existing = self.put(self.game, "INSTALL.md", "another project's instructions")
        self.assertEqual(install.install(self.game, self.package), 5)
        self.assertNotIn("INSTALL.md", uninstall.previous_files(self.game))
        self.assertEqual(uninstall.uninstall(self.game), 5)
        self.assertEqual(existing.read_text(), "another project's instructions")

    def test_old_directory_upgrade_with_and_without_manifest(self):
        for recorded in (True, False):
            with self.subTest(manifest=recorded):
                game = self.root / ("recorded" if recorded else "unrecorded")
                old = uninstall.OLD_PRIVATE
                self.put(game, "data.win", "original data")
                entry = self.put(game, uninstall.ENTRY,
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
                        "files": [uninstall.ENTRY, old + "/runtime.gml", old + "/outline.bin",
                                  old + "/font-config.json", old + "/fonts/old.ttf"]}))
                self.assertEqual(install.install(game, self.package), 5)
                self.assertTrue(entry.exists())
                self.assertTrue((game / self.font).exists())
                for relative in ("runtime.gml", "outline.bin", "font-config.json",
                                 "fonts/old.ttf", "install-manifest.json"):
                    self.assertFalse((game / old / relative).exists())
                self.assertEqual(note.read_text(), "keep")
                self.assertEqual(uninstall.uninstall(game), 5)
                self.assertEqual((game / "data.win").read_text(), "original data")

    def test_missing_shader_does_not_remove_previous_installation(self):
        install.install(self.game, self.package)
        for shader in ("outline.bin",):
            with self.subTest(shader=shader):
                source = self.package / uninstall.PRIVATE / shader
                content = source.read_bytes()
                source.unlink()
                with self.assertRaisesRegex(ValueError, "incomplete"):
                    install.install(self.game, self.package)
                self.assertTrue((self.game / self.font).is_file())
                self.assertTrue((self.game / uninstall.PRIVATE / shader).is_file())
                source.write_bytes(content)

    def test_native_font_upgrade_removes_obsolete_bitmap_shader(self):
        obsolete = self.put(self.package, uninstall.PRIVATE + "/bitmap.bin")
        install.install(self.game, self.package)
        obsolete.unlink()
        install.install(self.game, self.package)
        self.assertFalse((self.game / uninstall.PRIVATE / "bitmap.bin").exists())
        self.assertTrue((self.game / uninstall.PRIVATE / "outline.bin").is_file())

    def test_untracked_collision_is_not_overwritten(self):
        target = self.put(self.game, self.font, "unowned")
        with self.assertRaisesRegex(ValueError, "untracked file"):
            install.install(self.game, self.package)
        self.assertEqual(target.read_text(), "unowned")
        self.assertFalse((self.game / uninstall.MANIFEST).exists())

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
        self.assertFalse((self.game / uninstall.MANIFEST).exists())
        self.assertFalse((self.game / uninstall.ENTRY).exists())
        self.assertFalse((self.game / uninstall.PRIVATE).exists())

    def test_pending_installation_from_crash_can_be_removed(self):
        files = [uninstall.ENTRY, self.font]
        uninstall.write_manifest(self.game, files, "installing")
        self.put(self.game, uninstall.ENTRY)
        self.assertEqual(uninstall.uninstall(self.game), 1)
        self.assertFalse((self.game / uninstall.MANIFEST).exists())

    def test_interrupted_manifest_write_leaves_no_untracked_temporary_file(self):
        self.put(self.game, uninstall.PENDING, '{"unfinished')
        self.assertEqual(uninstall.uninstall(self.game), 0)
        self.assertFalse((self.game / uninstall.PRIVATE).exists())

    def test_permission_failure_keeps_manifest_for_retry(self):
        install.install(self.game, self.package)
        actual_unlink = Path.unlink

        def deny_font(path, *args, **kwargs):
            if path == self.game / self.font:
                raise PermissionError("file is busy")
            return actual_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", deny_font):
            with self.assertRaises(PermissionError):
                uninstall.uninstall(self.game)
        self.assertTrue((self.game / uninstall.MANIFEST).is_file())
        uninstall.uninstall(self.game)
        self.assertFalse((self.game / self.font).exists())

    def test_failed_uninstall_stops_install_before_copying(self):
        install.install(self.game, self.package)
        with patch("tools.install.uninstall", side_effect=PermissionError("file is busy")), \
             patch("tools.install.shutil.copy2") as copy:
            with self.assertRaises(PermissionError):
                install.install(self.game, self.package)
        copy.assert_not_called()

    def test_original_embedded_layout_only_removes_known_shared_files(self):
        self.put(self.game, uninstall.ENTRY,
                 '// [better-fonts] gml_GlobalScript_better_fonts mods/fonts/NotoSansSC-Regular.ttf')
        self.put(self.game, uninstall.LEGACY_FONT)
        self.put(self.game, uninstall.LEGACY_LICENSE)
        other = self.put(self.game, "mods/fonts/other.ttf", "keep")
        self.assertEqual(uninstall.uninstall(self.game), 3)
        self.assertEqual(other.read_text(), "keep")

    def test_damaged_or_unsafe_manifest_fails_before_any_deletion(self):
        installed = self.put(self.game, uninstall.ENTRY, "keep")
        for files in ([uninstall.ENTRY, "data.win"],
                      [uninstall.ENTRY, "mods/BetterFonts/../../data.win"],
                      [uninstall.ENTRY, "mods/BetterFonts/file:stream"],
                      [uninstall.ENTRY, uninstall.MANIFEST]):
            with self.subTest(files=files):
                self.put(self.game, uninstall.MANIFEST, json.dumps(
                    {"schema_version": 1, "state": "complete", "files": files}))
                with self.assertRaises(ValueError):
                    uninstall.uninstall(self.game)
                self.assertEqual(installed.read_text(), "keep")
        self.put(self.game, uninstall.MANIFEST, "{unfinished")
        with self.assertRaises(ValueError):
            install.install(self.game, self.package)
        self.assertEqual(installed.read_text(), "keep")

    def test_linked_private_directory_is_rejected(self):
        outside = self.root / "other-mod"
        outside.mkdir()
        sentinel = self.put(outside, "runtime.gml", "keep")
        link = self.game / uninstall.PRIVATE
        link.parent.mkdir(exist_ok=True)
        try:
            os.symlink(outside, link, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Symlinks unavailable: {error}")
        try:
            with self.assertRaisesRegex(ValueError, "link"):
                install.install(self.game, self.package)
            with self.assertRaisesRegex(ValueError, "link"):
                uninstall.uninstall(self.game)
            self.assertEqual(sentinel.read_text(), "keep")
        finally:
            link.unlink()

    def test_legacy_layout_migration_preserves_unrelated_files(self):
        for source in self.package.rglob("*"):
            if source.is_file() and source.name not in ("outline.bin", "bitmap.bin"):
                self.put(self.game, source.relative_to(self.package), source.read_text())
        self.put(self.game, uninstall.PRIVATE + "/font-config.json",
                 json.dumps({"languages": {"old": {"font": self.font}}}))
        other = self.put(self.game, uninstall.PRIVATE + "/fonts/unrelated.ttf", "keep")
        license_file = self.put(self.game, uninstall.PRIVATE + "/fonts/OFL.txt")
        self.assertEqual(uninstall.uninstall(self.game), 5)
        self.assertFalse(license_file.exists())
        self.assertEqual(other.read_text(), "keep")
        self.assertEqual(uninstall.uninstall(self.game), 0)

    def test_legacy_layout_with_missing_entry_can_still_be_recognized(self):
        for source in self.package.rglob("*"):
            if (source.is_file() and source.name not in ("outline.bin", "bitmap.bin")
                    and source.relative_to(self.package).as_posix() != uninstall.ENTRY):
                self.put(self.game, source.relative_to(self.package), source.read_text())
        self.put(self.game, uninstall.PRIVATE + "/runtime.gml",
                 "function bf_settings() {}\nfunction bf_apply_font_config() {}")
        self.assertEqual(uninstall.uninstall(self.game), 3)
        self.assertFalse((self.game / uninstall.PRIVATE).exists())


if __name__ == "__main__":
    unittest.main()

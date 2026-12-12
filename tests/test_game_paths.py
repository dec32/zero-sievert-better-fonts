"""Steam discovery must honor overrides and never choose an ambiguous target."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.game import paths as game_paths


class GamePathTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="better-fonts-paths-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.steam = self.base / "Steam"
        (self.steam / "steamapps").mkdir(parents=True)
        self.env_patch = patch.dict(os.environ, {"GAME_DIR": ""})
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)
        self.roots_patch = patch("tools.game.paths._steam_roots", return_value=[self.steam])
        self.roots_patch.start()
        self.addCleanup(self.roots_patch.stop)

    def game(self, library, folder="ZERO Sievert", appid="1782120"):
        apps = library / "steamapps"
        apps.mkdir(parents=True, exist_ok=True)
        (apps / "appmanifest_1782120.acf").write_text(
            '"AppState" { "appid" "' + appid + '" "installdir" "' + folder + '" }')
        game = apps / "common" / folder
        game.mkdir(parents=True, exist_ok=True)
        (game / "data.win").write_text("sentinel")
        (game / "ZERO Sievert.exe").write_text("sentinel")
        return game.resolve()

    def test_primary_library_and_duplicate_roots_resolve_once(self):
        expected = self.game(self.steam)
        with patch("tools.game.paths._steam_roots", return_value=[self.steam, self.steam]):
            self.assertEqual(game_paths.game_directory(require_data=True), expected)

    def test_secondary_library_supports_modern_and_legacy_vdf(self):
        secondary = self.base / "Another Steam Library"
        expected = self.game(secondary, "Custom Install Name")
        for value in ('{ "path" ' + json.dumps(str(secondary)) + ' "apps" { "1782120" "1" } }',
                      json.dumps(str(secondary))):
            with self.subTest(value=value):
                (self.steam / "steamapps/libraryfolders.vdf").write_text(
                    '// Comment\n"libraryfolders" { "1" ' + value + ' }', encoding="utf-8")
                self.assertEqual(game_paths.game_directory(require_data=True), expected)

    def test_explicit_path_has_priority_over_env_and_discovery(self):
        explicit = self.base / "test-copy"
        explicit.mkdir()
        with patch.dict(os.environ, {"GAME_DIR": "invalid"}), \
             patch("tools.game.paths._steam_games", side_effect=AssertionError("must not discover")):
            self.assertEqual(game_paths.game_directory(str(explicit)), explicit)

    def test_invalid_env_does_not_silently_fall_back_to_real_installation(self):
        self.game(self.steam)
        with patch.dict(os.environ, {"GAME_DIR": str(self.base / "missing")}):
            with self.assertRaisesRegex(ValueError, "Expected an existing"):
                game_paths.game_directory()

    def test_game_dir_environment_selects_a_copy_without_steam_discovery(self):
        selected = self.base / 'selected copy'
        selected.mkdir()
        with patch.dict(os.environ, {'GAME_DIR': str(selected)}), \
             patch('tools.game.paths._steam_games', side_effect=AssertionError('must not discover')):
            self.assertEqual(game_paths.game_directory(), selected)

    def test_multiple_installations_require_explicit_selection(self):
        self.game(self.steam)
        secondary = self.base / "OtherLibrary"
        self.game(secondary)
        (self.steam / "steamapps/libraryfolders.vdf").write_text(
            '"libraryfolders" { "1" { "path" ' + json.dumps(str(secondary)) + ' } }')
        with self.assertRaisesRegex(ValueError, "Multiple ZERO Sievert"):
            game_paths.game_directory()

    def test_wrong_appid_and_incomplete_install_are_not_selected(self):
        game = self.game(self.steam, appid="123")
        with self.assertRaisesRegex(ValueError, "not found"):
            game_paths.game_directory()
        self.game(self.steam)
        (game / "data.win").unlink()
        self.assertEqual(game_paths.game_directory(), game)
        with self.assertRaisesRegex(ValueError, "not found"):
            game_paths.game_directory(require_data=True)

    def test_malformed_library_metadata_is_ignored(self):
        (self.steam / "steamapps/libraryfolders.vdf").write_text('"libraryfolders" { "1" {')
        with self.assertRaisesRegex(ValueError, "not found"):
            game_paths.game_directory()


if __name__ == "__main__":
    unittest.main()

"""Packaging contract: source files stay intact and generated data stays out of src."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import build
from tools.game.profiles import calculate_profile


class PackageTests(unittest.TestCase):
    def setUp(self):
        # Package fixtures mock font construction and do not contain recipes.
        recipe = patch("tools.build.load_recipe", return_value=SimpleNamespace(subset=None))
        recipe.start()
        self.addCleanup(recipe.stop)
        loader = patch("tools.build.validate_windows_font")
        loader.start()
        self.addCleanup(loader.stop)
        version = patch("tools.build.configured_version", return_value="1.0.0-dev.20261212+zs1.5.0")
        version.start()
        self.addCleanup(version.stop)

    def test_commands_import_from_outside_the_repository(self):
        environment = dict(os.environ)
        environment.pop("PYTHONPATH", None)
        with tempfile.TemporaryDirectory() as directory:
            for command in ("build.py", "release.py", "font_candidates.py", "generate_font_config.py",
                            "install.py", "uninstall.py"):
                with self.subTest(command=command):
                    result = subprocess.run([sys.executable, str(ROOT / "tools" / command), "--help"],
                                            cwd=directory, env=environment, capture_output=True,
                                            text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertIn("usage:", result.stdout)

    def test_shared_regional_font_is_packaged_once_and_selected_recipe_is_forwarded(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            game = folder / "game"
            languages = game / "ZS_vanilla/gamedata/languages.json"
            languages.parent.mkdir(parents=True)
            languages.write_text(json.dumps({"data": {"languages": {"english": {}}}}))
            font = folder / "single.otf"
            font.write_bytes(b"test font")
            recipe = folder / "candidate.toml"
            output = folder / "package"
            with patch("tools.build.build_fonts", return_value=dict.fromkeys(("sc", "tc", "jp"), font)) as builder, \
                 patch("tools.build.compile_outline", return_value=b"shader"), \
                 patch("tools.build.calculate_profile", side_effect=lambda _game, _reference, _font,
                       path, script: {"font": path}) as calculator, \
                 patch("tools.build.validate"):
                build.build(game, output, recipe, version="2.0.0-dev.20261213+zs1.5.0")
            self.assertEqual((output / "mods/BetterFonts/VERSION").read_text(), "2.0.0-dev.20261213+zs1.5.0\n")
            with ZipFile(output.with_suffix(".zip")) as archive:
                self.assertEqual(archive.read("VM/mods/BetterFonts/VERSION"), b"2.0.0-dev.20261213+zs1.5.0\n")
            builder.assert_called_once_with(recipe)
            self.assertEqual(list((output / "mods/BetterFonts/fonts").iterdir()),
                             [output / "mods/BetterFonts/fonts/single.otf"])
            config = json.loads((output / "mods/BetterFonts/font-config.json").read_text())
            profiles = {**config["languages"], "default": config["default"]}
            self.assertEqual(len(profiles), 4)
            self.assertEqual({row["font"] for row in profiles.values()},
                             {"mods/BetterFonts/fonts/single.otf"})
            self.assertEqual([call.args[-1] for call in calculator.call_args_list],
                             ["cjk", "cjk", "cjk", "lgc"])

    def test_game_recipe_rejects_missing_or_extra_labels_before_replacing_package(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            languages = folder / "game/ZS_vanilla/gamedata/languages.json"
            languages.parent.mkdir(parents=True)
            languages.write_text(json.dumps({"data": {"languages": {"english": {}}}}))
            output = folder / "package"
            output.mkdir()
            marker = output / "previous"
            marker.write_bytes(b"successful package")
            for labels in (("sc", "tc"), ("sc", "tc", "jp", "kr"), ("regular",)):
                with self.subTest(labels=labels), patch("tools.build.build_fonts",
                        return_value=dict.fromkeys(labels, folder / "font.ttf")):
                    with self.assertRaisesRegex(ValueError, "exactly sc, tc and jp"):
                        build.build(folder / "game", output)
                    self.assertEqual(marker.read_bytes(), b"successful package")

    def test_generated_profile_matches_calibrated_layout(self):
        evidence = json.loads((ROOT / "tests/fixtures/font-baseline-metrics.json").read_text())
        reference = {"font": "silver.ttf", "font_sizes": [13, 15, 18, 27, 36, 68],
                     "font_offset": [{"x": 0, "y": y, "linebreak_height": h}
                                     for y, h in zip([2, 2, 3, 5, 6, 10], [18, 20, 23, 32, 41, 73], strict=True)]}
        with patch("tools.game.profiles.load_font_metrics",
                   side_effect=[evidence["reference"], evidence["custom"]]):
            result = calculate_profile(Path("."), reference, Path("font.ttf"), "font.ttf")
        expected = [8.240937411840427, 9.508773936738955, 11.410528724086747,
                    17.115793086130118, 22.821057448173498, 43.106441846549956]
        for actual, ideal in zip(result["font_sizes"], expected, strict=True):
            self.assertAlmostEqual(actual, ideal, places=12)
        self.assertNotIn("font_raster_sizes", result)
        self.assertNotIn("font_scale", result)
        self.assertEqual(set(result), {"font", "font_sizes", "font_offset", "font_vertical",
                                      "font_ascent", "antialias"})
        build.validate(result)
        self.assertEqual([v["baseline_shift"] for v in result["font_vertical"]],
                         [-2, -2, -2, -4, -5, -9])
        self.assertEqual([v["line_height"] for v in result["font_vertical"]], [19, 22, 27, 40, 53, 100])

    def test_sources_are_copied_and_missing_assets_preserve_previous_build(self):
        source_before = {p.name: p.read_bytes() for p in (ROOT / "src").iterdir()}
        with tempfile.TemporaryDirectory(prefix="better-fonts-package-") as temp:
            base = Path(temp)
            game = base / "game"
            language_file = game / "ZS_vanilla/gamedata/languages.json"
            language_file.parent.mkdir(parents=True)
            language_file.write_text(json.dumps({"data": {"languages": {"chinese_simplified": {}, "english": {}}}}))
            assets = {region: base / f"font-{region}.ttf" for region in ("sc", "tc", "jp")}
            for font in assets.values():
                font.write_bytes(b"test asset")
            output = base / "package"
            with patch("tools.build.build_fonts", return_value=assets) as font_builder, \
                 patch("tools.build.compile_outline", return_value=b"test shader"), \
                 patch("tools.build.calculate_profile", side_effect=lambda _game, _reference, _font,
                       font_path, script: {"font": font_path}), \
                 patch("tools.build.validate"):
                build.build(game, output)
                font_builder.assert_called_once_with(build.DEFAULT_RECIPE)
                first_generated = (output / "mods/BetterFonts/font-config.json").read_bytes()
                generated = json.loads(first_generated)
                self.assertEqual(set(generated), {"languages", "default"})
                self.assertEqual(set(generated["languages"]), {"chinese_simplified", "chinese_traditional", "japanese"})
                rows = [*generated["languages"].values(), generated["default"]]
                self.assertTrue(all("language_id" not in row for row in rows))
                expected_fonts = {f"mods/BetterFonts/fonts/font-{region}.ttf"
                                  for region in ("sc", "tc", "jp")}
                self.assertEqual({row["font"] for row in rows}, expected_fonts)
                self.assertEqual(len(list((output / "mods/BetterFonts/fonts").rglob("*.ttf"))), 3)
                self.assertTrue(all("matcher" not in row for row in rows))
                archive = output.with_name(output.name + ".zip")
                first_archive = archive.read_bytes()
                with ZipFile(archive) as release:
                    files = {"VM/" + p.relative_to(output).as_posix(): p.read_bytes()
                             for p in output.rglob("*") if p.is_file()}
                    self.assertEqual(set(release.namelist()), set(files))
                    self.assertEqual({name.split("/")[0] for name in release.namelist()},
                                     {"VM"})
                    self.assertTrue(all(name.startswith("VM/mods/") for name in release.namelist()))
                    self.assertEqual(release.read("VM/mods/BetterFonts/VERSION"), b"1.0.0-dev.20261212+zs1.5.0\n")
                    self.assertIsNone(release.testzip())
                    for name, content in files.items():
                        self.assertEqual(release.read(name), content)
                    installed = base / "installed game"
                    installed.mkdir()
                    (installed / "data.win").write_bytes(b"native data")
                    release.extractall(installed)
                    self.assertEqual((installed / "data.win").read_bytes(), b"native data")
                    self.assertTrue((installed / "VM/mods/csx/post/better_fonts.csx").is_file())
                    for row in rows:
                        self.assertTrue((installed / "VM" / row["font"]).is_file())
                    self.assertFalse((installed / "mods").exists())
                with patch("tools.build.ZipFile", side_effect=OSError("archive failed")):
                    with self.assertRaisesRegex(OSError, "archive failed"):
                        build.build(game, output)
                self.assertEqual(archive.read_bytes(), first_archive)
                self.assertEqual((output / "mods/BetterFonts/font-config.json").read_bytes(), first_generated)
                for stage in ("compile_outline", "validate_windows_font"):
                    with self.subTest(stage=stage), patch("tools.build." + stage,
                            side_effect=ValueError("package validation failed")):
                        with self.assertRaisesRegex(ValueError, "package validation failed"):
                            build.build(game, output)
                self.assertEqual((output / "mods/BetterFonts/font-config.json").read_bytes(), first_generated)
                self.assertEqual((output / "mods/BetterFonts/outline.bin").read_bytes(), b"test shader")
                self.assertEqual(archive.read_bytes(), first_archive)
                self.assertFalse(output.with_name(output.name + ".zip.staging").exists())
            self.assertEqual((output / "mods/csx/post/better_fonts.csx").read_bytes(),
                             source_before["better_fonts.csx"])
            self.assertEqual((output / "mods/BetterFonts/runtime.gml").read_bytes(),
                             source_before["runtime.gml"])
            self.assertFalse((output / "mods/BetterFonts/config.json").exists())
            self.assertEqual((output / "mods/BetterFonts/outline.bin").read_bytes(), b"test shader")
            self.assertFalse((output / "mods/BetterFonts/bitmap.bin").exists())
            generated = output / "mods/BetterFonts/font-config.json"
            previous = generated.read_bytes()
            with patch("tools.build.build_fonts", side_effect=ValueError("missing font")):
                with self.assertRaisesRegex(ValueError, "missing font"):
                    build.build(game, output)
            self.assertEqual(generated.read_bytes(), previous)
        self.assertEqual({p.name: p.read_bytes() for p in (ROOT / "src").iterdir()}, source_before)


if __name__ == "__main__":
    unittest.main()

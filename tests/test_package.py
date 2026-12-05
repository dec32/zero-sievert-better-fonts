"""Packaging contract: source files stay intact and generated data stays out of src."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build
from generate_font_config import calculate_profile


class PackageTests(unittest.TestCase):
    def test_generated_profile_matches_calibrated_layout(self):
        evidence = json.loads((ROOT / "research/evidence/font-baseline-metrics-2026-12-04.json").read_text())
        reference = {"font": "silver.ttf", "font_sizes": [13, 15, 18, 27, 36, 68],
                     "font_offset": [{"x": 0, "y": y, "linebreak_height": h}
                                     for y, h in zip([2, 2, 3, 5, 6, 10], [18, 20, 23, 32, 41, 73], strict=True)]}
        with patch("generate_font_config.load_font_metrics",
                   side_effect=[evidence["reference"], evidence["custom"]]):
            result = calculate_profile(Path("."), reference, Path("font.ttf"), "test", "font.ttf")
        expected = [8.240937411840427, 9.508773936738955, 11.410528724086747,
                    17.115793086130118, 22.821057448173498, 43.106441846549956]
        for actual, ideal in zip(result["font_sizes"], expected, strict=True):
            self.assertAlmostEqual(actual, ideal, places=12)
        self.assertNotIn("font_raster_sizes", result)
        self.assertNotIn("font_scale", result)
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
            font = base / "font.ttf"
            font.write_bytes(b"test asset")
            output = base / "package"
            with patch("build.cached_font", return_value=(font, "test/400-normal")), \
                 patch("build.compile_outline", return_value=b"test shader"), \
                 patch("build.calculate_profile", return_value={"language_id": "chinese_simplified_modded"}), \
                 patch("build.validate"):
                build.build(game, output)
                first_generated = (output / "mods/BetterFonts/font-config.json").read_bytes()
                archive = output.with_name(output.name + ".zip")
                first_archive = archive.read_bytes()
                with ZipFile(archive) as release:
                    files = {p.relative_to(output).as_posix(): p.read_bytes()
                             for p in output.rglob("*") if p.is_file()}
                    self.assertEqual(set(release.namelist()), set(files))
                    self.assertEqual({name.split("/")[0] for name in release.namelist()},
                                     {"INSTALL.md", "mods"})
                    self.assertIsNone(release.testzip())
                    for name, content in files.items():
                        self.assertEqual(release.read(name), content)
                    self.assertEqual(release.read("INSTALL.md"),
                                     (ROOT / "INSTALL.md").read_bytes())
                with patch("build.ZipFile", side_effect=OSError("archive failed")):
                    with self.assertRaisesRegex(OSError, "archive failed"):
                        build.build(game, output)
                self.assertEqual(archive.read_bytes(), first_archive)
                self.assertEqual((output / "mods/BetterFonts/font-config.json").read_bytes(), first_generated)
                for compiler in ("compile_outline",):
                    with self.subTest(compiler=compiler), patch("build." + compiler,
                            side_effect=ValueError("shader compile failed")):
                        with self.assertRaisesRegex(ValueError, "shader compile failed"):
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
            with patch("build.cached_font", side_effect=ValueError("missing font")):
                with self.assertRaisesRegex(ValueError, "missing font"):
                    build.build(game, output)
            self.assertEqual(generated.read_bytes(), previous)
        self.assertEqual({p.name: p.read_bytes() for p in (ROOT / "src").iterdir()}, source_before)


if __name__ == "__main__":
    unittest.main()

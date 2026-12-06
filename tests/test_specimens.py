"""Protect preview coverage diagnostics, wrapping and publication failures."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageChops
from test_build_fonts import font_bytes

from tools.font_candidates import build
from tools.preview.render import render_previews


class SpecimenTests(unittest.TestCase):
    def test_missing_glyphs_are_reported_and_long_samples_wrap_inside_the_image(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            fonts = folder / "fonts"
            fonts.mkdir()
            (fonts / "test.ttf").write_bytes(font_bytes())
            (fonts / "build.json").write_text(json.dumps({"fonts": {"custom": "test.ttf"}}))
            index = render_previews(fonts, folder / "preview",
                                    {"sizes": [32], "texts": ["H" * 150, "☃"]})
            self.assertIn("U+2603", index.read_text(encoding="utf-8"))
            with Image.open(index.parent / "font-01-32px.png") as image:
                ink = ImageChops.difference(image, Image.new("RGB", image.size, "white")).getbbox()
                self.assertIsNotNone(ink)
                self.assertGreater(image.height, 150)
                self.assertGreater(ink[0], 0)
                self.assertLess(ink[2], image.width)
                self.assertGreater(ink[1], 0)
                self.assertLess(ink[3], image.height)

    def test_failed_preview_keeps_the_previous_fonts_and_preview_together(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / "source.ttf"
            source.write_bytes(font_bytes())
            recipe = folder / "custom.toml"
            recipe.write_text('fonts = { custom = "local" }\n'
                              '[sources.local]\npath = "source.ttf"\n'
                              '[specimen]\nsizes = [0]\n', encoding="utf-8")
            output = folder / "result"
            (output / "fonts").mkdir(parents=True)
            (output / "preview").mkdir()
            (output / "fonts/old.ttf").write_bytes(b"previous font")
            (output / "preview/index.html").write_text("previous preview")
            with patch("tools.fontbuild.builder.CACHE", folder / "cache"):
                with self.assertRaisesRegex(ValueError, "specimen sizes"):
                    build(recipe, output)
            self.assertEqual((output / "fonts/old.ttf").read_bytes(), b"previous font")
            self.assertEqual((output / "preview/index.html").read_text(), "previous preview")

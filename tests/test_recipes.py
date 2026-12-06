"""Protect declarative composition and comparisons across small recipes."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fontTools.ttLib import TTFont
from test_build_fonts import cff_font, font_bytes

from tools.fontbuild.recipe import load_recipe

ROOT = Path(__file__).resolve().parents[1]


class DeclarativeRecipeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for module in ("tools.fontbuild.recipe", "tools.fontbuild.processing", "tools.fontbuild.sources"):
            cache_patch = patch(module + ".CACHE", self.folder / "cache")
            cache_patch.start()
            self.addCleanup(cache_patch.stop)
        (self.folder / "base.ttf").write_bytes(font_bytes())
        (self.folder / "donor.ttf").write_bytes(font_bytes(donor=True))

    def recipe(self, layer="", name="candidate", extra=""):
        path = self.folder / (name + ".toml")
        path.write_text('fonts = { sample = "base" }\n'
                        '[sources.base]\npath = "base.ttf"\n'
                        '[sources.donor]\npath = "donor.ttf"\n'
                        + layer + extra, encoding="utf-8")
        return path

    def test_missing_mode_preserves_base_and_replace_mode_assigns_donor(self):
        for mode, advance in (("missing", 1000), ("replace", 500)):
            path = self.recipe(f'[[overlays]]\nsource = "donor"\nmode = "{mode}"\n')
            assets, description = load_recipe(path).construct()
            with TTFont(assets["sample"]) as font:
                cmap = font.getBestCmap()
                self.assertEqual(font["hmtx"][cmap[ord("H")]][0], advance)
                self.assertIn(ord("á"), cmap)
                self.assertIn(ord("水"), cmap)
                self.assertEqual(font["hhea"].ascent, 880)
            self.assertEqual(description["overlays"][0]["applied_to"], ["sample"])

    def test_ranges_and_manual_fitting_are_applied_to_the_whole_selected_layer(self):
        path = self.recipe('[[overlays]]\nsource = "donor"\ncharacters = ["U+0048"]\n'
                           'fit = "cap-height"\nscale = 0.5\nshift_em = 0.1\n')
        assets, _ = load_recipe(path).construct()
        with TTFont(assets["sample"]) as font:
            cmap = font.getBestCmap()
            glyph = font["glyf"][cmap[ord("H")]]
            self.assertEqual((glyph.yMin, glyph.yMax), (100, 400))
            self.assertEqual(font["hmtx"][cmap[ord("H")]][0], 250)
            self.assertEqual(font["hmtx"][cmap[ord("a")]][0], 1000)
            self.assertNotIn(ord("á"), cmap)

    def test_preview_changes_and_another_recipe_reuse_composition_but_layer_changes_do_not(self):
        layer = '[[overlays]]\nsource = "donor"\ncharacters = "western"\nfit = "cap-height"\n'
        first, _ = load_recipe(self.recipe(layer)).construct()
        clone = self.recipe(layer, name="another", extra='[specimen]\nsizes = [24]\ntexts = ["H"]\n')
        with patch("tools.fontbuild.recipe.fit_overlay", side_effect=AssertionError("fit cache missed")), \
             patch("tools.fontbuild.processing.merge_fonts", side_effect=AssertionError("merge cache missed")):
            repeated, _ = load_recipe(clone).construct()
        self.assertEqual(first, repeated)
        changed, _ = load_recipe(self.recipe(layer + 'scale = 0.95\n')).construct()
        self.assertNotEqual(first["sample"], changed["sample"])
        self.assertNotEqual(first["sample"].read_bytes(), changed["sample"].read_bytes())

    def test_source_axis_override_preserves_the_url_and_other_axes(self):
        path = self.folder / "override.toml"
        path.write_text('fonts = { regular = "saira" }\n[sources.saira.axes]\nwght = 500\n')
        recipe = load_recipe(path)
        self.assertTrue(recipe.sources["saira"]["url"].startswith("https://"))
        self.assertEqual(recipe.sources["saira"]["axes"], {"wght": 500, "wdth": 100})

    def test_western_layer_keeps_private_use_glyphs_and_excludes_han_and_cjk_punctuation(self):
        path = self.folder / "donor.ttf"
        with TTFont(path) as font:
            for table in font["cmap"].tables:
                if table.isUnicode() and table.format != 14:
                    table.cmap.update({0xE0FF: "H", 0x4E00: "H", 0x3002: "H"})
            stream = io.BytesIO()
            font.save(stream)
        path.write_bytes(stream.getvalue())
        recipe = self.recipe('[[overlays]]\nsource = "donor"\ncharacters = "western"\n')
        assets, _ = load_recipe(recipe).construct()
        with TTFont(assets["sample"]) as font:
            self.assertIn(0xE0FF, font.getBestCmap())
            self.assertNotIn(0x4E00, font.getBestCmap())
            self.assertNotIn(0x3002, font.getBestCmap())

    def test_invalid_rules_fail_before_downloads(self):
        for layer in ('source = "absent"', 'source = "donor"\nmode = "typo"',
                      'source = "donor"\ncharacters = "typo"',
                      'source = "donor"\nfit = "typo"',
                      'source = "donor"\nscale = 0',
                      'source = "donor"\ntargets = ["absent"]'):
            with self.subTest(layer=layer), self.assertRaises(ValueError):
                load_recipe(self.recipe('[[overlays]]\n' + layer + '\n'))

    def test_empty_fallback_preserves_cff_base_byte_for_byte(self):
        path = self.folder / "base.otf"
        with cff_font() as font:
            font.save(path)
        recipe = self.folder / "unchanged.toml"
        recipe.write_text('fonts = { regular = "local" }\n[sources.local]\npath = "base.otf"\n'
                          '[[overlays]]\nsource = "local"\nmode = "missing"\nfit = "han"\n')
        assets, description = load_recipe(recipe).construct()
        self.assertEqual(assets["regular"].read_bytes(), path.read_bytes())
        self.assertEqual(description["overlays"], [])

    def test_cli_glob_builds_distinct_candidates_and_a_shared_comparison_with_valid_links(self):
        for name in ("one", "two"):
            self.recipe(name=name, extra='[specimen]\nsizes = [16]\ntexts = ["H"]\n')
        output = self.folder / "result"
        environment = dict(os.environ)
        environment.pop("PYTHONPATH", None)
        result = subprocess.run([sys.executable, str(ROOT / "tools/font_candidates.py"), "*.toml", "--output", str(output)],
                                cwd=self.folder, env=environment, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        page = (output / "compare/index.html").read_text(encoding="utf-8")
        self.assertIn("one / sample", page)
        self.assertIn("two / sample", page)
        self.assertIn('../one/fonts/sample.ttf', page)
        self.assertEqual(len(list((output / "compare").glob("*.png"))), 10)
        for name in ("one", "two"):
            manifest = json.loads((output / name / "fonts/build.json").read_text())
            self.assertEqual(manifest["fonts"], {"sample": "sample.ttf"})

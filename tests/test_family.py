"""Exercise role-based ownership and Silver fitting with small, local TTFs."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fontTools.ttLib import TTFont

from test_build_fonts import source_font
from tools import build
from tools.fontbuild.builder import build_fonts
from tools.fontbuild.coverage import HANGUL, plan_family, repertoire, required_text
from tools.fontbuild.recipe import SHARED_DIR, load_recipe
from tools.game.metrics import CJK_FALLBACK_CHARACTERS
from tools.game.profiles import calculate_profile


class FamilyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for module in ("family", "processing"):
            mock = patch("tools.fontbuild." + module + ".CACHE", self.root / "cache")
            mock.start()
            self.addCleanup(mock.stop)
        self.path = self.root / "example.toml"
        self.text = """lgc = "latin"
coverage = "shared/coverage.toml"
fallback = ["tc", "jp", "kr", "sc"]
[variants]
sc = "cn"
tc = "tw"
jp = "ja"
kr = "ko"
"""
        self.alphabets = {"latin": "Hx0ga", "tw": "Ａ華€", "cn": "Ａ华€", "ja": "Ａあ", "ko": "Ａ한"}
        for name, extra in self.alphabets.items():
            self.text += f'[sources.{name}]\npath = "{name}.ttf"\n'
            probes = "" if name == "latin" else HANGUL if name == "ko" else CJK_FALLBACK_CHARACTERS
            self.alphabets[name] = extra + probes
        self.path.write_text(self.text)
        self.coverage = self.root / "shared/coverage.toml"
        self.coverage.parent.mkdir()
        self.coverage.write_text("""[lgc]
scripts = ["Latn"]
ranges = ["U+20AC", "U+0030"]
[variants.sc]
ranges = ["U+534E", "U+FF21"]
[variants.tc]
ranges = ["U+83EF", "U+FF21"]
[variants.jp]
scripts = ["Hira"]
ranges = ["U+FF21"]
[variants.kr]
scripts = ["Hang"]
hangul = "ksx1001"
ranges = ["U+FF21"]
""")
        self.reference = {"font": "silver.ttf", "font_sizes": [13, 15, 18, 27, 36, 68],
                          "font_offset": [{"x": 0, "y": 1, "linebreak_height": 12}] * 6,
                          "display_name": "华한"}
        metadata = self.root / "ZS_vanilla/gamedata/languages.json"
        metadata.parent.mkdir(parents=True)
        metadata.write_text(json.dumps({"data": {"languages": {"english": self.reference}}}))
        self.maps = {a: set(map(ord, text)) for a, text in self.alphabets.items()}

    def test_shared_catalog_and_local_source_paths(self):
        catalog = self.root / "shared/sources.toml"
        catalog.write_text('[latin]\npath = "family.ttf"\n')
        self.path.write_text(self.text.replace('[sources.latin]\npath = "latin.ttf"\n', ''))
        with patch("tools.fontbuild.recipe.SHARED_DIR", catalog.parent):
            recipe = load_recipe(self.path)
            self.assertEqual(recipe.fonts["lgc"], "latin")
            self.assertEqual(Path(recipe.sources["latin"]["path"]), catalog.parent / "family.ttf")
            self.assertEqual(Path(recipe.sources["cn"]["path"]), self.root / "cn.ttf")

    def test_coverage_defaults_to_repository_and_allows_recipe_relative_override(self):
        self.path.write_text(self.text.replace('coverage = "shared/coverage.toml"\n', ''))
        shared = load_recipe(self.path).coverage
        self.assertEqual(shared, load_recipe(SHARED_DIR.parent / "kosugi.toml").coverage)
        self.path.write_text(self.text)
        self.assertNotEqual(load_recipe(self.path).coverage, shared)
        self.path.write_text(self.text.replace('"shared/coverage.toml"', '""'))
        with self.assertRaisesRegex(ValueError, "coverage"):
            load_recipe(self.path)

    def test_recipe_glob_contains_only_families(self):
        directory = Path(__file__).resolve().parents[1] / "recipes"
        self.assertEqual(SHARED_DIR, directory / "shared")
        paths = list(directory.glob("*.toml"))
        self.assertIn(directory / "kosugi.toml", paths)
        for path in paths:
            with self.subTest(recipe=path):
                self.assertIn("lgc", load_recipe(path).fonts)

    def test_blocks_select_available_points_and_respect_exclusions(self):
        spec = {"blocks": ["CJK Symbols and Punctuation", "Emoticons"],
                "scripts": ["Latn"], "ranges": ["U+30FB"], "exclude": ["U+3001"]}
        available = set(map(ord, "A\u2fff\u3000、。\u303f\u3040・😀"))
        self.assertEqual(repertoire(spec, available, {}), set(map(ord, "A\u3000。\u303f・😀")))

    def test_required_text_is_additive_and_scoped_to_outputs(self):
        self.coverage.write_text(self.coverage.read_text() + """
[required]
shared = ["華", "華한"]
tc = ["あ"]
lgc = ["Ａ"]
""", encoding="utf-8")
        recipe = load_recipe(self.path)
        routed = required_text(self.root)
        for full in (False, True):
            plans = plan_family(recipe, self.maps, routed, full=full)
            for role, plan in plans.items():
                with self.subTest(role=role, full=full):
                    self.assertIn(ord("華"), plan.layers["tw", "han"])
                    self.assertNotIn(ord("華"), routed[role])
                    self.assertTrue(set(map(ord, "华華한")) <= plan.required)
                    self.assertEqual(ord("あ") in plan.required, role == "tc")
                    self.assertEqual(ord("Ａ") in plan.required, role == "lgc")
                    if not full:
                        self.assertEqual(ord("あ") in set.union(*plan.layers.values()), role in ("tc", "jp"))

    def test_missing_configured_text_fails_even_outside_source_maps(self):
        self.coverage.write_text(self.coverage.read_text() + '\n[required]\ntc = ["雪"]\n', encoding="utf-8")
        recipe = load_recipe(self.path)
        for full in (False, True):
            with self.subTest(full=full), self.assertRaisesRegex(ValueError, r"tc: U\+96EA"):
                plan_family(recipe, self.maps, required_text(self.root), full=full)

    def test_invalid_block_names_and_required_text_are_rejected(self):
        base = self.coverage.read_text()
        for bad in ('blocks = "Arrows"', 'blocks = ["No_Block"]', 'blocks = ["Unknown"]',
                    'blocks = [1]', 'blocks = ["High Surrogates"]', '[required]\nxx = ["test"]',
                    '[required]\nshared = "test"', '[required]\nsc = [""]', '[required]\njp = [1]'):
            self.coverage.write_text(base + bad)
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "block|required"):
                load_recipe(self.path)

    def test_routed_exceptions_and_role_order(self):
        recipe = load_recipe(self.path)
        self.assertEqual(recipe.chain("jp"), ("ja", "tw", "ko", "cn"))
        required = required_text(self.root)
        required["jp"].add(ord("華"))
        plans = plan_family(recipe, self.maps, required)
        for role, plan in plans.items():
            assigned = {cp: key for key, points in plan.layers.items() for cp in points}
            self.assertEqual(len(assigned), sum(map(len, plan.layers.values())))
            self.assertEqual(assigned[ord("€")], ("tw", "lgc"))
            self.assertEqual(assigned[ord("Ａ")][0], "tw" if role == "lgc" else recipe.fonts[role])
            self.assertEqual(assigned[ord("한")], ("ko", "hangul"))
            self.assertEqual(assigned[ord("华")], ("cn", "han"))
            self.assertEqual(ord("華") in assigned, role in ("tc", "jp"))
        recipe.fallback = ("tc", "jp", "kr")
        with self.assertRaisesRegex(ValueError, "lgc: U\\+534E"):
            plan_family(recipe, self.maps, required)

    def test_invalid_role_and_coverage_are_rejected_before_fetching(self):
        for bad in ('["tw"]', '["sc","sc"]', '["lgc"]', '"sc"'):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "fallback"):
                self.path.write_text(self.text.replace('["tc", "jp", "kr", "sc"]', bad))
                load_recipe(self.path)
        self.path.write_text(self.text)
        self.coverage.write_text(self.coverage.read_text().replace("ksx1001", "unknown"))
        with self.assertRaisesRegex(ValueError, "Hangul"):
            load_recipe(self.path)

    def test_full_build_keeps_ownership_and_protected_text(self):
        recipe = load_recipe(self.path)
        required = required_text(self.root)
        plans = plan_family(recipe, self.maps, required, full=True)
        for plan in plans.values():
            self.assertEqual(set.union(*plan.layers.values()), set.union(*self.maps.values()))
        self.assertIn(ord("Ａ"), plans["jp"].layers["ja", "han"])

    def local_fonts(self):
        for name, text in {**self.alphabets, "silver": "".join(self.alphabets.values())}.items():
            with source_font(donor=name == "latin") as font:
                for table in font["cmap"].tables:
                    if table.format != 14:
                        table.cmap = {ord(ch): ("water" if ch == "水" else "H") for ch in text}
                font.save(self.root / f"{name}.ttf")

    def test_package_applies_coverage_and_no_subset_bypasses_it(self):
        self.local_fonts()
        self.coverage.write_text(self.coverage.read_text() + '\n[required]\nshared = ["華"]\n', encoding="utf-8")
        package = self.root / "package"
        # Keep the test independent of shader tools and the user's package cache.
        with patch("tools.build.ROOT", self.root), patch("tools.build.compile_outline", return_value=b"shader"), \
             patch("tools.build.validate_windows_font"):
            (self.root / "src").mkdir()
            for name in ("better_fonts.csx", "runtime.gml"):
                (self.root / "src" / name).write_bytes(b"fixture")
            for full in (False, True):
                build.build(self.root, package, self.path, version="test", subset_enabled=not full)
                with TTFont(package / "mods/BetterFonts/fonts/lgc.ttf") as font:
                    self.assertEqual(ord("あ") in font.getBestCmap(), full)
                    self.assertIn(ord("华"), font.getBestCmap())
                    self.assertIn(ord("華"), font.getBestCmap())

    def test_real_merge_common_metrics_and_cache(self):
        self.local_fonts()
        assets = build_fonts(self.path, self.root / "out", game_dir=self.root)
        before = {r: path.read_bytes() for r, path in assets.items()}
        sizes, baselines = set(), set()
        for role, path in assets.items():
            with TTFont(path) as font:
                cmap = font.getBestCmap()
                self.assertEqual(font["hmtx"][cmap[ord("H")]][0], 500)
                self.assertEqual(font["hhea"].ascent, 1100)
                self.assertTrue(set(map(ord, "华한Hx0g")) <= cmap.keys())
                if role == "sc":
                    self.assertTrue(any(t.format == 14 for t in font["cmap"].tables))
                if role == "kr":
                    self.assertNotIn(ord("水"), cmap)
            profile = calculate_profile(self.root, self.reference, path, path.name, "lgc")
            sizes.add(tuple(profile["font_sizes"]))
            baselines.add(tuple(row["baseline_shift"] for row in profile["font_vertical"]))
        self.assertEqual(len(sizes), 1)
        self.assertEqual(len(baselines), 1)
        with patch("tools.fontbuild.family._compose", side_effect=AssertionError("cache miss")):
            build_fonts(self.path, self.root / "out", game_dir=self.root)
        self.assertEqual(before, {r: path.read_bytes() for r, path in assets.items()})


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from fontTools.ttLib import TTFont

from test_build_fonts import font_bytes
from tools.fontbuild.subset import _excluded_points, subset_fonts, validate_policy, validate_language_names


class FontSubsetTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        cache = patch("tools.fontbuild.subset.CACHE", self.root / "cache")
        cache.start()
        self.addCleanup(cache.stop)
        self.source = self.root / "shared.ttf"
        self.source.write_bytes(font_bytes())
        # Cover common text absent from the game CSVs as well as rare examples.
        self.characters = set("Ha水語华国한국어éñçРусскийヨ€₽→\u00a0\u3000㐀㐁𠀀힣ᄓ龘㗎")
        with TTFont(self.source) as font:
            for table in font["cmap"].tables:
                if table.isUnicode() and table.format in (4, 12):
                    table.cmap.update({ord(c): "H" for c in self.characters - set("Ha水") if ord(c) <= 0xFFFF})
            # Use a format 12 subtable to exercise supplementary Han too.
            from fontTools.ttLib.tables._c_m_a_p import CmapSubtable
            table = CmapSubtable.newSubtable(12)
            table.platformID, table.platEncID, table.language = 3, 10, 0
            table.cmap = dict(font.getBestCmap()) | {ord("𠀀"): "H"}
            font["cmap"].tables.append(table)
            font.save(self.source)
        self.fonts = dict.fromkeys(("sc", "tc", "jp", "kr", "lgc"), self.source)
        self.policy = {"exclude": ["U+3400-4DBF", "U+20000-2F7FF", "U+1113-115E"], "hangul": "all"}

    def csv(self, text, language="example"):
        folder = self.root / "game/ZS_vanilla/languages" / language
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / "example.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("Number", "Text"))
            writer.writerow(("1", text))

    def test_general_coverage_survives_without_csvs_and_shared_fonts_stay_shared(self):
        assets, report = subset_fonts(self.root / "game", self.fonts, self.policy)
        self.assertEqual(len(set(assets.values())), 1)
        with TTFont(assets["sc"]) as font:
            self.assertEqual(set(font.getBestCmap()), {ord(c) for c in self.characters - set("㐀㐁㗎𠀀ᄓ")})
            # Keep composite and variation glyph closure, not just cmap entries.
            self.assertIn("water.alt", font.getGlyphOrder())
            self.assertIn("H", font.getGlyphOrder())
        metadata = json.loads(Path(report["regions"]["sc"]["report"]).read_text(encoding="utf-8"))
        self.assertEqual(metadata["removed_codepoints"], ["U+1113", "U+3400", "U+3401", "U+35CE", "U+20000"])
        self.assertEqual(report["regions"]["sc"]["removed_characters"], 5)

    def test_known_text_and_language_names_override_exclusions_in_every_region(self):
        self.csv("㐀\u00a0")
        metadata = self.root / "game/ZS_vanilla/gamedata/languages.json"
        metadata.parent.mkdir(parents=True)
        metadata.write_text(json.dumps({"data": {"languages": {"example": {"display_name": "𠀀"}}}}))
        policy = self.policy | {"exclude": self.policy["exclude"] + ["U+00A0"]}
        assets, _ = subset_fonts(self.root / "game", self.fonts, policy)
        for path in assets.values():
            with TTFont(path) as font:
                self.assertTrue({ord(c) for c in "㐀𠀀\u00a0"} <= set(font.getBestCmap()))
                self.assertNotIn(ord("㐁"), font.getBestCmap())

    def test_ksx1001_is_explicit_and_csv_is_only_an_additional_safety_net(self):
        policy = self.policy | {"hangul": "ksx1001"}
        assets, _ = subset_fonts(self.root / "game", self.fonts, policy)
        with TTFont(assets["sc"]) as font:
            self.assertIn(ord("한"), font.getBestCmap())
            self.assertNotIn(ord("힣"), font.getBestCmap())
        self.csv("힣")
        assets, _ = subset_fonts(self.root / "game", self.fonts, policy)
        with TTFont(assets["sc"]) as font:
            self.assertIn(ord("힣"), font.getBestCmap())

    def test_ksx1001_retains_exactly_2350_modern_syllables_before_game_exceptions(self):
        syllables = set(range(0xAC00, 0xD7A4))
        self.assertEqual(len(syllables - _excluded_points(syllables, {"hangul": "ksx1001"})), 2350)

    def test_iicore_prunes_rare_basic_han_but_keeps_common_extension_han_and_other_scripts(self):
        archive = self.root / "Unihan.zip"
        with ZipFile(archive, "w") as stream:
            stream.writestr("Unihan_IRGSources.txt", "# Unicode test fixture\n" + "".join(
                f"U+{ord(c):04X}\tkIICore\tAGTJ\n" for c in "水語华国㗎"))
        policy = {"han": "iicore", "iicore": {"url": "https://example.test/Unihan.zip",
                  "sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}}
        with patch("tools.fontbuild.subset.fetch", return_value=archive):
            assets, _ = subset_fonts(self.root / "game", self.fonts, policy)
            with TTFont(assets["sc"]) as font:
                cmap = set(font.getBestCmap())
                self.assertTrue({ord(c) for c in "水語华国㗎éñçРусскийヨ€₽→\u00a0한국어"} <= cmap)
                self.assertNotIn(ord("龘"), cmap)
                self.assertNotIn(ord("㐀"), cmap)
            # Even rare Han are retained when the game actually needs them.
            self.csv("龘")
            assets, _ = subset_fonts(self.root / "game", self.fonts, policy)
            with TTFont(assets["sc"]) as font:
                self.assertIn(ord("龘"), font.getBestCmap())
            policy["iicore"]["sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                subset_fonts(self.root / "game", self.fonts, policy)

    def test_cache_reuses_valid_output_and_rebuilds_corruption(self):
        assets, _ = subset_fonts(self.root / "game", self.fonts, self.policy)
        expected = assets["sc"].read_bytes()
        with patch("tools.fontbuild.subset.subset.Subsetter", side_effect=AssertionError("cache miss")):
            self.assertEqual(subset_fonts(self.root / "game", self.fonts, self.policy)[0], assets)
        assets["sc"].write_bytes(b"corrupt")
        rebuilt, _ = subset_fonts(self.root / "game", self.fonts, self.policy)
        self.assertEqual(rebuilt["sc"].read_bytes(), expected)

    def test_absent_policy_preserves_full_assets(self):
        assets, report = subset_fonts(self.root / "game", self.fonts)
        self.assertEqual(assets, self.fonts)
        self.assertFalse(report["enabled"])

    def test_invalid_policy_fails(self):
        for policy in ({"unknown": True}, {"hangul": "guess"}, {"exclude": "U+3400"},
                       {"exclude": ["all"]}, {"exclude": ["U+4DBF-3400"]},
                       {"exclude": ["U+D800"]}, {"exclude": ["U+110000"]},
                       {"han": "guess"}, {"han": "iicore"}, {"iicore": {}},
                       {"shared_scripts": ["Latn"]}, {"regions": {}},
                       {"regions": {"sc": {"scripts": ["Unknown"]}}},
                       {"regions": {"sc": {"han": None}}},
                       {"regions": {"sc": {"ranges": ["U+D800"]}}},
                       {"han": "iicore", "iicore": {"url": "https://example.test/Unihan.zip", "sha256": "bad"}}):
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                validate_policy(policy)

    def test_regional_coverage_protects_only_routed_csvs_and_shared_language_names(self):
        archive = self.root / "regional.zip"
        with ZipFile(archive, "w") as stream:
            stream.writestr("Unihan_IRGSources.txt", "".join(
                f"U+{ord(c):04X}\tkIICore\tA{tag}\n" for c, tag in [("华", "G"), ("語", "T"), ("龘", "J")]))
        policy = {"han": "iicore", "hangul": "ksx1001",
                  "iicore": {"url": "https://example.test/Unihan.zip",
                             "sha256": hashlib.sha256(archive.read_bytes()).hexdigest()},
                  "shared_scripts": ["Latn", "Grek", "Cyrl"], "shared_ranges": ["U+20A0-20CF"],
                  "regions": {"sc": {"han": "G"}, "tc": {"han": "T"},
                              "jp": {"han": "J", "scripts": ["Kana", "Hira"]},
                              "kr": {"scripts": ["Hang"]}, "lgc": {}}}
        self.csv("㐀", "chinese_simplified")
        self.csv("힣", "korean")
        self.csv("㐁", "english")
        metadata = self.root / "game/ZS_vanilla/gamedata/languages.json"
        metadata.parent.mkdir(parents=True)
        metadata.write_text(json.dumps({"data": {"languages": {"korean": {"display_name": "한"}}}}))
        with patch("tools.fontbuild.subset.fetch", return_value=archive):
            assets, _ = subset_fonts(self.root / "game", self.fonts, policy)
        self.assertEqual({path.name for path in assets.values()}, {f"{r}.ttf" for r in self.fonts})
        cmaps = {}
        for region, path in assets.items():
            with TTFont(path) as font:
                cmaps[region] = set(font.getBestCmap())
                self.assertTrue({ord(c) for c in "한éñçРусский€"} <= cmaps[region])
        for character, owner in [("华", "sc"), ("語", "tc"), ("龘", "jp"), ("ヨ", "jp"),
                                 ("힣", "kr"), ("국", "kr"), ("㐀", "sc"), ("㐁", "lgc")]:
            self.assertEqual({r for r, cmap in cmaps.items() if ord(character) in cmap}, {owner}, character)
        validate_language_names(self.root / "game", assets)
        metadata.write_text(json.dumps({"data": {"languages": {"new": {"display_name": "缺"}}}}))
        with self.assertRaisesRegex(ValueError, "Language names missing in sc"):
            validate_language_names(self.root / "game", assets)
        metadata.write_text(json.dumps({"data": {"languages": {"new": {"display_name": "한"}}}}))
        with TTFont(assets["sc"]) as font:
            font["glyf"][font.getBestCmap()[ord("한")]].numberOfContours = 0
            font.save(assets["sc"])
        with self.assertRaisesRegex(ValueError, "Language names missing in sc"):
            validate_language_names(self.root / "game", assets)


if __name__ == "__main__":
    unittest.main()

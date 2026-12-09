from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fontTools.ttLib import TTFont

from test_build_fonts import font_bytes
from tools.fontbuild.subset import subset_fonts


class FontSubsetTests(unittest.TestCase):
    def test_routes_csv_characters_and_keeps_requested_glyphs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            game = root / "game"
            for language, text in (("chinese_simplified", "水Ha"),
                                   ("japanese", "aH"),
                                   ("korean", "a")):
                folder = game / "ZS_vanilla/languages" / language
                folder.mkdir(parents=True)
                with (folder / f"{language}.csv").open("w", newline="") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(("Number", "Text"))
                    writer.writerow(("1", text))
            sources = {}
            for region in ("sc", "tc", "jp"):
                source = root / f"{region}.ttf"
                source.write_bytes(font_bytes())
                sources[region] = source
            with patch("tools.fontbuild.subset.CACHE", root / "cache"), \
                 patch("tools.fontbuild.subset.COMMON_CHARACTERS", set("Ha水")):
                assets, report = subset_fonts(game, sources)
            self.assertTrue(report["enabled"])
            for path in assets.values():
                with TTFont(path) as font:
                    cmap = font.getBestCmap()
                    self.assertIn(ord("H"), cmap)
                    self.assertIn(ord("a"), cmap)
                    self.assertIn(ord("水"), cmap)
            self.assertLess(assets["sc"].stat().st_size, sources["sc"].stat().st_size)


if __name__ == "__main__":
    unittest.main()

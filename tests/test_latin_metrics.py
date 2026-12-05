"""Latin fonts must not require ideographs or inherit CJK fitting weights."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from font_metrics import estimate_size, estimate_vertical_layout, load_font_metrics
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen


class LatinMetricsTests(unittest.TestCase):
    def test_latin_only_ttf_and_accent_safety_envelope(self):
        builder = FontBuilder(1000, isTTF=True)
        characters = "Hx0gÁ"
        names = [".notdef", *characters]
        builder.setupGlyphOrder(names)
        builder.setupCharacterMap({ord(ch): ch for ch in characters})
        glyphs = {}
        for name in names:
            pen = TTGlyphPen(None)
            top = 1200 if name == "Á" else 700
            bottom = -200 if name == "g" else 0
            pen.moveTo((0, bottom))
            pen.lineTo((500, bottom))
            pen.lineTo((500, top))
            pen.lineTo((0, top))
            pen.closePath()
            glyphs[name] = pen.glyph()
        builder.setupGlyf(glyphs)
        builder.setupHorizontalMetrics({name: (600, 0) for name in names})
        builder.setupHorizontalHeader(ascent=800, descent=-200)
        builder.setupNameTable({"familyName": "Latin Test", "styleName": "Regular"})
        builder.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=1200, usWinDescent=200)
        builder.setupPost()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "latin.ttf"
            builder.save(path)
            metrics = load_font_metrics(path, "lgc")
            self.assertIsNone(metrics["cjk_face"])
            self.assertNotIn("水", metrics["standard_characters"])
            with self.assertRaisesRegex(ValueError, "水"):
                load_font_metrics(path)
        source = copy.deepcopy(metrics)
        source["normalized"]["cjk_face_height"] = 100
        source["normalized"]["cjk_advance"] = 100
        self.assertAlmostEqual(estimate_size(12, source, metrics, "lgc")["continuous_size"], 12)
        layout = estimate_vertical_layout(source, metrics, 12, 12, 1, {"linebreak_height": 1})
        self.assertEqual(layout["linebreak_height"], 23)  # (1200 - -200) / 1000 * 12 * 96/72


if __name__ == "__main__":
    unittest.main()

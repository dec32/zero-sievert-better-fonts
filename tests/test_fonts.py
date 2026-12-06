"""Exercise Fontsource resolution and cache failure paths without network access."""
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.fontbuild import sources as fonts
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen


def static_font() -> bytes:
    builder = FontBuilder(1000, isTTF=True)
    builder.setupGlyphOrder([".notdef", "H"])
    builder.setupCharacterMap({ord("H"): "H"})
    pen = TTGlyphPen(None)
    pen.moveTo((0, 0))
    pen.lineTo((500, 0))
    pen.lineTo((500, 700))
    pen.lineTo((0, 700))
    pen.closePath()
    builder.setupGlyf({name: pen.glyph() for name in [".notdef", "H"]})
    builder.setupHorizontalMetrics({name: (600, 0) for name in [".notdef", "H"]})
    builder.setupHorizontalHeader(ascent=800, descent=-200)
    builder.setupNameTable({"familyName": "Test Font", "styleName": "Regular"})
    builder.setupOS2(usWeightClass=400)
    builder.setupPost()
    result = io.BytesIO()
    builder.save(result)
    return result.getvalue()


class FontDownloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="better-fonts-download-")
        self.addCleanup(self.temp.cleanup)
        self.cache = Path(self.temp.name)
        self.patch_cache = patch("tools.fontbuild.sources.CACHE", self.cache)
        self.patch_cache.start()
        self.addCleanup(self.patch_cache.stop)
        self.data = static_font()
        self.digest = hashlib.sha256(self.data).hexdigest()
        self.metadata = {
            "id": "test-font", "family": "Test Font", "sourceModified": "2026-12-04",
            "sources": [{"sha256": self.digest, "format": "ttf", "type": "static"}],
            "distribution": {"static": [{"weight": 400, "style": "normal", "source": self.digest}]},
        }
        self.declaration = {"family": "Test Font"}

    def download(self):
        with patch("tools.fontbuild.sources._request", side_effect=[json.dumps(self.metadata).encode(), self.data]) as request:
            result = fonts.cached_font(self.declaration)
            self.assertEqual(request.call_count, 2)
            self.assertTrue(request.call_args.args[0].endswith("/sources/" + self.digest))
            return result

    def test_cold_download_and_offline_reuse_without_license_or_lockfile(self):
        font, asset = self.download()
        self.assertEqual(asset, "test-font/400-normal")
        self.assertEqual(font.read_bytes(), self.data)
        self.assertEqual({p.suffix for p in self.cache.rglob("*") if p.is_file()}, {".json", ".ttf"})
        with patch("tools.fontbuild.sources._request", side_effect=AssertionError("must work offline")):
            self.assertEqual(fonts.cached_font(self.declaration), (font, asset))

    def test_corrupt_instance_recovers_from_verified_source_cache(self):
        font, _ = self.download()
        font.write_bytes(b"interrupted or corrupted file")
        with patch("tools.fontbuild.sources._request", return_value=json.dumps(self.metadata).encode()) as request:
            fonts.cached_font(self.declaration)
        self.assertEqual(request.call_count, 1)
        self.assertEqual(font.read_bytes(), self.data)

    def test_hash_mismatch_during_refresh_preserves_previous_instance(self):
        font, _ = self.download()
        before = font.read_bytes()
        changed = json.loads(json.dumps(self.metadata))
        changed["sources"][0]["sha256"] = "a" * 64
        changed["distribution"]["static"][0]["source"] = "a" * 64
        with patch("tools.fontbuild.sources._request", side_effect=[json.dumps(changed).encode(), b"bad download"]):
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                fonts.cached_font(self.declaration, refresh=True)
        self.assertEqual(font.read_bytes(), before)
        self.assertFalse((self.cache / "sources" / ("a" * 64 + ".ttf")).exists())

    def test_missing_style_is_not_silently_replaced(self):
        with patch("tools.fontbuild.sources._request", return_value=json.dumps(self.metadata).encode()) as request:
            with self.assertRaisesRegex(ValueError, "no supported TTF"):
                fonts.cached_font({"family": "Test Font", "style": "italic"})
        self.assertEqual(request.call_count, 1)

    def test_invalid_declaration_is_rejected_before_network(self):
        with patch("tools.fontbuild.sources._request", side_effect=AssertionError("no request expected")):
            for declaration in ({"family": "../escape"}, {"family": "Test Font", "weight": True},
                                {"family": "Test Font", "provider": "other"}):
                with self.subTest(declaration=declaration), self.assertRaises(ValueError):
                    fonts.cached_font(declaration)


if __name__ == "__main__":
    unittest.main()

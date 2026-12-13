"""Accept declared cmap export repair while rejecting unrelated font edits."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'research/tools'))
from inspect_recipe_fonts import verify_export
from report_sc_alignment import measure
from research_paths import sha
from tools.fontbuild.compatibility import ensure_windows_cmap


class FontInspectionTests(unittest.TestCase):
    def test_center_offsets_use_logical_pixels_and_reject_missing_glyphs(self):
        parent = ROOT / 'research/.cache/tests'
        parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent) as temp:
            path = Path(temp) / 'alignment.png'
            for scale in (1, 2):
                im = Image.new('L', (1920 * scale, 720 * scale))
                draw = ImageDraw.Draw(im)
                for row in range(6):
                    for column, offset in enumerate((0, 3, -1, 2)):
                        x = (10 + 100 * column) * scale
                        y = (10 + 120 * row + offset) * scale
                        draw.line((x, y, x, y + 12 * scale - 1), fill=128)
                        draw.point((x, y - 2), fill=127)
                im.save(path)
                self.assertEqual(measure(path, scale)['below_zhong_px'],
                                 {'H': [3] * 6, '0': [-1] * 6, 'x': [2] * 6})
                draw.rectangle((0, 0, 99 * scale, 119 * scale), fill=0)
                im.save(path)
                with self.assertRaisesRegex(ValueError, 'Empty or clipped'):
                    measure(path, scale)

    def test_only_the_declared_export_transform_is_accepted(self):
        parent = ROOT / 'research/.cache/tests'
        parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent) as temp:
            folder = Path(temp)
            source, output, validation = (folder / name for name in ('source.ttf', 'output.ttf', 'source.json'))
            builder = FontBuilder(1000, isTTF=True)
            builder.setupGlyphOrder(['.notdef', 'H'])
            builder.setupCharacterMap({ord('H'): 'H'})
            pen = TTGlyphPen(None)
            pen.moveTo((0, 0))
            pen.lineTo((400, 0))
            pen.lineTo((400, 700))
            pen.lineTo((0, 700))
            pen.closePath()
            builder.setupGlyf({'.notdef': TTGlyphPen(None).glyph(), 'H': pen.glyph()})
            builder.setupHorizontalMetrics({name: (500, 0) for name in ('.notdef', 'H')})
            builder.setupHorizontalHeader(ascent=800, descent=-200)
            builder.setupNameTable({'familyName': 'InspectionFixture', 'styleName': 'Regular'})
            builder.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
            builder.setupPost()
            table = CmapSubtable.newSubtable(12)
            table.platformID, table.platEncID, table.language = 3, 10, 0
            table.cmap = {ord('H'): 'H'}
            builder.font['cmap'].tables = [table]
            builder.save(source)
            built = {'sha256': sha(source)}
            validation.write_text(json.dumps(built))
            with TTFont(source, recalcTimestamp=False) as font:
                self.assertTrue(ensure_windows_cmap(font)['bmp_cmap_rebuilt'])
                font.save(output)
            self.assertTrue(verify_export(output, validation, built)['bmp_cmap_rebuilt'])
            with TTFont(output, recalcTimestamp=False) as font:
                font['hmtx']['H'] = (600, 0)
                font.save(output)
            with self.assertRaisesRegex(ValueError, 'Export differs'):
                verify_export(output, validation, built)

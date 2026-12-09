"""Preserve complete Windows cmaps and layout references during font export."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

from test_build_fonts import source_font
from tools.fontbuild.compatibility import ensure_windows_cmap, validate_windows_font
from tools.fontbuild.builder import build_fonts
from tools.fontbuild.subset import subset_fonts


def format12_only(font, mapping):
    table = CmapSubtable.newSubtable(12)
    table.platformID, table.platEncID, table.language = 3, 10, 0
    table.cmap = mapping
    font['cmap'].tables = [t for t in font['cmap'].tables if t.format == 14] + [table]


class FontCompatibilityTests(unittest.TestCase):
    def test_candidate_export_and_standalone_subset_restore_the_windows_bmp_map(self):
        with tempfile.TemporaryDirectory() as directory, source_font() as font:
            root = Path(directory)
            source = root / 'source.ttf'
            mapping = dict(font.getBestCmap())
            format12_only(font, mapping)
            font.save(source)
            recipe = root / 'candidate.toml'
            recipe.write_text('fonts = { primary = "base" }\n[sources.base]\npath = "source.ttf"\n')
            assets = build_fonts(recipe, root / 'output')
            with TTFont(assets['primary']) as exported:
                self.assertEqual(exported['cmap'].getcmap(3, 1).cmap, mapping)
            with patch('tools.fontbuild.subset.CACHE', root / 'cache'):
                subsets, _ = subset_fonts(root / 'game', {'tc': source}, {})
            with TTFont(subsets['tc']) as exported:
                self.assertEqual(exported['cmap'].getcmap(3, 1).cmap, mapping)

    def test_bmp_map_is_restored_without_losing_supplementary_or_variation_mappings(self):
        with source_font() as font:
            mapping = dict(font.getBestCmap()) | {0x20000: 'water'}
            variations = dict(font['cmap'].tables[-1].uvsDict)
            format12_only(font, mapping)
            status = ensure_windows_cmap(font)
            self.assertTrue(status['bmp_cmap_rebuilt'])
            self.assertFalse(status['glyph_order_changed'])
            self.assertEqual(font['cmap'].getcmap(3, 1).cmap, {cp:g for cp,g in mapping.items() if cp < 0xFFFF})
            self.assertEqual(font.getBestCmap(), mapping)
            self.assertEqual(font['cmap'].tables[0].uvsDict, variations)
            self.assertFalse(ensure_windows_cmap(font)['bmp_cmap_rebuilt'])

    def test_format4_overflow_reorders_ids_without_changing_composites_or_layout(self):
        with tempfile.TemporaryDirectory() as directory, source_font(donor=True) as font:
            names = [f'extra{i}' for i in range(33000)]
            original_order = font.getGlyphOrder()
            for name in names:
                font['glyf'].glyphs[name] = font['glyf']['H']
                font['hmtx'].metrics[name] = (1000, 0)
            font.setGlyphOrder(original_order + names)
            mapping = dict(font.getBestCmap()) | {0x1000 + i: names[i * 31 % len(names)] for i in range(len(names))}
            format12_only(font, mapping)
            metrics = dict(font['hmtx'].metrics)
            status = ensure_windows_cmap(font)
            self.assertTrue(status['glyph_order_changed'])
            self.assertLess(len(font['cmap'].getcmap(3, 1).compile(font)), 65536)
            output = Path(directory) / 'large.ttf'
            font.save(output)
            with TTFont(output) as reopened:
                self.assertEqual(reopened.getBestCmap(), mapping)
                self.assertEqual(reopened['hmtx'].metrics, metrics)
                self.assertEqual(reopened.getGlyphOrder()[0], '.notdef')
                self.assertEqual([c.glyphName for c in reopened['glyf']['aacute'].components], ['a', 'acute'])
                pair = reopened['GPOS'].table.LookupList.Lookup[0].SubTable[0]
                self.assertEqual(pair.Coverage.glyphs, ['H'])
                self.assertEqual(pair.PairSet[0].PairValueRecord[0].SecondGlyph, 'a')
                self.assertEqual(pair.PairSet[0].PairValueRecord[0].Value1.XAdvance, -40)

    @unittest.skipUnless(sys.platform == 'win32', 'Windows GDI required')
    def test_windows_rejects_format12_only_and_loads_repaired_font(self):
        source = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts/arial.ttf'
        if not source.is_file():
            self.skipTest('Windows Arial font required for native loading fixture')
        with tempfile.TemporaryDirectory() as directory, TTFont(source, recalcTimestamp=False) as font:
            output = Path(directory) / 'font.ttf'
            format12_only(font, dict(font.getBestCmap()))
            font.save(output)
            with self.assertRaisesRegex(ValueError, 'Windows GDI rejected'):
                validate_windows_font(output)
            ensure_windows_cmap(font)
            font.save(output)
            validate_windows_font(output)


if __name__ == '__main__':
    unittest.main()

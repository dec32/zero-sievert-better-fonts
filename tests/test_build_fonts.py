"""Protect character ownership and composite references without downloading fonts."""
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTCollection, TTFont, newTable
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable
from fontTools.ttLib.tables._f_v_a_r import Axis
from fontTools.ttLib.tables.ttProgram import Program
from fontTools.ttLib.tables.TupleVariation import TupleVariation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.fontbuild import builder as build_fonts
from tools.fontbuild import sources as fonts
from tools.fontbuild import processing as font_processing
from tools.fontbuild.overlays import fit_overlay


def source_font(*, donor=False):
    order = [".notdef", "H", "a", "acute", "aacute", "water", "water.alt"]
    builder = FontBuilder(1000, isTTF=True)
    builder.setupGlyphOrder(order)
    builder.setupCharacterMap({ord("H"): "H", ord("a"): "a", **(
        {ord("á"): "aacute"} if donor else {ord("水"): "water"})})
    glyphs = {}
    for index, name in enumerate(order):
        pen = TTGlyphPen(None)
        pen.moveTo((0, 0))
        pen.lineTo((200 + index * 20 + int(donor) * 100, 0))
        pen.lineTo((0, 600))
        pen.closePath()
        glyphs[name] = pen.glyph()
    # The base's surviving CJK outline depends on a glyph whose Unicode mapping
    # will be replaced. The donor's accented Latin also needs unmapped components.
    for name, parts in {"water": ["H"], "aacute": ["a", "acute"]}.items():
        pen = TTGlyphPen(glyphs)
        for part in parts:
            pen.addComponent(part, (1, 0, 0, 1, 0, 0))
        glyphs[name] = pen.glyph()
    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics({n: (500 if donor else 1000, 0) for n in order})
    builder.setupHorizontalHeader(ascent=1100 if donor else 880,
                                  descent=-300 if donor else -120)
    builder.setupNameTable({"familyName": "Donor" if donor else "Base",
                           "styleName": "Regular", "copyright": "Test source",
                           "psName": "Donor-Regular" if donor else "Base-Regular"})
    builder.setupOS2(usWeightClass=400, sTypoAscender=1100 if donor else 880,
                     sTypoDescender=-300 if donor else -120)
    builder.setupPost()
    font = builder.font
    if donor:
        addOpenTypeFeaturesFromString(font, "feature kern { pos H a -40; } kern;")
    else:
        variations = CmapSubtable.newSubtable(14)
        variations.platformID, variations.platEncID, variations.language = 0, 5, 0xFF
        variations.cmap = {}
        variations.uvsDict = {0xFE00: [(ord("水"), "water.alt")]}
        font["cmap"].tables.append(variations)
    return font


def font_bytes(*, donor=False):
    stream = io.BytesIO()
    with source_font(donor=donor) as font:
        font.save(stream)
    return stream.getvalue()


def archive_bytes(files, kind="zip"):
    stream = io.BytesIO()
    if kind == "zip":
        with ZipFile(stream, "w", compression=ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
    else:
        with tarfile.open(fileobj=stream, mode=kind) as archive:
            for name, data in files.items():
                entry = tarfile.TarInfo(name)
                entry.size = len(data)
                archive.addfile(entry, io.BytesIO(data))
    return stream.getvalue()


def cff_font():
    font = source_font()
    glyph_set = font.getGlyphSet()
    strings = {}
    for name in font.getGlyphOrder():
        pen = T2CharStringPen(font["hmtx"].metrics[name][0], glyph_set)
        if name == "H":
            pen.moveTo((0, 0))
            pen.curveTo((0, 800), (600, 800), (600, 0))
            pen.closePath()
        else:
            glyph_set[name].draw(pen)
        strings[name] = pen.getCharString()
    for tag in ("glyf", "loca", "maxp"):
        del font[tag]
    font.sfntVersion = "OTTO"
    builder = FontBuilder(font=font, isTTF=False)
    builder.setupMaxp()
    font["maxp"].numGlyphs = len(font.getGlyphOrder())
    builder.setupCFF("Base-Regular", {"FamilyName": "Base", "FullName": "Base Regular"}, strings, {})
    return font


class FontRecipeTests(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        for module in ("tools.fontbuild.builder", "tools.fontbuild.recipe", "tools.fontbuild.processing", "tools.fontbuild.sources"):
            cache_patch = patch(module + ".CACHE", Path(cache.name))
            cache_patch.start()
            self.addCleanup(cache_patch.stop)

    def test_cli_runs_from_another_directory_with_an_external_recipe(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "source.ttf").write_bytes(font_bytes())
            recipe = folder / "external.toml"
            recipe.write_text('''fonts = { primary = "local", shared = "local" }
[sources.local]
path = "source.ttf"
[specimen]
sizes = [16, 32]
texts = ["H水a"]
''', encoding="utf-8")
            environment = dict(os.environ)
            environment.pop("PYTHONPATH", None)
            command = [sys.executable, str(ROOT / "tools/font_candidates.py"), str(recipe),
                       "--output", str(folder / "result")]
            result = subprocess.run(command, cwd=folder, env=environment,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            report = json.loads((folder / "result/fonts/build.json").read_text(encoding="utf-8"))
            self.assertEqual(report["fonts"], {"primary": "primary.ttf", "shared": "primary.ttf"})
            self.assertEqual((folder / "result/fonts/primary.ttf").read_bytes(),
                             (folder / "source.ttf").read_bytes())
            self.assertEqual({path.name for path in (folder / "result/fonts").iterdir()},
                             {"primary.ttf", "build.json"})
            preview = folder / "result/preview"
            self.assertEqual(len(list(preview.glob("*.png"))), 2)
            recipe.write_text('''fonts = { primary = "local" }
[sources.local]
path = "must-not-read.ttf"
[specimen]
sizes = [24]
texts = ["H"]
''', encoding="utf-8")
            refreshed = subprocess.run(command + ["--preview-only"], cwd=folder, env=environment,
                                       capture_output=True, text=True, timeout=30)
            self.assertEqual(refreshed.returncode, 0, refreshed.stdout + refreshed.stderr)
            self.assertEqual([p.name for p in preview.glob("*.png")], ["font-01-24px.png"])
            self.assertEqual((folder / "result/fonts/primary.ttf").read_bytes(),
                             (folder / "source.ttf").read_bytes())

    def test_export_failure_preserves_previous_delivery(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "source.ttf").write_bytes(font_bytes())
            recipe = folder / "candidate.toml"
            recipe.write_text('fonts = { primary = "local" }\n'
                              '[sources.local]\npath = "source.ttf"\n', encoding="utf-8")
            output = folder / "output"
            output.mkdir()
            (output / "build.json").write_text("previous successful delivery")
            with patch("tools.fontbuild.builder.shutil.copyfile", side_effect=OSError("copy failed")):
                with self.assertRaisesRegex(OSError, "copy failed"):
                    build_fonts.build_fonts(recipe, output)
            self.assertEqual((output / "build.json").read_text(), "previous successful delivery")

    def test_unicode_subset_does_not_add_a_mirrored_character_owned_by_another_font(self):
        with source_font() as font:
            for table in font["cmap"].tables:
                if table.isUnicode() and table.format != 14:
                    table.cmap.update({0x2215: "H", 0x29F5: "water"})
            font_processing._subset(font, {ord("水"), 0x29F5})
            self.assertEqual(set(font.getBestCmap()), {ord("水"), 0x29F5})

    def test_whole_script_fit_preserves_relative_baselines_and_scales_positioning(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            reference, donor, output = folder / "base.ttf", folder / "donor.ttf", folder / "fit.ttf"
            with source_font() as base, source_font(donor=True) as source:
                for table in source["cmap"].tables:
                    if table.isUnicode():
                        table.cmap[0x301] = "acute"
                coordinates = base["glyf"]["H"].coordinates
                for i, (x, y) in enumerate(coordinates):
                    coordinates[i] = (x, y * 2 + 80)
                addOpenTypeFeaturesFromString(source, """
                    markClass acute <anchor 10 20> @marks;
                    feature mark { pos base a <anchor 100 600> mark @marks; } mark;
                    feature kern { pos H a -40; } kern;
                """)
                base.save(reference)
                source.save(donor)
            with patch("tools.fontbuild.processing.CACHE", folder / "cache"):
                fit_overlay(donor, reference, output, characters="western", fit="cap-height")
            with TTFont(output) as fitted:
                for char in "Ha":
                    glyph = fitted["glyf"][fitted.getBestCmap()[ord(char)]]
                    self.assertEqual((glyph.yMin, glyph.yMax), (80, 1280))
                self.assertEqual(fitted["hmtx"]["H"][0], 1000)
                lookups = fitted["GPOS"].table.LookupList.Lookup
                pair = next(x for x in lookups if x.LookupType == 2).SubTable[0]
                self.assertEqual(pair.PairSet[0].PairValueRecord[0].Value1.XAdvance, -80)
                mark = next(x for x in lookups if x.LookupType == 4).SubTable[0]
                anchor = mark.BaseArray.BaseRecord[0].BaseAnchor[0]
                self.assertEqual((anchor.XCoordinate, anchor.YCoordinate), (200, 1280))
                anchor = mark.MarkArray.MarkRecord[0].MarkAnchor
                self.assertEqual((anchor.XCoordinate, anchor.YCoordinate), (20, 120))

    def test_variable_recipe_input_selects_weight_and_pins_other_axes(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / "variable.ttf"
            with source_font() as font:
                font["fvar"] = newTable("fvar")
                font["fvar"].axes, font["fvar"].instances = [], []
                for tag, low, default, high, name_id in (
                    ("wght", 100, 400, 900, 256), ("wdth", 50, 100, 150, 257)
                ):
                    axis = Axis()
                    axis.axisTag, axis.minValue, axis.defaultValue, axis.maxValue = tag, low, default, high
                    axis.flags, axis.axisNameID = 0, name_id
                    font["fvar"].axes.append(axis)
                    font["name"].setName(tag, name_id, 3, 1, 0x409)
                font["gvar"] = newTable("gvar")
                font["gvar"].variations = {name: [] for name in font.getGlyphOrder()}
                font["gvar"].variations["H"] = [TupleVariation(
                    {"wght": (0, 1, 1)},
                    [(0, 0), (100, 0), (0, 0), (0, 0), (100, 0), (0, 0), (0, 0)],
                )]
                font.save(source)
            with patch("tools.fontbuild.processing.CACHE", folder / "cache"):
                prepared = font_processing.prepare_font(source, axes={"wght": 900})
                with self.assertRaisesRegex(ValueError, "Invalid variable font coordinate"):
                    font_processing.prepare_font(source, axes={"wght": 9999})
            with TTFont(prepared) as font:
                self.assertNotIn("fvar", font)
                self.assertNotIn("gvar", font)
                self.assertEqual(font["OS/2"].usWeightClass, 900)
                self.assertEqual(font["glyf"]["H"].xMax, 320)
                self.assertEqual(font["hmtx"].metrics["H"][0], 1100)

    def test_hinted_upm_conversion_requires_explicit_hint_removal(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / "hinted.ttf"
            with source_font() as font:
                program = Program()
                program.fromAssembly(["SVTCA[0]"])
                font["glyf"]["H"].program = program
                font.save(source)
            with patch("tools.fontbuild.processing.CACHE", folder / "cache"):
                with self.assertRaisesRegex(ValueError, "drop_hints=True"):
                    font_processing.prepare_font(source, upem=2048)
                result = font_processing.prepare_font(source, upem=2048, drop_hints=True)
            with TTFont(result) as font:
                self.assertEqual(font["head"].unitsPerEm, 2048)
                for name in font.getGlyphOrder():
                    font["glyf"][name]
                self.assertFalse(font_processing._has_hints(font))

    def test_otf_passthrough_and_explicit_cff_conversion_preserve_metrics_and_layout(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source, copy = folder / "source.otf", folder / "copy.otf"
            with cff_font() as font:
                font.save(source)
            font_processing.build_font(source, copy)
            self.assertEqual(source.read_bytes(), copy.read_bytes())
            with patch("tools.fontbuild.processing.CACHE", folder / "cache"):
                converted = font_processing.prepare_font(source, truetype=True, upem=2048)
            with TTFont(source) as original, TTFont(converted) as font:
                self.assertIn("glyf", font)
                self.assertNotIn("CFF ", font)
                self.assertEqual(set(original.getBestCmap()), set(font.getBestCmap()))
                for char, name in font.getBestCmap().items():
                    width = font["hmtx"].metrics[name][0] / font["head"].unitsPerEm
                    expected = original["hmtx"].metrics[original.getBestCmap()[char]][0] / 1000
                    self.assertAlmostEqual(width, expected, delta=1 / 2048)
                self.assertEqual(font["hhea"].ascent, round(880 * 2.048))
                # Cubic arch extrema and CJK variation mappings survive conversion.
                bounds = font.getGlyphSet()[font.getBestCmap()[ord("H")]]
                from fontTools.pens.boundsPen import BoundsPen
                pen = BoundsPen(font.getGlyphSet())
                bounds.draw(pen)
                self.assertAlmostEqual(pen.bounds[3] / 2048, .6, delta=.002)
                self.assertTrue(any(table.format == 14 for table in font["cmap"].tables))

    def test_collection_face_selection_is_explicit_and_supports_numeric_index(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / "fonts.ttc"
            with source_font() as base, source_font(donor=True) as donor:
                collection = TTCollection()
                collection.fonts = [base, donor]
                collection.save(source)
            with patch("tools.fontbuild.processing.CACHE", folder / "cache"):
                with self.assertRaisesRegex(ValueError, "Choose a collection face"):
                    font_processing.prepare_font(source)
                prepared = font_processing.prepare_font(source, face=1)
            with TTFont(prepared) as font:
                self.assertEqual(font["name"].getDebugName(6), "Donor-Regular")
                self.assertIn(ord("á"), font.getBestCmap())

    def test_recipe_can_share_archive_and_collection_without_overlay(self):
        stream = io.BytesIO()
        with source_font() as base, source_font(donor=True) as donor:
            collection = TTCollection()
            collection.fonts = [base, donor]
            collection.save(stream)
        payload = archive_bytes({"fonts/regular.ttc": stream.getvalue()})
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            script = folder / "candidate.toml"
            script.write_text('''fonts = { primary = "local", shared = "local" }
[sources.local]
name = "Test collection"
url = "https://example.test/fonts.zip"
member = "fonts/regular.ttc"
face = "Base-Regular"
''', encoding="utf-8")
            with patch("tools.fontbuild.sources._request", return_value=payload) as request, \
                 patch("tools.fontbuild.sources.CACHE", folder / "cache"), \
                 patch("tools.fontbuild.processing.CACHE", folder / "cache"):
                assets = build_fonts.build_fonts(script, folder / "output")
                request.assert_called_once()
                (folder / "output/stale.ttf").write_bytes(b"old font")
                (folder / "output/inputs").mkdir()
                (folder / "output/inputs/debug.json").write_text("old report")
                with patch("tools.fontbuild.sources._request", side_effect=AssertionError("network")):
                    repeated = build_fonts.build_fonts(script, folder / "output")
                self.assertEqual(assets, repeated)
            self.assertEqual(set(assets), {"primary", "shared"})
            self.assertEqual(len(set(assets.values())), 1)
            with TTFont(assets["primary"]) as font:
                self.assertIn(ord("水"), font.getBestCmap())
                self.assertNotIn(ord("á"), font.getBestCmap())
            self.assertEqual({path.name for path in (folder / "output").iterdir()},
                             {"primary.ttf", "build.json"})
            delivery = json.loads((folder / "output/build.json").read_text())
            for label, report_path in delivery["validation"].items():
                validation = json.loads(Path(report_path).read_text())
                self.assertEqual(validation["sha256"],
                                 font_processing.sha(assets[label].read_bytes()))
            self.assertEqual(delivery["construction"]["bases"],
                             {"primary": "local", "shared": "local"})
            self.assertEqual(delivery["construction"]["sources"]["local"], "Test collection")
            reports = [json.loads(path.read_text()) for path in build_fonts.CACHE.rglob("primary.json")]
            self.assertTrue(any(report["verification"]["source_font_copied_byte_for_byte"]
                                for report in reports))

    def test_recipe_contract_failure_preserves_previous_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            recipe = folder / "candidate.toml"
            output = folder / "output"
            output.mkdir()
            (output / "build.json").write_text("previous successful build")
            recipe.write_text("fonts = {}\n")
            with self.assertRaisesRegex(ValueError, "nonempty mapping"):
                build_fonts.build_fonts(recipe, output)
            self.assertEqual((output / "build.json").read_text(), "previous successful build")

    def test_recipe_invalidates_when_input_or_recipe_changes_and_reuses_offline(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            base_path, donor_path = folder / "base.ttf", folder / "donor.ttf"
            base_path.write_bytes(font_bytes())
            donor_path.write_bytes(font_bytes(donor=True))
            recipe = folder / "recipe.py"
            recipe.write_text("# candidate recipe\n")
            output = folder / "output.ttf"
            font_processing.build_font(base_path, output, overlay=donor_path, recipe=recipe)
            first = json.loads(output.with_suffix(".json").read_text())
            with patch("tools.fontbuild.processing.merge_fonts", side_effect=AssertionError("cache missed")):
                self.assertEqual(font_processing.build_font(
                    base_path, output, overlay=donor_path, recipe=recipe), output)
            with TTFont(donor_path) as changed:
                width, bearing = changed["hmtx"].metrics["H"]
                changed["hmtx"].metrics["H"] = (width + 20, bearing)
                stream = io.BytesIO()
                changed.save(stream)
            donor_path.write_bytes(stream.getvalue())
            font_processing.build_font(base_path, output, overlay=donor_path, recipe=recipe)
            second = json.loads(output.with_suffix(".json").read_text())
            self.assertNotEqual(first["cache_key"], second["cache_key"])
            self.assertNotEqual(first["sha256"], second["sha256"])
            recipe.write_text("# changed candidate recipe\n")
            font_processing.build_font(base_path, output, overlay=donor_path, recipe=recipe)
            third = json.loads(output.with_suffix(".json").read_text())
            self.assertNotEqual(second["cache_key"], third["cache_key"])

    def test_ownership_composite_closure_and_cjk_line_metrics(self):
        with source_font() as base, source_font(donor=True) as donor:
            merged = font_processing.merge_fonts(base, donor, "sc")
        with merged:
            stream = io.BytesIO()
            merged.save(stream)
        with source_font() as base, source_font(donor=True) as donor, TTFont(
            io.BytesIO(stream.getvalue())
        ) as output:
            report = font_processing.verify_merged(base, donor, output)
            self.assertEqual(report["lgc_owned"], 3)
            self.assertEqual(report["cjk_owned"], 1)
            self.assertEqual(report["variation_sequences_checked"], 1)
            self.assertEqual((output["hhea"].ascent, output["hhea"].descent), (880, -120))
            self.assertEqual(output["OS/2"].sTypoAscender, 880)
            self.assertEqual(output["hmtx"].metrics[output.getBestCmap()[ord("H")]][0], 500)
            self.assertEqual(output["hmtx"].metrics[output.getBestCmap()[ord("水")]][0], 1000)
            for name_id in (1, 4, 6, 16):
                self.assertEqual(output["name"].getDebugName(name_id), "sc")
            self.assertIn("GPOS", output)
            pair = output["GPOS"].table.LookupList.Lookup[0].SubTable[0]
            self.assertEqual(pair.PairSet[0].PairValueRecord[0].Value1.XAdvance, -40)

    def test_refuse_silent_loss_of_donor_glyph_hints(self):
        with source_font() as base, source_font(donor=True) as donor:
            program = Program()
            program.fromAssembly(["SVTCA[0]"])
            donor["glyf"]["H"].program = program
            with self.assertRaisesRegex(ValueError, "hinting would be discarded"):
                font_processing.merge_fonts(base, donor, "sc")

    def test_url_cache_reuses_offline_refreshes_and_preserves_valid_font_on_error(self):
        stream = io.BytesIO()
        with source_font() as font:
            font.save(stream)
        data = stream.getvalue()
        stream = io.BytesIO()
        with source_font(donor=True) as font:
            font.save(stream)
        replacement = stream.getvalue()
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            with patch("tools.fontbuild.sources._request", return_value=data) as request:
                path = fonts.download_font("https://example.test/font.ttf", cache_dir=cache)
                request.assert_called_once()
            with patch("tools.fontbuild.sources._request", side_effect=AssertionError("unexpected network")):
                self.assertEqual(fonts.download_font("https://example.test/font.ttf",
                                                    cache_dir=cache), path)
            with patch("tools.fontbuild.sources._request", return_value=replacement):
                fonts.download_font("https://example.test/font.ttf", cache_dir=cache, refresh=True)
            self.assertEqual(path.read_bytes(), replacement)
            with patch("tools.fontbuild.sources._request", return_value=b"<html>service unavailable</html>"):
                with self.assertRaisesRegex(ValueError, "not a readable font"):
                    fonts.download_font("https://example.test/font.ttf", cache_dir=cache, refresh=True)
            self.assertEqual(path.read_bytes(), replacement)
            path.write_bytes(b"corrupt cached font")
            with patch("tools.fontbuild.sources._request", return_value=data):
                fonts.download_font("https://example.test/font.ttf", cache_dir=cache)
            self.assertEqual(path.read_bytes(), data)

    def test_archive_formats_select_exact_member_and_reuse_offline(self):
        data, donor = font_bytes(), font_bytes(donor=True)
        for kind in ("zip", "w", "w:gz", "w:bz2", "w:xz"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                cache = Path(directory)
                payload = archive_bytes({"ttf/base.ttf": data, "ttf/donor.ttf": donor,
                                         "unused.txt": b"not a font"}, kind)
                url = "https://example.test/download"  # No filename extension required.
                with patch("tools.fontbuild.sources._request", return_value=payload) as request:
                    base = fonts.download_font(url, member="ttf/base.ttf", cache_dir=cache)
                    other = fonts.download_font(url, member="ttf/donor.ttf", cache_dir=cache)
                    request.assert_called_once_with(url)
                self.assertNotEqual(base, other)
                self.assertEqual(base.read_bytes(), data)
                self.assertEqual(other.read_bytes(), donor)
                base.unlink()  # Recreate from the archive cache with no network.
                with patch("tools.fontbuild.sources._request", side_effect=AssertionError("unexpected network")):
                    self.assertEqual(fonts.download_font(url, member="ttf/base.ttf", cache_dir=cache), base)
                    self.assertEqual(base.read_bytes(), data)

    def test_refresh_archive_invalidates_other_members_and_preserves_on_failure(self):
        data, donor = font_bytes(), font_bytes(donor=True)
        url = "https://example.test/fonts.zip"
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            with patch("tools.fontbuild.sources._request", return_value=archive_bytes({"a.ttf": data, "b.ttf": donor})):
                fonts.download_font(url, member="a.ttf", cache_dir=cache)
                old = fonts.download_font(url, member="b.ttf", cache_dir=cache)
            replacement = archive_bytes({"a.ttf": donor, "b.ttf": data})
            with patch("tools.fontbuild.sources._request", return_value=replacement):
                fonts.download_font(url, member="a.ttf", cache_dir=cache, refresh=True)
            with patch("tools.fontbuild.sources._request", side_effect=AssertionError("unexpected network")):
                current = fonts.download_font(url, member="b.ttf", cache_dir=cache)
            self.assertNotEqual(current, old)
            self.assertEqual(current.read_bytes(), data)
            for invalid in (b"<html>error</html>", archive_bytes({"a.ttf": b"invalid"}),
                            archive_bytes({"other.ttf": data})):
                with patch("tools.fontbuild.sources._request", return_value=invalid), self.assertRaises(ValueError):
                    fonts.download_font(url, member="a.ttf", cache_dir=cache, refresh=True)
                with patch("tools.fontbuild.sources._request", side_effect=AssertionError("unexpected network")):
                    kept = fonts.download_font(url, member="a.ttf", cache_dir=cache)
                    self.assertEqual(kept.read_bytes(), donor)

    def test_archive_rejects_ambiguous_missing_nonfile_and_oversize_members(self):
        data = font_bytes()
        duplicate = io.BytesIO()
        with ZipFile(duplicate, "w") as archive:
            archive.writestr("font.ttf", data)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                archive.writestr("font.ttf", data)
        linked = io.BytesIO()
        with tarfile.open(fileobj=linked, mode="w") as archive:
            entry = tarfile.TarInfo("font.ttf")
            entry.type, entry.linkname = tarfile.SYMTYPE, "other.ttf"
            archive.addfile(entry)
        for payload, member in ((duplicate.getvalue(), "font.ttf"),
                                (linked.getvalue(), "font.ttf"),
                                (archive_bytes({"folder/": b""}), "folder/"),
                                (archive_bytes({"font.ttf": data}), "missing.ttf")):
            with self.subTest(member=member), self.assertRaisesRegex(ValueError, "exactly one"):
                fonts._archive_font(payload, member)
        with patch("tools.fontbuild.sources.FONT_LIMIT", 1), self.assertRaisesRegex(ValueError, "size limit"):
            fonts._archive_font(archive_bytes({"font.ttf": data}), "font.ttf")


if __name__ == "__main__":
    unittest.main()

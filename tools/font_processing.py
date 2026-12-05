"""Reusable font operations for ordinary Python recipes; no source configuration."""
from __future__ import annotations

import copy
import hashlib
import io
import json
from pathlib import Path

import fontTools
from fontTools import subset
from fontTools.fontBuilder import FontBuilder
from fontTools.merge import Merger
from fontTools.merge.options import Options as MergeOptions
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTCollection, TTFont, newTable
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools.varLib.instancer import instantiateVariableFont

from .fonts import CACHE, _archive_font, _atomic_write


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _subset(font: TTFont, codepoints: set[int]) -> None:
    options = subset.Options(layout_features=["*"], notdef_outline=True, glyph_names=True,
                             retain_all_variation_sequences=True)
    options.drop_tables += ["FFTM", "DSIG"]
    worker = subset.Subsetter(options=options)
    worker.populate(unicodes=codepoints)
    worker.subset(font)
    if set(font.getBestCmap()) != codepoints:
        raise ValueError("Subsetting changed the assigned Unicode coverage")


def _has_hints(font: TTFont) -> bool:
    return any(
        hasattr(glyph, "program") and glyph.program.getBytecode()
        for glyph in font["glyf"].glyphs.values()
    )


def _rename(font: TTFont, region: str, copyrights: list[str], license_text: str,
            source_names: list[str]) -> None:
    family = f"ZS Better Fonts {region}"
    font["name"] = newTable("name")
    records = {
        0: "\n".join(dict.fromkeys(copyrights)),
        1: family,
        2: "Regular",
        3: f"0.001;ZSBFonts;ZSBetterFonts-{region}-Regular",
        4: f"{family} Regular",
        5: "Version 0.001",
        6: f"ZSBetterFonts-{region}-Regular",
        10: "Derived from " + " and ".join(source_names) + ". "
            "The overlay input owns its mapped characters; the base supplies the remainder. "
            "Original outline scale and horizontal advances are retained.",
        13: license_text,
        16: family,
        17: "Regular",
    }
    for name_id, value in records.items():
        font["name"].setName(value, name_id, 3, 1, 0x409)


def merge_fonts(cjk: TTFont, lgc: TTFont, region: str) -> TTFont:
    """Merge disjoint Unicode subsets; inputs are mutated, outlines are unscaled.

    CJK is first so FontTools retains its glyph instructions and CVT. The pinned
    Latin input has no glyph instructions; reject hints rather than lose them.
    CJK BASE/vertical metrics and horizontal line metrics remain the reference.
    """
    for font in (cjk, lgc):
        if "glyf" not in font or "fvar" in font or font.flavor is not None:
            raise ValueError("This recipe requires uncompressed static glyf TTFs")
        # Expand lazy glyph records before checking their instruction programs.
        for name in font.getGlyphOrder():
            font["glyf"][name]
    if cjk["head"].unitsPerEm != lgc["head"].unitsPerEm:
        raise ValueError("This recipe requires matching unitsPerEm")
    if _has_hints(lgc):
        raise ValueError("Latin glyph hinting would be discarded by FontTools merge")

    copyrights = [font["name"].getDebugName(0) or "" for font in (cjk, lgc)]
    copyrights.append("Derived from " + " and ".join(
        font["name"].getDebugName(1) or "unnamed source" for font in (cjk, lgc)) + ".")
    source_names = [font["name"].getDebugName(1) or "unnamed source" for font in (cjk, lgc)]
    license_text = "\n".join(dict.fromkeys(
        font["name"].getDebugName(13) or "" for font in (cjk, lgc)))
    created = cjk["head"].created
    modified = max(cjk["head"].modified, lgc["head"].modified)
    line_metrics = (cjk["hhea"].ascent, cjk["hhea"].descent, cjk["hhea"].lineGap)
    typo_metrics = (cjk["OS/2"].sTypoAscender, cjk["OS/2"].sTypoDescender,
                    cjk["OS/2"].sTypoLineGap)
    lgc_heights = {field: getattr(lgc["OS/2"], field)
                     for field in ("sxHeight", "sCapHeight")
                     if hasattr(lgc["OS/2"], field)}
    lgc_points = set(lgc.getBestCmap())
    cjk_points = set(cjk.getBestCmap()) - lgc_points
    _subset(cjk, cjk_points)
    _subset(lgc, lgc_points)

    # No Latin glyph programs use these font-wide programs. Do not combine them
    # with the CJK font's instruction environment.
    for tag in ("prep", "fpgm", "cvt ", "DSIG", "FFTM"):
        if tag in lgc:
            del lgc[tag]
    baseline = copy.deepcopy(cjk.get("BASE"))
    cjk_order = cjk.getGlyphOrder()[:]
    if "vmtx" in cjk:
        lgc["vhea"] = copy.deepcopy(cjk["vhea"])
        lgc["vmtx"] = newTable("vmtx")
        lgc["vmtx"].metrics = {
            name: (cjk["head"].unitsPerEm,
                   line_metrics[0] - getattr(lgc["glyf"][name], "yMax", 0))
            for name in lgc.getGlyphOrder()
        }

    # FontTools cannot merge BASE; its references stay valid because the first
    # font's glyph names and order are unchanged by the merger.
    merged = Merger(MergeOptions(drop_tables=["BASE", "DSIG", "FFTM"])).merge([cjk, lgc])
    if merged.getGlyphOrder()[:len(cjk_order)] != cjk_order:
        raise ValueError("First font glyph order changed; cannot restore BASE safely")
    if baseline is not None:
        merged["BASE"] = baseline
    if set(merged.getBestCmap()) != cjk_points | lgc_points:
        raise ValueError("Merge lost or added nominal Unicode mappings")
    if len(merged.getGlyphOrder()) > 65535:
        raise ValueError("Output exceeds the conventional TrueType glyph limit")
    merged["hhea"].ascent, merged["hhea"].descent, merged["hhea"].lineGap = line_metrics
    (merged["OS/2"].sTypoAscender, merged["OS/2"].sTypoDescender,
     merged["OS/2"].sTypoLineGap) = typo_metrics
    for field, value in lgc_heights.items():
        setattr(merged["OS/2"], field, value)
    merged["OS/2"].usWinAscent = max(merged["OS/2"].usWinAscent, merged["head"].yMax)
    merged["OS/2"].usWinDescent = max(merged["OS/2"].usWinDescent, -merged["head"].yMin)
    merged["head"].created, merged["head"].modified = created, modified
    merged.recalcTimestamp = False
    _rename(merged, region, copyrights, license_text, source_names)
    license_urls = [font["name"].getDebugName(14) for font in (cjk, lgc)]
    merged["name"].setName("\n".join(dict.fromkeys(url for url in license_urls if url)),
                           14, 3, 1, 0x409)
    return merged


def verify_merged(cjk: TTFont, lgc: TTFont, merged: TTFont) -> dict:
    """Compare every nominal/variation outline, hmtx and glyph program with its owner."""
    cmaps = [font.getBestCmap() for font in (cjk, lgc, merged)]
    if set(cmaps[2]) != set(cmaps[0]) | set(cmaps[1]):
        raise ValueError("Output coverage differs from the complete source union")
    glyph_sets = [font.getGlyphSet() for font in (cjk, lgc, merged)]
    signatures: dict[tuple[int, str], tuple] = {}

    def signature(index: int, name: str) -> tuple:
        key = (index, name)
        if key not in signatures:
            pen = DecomposingRecordingPen(glyph_sets[index])
            glyph_sets[index][name].draw(pen)
            signatures[key] = (
                sha(repr(pen.value).encode("utf-8")),
                (cjk, lgc, merged)[index]["hmtx"].metrics[name],
                getattr((cjk, lgc, merged)[index]["glyf"][name], "program", None),
            )
            outline, metrics, program = signatures[key]
            signatures[key] = (outline, metrics, bytes(program.getBytecode()) if program else b"")
        return signatures[key]

    for codepoint, name in cmaps[2].items():
        owner = int(codepoint in cmaps[1])
        if signature(owner, cmaps[owner][codepoint]) != signature(2, name):
            raise ValueError(f"Wrong owner, outline or hmtx for U+{codepoint:04X}")

    def variations(font: TTFont) -> dict:
        return {(selector, codepoint): name
                for table in font["cmap"].tables if table.format == 14
                for selector, mappings in table.uvsDict.items()
                for codepoint, name in mappings}

    expected = {sequence: (0, name) for sequence, name in variations(cjk).items()
                if sequence[1] not in cmaps[1]}
    expected.update({sequence: (1, name) for sequence, name in variations(lgc).items()})
    actual = variations(merged)
    if set(expected) != set(actual):
        raise ValueError("Merge changed the assigned Unicode variation sequences")
    for sequence, (owner, source_name) in expected.items():
        source_name = source_name or cmaps[owner][sequence[1]]
        output_name = actual[sequence] or cmaps[2][sequence[1]]
        if signature(owner, source_name) != signature(2, output_name):
            raise ValueError(f"Changed variation sequence {sequence}")
    if "cvt " in cjk and cjk["cvt "].values != merged["cvt "].values:
        raise ValueError("CJK hinting control values changed")
    # Force all retained tables to parse, and every composite to resolve.
    merged.ensureDecompiled()
    for name in merged.getGlyphOrder():
        glyph = merged["glyf"][name]
        if glyph.isComposite():
            for component in glyph.components:
                if component.glyphName not in merged["glyf"]:
                    raise ValueError("Dangling composite glyph reference")
    return {"nominal_characters_checked": len(cmaps[2]),
            "lgc_owned": len(cmaps[1]),
            "cjk_owned": len(set(cmaps[0]) - set(cmaps[1])),
            "all_nominal_outlines_and_hmtx_match_owner": True,
            "glyph_instructions_match_owner": True,
            "variation_sequences_checked": len(expected),
            "all_tables_decompiled": True, "composite_references_resolved": True}


def prepare_font(source: Path, *, member: str | None = None,
                 face: int | str | None = None, axes: dict[str, float] | None = None,
                 truetype: bool = False, upem: int | None = None,
                 drop_hints: bool = False) -> Path:
    """Select a face, make it static, and optionally convert it for a merge.

    CFF-to-glyf conversion approximates cubics within UPM/1000 font units and
    does not transfer PostScript hinting. It is explicit via truetype=True.
    """
    data = Path(source).read_bytes()
    if member is not None:
        data = _archive_font(data, member)
    if data[:4] == b"ttcf":
        with TTCollection(io.BytesIO(data), lazy=True) as collection:
            names = [font["name"].getDebugName(6) for font in collection.fonts]
            if face is None and len(names) == 1:
                face = 0
            if isinstance(face, str):
                matches = [i for i, name in enumerate(names) if name == face]
                if len(matches) != 1:
                    raise ValueError(f"Collection face {face!r} is missing or ambiguous: {names}")
                face = matches[0]
            if type(face) is not int or not 0 <= face < len(names):
                raise ValueError(f"Choose a collection face by index or PostScript name: {names}")
        font = TTFont(io.BytesIO(data), fontNumber=face, recalcTimestamp=False)
    else:
        font = TTFont(io.BytesIO(data), recalcTimestamp=False)
        if face is not None and face not in (0, font["name"].getDebugName(6)):
            font.close()
            raise ValueError(f"Face {face!r} does not match the standalone font")
    try:
        if "fvar" in font:
            defaults = {axis.axisTag: axis.defaultValue for axis in font["fvar"].axes}
            for tag, value in (axes or {}).items():
                axis = next((axis for axis in font["fvar"].axes if axis.axisTag == tag), None)
                if (axis is None or type(value) not in (int, float)
                        or not axis.minValue <= value <= axis.maxValue):
                    raise ValueError(f"Invalid variable font coordinate: {tag}={value}")
            instance = instantiateVariableFont(font, defaults | (axes or {}),
                                              inplace=False, static=True,
                                              downgradeCFF2="CFF2" in font)
            font.close()
            font = instance
        elif axes:
            raise ValueError("Axis coordinates require a variable font")
        font.flavor = None
        if truetype and "glyf" not in font:
            if "CFF " not in font:
                raise ValueError("TrueType conversion requires CFF outlines")
            glyph_set = font.getGlyphSet()
            glyphs = {}
            for name in font.getGlyphOrder():
                pen = TTGlyphPen(glyph_set)
                glyph_set[name].draw(Cu2QuPen(pen, font["head"].unitsPerEm / 1000,
                                             reverse_direction=True))
                glyphs[name] = pen.glyph()
            del font["CFF "]
            if "VORG" in font:
                del font["VORG"]
            font.sfntVersion = "\x00\x01\x00\x00"
            # Parse post while the original maxp still gives its glyph count.
            font["post"].formatType = 2.0
            font["post"].extraNames, font["post"].mapping = [], {}
            font["glyf"] = newTable("glyf")
            builder = FontBuilder(font=font, isTTF=True)
            builder.setupGlyf(glyphs)
            builder.setupMaxp()
        if drop_hints and "glyf" in font:
            font["glyf"].removeHinting()
            for tag in ("prep", "fpgm", "cvt "):
                if tag in font:
                    del font[tag]
        if upem is not None and upem != font["head"].unitsPerEm:
            if "glyf" in font:
                for name in font.getGlyphOrder():
                    font["glyf"][name]
                if _has_hints(font):
                    raise ValueError("UPM conversion of hinted outlines requires drop_hints=True")
            scale_upem(font, upem)
        if "DSIG" in font:
            del font["DSIG"]
        stream = io.BytesIO()
        font.save(stream)
        data = stream.getvalue()
        suffix = ".ttf" if "glyf" in font else ".otf"
    finally:
        font.close()
    # Content-addressed preparation permits reuse across recipes and regions.
    destination = CACHE / "prepared" / (sha(data) + suffix)
    if not destination.exists() or destination.read_bytes() != data:
        _atomic_write(destination, data)
    return destination


def build_font(base: Path, output: Path, *, overlay: Path | None = None,
               region: str = "candidate", recipe: Path | None = None) -> Path:
    """Build one standalone font. Omit overlay to preserve the base byte for byte.

    Merge inputs must already be static glyf fonts with equal UPM. Recipes may
    use prepare_font or their own Python tools to satisfy these requirements.
    """
    base, output = Path(base), Path(output)
    paths = [base] + ([Path(overlay)] if overlay is not None else [])
    inputs = [{"cache_path": str(path.resolve()), "sha256": sha(path.read_bytes())}
              for path in paths]
    cache_key = sha(json.dumps({
        "inputs": inputs, "region": region, "fonttools": fontTools.__version__,
        "recipe_sha256": sha(Path(recipe).read_bytes()) if recipe is not None else None,
        "processing_sha256": sha(Path(__file__).read_bytes()),
    }, sort_keys=True).encode())
    report_path = output.with_suffix(".json")
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if report["cache_key"] == cache_key and sha(output.read_bytes()) == report["sha256"]:
            print(f"Reusing verified font: {output}", flush=True)
            return output
    except (OSError, ValueError, KeyError, TypeError):
        pass
    print(f"Building font: {output.name}", flush=True)
    versions = []
    for path in paths:
        with TTFont(path, recalcTimestamp=False) as font:
            if "fvar" in font or font.flavor is not None:
                raise ValueError("Prepare a static, uncompressed font before building")
            if not font.getBestCmap():
                raise ValueError("Font has no Unicode character map")
            versions.append(font["name"].getDebugName(5))
    if overlay is None:
        data = base.read_bytes()
        verification = {"source_font_copied_byte_for_byte": True}
    else:
        with TTFont(base, recalcTimestamp=False) as cjk, TTFont(
            overlay, recalcTimestamp=False
        ) as donor:
            merged = merge_fonts(cjk, donor, region)
        try:
            stream = io.BytesIO()
            merged.save(stream)
            data = stream.getvalue()
        finally:
            merged.close()
        print(f"Checking every character and variation sequence: {output.name}", flush=True)
        with TTFont(base) as cjk, TTFont(overlay) as donor, TTFont(io.BytesIO(data)) as checked:
            verification = verify_merged(cjk, donor, checked)
    with TTFont(io.BytesIO(data)) as checked:
        suffix = ".ttf" if "glyf" in checked else ".otf"
        if output.suffix.lower() != suffix:
            raise ValueError(f"Output extension must be {suffix}: {output}")
        metadata = {"glyphs": checked["maxp"].numGlyphs,
                    "units_per_em": checked["head"].unitsPerEm,
                    "tables": list(checked.keys()),
                    "hhea": {field: getattr(checked["hhea"], field)
                             for field in ("ascent", "descent", "lineGap")}}
    report = {
        "recipe": str(Path(recipe).resolve()) if recipe is not None else None,
        "region": region, "cache_key": cache_key,
        "inputs": [dict(item, font_version=version)
                   for item, version in zip(inputs, versions, strict=True)],
        "fonttools": fontTools.__version__, "sha256": sha(data), "bytes": len(data),
        "font": metadata, "verification": verification,
        "policy": "Base copied unchanged" if overlay is None else
                  "Donor cmap overrides base; base horizontal line metrics and BASE retained. "
                  "No further outline or advance changes after input preparation.",
        "limits": "Font-asset verification only, relative to the prepared inputs; "
                  "does not establish pre-conversion outline equality or in-game acceptance.",
    }
    _atomic_write(output, data)
    _atomic_write(report_path, (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode())
    print(f"Built {output} ({len(data):,} bytes)", flush=True)
    return output

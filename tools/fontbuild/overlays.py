"""Select and fit a donor layer without recipe-specific FontTools code."""
from __future__ import annotations

import io
import json
import re
import unicodedata
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.scaleUpem import ScalerVisitor
from fontTools.ttLib.tables import otTables
from fontTools.ttLib.ttVisitor import TTVisitor
from fontTools.unicodedata import script

from tools.fontbuild.processing import _subset, prepare_font, sha
from tools.fontbuild.sources import _atomic_write

HAN = "水中日月田国木永人大小"
PROBES = {"han": (HAN, HAN), "hangul": ("가나다라마바사아자차카타파하", HAN),
          "cap-height": ("H", "H")}


class _AnchorShift(TTVisitor):
    def __init__(self, amount):
        self.amount = amount


@_AnchorShift.register_attr(otTables.Anchor, "YCoordinate")
def visit(visitor, obj, attr, value):
    setattr(obj, attr, round(value + visitor.amount))


def select_points(points: set[int], characters: str | list[str]) -> set[int]:
    if isinstance(characters, list) and characters:
        ranges = []
        for item in characters:
            if not isinstance(item, str):
                raise ValueError("Unicode ranges must be strings")
            match = re.fullmatch(r"U\+([0-9A-Fa-f]{4,6})(?:-([0-9A-Fa-f]{4,6}))?", item)
            if not match:
                raise ValueError(f"Invalid Unicode range: {item}")
            first, last = int(match[1], 16), int(match[2] or match[1], 16)
            if not 0 <= first <= last <= 0x10FFFF:
                raise ValueError(f"Invalid Unicode range: {item}")
            ranges.append((first, last))
        return {cp for cp in points if any(first <= cp <= last for first, last in ranges)}
    if characters == "all":
        return points.copy()
    if characters == "hangul":
        return {cp for cp in points if any(first <= cp <= last for first, last in (
            (0x1100, 0x11FF), (0x3130, 0x318F), (0xA960, 0xA97F),
            (0xAC00, 0xD7AF), (0xD7B0, 0xD7FF)))}
    if characters == "western":
        return {cp for cp in points if (script(cp) in {"Latn", "Grek", "Cyrl", "Zyyy", "Zinh"}
                                       or unicodedata.category(chr(cp)) == "Co")
                and not (0x3000 <= cp <= 0x303F or 0xFE10 <= cp <= 0xFE4F
                         or 0xFF00 <= cp <= 0xFFEF)}
    raise ValueError(f"Unknown character selection: {characters}")


def _bounds(font: TTFont, text: str) -> tuple[float, float]:
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    boxes = []
    for char in text:
        if ord(char) not in cmap:
            raise ValueError(f"Fitting sample contains missing character: {char}")
        pen = BoundsPen(glyphs)
        glyphs[cmap[ord(char)]].draw(pen)
        if pen.bounds is not None:
            boxes.append(pen.bounds)
    if not boxes:
        raise ValueError("Fitting sample has no visible outlines")
    return min(b[1] for b in boxes), max(b[3] for b in boxes)


def transform_glyphs(font: TTFont, scale: float, shift: float, upem: int) -> None:
    # Scale OpenType positioning and font-wide metrics with the geometry.
    ScalerVisitor(scale).visit(font)
    if "GPOS" in font:
        _AnchorShift(shift).visit(font["GPOS"])
    glyphs = font.getGlyphSet()
    transformed = {}
    advances = {}
    for name in font.getGlyphOrder():
        recording = DecomposingRecordingPen(glyphs)
        glyphs[name].draw(recording)
        pen = TTGlyphPen(None)
        recording.replay(TransformPen(pen, (1, 0, 0, 1, 0, shift)))
        transformed[name] = pen.glyph()
        advance, _ = font["hmtx"].metrics[name]
        transformed[name].recalcBounds(font["glyf"])
        advances[name] = (advance, getattr(transformed[name], "xMin", 0))
    font["glyf"].glyphs = transformed
    font["hmtx"].metrics = advances
    font["head"].unitsPerEm = upem
    for tag in ("BASE", "VORG", "vhea", "vmtx", "hdmx", "LTSH"):
        if tag in font:
            del font[tag]
    for field in ("sxHeight", "sCapHeight"):
        if hasattr(font["OS/2"], field):
            setattr(font["OS/2"], field, round(getattr(font["OS/2"], field) + shift))
    for field in ("ascent", "descent"):
        setattr(font["hhea"], field, round(getattr(font["hhea"], field) + shift))


def fit_overlay(source: Path, reference: Path, output: Path, *,
                characters: str | list[str] = "all", mode: str = "replace",
                fit: str | dict = "none", scale: float = 1.0,
                shift_em: float = 0.0, prepared_source: Path | None = None) -> Path | None:
    """One transform for the complete selected layer; empty selections are skipped."""
    if mode not in {"replace", "missing"}:
        raise ValueError("Overlay mode must be replace or missing")
    with TTFont(reference) as base:
        upem = base["head"].unitsPerEm
        base_points = set(base.getBestCmap())
    prepared = prepared_source or prepare_font(source, truetype=True, drop_hints=True)
    with TTFont(prepared, recalcTimestamp=False) as font:
        cmap = font.getBestCmap()
        points = select_points(set(cmap), characters)
        if mode == "missing":
            points -= base_points
        if not points:
            return None
        if fit == "none":
            old_bottom = bottom = 0
            old_top, top = font["head"].unitsPerEm, upem
        else:
            source_sample, target_sample = PROBES[fit] if isinstance(fit, str) else (fit["source"], fit["target"])
            old_bottom, old_top = _bounds(font, source_sample)
            with TTFont(reference) as base:
                bottom, top = _bounds(base, target_sample)
        if old_top <= old_bottom or top <= bottom:
            raise ValueError("Fitting samples must have positive heights")
        _subset(font, points)
        scale = (top - bottom) / (old_top - old_bottom) * scale
        shift = bottom - old_bottom * scale + shift_em * upem
        transform_glyphs(font, scale, shift, upem)
        output.parent.mkdir(parents=True, exist_ok=True)
        stream = io.BytesIO()
        font.save(stream)
        _atomic_write(output, stream.getvalue())
    output.with_suffix(".fit.json").write_text(json.dumps({
        "sha256": sha(output.read_bytes()), "source": str(source.resolve()), "reference": str(reference.resolve()),
        "source_sample_bounds": [old_bottom, old_top], "reference_bounds": [bottom, top],
        "scale": scale, "baseline_translation": shift, "target_upem": upem,
        "method": "One affine transform for the entire donor script; integer rounding, "
                  "OpenType positioning scaled and anchors translated. No per-character fitting.",
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output

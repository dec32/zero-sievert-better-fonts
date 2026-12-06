"""Default font recipe. Alternative candidates can be ordinary Python scripts.

Run: .venv/Scripts/python.exe font_recipe.py [--region sc] [--refresh]
JP Kosugi Maru, TC jf open-huninn, SC ChillRoundF; Gowun Dodum supplies Hangul.
Saira supplies Western text. JP/KR share an asset with different script coverage.
"""
import json
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.scaleUpem import ScalerVisitor
from fontTools.ttLib.tables import otTables
from fontTools.ttLib.ttVisitor import TTVisitor

from tools.font_processing import _subset, build_font, prepare_font
from tools.fonts import download_font


class _AnchorShift(TTVisitor):
    def __init__(self, amount):
        self.amount = amount


@_AnchorShift.register_attr(otTables.Anchor, "YCoordinate")
def visit(visitor, obj, attr, value):
    setattr(obj, attr, round(value + visitor.amount))

SOURCES = {
    "sc": ("https://github.com/Warren2060/ChillRound/releases/download/"
           "v3.200/ChillRoundF_v3.200.zip", "ChillRoundF_v3.200/ChillRoundFRegular.ttf"),
    "tc": ("https://raw.githubusercontent.com/justfont/open-huninn-font/"
           "master/font/jf-openhuninn-2.1.ttf", None),
    "jp": ("https://raw.githubusercontent.com/google/fonts/main/apache/"
           "kosugimaru/KosugiMaru-Regular.ttf", None),
    "kr": ("https://raw.githubusercontent.com/google/fonts/main/ofl/"
           "gowundodum/GowunDodum-Regular.ttf", None),
    "western": ("https://raw.githubusercontent.com/google/fonts/main/ofl/saira/"
                "Saira%5Bwdth,wght%5D.ttf", None),
}


def _hangul(codepoint: int) -> bool:
    return any(start <= codepoint <= end for start, end in (
        (0x1100, 0x11FF), (0x3130, 0x318F), (0xA960, 0xA97F),
        (0xAC00, 0xD7AF), (0xD7B0, 0xD7FF)))


def _bounds(font: TTFont, text: str) -> tuple[float, float]:
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    boxes = []
    for char in text:
        pen = BoundsPen(glyphs)
        glyphs[cmap[ord(char)]].draw(pen)
        if pen.bounds is not None:
            boxes.append(pen.bounds)
    return min(b[1] for b in boxes), max(b[3] for b in boxes)


def _fit_overlay(source: Path, reference: Path, output: Path, *, hangul: bool,
                 fallback: bool = False) -> Path:
    """Fit one entire donor script, preserving relative glyph positions.

    Hangul shares the Han reference frame; Western capitals share the base's H.
    No character receives its own correction. Prepared donors are unhinted because
    their outlines, advances and UPM change; the CJK base keeps its instructions.
    """
    with TTFont(reference) as base:
        upem = base["head"].unitsPerEm
        base_points = set(base.getBestCmap())
        bottom, top = _bounds(base, "水中日月田国木永人大小" if hangul or fallback else "H")
    prepared = prepare_font(source, drop_hints=True)
    with TTFont(prepared, recalcTimestamp=False) as font:
        cmap = font.getBestCmap()
        points = set(cmap) - base_points if fallback else {cp for cp in cmap if _hangul(cp)} if hangul else {
            cp for cp in cmap if not (0x3000 <= cp <= 0x303F or 0xFE10 <= cp <= 0xFE4F
                                     or 0xFF00 <= cp <= 0xFFEF)}
        old_bottom, old_top = _bounds(font, "水中日月田国木永人大小" if fallback else
                                      "가나다라마바사아자차카타파하" if hangul else "H")
        _subset(font, points)
        scale = (top - bottom) / (old_top - old_bottom)
        shift = bottom - old_bottom * scale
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
        output.parent.mkdir(parents=True, exist_ok=True)
        font.save(output)
    output.with_suffix(".fit.json").write_text(json.dumps({
        "source": str(source.resolve()), "reference": str(reference.resolve()),
        "source_sample_bounds": [old_bottom, old_top], "reference_bounds": [bottom, top],
        "scale": scale, "baseline_translation": shift, "target_upem": upem,
        "method": "One affine transform for the entire donor script; integer rounding, "
                  "OpenType positioning scaled and anchors translated. No per-character fitting.",
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output


def build(output_dir: Path, regions: tuple[str, ...], refresh: bool = False) -> dict[str, Path]:
    source_paths = {name: download_font(url, member=member, refresh=refresh)
                    for name, (url, member) in SOURCES.items()}
    western = prepare_font(source_paths["western"], axes={"wght": 400, "wdth": 100})
    result = {}
    for region in dict.fromkeys("jp" if r == "kr" else r for r in regions):
        base = source_paths[region]
        inputs = output_dir / "inputs"
        if region != "sc":
            missing = _fit_overlay(source_paths["sc"], base, inputs / f"{region}-missing.ttf",
                                    hangul=False, fallback=True)
            base = build_font(base, inputs / f"{region}-with-fallback.ttf", overlay=missing,
                              region=f"{region}-fallback", recipe=Path(__file__))
        korean = _fit_overlay(source_paths["kr"], base, inputs / f"{region}-hangul.ttf", hangul=True)
        with_korean = build_font(base, inputs / f"{region}-with-hangul.ttf", overlay=korean,
                                 region=f"{region}-hangul", recipe=Path(__file__))
        latin = _fit_overlay(western, base, inputs / f"{region}-western.ttf", hangul=False)
        result[region] = build_font(with_korean, output_dir / f"{region}.ttf",
                                    overlay=latin, region=region, recipe=Path(__file__))
    return {region: result["jp" if region == "kr" else region] for region in regions}


if __name__ == "__main__":
    from tools.build_fonts import main
    main(default_recipe=Path(__file__))

"""Standard font metrics used by production and research tooling.

Size estimation uses either CJK face/advance metrics or Latin-only probes.
CJK faces use BASE/icfb/icft when available and a fixed outline set otherwise.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Any

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

STANDARD_CHARACTERS = ("H", "x", "0", "g", "水")
CJK_FALLBACK_CHARACTERS = "水中日月田国木永人大小"

# CJK metrics define the primary target. Latin metrics keep mixed-language UI
# coherent, while the descender checks the baseline relationship.
SIZE_WEIGHTS = {
    "cjk_face_height": 0.35,
    "cjk_advance": 0.25,
    "cap_height": 0.15,
    "x_height": 0.10,
    "digit_advance": 0.10,
    "descender": 0.05,
}
LGC_SIZE_WEIGHTS = {"cap_height": 0.35, "x_height": 0.30,
                      "digit_advance": 0.20, "descender": 0.15}


def _glyph_bounds(glyph_set: Any, glyph_name: str) -> tuple[float, float, float, float]:
    pen = BoundsPen(glyph_set)
    glyph_set[glyph_name].draw(pen)
    if pen.bounds is None:
        raise ValueError(f"glyph has no outline: {glyph_name}")
    return tuple(float(value) for value in pen.bounds)


def _base_axis_values(font: TTFont, axis_name: str) -> dict[str, float]:
    base = font.get("BASE")
    if base is None:
        return {}
    axis = getattr(base.table, axis_name, None)
    if axis is None or axis.BaseTagList is None or axis.BaseScriptList is None:
        return {}
    tags = axis.BaseTagList.BaselineTag
    for record in axis.BaseScriptList.BaseScriptRecord:
        values = record.BaseScript.BaseValues
        if values is None:
            continue
        result = {}
        for tag, coordinate in zip(tags, values.BaseCoord, strict=True):
            value = getattr(coordinate, "Coordinate", None)
            if value is not None:
                result[tag] = float(value)
        if result:
            return result
    return {}


def _metric_from_outline(bounds: tuple[float, float, float, float], units_per_em: int) -> dict[str, Any]:
    x_min, y_min, x_max, y_max = bounds
    return {
        "bounds": [x_min, y_min, x_max, y_max],
        "height": y_max - y_min,
        "height_em": (y_max - y_min) / units_per_em,
    }


def load_font_metrics(path: Path, script: str = "cjk") -> dict[str, Any]:
    """Read normalized metrics needed for standard size estimation."""
    with TTFont(path) as font:
        head = font["head"]
        units_per_em = float(head.unitsPerEm)
        cmap = font.getBestCmap()
        if script not in ("cjk", "lgc"):
            raise ValueError("Unsupported font metrics mode: " + script)
        characters = STANDARD_CHARACTERS if script == "cjk" else STANDARD_CHARACTERS[:-1]
        missing = [character for character in characters if ord(character) not in cmap]
        if missing:
            raise ValueError(f"font lacks required standard characters: {''.join(missing)}")

        glyph_set = font.getGlyphSet()
        hmtx = font["hmtx"].metrics

        def glyph(character: str) -> dict[str, Any]:
            name = cmap[ord(character)]
            bounds = _glyph_bounds(glyph_set, name)
            advance = float(hmtx[name][0])
            return {
                "character": character,
                "glyph_name": name,
                "advance": advance,
                "advance_em": advance / units_per_em,
                **_metric_from_outline(bounds, units_per_em),
            }

        standard = {character: glyph(character) for character in characters}
        if script == "lgc":
            # Include existing accents and descenders in the safety envelope.
            for character in "ÁÉÍÓÚÀÂÄÅÇÈÊËÌÎÏÑÒÔÖÙÛÜÝŸáéíóúàâäåçèêëìîïñòôöùûüýÿjpqy":
                if ord(character) in cmap:
                    standard[character] = glyph(character)
        horizontal_base = _base_axis_values(font, "HorizAxis")
        icf_bottom = horizontal_base.get("icfb")
        icf_top = horizontal_base.get("icft")
        if script == "lgc":
            cjk_face = None
        elif icf_bottom is not None and icf_top is not None and icf_top > icf_bottom:
            cjk_face = {
                "source": "BASE.icfb_icft",
                "bottom": icf_bottom,
                "top": icf_top,
            }
        else:
            fallback = []
            for character in CJK_FALLBACK_CHARACTERS:
                codepoint = ord(character)
                if codepoint not in cmap:
                    continue
                name = cmap[codepoint]
                try:
                    fallback.append((character, _glyph_bounds(glyph_set, name)))
                except ValueError:
                    continue
            if not fallback:
                raise ValueError("font has no usable CJK fallback outlines")
            cjk_face = {
                "source": "CJK_outline_fallback",
                "characters": [character for character, _ in fallback],
                "bottom": min(bounds[1] for _, bounds in fallback),
                "top": max(bounds[3] for _, bounds in fallback),
            }

        if cjk_face is not None:
            cjk_face["height"] = cjk_face["top"] - cjk_face["bottom"]
            cjk_face["height_em"] = cjk_face["height"] / units_per_em
            cjk_face["center"] = (cjk_face["bottom"] + cjk_face["top"]) / 2
            cjk_face["center_em"] = cjk_face["center"] / units_per_em

        normalized = {
            "cap_height": standard["H"]["bounds"][3] / units_per_em,
            "x_height": standard["x"]["bounds"][3] / units_per_em,
            "digit_advance": standard["0"]["advance_em"],
            "descender": max(0.0, -standard["g"]["bounds"][1] / units_per_em),
        }
        if cjk_face is not None:
            normalized.update(cjk_face_height=cjk_face["height_em"],
                              cjk_advance=standard["水"]["advance_em"])
        # Controlled table variants in this Windows runner select typo metrics
        # when USE_TYPO_METRICS is set, and hhea otherwise. usWinAscent/Descent
        # are clipping bounds, not the line box; the unmodified fonts happen to
        # use the same numbers for hhea and Windows clipping.
        os2 = font.get("OS/2")
        hhea = font["hhea"]
        use_typo = os2 is not None and bool(os2.fsSelection & (1 << 7))
        vertical = {
            "source": "OS/2.sTypo (USE_TYPO_METRICS)" if use_typo else "hhea",
            "ascent": float(os2.sTypoAscender if use_typo else hhea.ascent),
            "descent": float(-os2.sTypoDescender if use_typo else -hhea.descent),
            "line_gap": float(os2.sTypoLineGap if use_typo else hhea.lineGap),
            "hhea": {"ascent": hhea.ascent, "descent": hhea.descent, "line_gap": hhea.lineGap},
        }
        if os2 is not None:
            vertical["win_clipping"] = {"ascent": os2.usWinAscent, "descent": os2.usWinDescent}
            vertical["typo"] = {"ascent": os2.sTypoAscender,
                                "descent": os2.sTypoDescender, "line_gap": os2.sTypoLineGap}
        return {
            "file": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "units_per_em": units_per_em,
            "ink_bounds": [head.yMin, head.yMax],
            "base_horizontal": horizontal_base,
            "standard_characters": standard,
            "cjk_face": cjk_face,
            "normalized": normalized,
            "vertical": vertical,
        }


def estimate_size(reference_size: float, reference: dict[str, Any], custom: dict[str, Any],
                  script: str = "cjk") -> dict[str, Any]:
    """Estimate one logical size from normalized standard metrics."""
    reference_values = reference["normalized"]
    custom_values = custom["normalized"]
    metric_sizes = {}
    weighted_log_sum = 0.0
    total_weight = 0.0
    weights = LGC_SIZE_WEIGHTS if script == "lgc" else SIZE_WEIGHTS
    for metric, weight in weights.items():
        reference_value = reference_values[metric]
        custom_value = custom_values[metric]
        if reference_value <= 0 or custom_value <= 0:
            continue
        size = reference_size * reference_value / custom_value
        metric_sizes[metric] = size
        weighted_log_sum += weight * math.log(size)
        total_weight += weight
    if not metric_sizes:
        raise ValueError("no usable standard metrics for size estimation")
    estimate = math.exp(weighted_log_sum / total_weight)
    return {
        "reference_size": reference_size,
        "continuous_size": estimate,
        "metric_sizes": metric_sizes,
        "weights": {metric: weights[metric] for metric in metric_sizes},
    }


def quantize_raster_size(continuous_size: float, raster_scale: float) -> int:
    """Round a positive size after scaling it into raster pixels."""
    return max(1, math.floor(continuous_size * raster_scale + 0.5))


def windows_vertical_metrics(metrics: dict[str, Any], size: float, dpi: float = 96) -> dict[str, float]:
    """Predict this game's Windows file-font line box in raster pixels.

    Verified against font_add at all six Silver and Noto raster sizes. Keep the
    fractional point-to-pixel conversion until the final rounding; rounding the
    em size first (as CreateFontW does) differs from this runner at several sizes.
    """
    if not math.isfinite(size) or size <= 0 or not math.isfinite(dpi) or dpi <= 0:
        raise ValueError("font size and DPI must be positive and finite")
    unit_scale = size * dpi / 72 / metrics["units_per_em"]
    ascent = metrics["vertical"]["ascent"] * unit_scale
    descent = metrics["vertical"]["descent"] * unit_scale
    line_gap = metrics["vertical"]["line_gap"] * unit_scale
    return {"baseline": math.ceil(ascent),
            "line_height": max(1, math.floor(ascent + descent + line_gap + 0.5))}


def estimate_vertical_layout(reference: dict[str, Any], custom: dict[str, Any],
                             reference_size: float, raster_size: float, scale: float,
                             old: dict[str, Any], dpi: float = 96) -> dict[str, Any]:
    reference_box = windows_vertical_metrics(reference, reference_size, dpi)
    custom_box = windows_vertical_metrics(custom, raster_size, dpi)
    # Keep the original baseline-to-baseline distance, unless the fitted font's
    # actual design envelope would overlap. This is not the font's padded cell.
    bounds = [glyph["bounds"] for glyph in custom["standard_characters"].values()]
    if "ink_bounds" in custom:
        bottom, top = custom["ink_bounds"]
        bounds.append([0, bottom, 0, top])
    face = custom["cjk_face"]
    if face is not None:
        bounds.append([0, face["bottom"], 0, face["top"]])
    ink_top = max(bound[3] for bound in bounds)
    ink_bottom = min(bound[1] for bound in bounds)
    ink_height = (ink_top - ink_bottom) / custom["units_per_em"] * raster_size * dpi / 72 * scale
    safe_height = math.ceil(ink_height)
    return {
        "baseline_shift": reference_box["baseline"] - custom_box["baseline"] * scale,
        "line_height": max(reference_box["line_height"], safe_height),
        "linebreak_height": max(old["linebreak_height"], safe_height),
    }


def alignment_coordinate(metrics: dict[str, Any], size: float, alignment: str) -> float:
    face = metrics["cjk_face"]
    bottom = face["bottom"] / metrics["units_per_em"] * size
    top = face["top"] / metrics["units_per_em"] * size
    if alignment == "top":
        return top
    if alignment == "bottom":
        return bottom
    if alignment == "middle":
        return (top + bottom) / 2
    raise ValueError(f"unknown alignment: {alignment}")


def estimate_offset(reference: dict[str, Any], custom: dict[str, Any], reference_size: float,
                    custom_size: float, old: dict[str, Any], alignment: str) -> dict[str, Any]:
    if alignment == "reference":
        y = old["y"]
    else:
        reference_coordinate = alignment_coordinate(reference, reference_size, alignment)
        custom_coordinate = alignment_coordinate(custom, custom_size, alignment)
        y = round(old["y"] + reference_coordinate - custom_coordinate)
    return {"x": old["x"], "y": y, "linebreak_height": old["linebreak_height"]}

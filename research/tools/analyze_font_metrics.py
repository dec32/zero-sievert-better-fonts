"""Read-only, offline font fitting against the game's default language font.

Uses Pillow/FreeType as an estimate, not a substitute for GameMaker rendering.
Outputs a research report, never edits mod/config.json or game files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".cache/font-research"))
try:
    from fontTools.ttLib import TTFont
    from PIL import ImageFont
    import PIL
    import fontTools
except ImportError as error:
    raise SystemExit("Install fonttools and Pillow; see docs/font-metrics.md") from error

SAMPLES = [("Hgx", 0.10), ("0123456789", 0.10), ("Agyp", 0.10),
           ("中文酒保博士", 0.35), ("联络员任务装备", 0.25), ("（）。，", 0.10)]


def metadata(path: Path) -> dict:
    with TTFont(path) as font:
        os2, hhea, head = font["OS/2"], font["hhea"], font["head"]
        chars = font.getBestCmap()
        return {
            "filename": path.name,
            "family": font["name"].getDebugName(1),
            "subfamily": font["name"].getDebugName(2),
            "typographic_subfamily": font["name"].getDebugName(17),
            "weight_class": os2.usWeightClass,
            "variable": "fvar" in font,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "units_per_em": head.unitsPerEm,
            "hhea": [hhea.ascent, hhea.descent, hhea.lineGap],
            "typo": [os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap],
            "win": [os2.usWinAscent, os2.usWinDescent],
            "use_typo_metrics": bool(os2.fsSelection & 128),
            "cap_height": getattr(os2, "sCapHeight", None),
            "x_height": getattr(os2, "sxHeight", None),
            "missing_sample_characters": sorted({c for s, _ in SAMPLES for c in s if ord(c) not in chars}),
        }


def measure(path: Path, size: int) -> dict:
    font = ImageFont.truetype(str(path), size)
    ascent, descent = font.getmetrics()
    samples = []
    for text, weight in SAMPLES:
        # Mask bounds describe actual nonzero-alpha pixels, not the glyph cell.
        mask, offset = font.getmask2(text, mode="L", anchor="ls")
        bbox = mask.getbbox()
        if bbox is None:
            raise ValueError(f"Empty sample at size {size}: {text}")
        bounds = [bbox[0] + offset[0], bbox[1] + offset[1],
                  bbox[2] + offset[0], bbox[3] + offset[1]]
        samples.append({"text": text, "weight": weight,
                        "advance": font.getlength(text), "ink_bounds_baseline": bounds})
    return {"size": size, "ascent": ascent, "descent": descent,
            "cell_height_estimate": ascent + descent, "samples": samples}


def score(reference: dict, candidate: dict) -> float:
    total = 0.0
    for ref, new in zip(reference["samples"], candidate["samples"]):
        rh = ref["ink_bounds_baseline"][3] - ref["ink_bounds_baseline"][1]
        nh = new["ink_bounds_baseline"][3] - new["ink_bounds_baseline"][1]
        total += ref["weight"] * (abs(math.log(new["advance"] / ref["advance"]))
                                   + abs(math.log(nh / rh))) / 2
    return total


def offsets(reference: dict, candidate: dict, old: dict) -> dict:
    # Approximate baseline position for top/middle/bottom line-cell alignment.
    # GameMaker must confirm the exact cell height; FreeType is only a proxy.
    result = {}
    for align, factor in [("top", 0), ("middle", 0.5), ("bottom", 1)]:
        ref_baseline = reference["ascent"] - factor * reference["cell_height_estimate"]
        new_baseline = candidate["ascent"] - factor * candidate["cell_height_estimate"]
        center_delta = sum(r["weight"] * (
            (r["ink_bounds_baseline"][1] + r["ink_bounds_baseline"][3]) / 2
            - (n["ink_bounds_baseline"][1] + n["ink_bounds_baseline"][3]) / 2
        ) for r, n in zip(reference["samples"], candidate["samples"]))
        result[align] = {"x": old["x"],
                         "y": round(old["y"] + ref_baseline - new_baseline + center_delta),
                         "linebreak_height": old["linebreak_height"]}
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", default=os.environ.get("ZS_GAME_DIR"))
    parser.add_argument("--font", type=Path, default=ROOT / "mod/font/NotoSansSC-Regular.ttf")
    parser.add_argument("--reference-language", default="chinese_simplified")
    parser.add_argument("--embedded", type=Path, help="Optional GMLoader metadata export")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not args.game_dir:
        parser.error("Set ZS_GAME_DIR or --game-dir")
    game = Path(args.game_dir)
    if (args.output.suffix.lower() != ".json"
            or args.output.resolve().is_relative_to((ROOT / "mod").resolve())
            or args.output.resolve().is_relative_to(game.resolve())):
        parser.error("Write a .json research report outside mod/ and the game directory")
    languages = json.loads((game / "ZS_vanilla/gamedata/languages.json").read_text(encoding="utf-8-sig"))["data"]["languages"]
    reference_config = languages[args.reference_language]
    ref_path = game / reference_config["font"]
    ref_meta, custom_meta = metadata(ref_path), metadata(args.font)
    if ref_meta["missing_sample_characters"] or custom_meta["missing_sample_characters"]:
        parser.error("A font lacks sample characters; do not fit missing-glyph boxes")
    current = json.loads((ROOT / "mod/config.json").read_text(encoding="utf-8"))
    cache = {size: measure(args.font, size) for size in range(4, math.ceil(max(reference_config["font_sizes"]) * 1.5) + 1)}
    slots = []
    for index, ref_size in enumerate(reference_config["font_sizes"]):
        ref = measure(ref_path, ref_size)
        candidates = [(score(ref, m), size) for size, m in cache.items()
                      if max(4, ref_size * 0.3) <= size <= ref_size * 1.5]
        error, size = min(candidates)
        top = sorted(candidates)[:3]
        slots.append({"slot": index, "reference": ref,
                      "current": measure(args.font, current["font_sizes"][index]),
                      "candidate": cache[size], "score": error,
                      "nearby_candidates": [{"size": s, "score": e} for e, s in top],
                      "offset_estimates_by_alignment": offsets(ref, cache[size], reference_config["font_offset"][index])})
    result = {"engine_calibrated": False, "objective": "Preserve default sample widths and visible ink heights; not a readability optimum",
              "versions": {"pillow": PIL.__version__, "fonttools": fontTools.__version__},
              "reference_language": args.reference_language,
              "reference_font": ref_meta, "custom_font": custom_meta,
              "reference_config": reference_config, "current_config": current,
              "slots": slots}
    if args.embedded:
        raw = json.loads(args.embedded.read_text(encoding="utf-8-sig"))
        result["embedded_fonts"] = [{**{k: v for k, v in f.items() if k != "glyphs"},
                                      "glyph_count": len(f["glyphs"]),
                                      "median_glyph_cell_height": statistics.median(g["height"] for g in f["glyphs"]),
                                      "sample_glyphs": [g for g in f["glyphs"] if g["character"] in [32, 72, 120, 103]]} for f in raw]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Reference:", reference_config["font_sizes"])
    print("Current:  ", current["font_sizes"])
    print("Estimated:", [s["candidate"]["size"] for s in slots])
    print("Estimates only; production configuration was not changed.")


if __name__ == "__main__":
    main()

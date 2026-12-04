#!/usr/bin/env python3
"""Generate the production font profile from a game's reference language font.

This tool writes the effective mod/config.json by default. The generated JSON is
intentionally editable. Run the tool again only when regenerating a profile.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".cache/font-research"))
try:
    from fontTools.ttLib import TTFont
    from PIL import ImageFont
except ImportError as error:
    raise SystemExit(
        "Install fonttools and Pillow in .cache/font-research; see docs/font-metrics.md"
    ) from error

SAMPLES = [
    ("Hgx", 0.10),
    ("0123456789", 0.10),
    ("Agyp", 0.10),
    ("中文酒保博士", 0.35),
    ("联络员任务装备", 0.25),
    ("（）。，", 0.10),
]


def load_font_metadata(path: Path) -> dict:
    with TTFont(path) as font:
        return {"characters": font.getBestCmap(), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def measure(path: Path, size: int) -> dict:
    font = ImageFont.truetype(str(path), size)
    ascent, descent = font.getmetrics()
    samples = []
    for text, weight in SAMPLES:
        mask, offset = font.getmask2(text, mode="L", anchor="ls")
        bbox = mask.getbbox()
        if bbox is None:
            raise ValueError(f"empty sample at size {size}: {text}")
        bounds = [bbox[0] + offset[0], bbox[1] + offset[1],
                  bbox[2] + offset[0], bbox[3] + offset[1]]
        samples.append({
            "weight": weight,
            "advance": font.getlength(text),
            "ink_bounds": bounds,
        })
    return {
        "size": size,
        "ascent": ascent,
        "descent": descent,
        "cell_height": ascent + descent,
        "samples": samples,
    }


def score(reference: dict, candidate: dict) -> float:
    total = 0.0
    for ref, new in zip(reference["samples"], candidate["samples"]):
        ref_height = ref["ink_bounds"][3] - ref["ink_bounds"][1]
        new_height = new["ink_bounds"][3] - new["ink_bounds"][1]
        total += ref["weight"] * (
            abs(math.log(new["advance"] / ref["advance"]))
            + abs(math.log(new_height / ref_height))
        ) / 2
    return total


def estimate_offset(reference: dict, candidate: dict, old: dict, alignment: str) -> dict:
    if alignment == "reference":
        y = old["y"]
    else:
        factor = {"top": 0.0, "middle": 0.5, "bottom": 1.0}[alignment]
        ref_baseline = reference["ascent"] - factor * reference["cell_height"]
        new_baseline = candidate["ascent"] - factor * candidate["cell_height"]
        center_delta = sum(
            item["weight"] * (
                (item["ink_bounds"][1] + item["ink_bounds"][3]) / 2
                - (new_item["ink_bounds"][1] + new_item["ink_bounds"][3]) / 2
            )
            for item, new_item in zip(reference["samples"], candidate["samples"])
        )
        y = round(old["y"] + ref_baseline - new_baseline + center_delta)
    return {"x": old["x"], "y": y, "linebreak_height": old["linebreak_height"]}


def choose_sizes(reference_path: Path, custom_path: Path, reference_sizes: list[int]) -> list[int]:
    maximum = math.ceil(max(reference_sizes) * 1.5)
    cache = {size: measure(custom_path, size) for size in range(4, maximum + 1)}
    chosen = []
    for reference_size in reference_sizes:
        reference = measure(reference_path, reference_size)
        candidates = [
            (score(reference, candidate), size)
            for size, candidate in cache.items()
            if max(4, reference_size * 0.3) <= size <= reference_size * 1.5
        ]
        if not candidates:
            raise ValueError(f"no candidate size found for reference size {reference_size}")
        chosen.append(min(candidates)[1])
    return chosen


def build_config(args: argparse.Namespace) -> dict:
    game_dir = Path(args.game_dir)
    languages_path = game_dir / "ZS_vanilla/gamedata/languages.json"
    languages = json.loads(languages_path.read_text(encoding="utf-8-sig"))["data"]["languages"]
    reference_config = languages[args.reference_language]
    reference_path = game_dir / reference_config["font"]
    custom_path = args.font.resolve()

    reference_meta = load_font_metadata(reference_path)
    custom_meta = load_font_metadata(custom_path)
    missing_reference = sorted({char for text, _ in SAMPLES for char in text if ord(char) not in reference_meta["characters"]})
    missing_custom = sorted({char for text, _ in SAMPLES for char in text if ord(char) not in custom_meta["characters"]})
    if missing_reference or missing_custom:
        raise ValueError(
            "the reference or custom font lacks sample characters: "
            + "".join(missing_reference + missing_custom)
        )

    logical_sizes = choose_sizes(reference_path, custom_path, reference_config["font_sizes"])
    raster_sizes = [round(size * args.raster_scale) for size in logical_sizes]
    scales = [1 / args.raster_scale] * len(logical_sizes)
    offsets = []
    for reference_size, logical_size, old_offset in zip(
        reference_config["font_sizes"], logical_sizes, reference_config["font_offset"]
    ):
        reference = measure(reference_path, reference_size)
        candidate = measure(custom_path, logical_size)
        offsets.append(estimate_offset(reference, candidate, old_offset, args.alignment))

    return {
        "language_id": args.language_id,
        "font_sizes": logical_sizes,
        "font_raster_sizes": raster_sizes,
        "font_scale": scales,
        "font_offset": offsets,
        "antialias": args.antialias,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", default=os.environ.get("ZS_GAME_DIR"),
                        help="ZERO Sievert directory containing ZS_vanilla")
    parser.add_argument("--font", type=Path,
                        default=ROOT / "mod/font/NotoSansSC-Regular.ttf")
    parser.add_argument("--reference-language", default="chinese_simplified")
    parser.add_argument("--language-id", help="target language ID, defaults to mod/config.json")
    parser.add_argument("--raster-scale", type=float, default=4.0)
    parser.add_argument("--alignment", choices=["reference", "top", "middle", "bottom"],
                        default="reference")
    parser.add_argument("--output", type=Path, default=ROOT / "mod/config.json")
    parser.add_argument("--no-antialias", action="store_true")
    args = parser.parse_args()
    if not args.game_dir:
        parser.error("set ZS_GAME_DIR or pass --game-dir")
    if args.raster_scale < 1:
        parser.error("--raster-scale must be at least 1")
    if args.output.suffix.lower() != ".json":
        parser.error("--output must be a JSON file")
    args.font = args.font.resolve()
    if not args.font.is_file():
        parser.error(f"font file does not exist: {args.font}")
    if args.language_id is None:
        current_path = ROOT / "mod/config.json"
        if current_path.is_file():
            current = json.loads(current_path.read_text(encoding="utf-8"))
            args.language_id = current["language_id"]
        else:
            args.language_id = args.reference_language
    args.antialias = not args.no_antialias
    return args


def main() -> None:
    args = parse_args()
    config = build_config(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}")
    print(f"Logical sizes: {config['font_sizes']}")
    print(f"Raster sizes:  {config['font_raster_sizes']}")
    print(f"Scale:         {config['font_scale']}")


if __name__ == "__main__":
    main()

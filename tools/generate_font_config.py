#!/usr/bin/env python3
"""Generate the production font profile from standard font metrics.

The generated JSON is intentionally editable. Run this tool again only when
regenerating a profile.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".cache/font-research"))
sys.path.insert(0, str(ROOT / "tools"))
try:
    from font_metrics import (
        estimate_offset,
        estimate_size,
        estimate_vertical_layout,
        load_font_metrics,
        quantize_raster_size,
    )
except ImportError as error:
    raise SystemExit(
        "Install fonttools in .cache/font-research; see docs/font-configuration.md"
    ) from error


def build_config(args: argparse.Namespace) -> dict:
    game_dir = Path(args.game_dir)
    languages_path = game_dir / "ZS_vanilla/gamedata/languages.json"
    languages = json.loads(languages_path.read_text(encoding="utf-8-sig"))["data"]["languages"]
    reference_config = languages[args.reference_language]
    reference_path = game_dir / reference_config["font"]
    custom_path = args.font.resolve()

    reference_metrics = load_font_metrics(reference_path)
    custom_metrics = load_font_metrics(custom_path)
    estimates = [
        estimate_size(size, reference_metrics, custom_metrics)
        for size in reference_config["font_sizes"]
    ]
    logical_sizes = [estimate["continuous_size"] for estimate in estimates]
    raster_sizes = [
        quantize_raster_size(size, args.raster_scale)
        for size in logical_sizes
    ]
    rendered_sizes = [size / args.raster_scale for size in raster_sizes]
    scales = [1 / args.raster_scale] * len(logical_sizes)
    offsets = [
        estimate_offset(
            reference_metrics,
            custom_metrics,
            reference_size,
            logical_size,
            old_offset,
            args.alignment,
        )
        for reference_size, logical_size, old_offset in zip(
            reference_config["font_sizes"], rendered_sizes, reference_config["font_offset"]
        )
    ]

    vertical = [
        estimate_vertical_layout(reference_metrics, custom_metrics, reference_size,
                                 raster_size, scale, offset, args.font_dpi)
        for reference_size, raster_size, scale, offset in zip(
            reference_config["font_sizes"], raster_sizes, scales, reference_config["font_offset"])
    ]
    for offset, layout in zip(offsets, vertical):
        offset["linebreak_height"] = layout.pop("linebreak_height")

    return {
        "language_id": args.language_id,
        "font_sizes": logical_sizes,
        "font_raster_sizes": raster_sizes,
        "font_scale": scales,
        "font_offset": offsets,
        "font_vertical": vertical,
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
    parser.add_argument("--font-dpi", type=float, default=96.0,
                        help="Windows file-font raster DPI; verified runner uses 96")
    parser.add_argument("--alignment", choices=["reference", "top", "middle", "bottom"],
                        default="reference")
    parser.add_argument("--output", type=Path, default=ROOT / "mod/config.json")
    parser.add_argument("--no-antialias", action="store_true")
    args = parser.parse_args()
    if not args.game_dir:
        parser.error("set ZS_GAME_DIR or pass --game-dir")
    if not math.isfinite(args.raster_scale) or args.raster_scale < 1:
        parser.error("--raster-scale must be at least 1")
    if not math.isfinite(args.font_dpi) or args.font_dpi <= 0:
        parser.error("--font-dpi must be positive and finite")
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

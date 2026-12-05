#!/usr/bin/env python3
"""Generate a derived font profile without modifying source declarations."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from game_paths import game_directory
from language_rules import font_declaration, resolve_rule
from json_format import format_json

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


def calculate_profile(game_dir: Path, reference_config: dict, font: Path,
                      language_id: str, font_path: str, script: str = "cjk") -> dict:
    """Calculate the production layout with the calibrated, fixed policy."""
    reference_path = game_dir / reference_config["font"]
    custom_path = font.resolve()
    reference_metrics = load_font_metrics(reference_path, script)
    custom_metrics = load_font_metrics(custom_path, script)
    estimates = [
        estimate_size(size, reference_metrics, custom_metrics, script)
        for size in reference_config["font_sizes"]
    ]
    logical_sizes = [estimate["continuous_size"] for estimate in estimates]
    raster_sizes = [
        quantize_raster_size(size, 4.0)
        for size in logical_sizes
    ]
    rendered_sizes = [size / 4.0 for size in raster_sizes]
    scales = [0.25] * len(logical_sizes)
    offsets = [
        estimate_offset(
            reference_metrics,
            custom_metrics,
            reference_size,
            logical_size,
            old_offset,
            "reference",
        )
        for reference_size, logical_size, old_offset in zip(
            reference_config["font_sizes"], rendered_sizes, reference_config["font_offset"]
        )
    ]

    vertical = [
        estimate_vertical_layout(reference_metrics, custom_metrics, reference_size,
                                 raster_size, scale, offset, 96.0)
        for reference_size, raster_size, scale, offset in zip(
            reference_config["font_sizes"], raster_sizes, scales, reference_config["font_offset"])
    ]
    for offset, layout in zip(offsets, vertical):
        offset["linebreak_height"] = layout.pop("linebreak_height")

    return {
        "language_id": language_id,
        "font": font_path,
        "font_sizes": logical_sizes,
        "font_raster_sizes": raster_sizes,
        "font_scale": scales,
        "font_offset": offsets,
        "font_vertical": vertical,
        "antialias": True,
        "metrics": script,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", default=os.environ.get("ZS_GAME_DIR"),
                        help="ZERO Sievert directory containing ZS_vanilla")
    parser.add_argument("--font", type=Path, help="local candidate; otherwise resolve the source declaration")
    parser.add_argument("--language-id", default="chinese_simplified_modded")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        args.game_dir = game_directory(args.game_dir, require_data=True)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.output.suffix.lower() != ".json":
        parser.error("--output must be a JSON file")
    if args.output.resolve().is_relative_to(ROOT / "src"):
        parser.error("generated profiles cannot be written into src/")
    if args.font is not None:
        args.font = args.font.resolve()
    if args.font is not None and not args.font.is_file():
        parser.error(f"font file does not exist: {args.font}")
    return args


def main() -> None:
    args = parse_args()
    game_dir = Path(args.game_dir).resolve()
    languages = json.loads((game_dir / "ZS_vanilla/gamedata/languages.json").read_text(
        encoding="utf-8-sig"))["data"]["languages"]
    declarations = json.loads((ROOT / "src/config.json").read_text(encoding="utf-8"))["languages"]
    _, rule = resolve_rule(declarations, args.language_id)
    script = rule.get("metrics", "cjk")
    if args.font is None:
        from fonts import cached_font
        args.font, asset_id = cached_font(font_declaration(rule))
        font_path = "mods/better-fonts/fonts/" + asset_id + "/" + args.font.name
    else:
        font_path = "mods/better-fonts/fonts/" + args.font.name
    config = calculate_profile(game_dir, languages["english"], args.font,
                               args.language_id, font_path, script)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(format_json(config), encoding="utf-8")
    print(f"Wrote {args.output}")
    print(f"Logical sizes: {config['font_sizes']}")
    print(f"Raster sizes:  {config['font_raster_sizes']}")
    print(f"Scale:         {config['font_scale']}")


if __name__ == "__main__":
    main()

"""Report standard font metrics and size estimates.

The report reads the game's default language font and a candidate font. It does
not edit src/config.json or any game files.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".cache/font-research"))
sys.path.insert(0, str(ROOT / "tools"))
from language_rules import font_declaration, resolve_rule
try:
    import fontTools
    from font_metrics import (
        estimate_offset,
        estimate_size,
        estimate_vertical_layout,
        load_font_metrics,
        quantize_raster_size,
    )
except ImportError as error:
    raise SystemExit("Install fonttools; see docs/font-configuration.md") from error


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", default=os.environ.get("ZS_GAME_DIR"))
    parser.add_argument("--font", type=Path, help="local candidate; defaults to the matched language rule")
    parser.add_argument("--language-id", default="chinese_simplified")
    parser.add_argument("--raster-scale", type=float, default=4.0)
    parser.add_argument("--embedded", type=Path, help="Optional GMLoader metadata export")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not args.game_dir:
        parser.error("Set ZS_GAME_DIR or --game-dir")
    game = Path(args.game_dir)
    if (args.output.suffix.lower() != ".json"
            or args.output.resolve().is_relative_to((ROOT / "src").resolve())
            or args.output.resolve().is_relative_to(game.resolve())):
        parser.error("Write a .json research report outside src/ and the game directory")

    languages = json.loads(
        (game / "ZS_vanilla/gamedata/languages.json").read_text(encoding="utf-8-sig")
    )["data"]["languages"]
    reference_config = languages["english"]
    reference_path = game / reference_config["font"]
    declarations = json.loads((ROOT / "src/config.json").read_text(encoding="utf-8"))["languages"]
    _, rule = resolve_rule(declarations, args.language_id)
    script = rule.get("metrics", "cjk")
    if args.font is None:
        from fonts import cached_font
        args.font, _ = cached_font(font_declaration(rule))
    reference_metrics = load_font_metrics(reference_path, script)
    custom_metrics = load_font_metrics(args.font.resolve(), script)
    profile_path = ROOT / "dist/better-fonts/mods/BetterFonts/font-config.json"
    current = json.loads(profile_path.read_text(encoding="utf-8")) if profile_path.exists() else None

    slots = []
    for index, reference_size in enumerate(reference_config["font_sizes"]):
        estimate = estimate_size(reference_size, reference_metrics, custom_metrics, script)
        raster_size = quantize_raster_size(estimate["continuous_size"], args.raster_scale)
        rendered_size = raster_size / args.raster_scale
        slots.append({
            "slot": index,
            "estimate": estimate,
            "raster_scale": args.raster_scale,
            "raster_size": raster_size,
            "rendered_size": rendered_size,
            "reference_offset": reference_config["font_offset"][index],
            "vertical_layout": estimate_vertical_layout(
                reference_metrics, custom_metrics, reference_size, raster_size,
                1 / args.raster_scale, reference_config["font_offset"][index]),

            "offset_estimates": {
                alignment: estimate_offset(
                    reference_metrics,
                    custom_metrics,
                    reference_size,
                    rendered_size,
                    reference_config["font_offset"][index],
                    alignment,
                )
                for alignment in (("reference",) if script == "lgc" else ("reference", "top", "middle", "bottom"))
            },
        })

    result = {
        "engine_calibrated": False,
        "metrics": script,
        "objective": "Match normalized cap height, x-height, digit width and descender metrics"
                     + (", CJK face and width" if script == "cjk" else ""),
        "method": "OpenType metrics and script-specific reference glyphs",
        "versions": {"fonttools": fontTools.__version__},
        "language_id": args.language_id,
        "reference_config": reference_config,
        "current_config": current,
        "reference_metrics": reference_metrics,
        "custom_metrics": custom_metrics,
        "slots": slots,
    }
    if args.embedded:
        raw = json.loads(args.embedded.read_text(encoding="utf-8-sig"))
        result["embedded_fonts"] = [
            {
                **{key: value for key, value in font.items() if key != "glyphs"},
                "glyph_count": len(font["glyphs"]),
                "sample_glyphs": [
                    glyph for glyph in font["glyphs"]
                    if glyph["character"] in [32, 72, 120, 48, 103]
                ],
            }
            for font in raw
        ]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Reference:", reference_config["font_sizes"])
    print("Built profiles:", list(current["languages"]) if current else "not built")
    print("Ideal:     ", [slot["estimate"]["continuous_size"] for slot in slots])
    print("Raster:    ", [slot["raster_size"] for slot in slots])
    print("Estimates only; production configuration was not changed.")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Generate a derived font profile without modifying source declarations."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.game.languages import font_policy
from tools.game.paths import game_directory
from tools.game.profiles import calculate_profile
from tools.json_format import format_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", default=os.environ.get("GAME_DIR"),
                        help="ZERO Sievert directory containing ZS_vanilla")
    parser.add_argument("--font", type=Path, help="local candidate; otherwise build the TOML recipe")
    parser.add_argument("--recipe", type=Path, help="alternative TOML recipe")
    parser.add_argument("--language-id", default="chinese_simplified")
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
    region, script = font_policy(args.language_id)
    if args.font is None:
        from tools.fontbuild.builder import DEFAULT_RECIPE, build_fonts
        args.font = build_fonts(args.recipe or DEFAULT_RECIPE, game_dir=game_dir)[region]
    font_path = "mods/BetterFonts/fonts/" + args.font.name
    config = calculate_profile(game_dir, languages["english"], args.font,
                               font_path, script)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(format_json(config), encoding="utf-8")
    print(f"Wrote {args.output}")
    print(f"Logical sizes: {config['font_sizes']}")


if __name__ == "__main__":
    main()

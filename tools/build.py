#!/usr/bin/env python3
"""Calculate font profiles and package unmodified sources from src/."""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from fonts import cached_font
from generate_font_config import calculate_profile
from game_paths import game_directory
from shader import compile_outline
from language_rules import compile_matcher, font_declaration, select_rule
from json_format import format_json

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dist" / "better-fonts"

def copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def write_text(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def validate(config: dict) -> None:
    sizes = config["font_sizes"]
    raster_sizes = config["font_raster_sizes"]
    scales = config["font_scale"]
    offsets = config["font_offset"]
    vertical = config["font_vertical"]
    if any(len(values) != 6 for values in (sizes, raster_sizes, scales, offsets, vertical)):
        raise ValueError(
            "font_sizes, font_raster_sizes, font_scale, font_offset and font_vertical need six entries"
        )
    if not all(type(size) in (int, float) and size > 0 for size in sizes):
        raise ValueError("font_sizes must contain positive numbers")
    if not all(type(size) is int and size > 0 for size in raster_sizes):
        raise ValueError("font_raster_sizes must contain positive integers")
    if not all(type(scale) in (int, float) and 0 < scale <= 1 for scale in scales):
        raise ValueError("font_scale must contain values in (0, 1]")
    if not all(math.isfinite(float(size)) for size in sizes + raster_sizes + scales):
        raise ValueError("font sizes and scales must be finite")
    for offset in offsets:
        if set(offset) != {"x", "y", "linebreak_height"}:
            raise ValueError("each font_offset entry needs x, y and linebreak_height")
        if not all(type(value) in (int, float) and math.isfinite(value) for value in offset.values()):
            raise ValueError("font offsets must be numeric")
        if offset["linebreak_height"] <= 0:
            raise ValueError("linebreak_height must be positive")
    for layout in vertical:
        if set(layout) != {"baseline_shift", "line_height"}:
            raise ValueError("each font_vertical entry needs baseline_shift and line_height")
        if not all(type(value) in (int, float) and math.isfinite(value) for value in layout.values()):
            raise ValueError("font_vertical values must be finite numbers")
        if layout["line_height"] <= 0:
            raise ValueError("font_vertical line_height must be positive")
    if not isinstance(config["language_id"], str) or not config["language_id"]:
        raise ValueError("language_id is required")
    if type(config["antialias"]) is not bool:
        raise ValueError("antialias must be boolean")


def build(game_dir: Path, output: Path = OUTPUT) -> Path:
    declaration = json.loads((ROOT / "src/config.json").read_text(encoding="utf-8"))
    if (not isinstance(declaration, dict) or set(declaration) != {"languages"}
            or not isinstance(declaration["languages"], dict) or not declaration["languages"]):
        raise ValueError("src/config.json needs a nonempty languages object")
    languages = json.loads((game_dir / "ZS_vanilla/gamedata/languages.json").read_text(
        encoding="utf-8-sig"))["data"]["languages"]
    profiles = {}
    assets = {}
    matchers = {key: compile_matcher(key) for key in declaration["languages"]}
    for registered_id in languages:
        select_rule(matchers, registered_id)
    for language_id, font in declaration["languages"].items():
        font_source = font_declaration(font)
        script = font.get("metrics", "cjk")
        if script not in ("cjk", "lgc"):
            raise ValueError("metrics must be cjk or lgc")
        font_file, asset_id = cached_font(font_source)
        relative = "fonts/" + asset_id + "/" + font_file.name
        profile = calculate_profile(game_dir, languages["english"], font_file,
                                    language_id, "mods/BetterFonts/" + relative, script)
        validate(profile)
        profile.update(matcher=matchers[language_id])
        profiles[language_id] = profile
        assets[asset_id] = font_file

    # Prepare a complete package before replacing the previous successful build.
    staging = output.with_name(output.name + ".staging")
    archive = output.with_name(output.name + ".zip")
    staged_archive = archive.with_name(archive.name + ".staging")
    if staging.exists():
        shutil.rmtree(staging)
    try:
        package = staging / "mods/BetterFonts"
        copy(ROOT / "src/better_fonts.csx", staging / "mods/csx/post/better_fonts.csx")
        copy(ROOT / "src/runtime.gml", package / "runtime.gml")
        copy(ROOT / "INSTALL.md", staging / "INSTALL.md")
        (package / "outline.bin").write_bytes(compile_outline(ROOT / "src/outline.hlsl"))
        write_text(package / "font-config.json", format_json({"languages": profiles}))
        for asset_id, font_file in assets.items():
            copy(font_file, package / "fonts" / asset_id / font_file.name)
        # Keep INSTALL.md beside mods/ for manual installation and managers.
        with ZipFile(staged_archive, "w", compression=ZIP_DEFLATED) as release:
            for source in sorted(staging.rglob("*")):
                if source.is_file():
                    release.write(source, source.relative_to(staging).as_posix())
        if output.exists():
            shutil.rmtree(output)
        staging.rename(output)
        staged_archive.replace(archive)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
        staged_archive.unlink(missing_ok=True)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", default=os.environ.get("ZS_GAME_DIR"))
    args = parser.parse_args()
    try:
        result = build(game_directory(args.game_dir, require_data=True))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Build failed: {error}\n")
    print(f"Built {result}")
    print(f"Archive {result.with_name(result.name + '.zip')}")


if __name__ == "__main__":
    main()

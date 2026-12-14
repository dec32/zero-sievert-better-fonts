#!/usr/bin/env python3
"""Calculate font profiles and package unmodified sources from src/."""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.fontbuild.builder import DEFAULT_RECIPE, build_fonts
from tools.fontbuild.compatibility import validate_windows_font
from tools.fontbuild.recipe import load_recipe
from tools.fontbuild.subset import subset_fonts
from tools.game.languages import CJK_LANGUAGES, font_policy
from tools.game.paths import game_directory
from tools.game.profiles import calculate_profile
from tools.game.shader import compile_outline
from tools.json_format import format_json
from tools.package_version import configured_version

OUTPUT = ROOT / "dist" / "better-fonts"

def copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def write_text(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def validate(config: dict) -> None:
    sizes = config["font_sizes"]
    offsets = config["font_offset"]
    vertical = config["font_vertical"]
    if any(len(values) != 6 for values in (sizes, offsets, vertical)):
        raise ValueError(
            "font_sizes, font_offset and font_vertical need six entries"
        )
    if not all(type(size) in (int, float) and size > 0 for size in sizes):
        raise ValueError("font_sizes must contain positive numbers")
    if not all(math.isfinite(float(size)) for size in sizes):
        raise ValueError("font sizes must be finite")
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
    if type(config["antialias"]) is not bool:
        raise ValueError("antialias must be boolean")
    if (type(config["font_ascent"]) not in (int, float)
            or not math.isfinite(config["font_ascent"]) or config["font_ascent"] <= 0):
        raise ValueError("font_ascent must be positive and finite")


def build(game_dir: Path, output: Path = OUTPUT, recipe: Path = DEFAULT_RECIPE,
          *, subset_enabled: bool = True, version: str | None = None) -> Path:
    version = version if version is not None else configured_version(ROOT / "release.toml")
    languages = json.loads((game_dir / "ZS_vanilla/gamedata/languages.json").read_text(
        encoding="utf-8-sig"))["data"]["languages"]
    config = {"languages": {}}
    full_assets = build_fonts(recipe)
    if set(full_assets) != {"sc", "tc", "jp"}:
        raise ValueError("Game recipes must provide exactly sc, tc and jp fonts")
    assets = full_assets
    if subset_enabled:
        assets, subset_report = subset_fonts(game_dir, full_assets, load_recipe(recipe).subset)
        if subset_report.get("enabled"):
            print("Subset fonts: " + ", ".join(
                f"{region} {data['bytes']:,} bytes ({data['removed_characters']:,} characters removed)"
                for region, data in subset_report["regions"].items()),
                flush=True)
    packaged = {}
    for font_file in assets.values():
        key = font_file.name.casefold()
        if key in packaged and packaged[key].read_bytes() != font_file.read_bytes():
            raise ValueError(f"Recipe outputs have conflicting filenames: {font_file.name}")
        packaged[key] = font_file
    for language in (*CJK_LANGUAGES, "default"):
        region, script = font_policy(language)
        font_file = assets[region]
        relative = f"fonts/{packaged[font_file.name.casefold()].name}"
        profile = calculate_profile(game_dir, languages["english"], font_file,
                                    "mods/BetterFonts/" + relative, script)
        validate(profile)
        if language == "default":
            config["default"] = profile
        else:
            config["languages"][language] = profile

    # Prepare a complete package before replacing the previous successful build.
    staging = output.with_name(output.name + ".staging")
    archive = output.with_name(output.name + ".zip")
    staged_archive = archive.with_name(archive.name + ".staging")
    if staging.exists():
        shutil.rmtree(staging)
    try:
        package = staging / "mods/BetterFonts"
        package.mkdir(parents=True, exist_ok=True)
        (package / "VERSION").write_text(version + "\n", encoding="utf-8", newline="\n")
        copy(ROOT / "src/better_fonts.csx", staging / "mods/csx/post/better_fonts.csx")
        copy(ROOT / "src/runtime.gml", package / "runtime.gml")
        (package / "outline.bin").write_bytes(compile_outline(ROOT / "src/outline.hlsl"))
        write_text(package / "font-config.json", format_json(config))
        for font_file in packaged.values():
            target = package / "fonts" / font_file.name
            copy(font_file, target)
            validate_windows_font(target)
        with ZipFile(staged_archive, "w", compression=ZIP_DEFLATED) as release:
            for source in sorted(staging.rglob("*")):
                if source.is_file():
                    release.write(source, "VM/" + source.relative_to(staging).as_posix())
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
    parser.add_argument("--game-dir", default=os.environ.get("GAME_DIR"))
    parser.add_argument("--recipe", type=Path, default=DEFAULT_RECIPE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--no-subset", action="store_true",
                        help="keep full recipe coverage instead of applying recipe subset exclusions")
    args = parser.parse_args()
    try:
        result = build(game_directory(args.game_dir, require_data=True), args.output, args.recipe,
                       subset_enabled=not args.no_subset)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Build failed: {error}\n")
    print(f"Built {result}")
    print(f"Archive {result.with_name(result.name + '.zip')}")


if __name__ == "__main__":
    main()

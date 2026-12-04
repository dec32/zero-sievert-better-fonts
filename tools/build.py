#!/usr/bin/env python3
"""Build the GMLoader package from the files under mod/."""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dist" / "gmloader"
FONT_PATH = "mods/fonts/NotoSansSC-Regular.ttf"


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


def gml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def gml_settings(config: dict) -> str:
    sizes = ", ".join(str(value) for value in config["font_sizes"])
    raster_sizes = ", ".join(str(value) for value in config["font_raster_sizes"])
    scales = ", ".join(str(value) for value in config["font_scale"])
    offsets = ", ".join(
        "{x: %s, y: %s, linebreak_height: %s}"
        % (item["x"], item["y"], item["linebreak_height"])
        for item in config["font_offset"]
    )
    vertical = ", ".join(
        "{baseline_shift: %s, line_height: %s}" % (item["baseline_shift"], item["line_height"])
        for item in config["font_vertical"]
    )
    return (
        "{language_id: %s, font: %s, font_sizes: [%s], "
        "font_raster_sizes: [%s], font_scale: [%s], font_offset: [%s], font_vertical: [%s], antialias: %s}"
        % (
            gml_string(config["language_id"]),
            gml_string(FONT_PATH),
            sizes,
            raster_sizes,
            scales,
            offsets,
            vertical,
            "true" if config["antialias"] else "false",
        )
    )


def main() -> None:
    config = json.loads((ROOT / "mod/config.json").read_text(encoding="utf-8"))
    validate(config)

    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)

    mod = OUTPUT / "mods/fonts"
    copy(ROOT / "mod/font/NotoSansSC-Regular.ttf", mod / "NotoSansSC-Regular.ttf")
    copy(ROOT / "mod/font/OFL.txt", mod / "OFL.txt")

    helper = (ROOT / "mod/gml/better_fonts.gml").read_text(encoding="utf-8")
    helper = helper.replace("/* SETTINGS */", gml_settings(config))
    csx = (ROOT / "mod/csx/better_fonts.csx").read_text(encoding="utf-8")
    csx = csx.replace("/* HELPER_SOURCE */", json.dumps(helper))
    write_text(OUTPUT / "mods/csx/post/better_fonts.csx", csx)
    print(f"Built {OUTPUT}")


if __name__ == "__main__":
    main()

"""Recheck cached rounded candidates using design bounds and native-resolution FreeType.

First run compare_font_styles.py for open-counters, source-han-rounded and youyuan lists.
Then: research/.venv/Scripts/python.exe research/tools/compare_rounded_baselines.py
Measurements go to research/evidence; specimens to research/.cache/specimens. No game launch.
"""
from __future__ import annotations

import csv
import hashlib
import json
import statistics
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont, features
from research_paths import artifact_reference, specimen_path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from game_paths import game_directory  # noqa: E402

PROBES = "返回国园圆围困口日目田中水上下人0123456789"
BOXES = "回国园圆围困"


def main() -> None:
    candidates = {}
    for study in ("open-counters", "source-han-rounded", "youyuan"):
        report = json.loads((ROOT / "research/.cache/font-style-study" / study / "report.json").read_text())
        for row in report["fonts"]:
            if row["family"] not in candidates:
                candidates[row["family"]] = row
    # Keep a non-rounded structural control, all relevant old candidates, and two exclusions.
    order = ["Noto Sans SC", "WenYuan Rounded SC", "LXGW 975 Yuan SC", "Chiron GoRound TC",
             "GenSen Rounded 2 TW", "Resource Han Rounded SC", "ChillRoundF", "ChillRoundM",
             "Tsanger YuYang W02", "Tsanger ShuYuan W02"]
    game = game_directory()
    languages = json.loads((game / "ZS_vanilla/gamedata/languages.json").read_text(
        encoding="utf-8-sig"))["data"]["languages"]
    corpus = game / languages["chinese_simplified"]["csv"]
    with corpus.open(encoding="utf-8-sig", newline="") as stream:
        characters = {c for row in csv.DictReader(stream) for c in row["Text"] if not c.isspace()}
    result = {"date": "2026-12-06", "corpus_sha256": hashlib.sha256(corpus.read_bytes()).hexdigest(),
              "method": "Native-resolution Pillow BASIC / FreeType, shared alphabetic baseline, "
                        "16/24/32 em px. No per-glyph shift, hint removal, resampling or Latin merge. "
                        "Bounds normalized to 1000/em; bbox centers are not perceptual centers.",
              "freetype": features.version("freetype2"), "fonts": [],
              "limits": "Offline screening only, not an in-game ranking. No claim that all Han "
                        "should share yMin or that a single pair proves global baseline quality."}
    label_path = ROOT / candidates["Noto Sans SC"]["path"]
    label = ImageFont.truetype(str(label_path), 19)
    small = ImageFont.truetype(str(label_path), 15)
    image = Image.new("RGB", (1600, len(order) * 130 + 100), "#141a22")
    draw = ImageDraw.Draw(image)
    draw.text((24, 15), "简体圆体候选 · 同基线、同 em；原生 FreeType 样张（非游戏截图）", font=label, fill="white")
    draw.text((24, 47), "比较返回、国字框、小字与自带数字；不同字符保留自身的正常设计差异。", font=small, fill="#afbfce")
    for index, name in enumerate(order):
        path = ROOT / candidates[name]["path"]
        with TTFont(path) as font:
            glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
            scale = 1000 / font["head"].unitsPerEm
            bounds = {}
            for char in PROBES:
                if ord(char) in cmap:
                    pen = BoundsPen(glyphs)
                    glyphs[cmap[ord(char)]].draw(pen)
                    bounds[char] = [v * scale for v in pen.bounds]
            centers = {c: (bounds[c][1] + bounds[c][3]) / 2 for c in BOXES}
            row = {"family": name, "path": str(path.relative_to(ROOT)),
                   "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                   "version": font["name"].getDebugName(5), "bounds_per_1000em": bounds,
                   "missing_csv": sorted(c for c in characters if ord(c) not in cmap),
                   "hui_below_fan_center": (sum(bounds['返'][1::2]) - sum(bounds['回'][1::2])) / 2,
                   "enclosure_center_range": max(centers.values()) - min(centers.values()),
                   "enclosure_center_sd": statistics.pstdev(centers.values()), "pixels": {}}
        y = 100 + index * 130
        draw.text((24, y), name, font=label, fill="#b5e6ed")
        for column, size in enumerate((16, 24, 32)):
            face = ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.BASIC)
            x = 24 + column * 520
            baseline = y + 61
            text = "返回 国园圆围困 日目田口 中水"
            draw.text((x, baseline), text, font=face, fill="white", anchor="ls")
            draw.line((x, baseline + 1, x + 7, baseline + 1), fill="#ff7f86")
            draw.text((x, y + 100), "任务详情  装备弹药  0123456789", font=face, fill="white", anchor="ls")
            draw.text((x + 390, y + 106), f"{size}px", font=small, fill="#9bafc2")
            row["pixels"][str(size)] = {c: list(face.getbbox(c, anchor="ls")) for c in PROBES}
        result["fonts"].append(row)
        print(name, "center delta", round(row["hui_below_fan_center"], 2),
              "box range", round(row["enclosure_center_range"], 2), "missing", len(row["missing_csv"]))
    dest = ROOT / "research/evidence"
    image_path = specimen_path("rounded-sc-baseline-candidates-2026-12-06.png")
    image.save(image_path)
    result["specimen"] = {"file": artifact_reference(image_path), "sha256": hashlib.sha256(image_path.read_bytes()).hexdigest()}
    (dest / "rounded-sc-baseline-candidates-2026-12-06.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

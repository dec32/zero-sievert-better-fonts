"""Verify and show the actual regional recipe outputs, without launching the game.

Build with root .venv first. Run research/.venv/Scripts/python.exe
research/tools/inspect_kosugi_build.py --game-dir <installation>.
The optional installation is read only for the 13 translation CSVs.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from font_specimens import canvas, face, label_path, textline
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw
from research_paths import EVIDENCE as DEST
from research_paths import ROOT, artifact_reference, sha, specimen_path

sys.path.insert(0, str(ROOT))
from tools.game.languages import font_policy

FONT_DIR = ROOT / ".cache/font-candidates/kosugi/fonts"
LETTERS_DIGITS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"


def bounds(font, char):
    glyphs = font.getGlyphSet()
    pen = BoundsPen(glyphs)
    glyphs[font.getBestCmap()[ord(char)]].draw(pen)
    return pen.bounds


def signature(font, char):
    glyphs = font.getGlyphSet()
    name = font.getBestCmap()[ord(char)]
    pen = DecomposingRecordingPen(glyphs)
    glyphs[name].draw(pen)
    return pen.value, font["hmtx"][name]


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--game-dir", type=Path)
    args = parser.parse_args()
    manifest = json.loads((FONT_DIR / "build.json").read_text(encoding="utf-8"))
    paths = {key: FONT_DIR / value for key, value in manifest["fonts"].items()}
    report = {"date": "2026-12-06", "scope": "Actual merged assets, native FreeType specimens, source Han/kana/punctuation ownership and donor affine fitting. No game process, Steam or runner rendering.",
              "recipe_sha256": sha(ROOT / "recipes/kosugi.toml"), "assets": {}, "fits": {},
              "coverage": {}, "limits": "CSV coverage does not prove all regional shapes, arbitrary translations, in-game clipping or full rendering acceptance. Intentional curve overshoot and descenders remain. Pixel comparisons are recorded at the selected sizes only."}
    fit_paths = set()
    for region, path in paths.items():
        built = json.loads(Path(manifest["validation"][region]).read_text(encoding="utf-8"))
        assert built["sha256"] == sha(path)
        row = {"path": str(path.relative_to(ROOT)), "sha256": sha(path), "bytes": path.stat().st_size,
               "build": built, "outline_bottoms_per_1000em": {}, "native_ink_bottoms": {}}
        with TTFont(path) as font:
            row["upem"] = font["head"].unitsPerEm
            row["modern_hangul_drawn"] = sum(bounds(font, chr(cp)) is not None for cp in range(0xAC00, 0xD7A4))
            for char in LETTERS_DIGITS + "返回国口日目田":
                if ord(char) in font.getBestCmap():
                    row["outline_bottoms_per_1000em"][char] = bounds(font, char)[1] * 1000 / row["upem"]
        # Follow the composition reports back to the regional base. Fit reports
        # are keyed by content, rather than by recipe-specific filenames.
        origin = Path(manifest["validation"][region]).with_suffix(".ttf")
        seen = set()
        while origin.with_suffix(".json").is_file():
            if origin in seen:
                raise ValueError("Cyclic composition provenance")
            seen.add(origin)
            stage = json.loads(origin.with_suffix(".json").read_text(encoding="utf-8"))
            assert stage["sha256"] == sha(origin)
            for item in stage["inputs"]:
                source_path = Path(item["cache_path"])
                assert sha(source_path) == item["sha256"]
                fit_path = source_path.with_suffix(".fit.json")
                if fit_path.is_file():
                    fit_paths.add(fit_path)
            origin = Path(stage["inputs"][0]["cache_path"])
        with TTFont(origin) as source, TTFont(path) as final:
            cm = source.getBestCmap()
            points = [cp for cp in cm if 0x3000 <= cp <= 0x30FF or 0x3400 <= cp <= 0x9FFF
                      or 0xF900 <= cp <= 0xFAFF or 0xFF00 <= cp <= 0xFFEF or 0x20000 <= cp <= 0x323AF]
            for cp in points:
                assert signature(source, chr(cp)) == signature(final, chr(cp)), (region, hex(cp))
            row["original_cjk_unchanged"] = {"source_sha256": sha(origin), "checked_mappings": len(points),
                "outline_and_advance_equal": True}
        for size in (12, 14, 16, 20, 24, 32):
            pixels = {}
            for char in LETTERS_DIGITS:
                glyph = Image.new("L", (120, 100))
                ImageDraw.Draw(glyph).text((10, 70), char, font=face(path, size), fill=255, anchor="ls")
                pixels[char] = {}
                for threshold in (32, 128):
                    box = glyph.point(lambda v, t=threshold: 255 if v >= t else 0).getbbox()
                    pixels[char][str(threshold)] = None if box is None else box[3] - 1 - 70
            row["native_ink_bottoms"][str(size)] = pixels
        report["assets"][region] = row
        print(region, path.name, "Hangul", row["modern_hangul_drawn"], flush=True)
    for fit_path in sorted(fit_paths):
        fit = json.loads(fit_path.read_text(encoding="utf-8"))
        output = fit_path.with_name(fit_path.name.replace(".fit.json", ".ttf"))
        errors = []
        with TTFont(output) as donor:
            sample = "".join(c for c in LETTERS_DIGITS + "가나다라마바사아자차카타파하水中日月田国木永人大小"
                             if ord(c) in donor.getBestCmap())
        with TTFont(fit["source"]) as source, TTFont(output) as final:
            for char in sample:
                old, new = bounds(source, char), bounds(final, char)
                for index in range(4):
                    expected = old[index] * fit["scale"] + (fit["baseline_translation"] if index % 2 else 0)
                    errors.append(abs(new[index] - expected))
        if errors:
            assert max(errors) <= 1.01, (fit_path.name, max(errors))
        report["fits"][fit_path.name] = {**fit, "output_sha256": sha(output),
            "sample": sample, "max_bounds_error_units": max(errors, default=None)}
    if args.game_dir:
        languages = json.loads((args.game_dir / "ZS_vanilla/gamedata/languages.json").read_text(encoding="utf-8-sig"))["data"]["languages"]
        for name, language in languages.items():
            path = args.game_dir / language["csv"]
            with path.open(encoding="utf-8-sig", newline="") as stream:
                chars = {c for row in csv.DictReader(stream) for c in row["Text"] if not c.isspace()}
            region, _ = font_policy(name)
            with TTFont(paths[region]) as font:
                cm = font.getBestCmap()
                missing = sorted(c for c in chars if ord(c) not in cm or bounds(font, c) is None)
            report["coverage"][name] = {"region": region, "csv_sha256": sha(path), "total": len(chars), "missing": "".join(missing)}
            print(name, "missing", "".join(missing), flush=True)
    label = label_path()
    image, draw = canvas("当前三份地区成品 · Gowun 韩文 + Saira 西文", "原生 12 / 16 / 24 / 32 em px，共同基线；直接绘制实际合并 TTF，无分段替换、回退或逐字修正。", 1740, 910)
    for i, (region, title, sample) in enumerate((
        ("sc", "SC / 寒蝉全圆", "返回地堡 HP 120/240"),
        ("tc", "TC / jf open 粉圆", "返回地堡 HP 120/240"),
        ("jp", "JP / 小杉圆体", "装備確認 HP 120/240"),
        ("tc", "韩文 / TC 默认成品", "기지 복귀 HP 120/240"),
    )):
        y = 90 + i * 200
        draw.text((24, y), title, font=face(label, 20), fill="#b5e6ed")
        for j, size in enumerate((12, 16, 24, 32)):
            x = 24 + j * 430
            draw.text((x, y + 29), f"{size}px", font=face(label, 13), fill="#a8bacb")
            for k, text in enumerate((sample, "HExn 0123456789", "가각간갇갈" if "韩文" in title else "返回 国口日目田")):
                textline(draw, paths[region], text, x, y + 75 + k * 49, size, 398)
    output = specimen_path("kosugi-regional-built-native-2026-12-06.png")
    image.save(output)
    report["specimen"] = {"file": artifact_reference(output), "sha256": sha(output)}
    (DEST / "kosugi-toml-build-2026-12-06.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

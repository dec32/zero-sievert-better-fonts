"""Native-size Latin/Korean selection, independent of game data or rendering.

Run: research/.venv/Scripts/python.exe research/tools/select_kosugi_companions.py
Research downloads/caches stay in research/.cache; sources and measurements are
retained in research/evidence; images go to research/.cache/specimens.
Uses compare_font_styles.acquire.
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

import compare_font_styles as styles
from font_specimens import canvas, face, label_path, textline
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
from research_paths import EVIDENCE as DEST
from research_paths import ROOT, artifact_reference, sha, specimen_path

CACHE = ROOT / "research/.cache/kosugi-study"

LATIN_PROBES = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
KR_PROBES = "가나다라마바사아자차카타파하"


def analyze(path, probes):
    with TTFont(path) as font:
        cm, glyphs = font.getBestCmap(), font.getGlyphSet()
        scale = 1000 / font["head"].unitsPerEm
        bounds = {}
        for char in probes:
            if ord(char) not in cm:
                continue
            pen = BoundsPen(glyphs)
            glyphs[cm[ord(char)]].draw(pen)
            bounds[char] = [v * scale for v in pen.bounds]
        hangul = {"mapped": 0, "empty": 0, "drawn": 0}
        for cp in range(0xAC00, 0xD7A4):
            if cp not in cm:
                continue
            hangul["mapped"] += 1
            pen = BoundsPen(glyphs)
            glyphs[cm[cp]].draw(pen)
            hangul["empty"] += pen.bounds is None
        hangul["drawn"] = hangul["mapped"] - hangul["empty"]
        return {"path": str(path.relative_to(ROOT)), "sha256": sha(path),
                "version": font["name"].getDebugName(5), "bounds_per_1000em": bounds,
                "modern_hangul": hangul,
                "cyrillic_ru_uk_missing": "".join(c for c in "ЁЙІЇЄҐёійіїєґ" if ord(c) not in cm),
                "native_pixel_bbox": {str(size): {c: face(path, size).getbbox(c, anchor="ls")
                    for c in probes if c in bounds} for size in (12, 14, 16, 20, 24, 32)}}


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    styles.fonts.CACHE = ROOT / "research/.cache/companion-study"
    latin = json.loads((ROOT / "research/font-candidates/titillium-like-latin.json").read_text(encoding="utf-8"))
    korean = [("Gowun Dodum", 400), ("Dongle", 300), ("Dongle", 400),
              ("Sunflower", 300), ("Sunflower", 500)]
    candidates = [(r["family"], r["weight"], "lgc", r["note"]) for r in latin]
    candidates += [(name, weight, "kr", "原生韩文候选") for name, weight in korean]
    with ThreadPoolExecutor(max_workers=4) as pool:
        acquired = list(pool.map(styles.acquire, candidates))
    report = {"date": "2026-12-06", "method": "Native Pillow BASIC/FreeType; Latin uses shared coordinate baseline and 12/16/24/32 em px. Korean compares native em and one whole-face size fit, no per-glyph shifts or game inputs.",
              "criteria": "Titillium-like squared letterforms; stable flat letter/digit baseline, with intentional overshoot and descenders measured separately. No preference for corner cuts or an industrial theme. Korean closest visual match to Kosugi rounded strokes and regular text rhythm.", "fonts": {}}
    for name, weight, script, note, path, acquisition in acquired:
        key = f"{name} {weight}"
        row = analyze(path, LATIN_PROBES if script == "lgc" else KR_PROBES)
        row.update({"family": name, "weight": weight, "script": script, "note": note,
                    "acquisition": acquisition})
        b = row["bounds_per_1000em"]
        if script == "lgc":
            row["flat_caps_ymin"] = {c: b[c][1] for c in "HEILMNTXZ"}
            row["digit_ymin"] = {c: b[c][1] for c in "0123456789"}
            print(key, "caps", row["flat_caps_ymin"], "digits", row["digit_ymin"], flush=True)
        else:
            print(key, row["modern_hangul"], flush=True)
        report["fonts"][key] = row
    image, draw = canvas("Titillium 相近西文 · 字母、数字与基线", "12 / 16 / 24 / 32 em px，原字体直出。曲线越界与下伸部单独观察；字母形态以 Titillium 为参照。", 1740, 90 + len(latin) * 180)
    label = label_path()
    for i, entry in enumerate(latin):
        key = f'{entry["family"]} {entry["weight"]}'
        path = ROOT / report["fonts"][key]["path"]
        y = 90 + i * 180
        draw.text((24, y), key, font=face(label, 19), fill="#b5e6ed")
        for j, size in enumerate((12, 16, 24, 32)):
            x = 24 + j * 430
            draw.text((x, y + 27), f"{size}px", font=face(label, 13), fill="#a8bacb")
            for k, text in enumerate(("HExn 0123456789", "Ammo 120/240 - 98.5%", "Return to bunker. gjpqy")):
                textline(draw, path, text, x, y + 65 + k * 43, size, 398)
    outputs = []
    output = specimen_path("titillium-like-baselines-2026-12-06.png")
    image.save(output)
    outputs.append({"file": artifact_reference(output), "sha256": sha(output)})
    kr_rows = [("Kosugi Maru / JP control", CACHE / "kosugi-maru.ttf", "国口日目田水", "装備を確認して帰還。")]
    kr_rows += [(f"{name} {weight}", ROOT / report["fonts"][f"{name} {weight}"]["path"], KR_PROBES,
                 "임무 완료, 기지로 복귀하세요.") for name, weight in korean]
    kr_rows.append(("NanumSquareRound R / coverage-limited", CACHE / "NanumSquareRoundR.ttf", KR_PROBES,
                    "임무 완료, 기지로 복귀하세요."))
    image, draw = canvas("小杉搭配韩文 · 原生圆体候选", "左两列为原生 16 / 24 em px；右列按整套探针字面高拟合到 22px，保留各字自然高低；无逐字修正。", 1580, 90 + len(kr_rows) * 150)
    fits = {}
    for i, (key, path, probes, sentence) in enumerate(kr_rows):
        row = analyze(path, probes)
        b = row["bounds_per_1000em"].values()
        body_height = max(v[3] for v in b) - min(v[1] for v in b)
        fitted = 22 * 1000 / body_height
        fits[key] = {"face_height_per_1000em": body_height, "size_for_22px_face": fitted}
        y = 90 + i * 150
        draw.text((24, y), key, font=face(label, 19), fill="#b5e6ed")
        for j, size in enumerate((16, 24, fitted)):
            x = 24 + j * 520
            draw.text((x, y + 28), f"{size:.2f} em px", font=face(label, 13), fill="#a8bacb")
            textline(draw, path, sentence, x, y + 80, size, 485)
            textline(draw, path, probes[:10], x, y + 120, size, 485)
    output = specimen_path("kosugi-native-korean-selection-2026-12-06.png")
    image.save(output)
    outputs.append({"file": artifact_reference(output), "sha256": sha(output)})
    report.update({"specimens": outputs, "korean_face_fit": fits})
    (DEST / "kosugi-companion-selection-2026-12-06.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

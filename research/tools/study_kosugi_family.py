"""Offline regional coverage, contour measurements and native-size specimens.

Requires caches from compare_font_styles.py: youyuan, open-counters,
rounded-square-latin, squared. Downloads new official inputs to research/.cache.
Run: research/.venv/Scripts/python.exe research/tools/study_kosugi_family.py
Optional --game-dir reads translation CSVs only; it never launches the game.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import urllib.request
import zipfile
from functools import lru_cache
from pathlib import Path

from font_specimens import RULE, canvas, face, label_path, textline
from fontTools.agl import toUnicode
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
from PIL import features
from research_paths import artifact_reference, specimen_path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "research/.cache/kosugi-study"
DEST = ROOT / "research/evidence"
DATE = "2026-12-06"
INPUTS = {
    "Kosugi Maru": ("kosugi-maru.ttf", "https://raw.githubusercontent.com/google/fonts/main/apache/kosugimaru/KosugiMaru-Regular.ttf", None),
    "jf open-huninn 2.1": ("huninn-2.1.ttf", "https://raw.githubusercontent.com/justfont/open-huninn-font/master/font/jf-openhuninn-2.1.ttf", None),
    "MaoKen TangYuan": ("tangyuan-0.12.ttf", "https://github.com/NightFurySL2001/TangYuan-font/releases/download/v0.12beta/MaoKenTangYuan-beta0.12-20210702.zip", "MaoKenTangYuan-beta0.12-20210702.ttf"),
    "NanumSquareRound R": ("NanumSquareRoundR.ttf", "https://campaign.naver.com/nanumsquare_neo/download/NaverNanumSquareRound.zip", "NaverNanumSquareRound/NanumFontSetup_TTF_SQUARE_ROUND/NanumSquareRoundR.ttf"),
    "LINE Seed KR Regular": ("LINESeedKR-Rg.ttf", "https://seed.line.me/src/images/fonts/LINE_Seed_Sans_KR.zip", "LINE_SeedKR_2023.09.06/TTF/LINESeedKR-Rg.ttf"),
    "Gowun Dodum": ("gowun-dodum.ttf", "https://raw.githubusercontent.com/google/fonts/main/ofl/gowundodum/GowunDodum-Regular.ttf", None),
    "Chakra Petch": ("chakra-petch-400.ttf", "https://raw.githubusercontent.com/google/fonts/main/ofl/chakrapetch/ChakraPetch-Regular.ttf", None),
}
PROBES = "返回国园圆围困口日目田骨直令雨HEILMN0123456789Oogjpy"
INK, MUTED = "#f0f3f7", "#a8bacb"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def request(url):
    with urllib.request.urlopen(url, timeout=90) as response:
        return response.read()


def inputs():
    CACHE.mkdir(parents=True, exist_ok=True)
    rows = {}
    keep = {"ChillRoundF", "Huninn", "Play", "Exo 2", "Saira", "Aldrich", "Rajdhani"}
    for study in ("youyuan", "open-counters", "rounded-square-latin", "squared"):
        report_path = ROOT / "research/.cache/font-style-study" / study / "report.json"
        for row in json.loads(report_path.read_text(encoding="utf-8"))["fonts"]:
            if row["family"] in keep:
                rows[row["family"]] = {"path": ROOT / row["path"],
                                       "source_report": str(report_path.relative_to(ROOT)),
                                       "acquisition": row.get("acquisition"),
                                       "weight": row["weight"]}
    for name, (filename, url, member) in INPUTS.items():
        path = CACHE / filename
        if not path.exists():
            data = request(url)
            if member:
                data = zipfile.ZipFile(io.BytesIO(data)).read(member)
            path.write_bytes(data)
        rows[name] = {"path": path, "url": url, "archive_member": member, "weight": 400}
    return rows


def han_set(codec):
    chars = set()
    for high in range(0xA1, 0xFF):
        for low in range(0x40, 0xFF):
            try:
                text = bytes((high, low)).decode(codec)
            except UnicodeDecodeError:
                continue
            chars.update(c for c in text if 0x4E00 <= ord(c) <= 0x9FFF)
    return chars


def corpora(game):
    jf_url = "https://raw.githubusercontent.com/justfont/jf7000/main/charset/0.9/list_base.txt"
    jf_path = CACHE / "jf7000-base-0.9.txt"
    if not jf_path.exists():
        jf_path.write_bytes(request(jf_url))
    # Upstream stores glyph names, not literal characters. Decode uniXXXX names;
    # this diagnostic is only the core list's Han, not all jf7000 extensions.
    sets = {"gb2312_han": han_set("gb2312"), "big5_han": han_set("big5"),
            "jf7000_base_han": {c for name in jf_path.read_text(encoding="utf-8-sig").splitlines()
                                for c in toUnicode(name.strip())
                                if 0x3400 <= ord(c) <= 0x9FFF or 0x20000 <= ord(c) <= 0x323AF},
            "kana": {chr(c) for start, end in ((0x3041, 0x3096), (0x30A1, 0x30FA))
                     for c in range(start, end + 1)},
            "modern_hangul": {chr(c) for c in range(0xAC00, 0xD7A4)}}
    sets["ascii_visible"] = {chr(c) for c in range(0x21, 0x7F)}
    sets["russian_ukrainian_letters"] = set("АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯІЇЄҐабвгдеёжзийклмнопрстуфхцчшщъыьэюяіїєґ")
    identities = {"jf7000_base_han": {"url": jf_url, "sha256": sha(jf_path)}}
    if game:
        table = game / "ZS_vanilla/gamedata/languages.json"
        languages = json.loads(table.read_text(encoding="utf-8-sig"))["data"]["languages"]
        for name in ("chinese_simplified", "japanese", "korean"):
            path = game / languages[name]["csv"]
            with path.open(encoding="utf-8-sig", newline="") as stream:
                sets[name + "_csv"] = {c for row in csv.DictReader(stream)
                                         for c in row["Text"] if not c.isspace()}
            identities[name + "_csv"] = {"sha256": sha(path), "path": str(path)}
    return sets, identities


def measure(row, sets):
    path = row["path"]
    with TTFont(path) as font:
        glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
        scale = 1000 / font["head"].unitsPerEm

        @lru_cache(None)
        def bounds(name):
            pen = BoundsPen(glyphs)
            glyphs[name].draw(pen)
            return None if pen.bounds is None else [v * scale for v in pen.bounds]

        coverage = {}
        for key, chars in sets.items():
            if row.get("role") == "latin" and key not in {"ascii_visible", "russian_ukrainian_letters"}:
                continue
            missing = sorted(c for c in chars if ord(c) not in cmap)
            empty = sorted(c for c in chars if ord(c) in cmap and bounds(cmap[ord(c)]) is None)
            coverage[key] = {"total": len(chars), "drawn": len(chars) - len(missing) - len(empty),
                             "unmapped": "".join(missing), "mapped_empty": "".join(empty)}
        probes = {c: bounds(cmap[ord(c)]) for c in PROBES if ord(c) in cmap}
        result = {**row, "path": str(path.relative_to(ROOT)), "sha256": sha(path),
                  "version": font["name"].getDebugName(5), "upm": font["head"].unitsPerEm,
                  "hhea": [font["hhea"].ascent, font["hhea"].descent, font["hhea"].lineGap],
                  "coverage": coverage, "bounds_per_1000em": probes}
        if all(c in probes for c in "返回"):
            result["hui_below_fan_center"] = (sum(probes["返"][1::2]) - sum(probes["回"][1::2])) / 2
        if all(c in probes for c in "HEILMN0123456789"):
            result["flat_cap_ymin_range"] = [min(probes[c][1] for c in "HEILMN"), max(probes[c][1] for c in "HEILMN")]
            result["digit_ymin_range"] = [min(probes[c][1] for c in "0123456789"), max(probes[c][1] for c in "0123456789")]
    result["native_bboxes"] = {str(size): {c: face(path, size).getbbox(c, anchor="ls")
                                           for c in probes} for size in (12, 14, 16, 20, 24, 28, 32)}
    return result


def save(image, stem):
    path = specimen_path(f"kosugi-{stem}-{DATE}.png")
    image.save(path)
    return {"file": artifact_reference(path), "sha256": sha(path), "size": image.size}


def specimens(rows):
    order = ["Kosugi Maru", "jf open-huninn 2.1", "Huninn", "MaoKen TangYuan", "ChillRoundF",
             "NanumSquareRound R", "LINE Seed KR Regular", "Gowun Dodum"]
    image, draw = canvas("小杉圆体谱系与韩文补位 · 原字体直出", "14 / 20 / 28 em px；红线为共同坐标基线，无回退、逐字移动或缩放。韩文三款为独立家族。", 1580, 80 + len(order) * 170)
    for i, name in enumerate(order):
        y = 90 + i * 170
        path = rows[name]["path"]
        draw.text((24, y), name, font=face(label_path(), 20), fill="#b5e6ed")
        korean = i >= 5
        sentence = "임무 완료, 기지로 복귀하세요." if korean else (
            "装備を確認して帰還。" if i == 0 else "返回地堡，裝備與彈藥。" if i in (1, 2) else "返回地堡，装备与弹药。")
        for j, size in enumerate((14, 20, 28)):
            x = 24 + j * 520
            draw.text((x, y + 32), f"{size}px", font=face(label_path(), 13), fill=MUTED)
            textline(draw, path, sentence, x, y + 85, size, 485)
            probe = "가각간갇갈 0123456789" if korean else "返回 国口日目田 骨直令雨"
            textline(draw, path, probe, x, y + 130, size, 485)
    result = [save(image, "regional")]
    latin = ["Play", "Chakra Petch", "Rajdhani", "Saira", "Exo 2", "Aldrich"]
    image, draw = canvas("方化无衬线西文 · 基线与数字", "原生 12 / 16 / 24 / 32 em px；红线为坐标基线。曲线 overshoot 和 g/j/p/q/y 下伸部不等于错位。Rajdhani 为 500，其余为 400。", 1740, 80 + len(latin) * 185)
    for i, name in enumerate(latin):
        y = 90 + i * 185
        path = rows[name]["path"]
        draw.text((24, y), name, font=face(label_path(), 20), fill="#b5e6ed")
        for j, size in enumerate((12, 16, 24, 32)):
            x = 24 + j * 430
            draw.text((x, y + 32), f"{size}px", font=face(label_path(), 13), fill=MUTED)
            for line, baseline in zip(("HEILMN 0123456789", "Ammo 120/240 - 98.5%", "Return to bunker. gjpqy"), (y + 75, y + 120, y + 165), strict=True):
                textline(draw, path, line, x, baseline, size, 398)
    result.append(save(image, "latin"))
    regions = [("SC / ChillRoundF", "ChillRoundF", "返回地堡"),
               ("TC / jf open-huninn 2.1", "jf open-huninn 2.1", "返回地堡"),
               ("JP / Kosugi Maru", "Kosugi Maru", "帰還する"),
               ("KR / LINE Seed", "LINE Seed KR Regular", "기지 복귀")]
    image, draw = canvas("四地区与方化西文搭配 · 分段绘制的候选预览", "同 em、同坐标基线；无视觉尺寸或基线拟合。用于比较风格，尚未缝合；中西文整行位置仍需统一适配。", 1740, 1020)
    for j, (title, _, _) in enumerate(regions):
        draw.text((24 + j * 430, 90), title, font=face(label_path(), 17), fill="#b5e6ed")
    for i, latin_name in enumerate(("Play", "Chakra Petch", "Exo 2", "Saira")):
        y = 135 + i * 215
        for j, (_, cjk_name, sample) in enumerate(regions):
            x = 24 + j * 430
            draw.text((x, y), latin_name, font=face(label_path(), 19), fill=MUTED)
            for k, size in enumerate((14, 20, 28)):
                baseline = y + 54 + k * 52
                cjk_face, latin_face = face(rows[cjk_name]["path"], size), face(rows[latin_name]["path"], size)
                draw.line((x, baseline, x + 398, baseline), fill=RULE)
                draw.text((x, baseline), sample, font=cjk_face, anchor="ls", fill=INK)
                dx = cjk_face.getlength(sample) + latin_face.getlength(" ")
                draw.text((x + dx, baseline), "HP 120/240", font=latin_face, anchor="ls", fill=INK)
    result.append(save(image, "pairings"))
    return result


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--game-dir", type=Path)
    args = parser.parse_args()
    rows = inputs()
    sets, identities = corpora(args.game_dir)
    report = {"date": DATE, "method": "Unmodified source fonts. Native Pillow BASIC / FreeType; no supersampling, per-glyph movement, merging or game rendering. Outline bounds normalized to 1000 em. Coverage requires a cmap mapping AND nonempty BoundsPen outline.",
              "limits": "Coverage is not locale-shape conformity. Big5 is a broad diagnostic, not a mandatory TC target. Centers of bounding boxes are not perceptual centers. Han and Hangul glyphs need not share a visible bottom; intentional overshoot and descenders are preserved. These specimens have no cross-font optical fitting. Offline only.",
              "freetype": features.version("freetype2"), "corpora": identities, "fonts": {}}
    for name, row in rows.items():
        row["role"] = "latin" if name in {"Play", "Exo 2", "Saira", "Aldrich", "Rajdhani", "Chakra Petch"} else "regional"
        report["fonts"][name] = measure(row, sets)
        c = report["fonts"][name]["coverage"]
        print(name, {k: f'{v["drawn"]}/{v["total"]}' for k, v in c.items()}, flush=True)
    report["specimens"] = specimens(rows)
    (DEST / f"kosugi-regional-study-{DATE}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

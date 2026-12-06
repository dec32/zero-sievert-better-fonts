"""Compare smooth sans candidates without changing the mod or game.

Requires research/requirements.txt and the locally installed game. Run at repo root:
research/.venv/Scripts/python.exe research/tools/compare_font_styles.py
Use --font-list research/font-candidates/titillium-like-latin.json --output-dir
research/.cache/font-style-study/titillium-like for an explicit Latin comparison.
Downloads and specimen PNGs stay in research/.cache/font-style-study/. The JSON report
records font/CSV hashes, cmap coverage and production six-slot calculations.
Shape sheets normalize visible face/cap heights; small-text and paired sheets
use equal em sizes. None simulate GameMaker rendering or produce merged fonts.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import shutil
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from font_specimens import label_path
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from research_paths import EVIDENCE

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import fonts  # noqa: E402
from font_metrics import load_font_metrics  # noqa: E402
from game_paths import game_directory  # noqa: E402
from generate_font_config import calculate_profile  # noqa: E402

CANDIDATES = [
    ("Noto Sans SC", 400, "cjk", "中文结构对照"),
    ("Titillium Web", 400, "lgc", "西文字母结构参照"),
    ("Saira", 400, "lgc", "当前西文 / 方化字母与统一曲线超调"),
    ("Cairo", 400, "lgc", "Titillium 衍生对照"),
    ("Exo 2", 400, "lgc", "方化字母对照"),
    ("Maven Pro", 400, "lgc", "方化曲线对照"),
]

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def cjk_coverage(codepoints: set[int]) -> dict:
    """Count explicit character sets; this is cmap coverage, not language acceptance."""
    gb2312_han = set()
    for high in range(0xB0, 0xF8):
        for low in range(0xA1, 0xFF):
            try:
                point = ord(bytes((high, low)).decode("gb2312"))
                if 0x4E00 <= point <= 0x9FFF:
                    gb2312_han.add(point)
            except UnicodeDecodeError:
                pass
    return {
        "gb2312_han": len(codepoints & gb2312_han), "gb2312_han_total": len(gb2312_han),
        "hiragana_3041_3096": sum(p in codepoints for p in range(0x3041, 0x3097)),
        "katakana_30a1_30fa": sum(p in codepoints for p in range(0x30A1, 0x30FB)),
        "hangul_ac00_d7a3": sum(p in codepoints for p in range(0xAC00, 0xD7A4)),
        "basic_han_4e00_9fff": sum(p in codepoints for p in range(0x4E00, 0xA000)),
    }


def acquire(candidate: tuple, resource: dict | None = None) -> tuple:
    family, weight, script, note = candidate
    if resource is not None:
        # External inputs are only for offline comparison, including OTF/CFF.
        # They never enter the production downloader's verified TTF cache.
        download = ROOT / resource["cache"]
        if not download.exists():
            download.parent.mkdir(parents=True, exist_ok=True)
            download.write_bytes(fonts._request(resource["url"], limit=256 * 1024 * 1024))
        data = download.read_bytes()
        if sha(data) != resource["sha256"]:
            raise ValueError(f"Research input SHA-256 mismatch: {family}")
        if "member" in resource:
            if resource.get("archive_format") == "7z":
                executable = shutil.which("7z") or shutil.which("7zz")
                if not executable:
                    raise ValueError("This research font archive requires 7-Zip (7z or 7zz on PATH)")
                data = subprocess.run([executable, "x", "-so", str(download), resource["member"]],
                                      check=True, capture_output=True).stdout
            else:
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    data = archive.read(resource["member"])
            suffix = Path(resource["member"]).suffix
        else:
            suffix = download.suffix
        with TTFont(io.BytesIO(data)) as source_font:
            variable = "fvar" in source_font
        if variable:
            data = fonts._static_ttf(data, weight)
        path = fonts.CACHE / "external" / f"{sha(data)}{suffix}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return (*candidate, path, {"production_downloader": "external research input; not tested",
                                   "resource": resource})
    declaration = {"family": family, "weight": weight}
    acquisition = {"production_downloader": "passed"}
    try:
        path, _ = fonts.cached_font(declaration)
    except ValueError as error:
        if "source SHA-256 mismatch" not in str(error):
            raise
        # Research-only fallback: retain the rejection and verify the pinned
        # upstream bytes against the SAME digest. Never relax production checks.
        slug = family.lower().replace(" ", "-")
        metadata = json.loads(fonts._request(f"{fonts.API}/families/{slug}"))
        source = fonts._select_source(metadata, weight, "normal")
        revision = metadata["provenance"]["revision"]
        url = f'https://raw.githubusercontent.com/google/fonts/{revision}/{source["path"]}'
        data = fonts._request(url)
        if sha(data) != source["sha256"]:
            raise ValueError("Pinned upstream also failed SHA-256 verification") from error
        path = fonts.CACHE / "upstream" / f'{source["sha256"]}.ttf'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(fonts._static_ttf(data, weight))
        acquisition = {"production_downloader": str(error), "verified_upstream_url": url,
                       "source_sha256": source["sha256"]}
    return family, weight, script, note, path, acquisition


def specimen(rows: list[dict], output: Path, label_font: Path, script: str,
             mode: str = "shape") -> None:
    scale, width = 1, 1400
    row_height = {"shape": 228, "small-text": 252, "multilingual": 312}[mode]
    image = Image.new("RGB", (width * scale, (120 + row_height * len(rows)) * scale), "#1c211d")
    draw = ImageDraw.Draw(image)

    def text(x: int, y: int, value: str, path: Path, size: float, color: str) -> None:
        font = ImageFont.truetype(str(path), round(size * scale), layout_engine=ImageFont.Layout.BASIC)
        draw.text((x * scale, y * scale), value, font=font, fill=color, anchor="lt")

    text(32, 22, "ZERO SIEVERT / 非像素无衬线字体比较", label_font, 26, "#d2c494")
    subtitle = ("实际字体文件的简繁日与西文；相同 em，四倍抗锯齿后缩小，非游戏截图。"
                if mode == "multilingual" else
                "相同 em 像素字号：24 / 16 / 14 / 12；四倍抗锯齿后缩小，非游戏截图。"
                if mode == "small-text" else "等可见字高，四倍抗锯齿后缩小；仅比较字形，非游戏截图。")
    text(32, 66, subtitle, label_font, 18, "#a5aa9c")
    for index, row in enumerate(rows):
        y = 120 + index * row_height
        path = Path(row["path"])
        norm = row["metrics"]["normalized"]
        unit = norm["cjk_face_height" if script == "cjk" else "cap_height"]
        draw.rectangle((24 * scale, y * scale, (width - 24) * scale, (y + row_height - 14) * scale), fill="#282e27")
        text(42, y + 14, f'{index + 1:02}  {row["family"]} / {row["weight"]}  |  {row["note"]}', label_font, 18, "#d2c494")
        if mode == "multilingual":
            unit = 1
            samples = [
                (26, "骨直令返雨言青  O0 o c e a s  Il1  0123456789"),
                (18, "地堡商人 Bunker trader  |  武器改装 Weapon modding"),
                (16, "撤離區域：檢查背包中的繃帶，在天黑之前返回地堡。醫療包 Medkit ×3"),
                (16, "脱出地点：装備と放射線を確認。日没までにバンカーに戻れ。耐久 75/100"),
                (14, "弹药不足 Ammo is running low.  止血绷带 Bandage  ·  7.62×39 mm"),
                (12, "弹药不足。天黑之前返回地堡。Ammo is running low. Return before nightfall."),
            ]
        elif mode == "small-text":
            unit = 1
            samples = [
                (24, "国回田目  器警撤藏  背包装备  辐射区域  撤离地堡"),
                (16, "弹药不足。检查背包中的止血绷带，在天黑之前返回地堡。饥饿 42%  耐久 75/100"),
                (14, "弹药不足。检查背包中的止血绷带，在天黑之前返回地堡。饥饿 42%  耐久 75/100"),
                (12, "弹药不足。检查背包中的止血绷带，在天黑之前返回地堡。饥饿 42%  耐久 75/100"),
            ]
        elif script == "cjk":
            samples = [
                (34, "撤离区域   武器改装   辐射警告   地堡商人"),
                (21, "弹药不足。检查背包中的止血绷带，在天黑之前返回地堡。"),
                (15, "饥饿 42%  辐射 0.8  耐久 75/100  7.62×39 mm  AK-74"),
            ]
        else:
            samples = [
                (28, "EXTRACTION ZONE   WEAPON MODDING   RADIATION"),
                (17, "Ammo is running low. Find medical supplies and return to the bunker."),
                (12, "HP 75/100   RAD 0.8   7.62x39 mm   AK-74   Il1 O0  0123456789"),
            ]
        offsets = ((54, 104, 148, 188, 230, 272) if mode == "multilingual" else
                   (54, 110, 154, 196) if mode == "small-text" else (52, 114, 164))
        for offset, (height, value) in zip(offsets, samples, strict=True):
            text(42, y + offset, value, path, height / unit, "#e4e3d4")
    image.save(output)


def paired_specimen(rows: list[dict], cjk_font: Path, label_font: Path, output: Path) -> None:
    """Draw separate fonts on a common em/baseline; do not create a merged font."""
    scale, width, row_height = 1, 1400, 264
    canvas = Image.new("RGB", (width * scale, (140 + row_height * len(rows)) * scale), "#1c211d")
    draw = ImageDraw.Draw(canvas)
    label = ImageFont.truetype(str(label_font), 18 * scale, layout_engine=ImageFont.Layout.BASIC)
    heading = ImageFont.truetype(str(label_font), 26 * scale, layout_engine=ImageFont.Layout.BASIC)
    draw.text((32 * scale, 22 * scale), "地区圆体 + 方化西文 / 混排比较", font=heading, fill="#d2c494", anchor="lt")
    draw.text((32 * scale, 67 * scale), "相同 em、同基线；未做缩放和粗细校准；分字体绘制，尚非合并字体。", font=label, fill="#a5aa9c", anchor="lt")

    def mixed(value: str, latin_path: Path, size: int, baseline: int) -> None:
        faces = [ImageFont.truetype(str(path), size * scale, layout_engine=ImageFont.Layout.BASIC)
                 for path in (cjk_font, latin_path)]
        runs = []
        for character in value:
            western = ord(character) < 0x0250
            if runs and runs[-1][0] == western:
                runs[-1][1] += character
            else:
                runs.append([western, character])
        x = 42 * scale
        for western, content in runs:
            face = faces[int(western)]
            draw.text((x, baseline * scale), content, font=face, fill="#e4e3d4", anchor="ls")
            x += draw.textlength(content, font=face)

    for index, row in enumerate(rows):
        y = 140 + index * row_height
        draw.rectangle((24 * scale, y * scale, (width - 24) * scale, (y + row_height - 14) * scale), fill="#282e27")
        draw.text((42 * scale, (y + 14) * scale), f'{index + 1:02}  {row["family"]} / {row["weight"]}  |  {row["note"]}', font=label, fill="#d2c494", anchor="lt")
        path = ROOT / row["path"]
        mixed("国回目  O0 o c e a s  B D G C S  0123456789", path, 30, y + 88)
        mixed("地堡商人 Bunker trader  |  武器改装 Weapon modding", path, 18, y + 145)
        mixed("急救包 Medkit ×3  ·  耐久 Durability 75/100  ·  7.62×39 mm", path, 14, y + 190)
        mixed("弹药不足 Ammo is running low. 天黑之前返回地堡 Return before nightfall.", path, 12, y + 231)
    canvas.save(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "research/.cache/font-style-study")
    parser.add_argument("--font-list", type=Path, help="JSON candidate list; optional pinned external resources")
    parser.add_argument("--rows-per-sheet", type=int, default=0, help="split large specimen sheets; 0 keeps one sheet")
    parser.add_argument("--specimen-mode", choices=("shape", "small-text", "multilingual"), default="shape")
    parser.add_argument("--exclude-specimen", action="append", default=[], help="still check coverage but omit this family from specimen sheets")
    parser.add_argument("--pair-cjk", type=Path, help="also draw Latin candidates beside this local CJK font")
    args = parser.parse_args()
    candidates = CANDIDATES
    resources = {}
    if args.font_list:
        declarations = json.loads(args.font_list.read_text(encoding="utf-8"))
        candidates = [(d["family"], d["weight"], d["script"], d["note"]) for d in declarations]
        resources = {d["family"]: d["resource"] for d in declarations if "resource" in d}
    if args.rows_per_sheet < 0:
        parser.error("--rows-per-sheet must be nonnegative")
    game = game_directory(args.game_dir)
    output = args.output_dir.resolve()
    if output.is_relative_to(EVIDENCE):
        parser.error("Use research/.cache for image output; research/evidence is data-only")
    output.mkdir(parents=True, exist_ok=True)
    fonts.CACHE = output / "fonts"
    # Reuse verified production caches for the two controls; all new downloads
    # go to the study directory, with unchanged Fontsource verification.
    sources = []
    pending = []
    for candidate in candidates:
        slug = candidate[0].lower().replace(" ", "-")
        control = ROOT / f".cache/fonts/{slug}/{candidate[1]}-normal/{slug}-{candidate[1]}-normal.ttf"
        if candidate[0] in ("Noto Sans SC", "Inter") and control.exists():
            sources.append((*candidate, control, {"production_downloader": "existing production cache"}))
        else:
            pending.append(candidate)
    with ThreadPoolExecutor(max_workers=4) as pool:
        sources.extend(pool.map(lambda c: acquire(c, resources.get(c[0])), pending))
    sources.sort(key=lambda item: [c[0] for c in candidates].index(item[0]))
    languages = json.loads((game / "ZS_vanilla/gamedata/languages.json").read_text(encoding="utf-8-sig"))["data"]["languages"]
    report = {
        "method": "Fontsource verified full TTF or explicitly pinned external research input; fontTools cmap vs non-whitespace CSV Text field; production calculate_profile; native-resolution Pillow BASIC layout, no supersampling.",
        "limits": "Offline only; no GameMaker loading, in-game visual acceptance, translation-mod coverage, glyph fallback or GSUB/GPOS behavior verified. Missing symbols are reported separately from CJK ideographs.",
        "fonts": [],
        "specimen_mode": args.specimen_mode,
        "specimen_sizing": ("Equal em pixel sizes 24, 16, 14, 12; no visible-height normalization."
                            if args.specimen_mode == "small-text" else
                            "Equal em pixel sizes 26, 18, 16, 16, 14, 12; multilingual actual font files."
                            if args.specimen_mode == "multilingual" else "Normalized by visible CJK face/cap height."),
    }
    for family, weight, script, note, path, acquisition in sources:
        language = "chinese_simplified" if script == "cjk" else "english"
        csv_data = (game / languages[language]["csv"]).read_bytes()
        csv_rows = list(csv.DictReader(io.StringIO(csv_data.decode("utf-8-sig"))))
        characters = {c for row in csv_rows for c in row["Text"] if not c.isspace()}
        metrics = load_font_metrics(path, script)
        with TTFont(path) as font:
            cmap = font.getBestCmap()
            missing = sorted(c for c in characters if ord(c) not in cmap)
            version = font["name"].getDebugName(5)
            outline = "TrueType/glyf" if "glyf" in font else "CFF"
        slug = family.lower().replace(" ", "-")
        row = {
            "family": family, "weight": weight, "script": script, "note": note,
            "path": path.relative_to(ROOT).as_posix(), "sha256": sha(path.read_bytes()),
            "font_version": version,
            "outline": outline,
            "acquisition": acquisition,
            "registry_url": f"https://api.fontsource.org/v1/registry/families/{slug}",
            "csv_sha256": sha(csv_data), "csv_rows": len(csv_rows),
            "csv_unique_nonspace_characters": len(characters), "missing_characters": missing,
            "missing_cjk_ideographs": [c for c in missing if 0x3400 <= ord(c) <= 0x9FFF or 0x20000 <= ord(c) <= 0x323AF],
            "script_coverage": cjk_coverage(set(cmap)),
            "metrics": metrics,
            "profile": calculate_profile(game, languages["english"], path, str(path.relative_to(ROOT)), script),
        }
        report["fonts"].append(row)
        print(f"{family}: six-slot calculation OK; missing {len(missing)}: {missing[:12]}", flush=True)
    label = next((ROOT / r["path"] for r in report["fonts"] if r["family"] == "Noto Sans SC"), None)
    if label is None:
        label = label_path()
    for script in ("cjk", "lgc"):
        rows = [r for r in report["fonts"] if r["script"] == script and r["family"] not in args.exclude_specimen]
        if not rows:
            continue
        per_sheet = args.rows_per_sheet or len(rows)
        for start in range(0, len(rows), per_sheet):
            suffix = f"-{start // per_sheet + 1}" if len(rows) > per_sheet else ""
            specimen(rows[start:start + per_sheet], output / f"{script}-comparison{suffix}.png", label, script,
                     args.specimen_mode)
    if args.pair_cjk:
        pair_path = args.pair_cjk.resolve()
        report["paired_specimen"] = {"cjk_path": str(pair_path.relative_to(ROOT)),
                                     "cjk_sha256": sha(pair_path.read_bytes()),
                                     "sizes_em_px": [30, 18, 14, 12],
                                     "method": "Equal em and baseline. U+0000-024F uses candidate; other characters use CJK input. Separate Pillow BASIC runs, no font merge, shaping or per-font size/stroke tuning."}
        rows = [r for r in report["fonts"] if r["script"] == "lgc" and r["family"] not in args.exclude_specimen]
        per_sheet = args.rows_per_sheet or len(rows)
        for start in range(0, len(rows), per_sheet):
            paired_specimen(rows[start:start + per_sheet], pair_path, label,
                            output / f"paired-comparison-{start // per_sheet + 1}.png")
    (output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()

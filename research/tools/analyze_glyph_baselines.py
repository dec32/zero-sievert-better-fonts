"""Compare per-glyph design bounds and baseline-aligned runner/FreeType pixels.

Prepare with the production recipe first. Capture with:
research/.venv/Scripts/python.exe research/tools/run_text_sampling_probe.py
  --isolated-dir C:/external/game-copy --output research/.cache/glyph-baselines
  --glyph-baselines
Then run this script with that output directory as its positional argument.
Requires research/requirements.txt; never changes the production recipe/assets.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageDraw, ImageFont, features
from research_paths import artifact_reference, specimen_path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.game.metrics import load_font_metrics
from tools.game.paths import game_directory
from tools.game.languages import config_key, font_policy

CHARACTERS = ("返回口日目田由甲申国國囗中水上下人三因囚囤园圃圆圓围圍固团團困四西白自且里冒昌品"
              "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_control(path: Path) -> None:
    """No instructions; identical flat bottoms at differing top coordinates."""
    bounds = {"H": (0, 692), "I": (0, 500), "E": (0, 718),
              "L": (-76, 794), "M": (-76, 500), "N": (-10, 702),
              "O": (-222, 510), "a": (349, 430)}
    builder = FontBuilder(1000, isTTF=True)
    order = [".notdef", *bounds]
    builder.setupGlyphOrder(order)
    glyphs = {}
    for name in order:
        pen = TTGlyphPen(None)
        if name in bounds:
            low, high = bounds[name]
            pen.moveTo((60, low))
            pen.lineTo((60, high))
            pen.lineTo((400, high))
            pen.lineTo((400, low))
            pen.closePath()
        glyphs[name] = pen.glyph()
    builder.setupCharacterMap({ord(name): name for name in bounds})
    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics({name: (500, 60) for name in order})
    builder.setupHorizontalHeader(ascent=880, descent=-120)
    builder.setupNameTable({"familyName": "BFGlyphControl", "styleName": "Regular",
                            "uniqueFontIdentifier": "BFGlyphControl",
                            "fullName": "BFGlyphControl", "psName": "BFGlyphControl"})
    builder.setupOS2(sTypoAscender=880, sTypoDescender=-120,
                     usWinAscent=880, usWinDescent=222)
    builder.setupPost()
    builder.save(path)


def describe(path: Path, characters: str) -> dict:
    metrics = load_font_metrics(path, "lgc") if "control" not in path.name else None
    with TTFont(path) as font:
        cmap, glyphs = font.getBestCmap(), font.getGlyphSet()
        result = {}
        for char in characters:
            if ord(char) not in cmap:
                continue
            pen = BoundsPen(glyphs)
            glyphs[cmap[ord(char)]].draw(pen)
            result[char] = {"bounds": pen.bounds,
                            "advance": font["hmtx"][cmap[ord(char)]][0]}
        return {"path": str(path), "sha256": digest(path),
                "family": font["name"].getDebugName(1),
                "upem": font["head"].unitsPerEm,
                "ascent": metrics["vertical"]["ascent"] if metrics else font["hhea"].ascent,
                "vertical": metrics["vertical"] if metrics else None,
                "gasp": getattr(font.get("gasp"), "gaspRange", None),
                "characters": "".join(result), "glyphs": result}


def prepare_assets(isolated: Path, output: Path, language: str = "chinese_simplified") -> str:
    region, metrics_mode = font_policy(language)
    font_dir = ROOT / ".cache/font-candidates/kosugi/fonts"
    delivery = json.loads((font_dir / "build.json").read_text(encoding="utf-8"))
    merged = font_dir / delivery["fonts"][region]
    built = json.loads(Path(delivery["validation"][region]).read_text(encoding="utf-8"))
    # The clean export follows a final passthrough composition stage.
    while len(built["inputs"]) == 1:
        previous = Path(built["inputs"][0]["cache_path"]).with_suffix(".json")
        if not previous.is_file():
            raise ValueError("Baseline comparison requires a base and a Western overlay")
        built = json.loads(previous.read_text(encoding="utf-8"))
    sources = [Path(item["cache_path"]) for item in built["inputs"]]
    paths = {"source-cjk": sources[0], "source-latin": sources[1], "merged": merged}
    controls = output / "controls"
    controls.mkdir(exist_ok=True)
    synthetic = controls / "synthetic-control.ttf"
    make_control(synthetic)
    paths["synthetic"] = synthetic
    nohint = controls / "merged-nohint.ttf"
    with TTFont(merged, recalcTimestamp=False) as font:
        font["glyf"].removeHinting()
        for tag in ("prep", "fpgm", "cvt ", "gasp"):
            if tag in font:
                del font[tag]
        for name_id in (1, 3, 4, 6, 16):
            font["name"].setName("BFGlyphNoHint", name_id, 3, 1, 0x409)
        font.save(nohint)
    paths["merged-nohint"] = nohint
    game = game_directory(require_data=True)
    paths["silver"] = game / "ZS_vanilla/languages/english/silver.ttf"
    metadata, assets = {}, []
    folder = isolated / "mods/BetterFonts/fonts/glyph-baselines"
    folder.mkdir(parents=True, exist_ok=True)
    for key, path in paths.items():
        chars = "HIELMNOa" if key == "synthetic" else CHARACTERS
        item = describe(path, chars)
        metadata[key] = item
        target = folder / (key + ".ttf")
        shutil.copy2(path, target)
        assets.append({"id": key, "path": target.relative_to(isolated).as_posix(),
                       "characters": item["characters"], "ascent": item["ascent"],
                       "upem": item["upem"]})
    config = json.loads((isolated / "mods/BetterFonts/font-config.json").read_text())
    profile = config["default"] if config_key(language) == "default" else config["languages"][language]
    report = {"fonts": metadata, "profile": profile,
              "language": language, "region": region, "metrics_mode": metrics_mode,
              "sizes": [*profile["font_sizes"], 33, 72],
              "method": "Native draw_text, black surface, shared alphabetic baseline y=128, "
                        "128x192px per glyph, 26 columns. Source fonts keep their own line metrics; "
                        "origins align the measured baseline (flat-bottom H cell), "
                        "with predicted baseline recorded separately."}
    (output / "glyph-inputs.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)
                                             + "\n", encoding="utf-8")
    return ("\nglobal.bf_glyph_assets = json_parse(" + json.dumps(json.dumps(assets, ensure_ascii=False), ensure_ascii=False) + ");\n"
            + "global.bf_glyph_sizes = " + json.dumps(report["sizes"]) + ";\n"
            + "global.bf_glyph_characters = " + json.dumps(CHARACTERS, ensure_ascii=False) + ";\n")


def design_survey(inputs: dict) -> dict:
    game = game_directory(require_data=True)
    languages = json.loads((game / "ZS_vanilla/gamedata/languages.json").read_text(
        encoding="utf-8-sig"))["data"]["languages"]
    corpus = game / languages["chinese_simplified"]["csv"]
    with corpus.open(encoding="utf-8-sig", newline="") as stream:
        counts = Counter(c for row in csv.DictReader(stream) for c in row["Text"]
                         if "\u4e00" <= c <= "\u9fff")
    bounds = {}
    with TTFont(inputs["fonts"]["source-cjk"]["path"]) as font:
        cmap, glyphs = font.getBestCmap(), font.getGlyphSet()
        for char in counts:
            if ord(char) in cmap:
                pen = BoundsPen(glyphs)
                glyphs[cmap[ord(char)]].draw(pen)
                if pen.bounds:
                    bounds[char] = pen.bounds
    lows = sorted(b[1] for b in bounds.values())
    return {"csv_sha256": digest(corpus), "han_range": "U+4E00..U+9FFF",
            "unique_outlined_han": len(bounds),
            "ymin_at_or_below_hui_minus76": sum(b[1] <= -76 for b in bounds.values()),
            "ymin_quantiles": {str(q): lows[int((len(lows) - 1) * q)]
                               for q in (0, .1, .25, .5, .75, .9, 1)},
            "bounds": bounds}


def glyph_pixels(path: Path, characters: str, cell_width: int = 128, columns: int = 26) -> dict:
    with Image.open(path) as image:
        image = image.convert("L")
        result = {}
        for index, char in enumerate(characters):
            x, y = index % columns * cell_width, index // columns * 192
            cell = image.crop((x, y, x + cell_width, y + 192))
            result[char] = {"ink_bbox": cell.getbbox(),
                            "solid_bbox": cell.point(lambda v: 255 if v >= 128 else 0).getbbox(),
                            "sha256": hashlib.sha256(cell.tobytes()).hexdigest()}
        return result


def currency_pixels(path: Path, text: str, region: tuple[int, int, int, int] | None = None) -> dict:
    """Measure separated currency digits, preserving their shared raster origin."""
    with Image.open(path) as image:
        offset_x, offset_y = (region[0], region[1]) if region is not None else (0, 0)
        if region is not None:
            image = image.crop(region)
        mask = image.convert("L").point(lambda value: 255 if value >= 128 else 0)
        spans = []
        for x in range(mask.width):
            if mask.crop((x, 0, x + 1, mask.height)).getbbox() is not None:
                if spans and spans[-1][1] == x:
                    spans[-1][1] = x + 1
                else:
                    spans.append([x, x + 1])
        if len(spans) != len(text):
            raise ValueError(f"Expected {len(text)} separated currency digits: {path}")
        boxes = []
        for char, (left, right) in zip(text, spans, strict=True):
            box = mask.crop((left, 0, right, mask.height)).getbbox()
            boxes.append({"character": char, "bbox": [left + offset_x, box[1] + offset_y,
                                                       right + offset_x, box[3] + offset_y]})
        bottoms = [row["bbox"][3] for row in boxes]
        return {"digits": boxes, "bottom_spread": max(bottoms) - min(bottoms),
                "image_sha256": digest(path)}


def analyze(output: Path) -> dict:
    inputs = json.loads((output / "glyph-inputs.json").read_text(encoding="utf-8"))
    runtime = json.loads((output / "bf-bitmap-result.json").read_text(encoding="utf-8"))
    rows = []
    for raw in runtime["rows"]:
        rows.append(dict(raw, pixels=glyph_pixels(output / raw["image"], raw["characters"])))
    by_key = {(row["id"], row["requested"]): row for row in rows}
    comparisons = []
    for size in inputs["sizes"]:
        for source in ("source-cjk", "source-latin", "merged-nohint"):
            row, merged = by_key[source, size], by_key["merged", size]
            common = set(row["pixels"]) & set(merged["pixels"])
            if source == "source-cjk":
                common -= set(by_key["source-latin", size]["pixels"])
            different = [c for c in sorted(common)
                         if row["pixels"][c]["sha256"] != merged["pixels"][c]["sha256"]]
            comparisons.append({"source": source, "size": size,
                                "checked": len(common), "different_pixels": different})
    phrase_checks = []
    for slot in range(6):
        selected = {row["mode"]: row for row in runtime.get("phrases", []) if row["slot"] == slot}
        if selected:
            with Image.open(output / selected["native"]["image"]) as native, Image.open(
                    output / selected["bitmap"]["image"]) as bitmap:
                equal = ImageChops.difference(native.convert("RGB"), bitmap.convert("RGB")).getbbox() is None
            phrase_checks.append({"slot": slot, "bitmap_equals_native": equal})
    report = {"inputs": inputs, "runtime": {key: value for key, value in runtime.items()
                                              if key not in ("rows", "production")},
              "rows": rows, "source_comparisons": comparisons,
              "production": [dict(row, pixels=glyph_pixels(output / row["image"], row["characters"]))
                             for row in runtime["production"]],
              "phrase_checks": phrase_checks,
              "currency": [dict(row, pixels=currency_pixels(output / row["image"], row["text"]))
                           for row in runtime.get("currency", [])],
              "design_survey": design_survey(inputs),
              "freetype_version": features.version("freetype2")}
    (output / "glyph-analysis.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)
                                                + "\n", encoding="utf-8")
    return report


def cell_image(output: Path, row: dict, char: str) -> Image.Image:
    index = row["characters"].index(char)
    x, y = index % 26 * 128, index // 26 * 192
    with Image.open(output / row["image"]) as image:
        return image.convert("RGB").crop((x, y, x + 128, y + 192))


def figure(output: Path, report: dict, destination: Path) -> None:
    """Annotated raw runner pixels; no smoothing or manual glyph movement."""
    cjk = report["inputs"]["fonts"]["source-cjk"]["path"]
    title_font = ImageFont.truetype(cjk, 27)
    label_font = ImageFont.truetype(cjk, 19)
    small_font = ImageFont.truetype(cjk, 16)
    metric_font = ImageFont.truetype(cjk, 14)
    canvas = Image.new("RGB", (1480, 1000), "#10151d")
    draw = ImageDraw.Draw(canvas)
    white, muted, red, cyan = "#ecf1f7", "#a9bacd", "#ff7f86", "#86dbe3"
    draw.text((36, 24), "「返回」与数字：源字形、基线与实际像素", font=title_font, fill=white)
    region = report["inputs"].get("region", "sc").upper()
    mode = report["inputs"].get("metrics_mode", "cjk")
    draw.text((36, 66), f"ZERO Sievert 1.4.13 / runner 2026.0.0.23 / 当前 {region} 成品 · {mode} / 原生 surface 像素", font=label_font, fill=muted)
    focus = "返回中水H0123456789"
    row = next(r for r in report["rows"] if r["id"] == "merged"
               and r["requested"] == report["inputs"]["sizes"][4])
    size_label = report["inputs"]["sizes"][4]
    draw.text((36, 113), f"档位 4 · {size_label:.6f} pt · 逐字原始像素放大 3 倍（最近邻）", font=label_font, fill=white)
    base_y, pitch, left = 181, 94, 36
    for index, char in enumerate(focus):
        x = left + index * pitch
        image = cell_image(output, row, char)
        bbox = row["pixels"][char]["ink_bbox"]
        strip = image.crop((max(0, bbox[0] - 1), 90, bbox[2] + 1, 146))
        strip = strip.resize((strip.width * 3, strip.height * 3), Image.Resampling.NEAREST)
        # Keep source y=128 at the same destination y in every cell.
        canvas.paste(strip, (x + (pitch - strip.width) // 2, base_y))
        draw.text((x + 29, 151), char, font=label_font, fill=white)
        baseline = base_y + (128 - 90) * 3
        draw.line((x, baseline, x + 7, baseline), fill=red, width=2)
        draw.line((x + pitch - 8, baseline, x + pitch - 1, baseline), fill=red, width=2)
        source = "source-cjk" if char in "返回中水" else "source-latin"
        low = report["inputs"]["fonts"][source]["glyphs"][char]["bounds"][1]
        low_label = f"{low:.1f}".rstrip("0").rstrip(".")
        metric_label = f"yMin {low_label}"
        metric_x = x + (pitch - draw.textlength(metric_label, font=metric_font)) / 2
        draw.text((metric_x, 357), metric_label, font=metric_font, fill=cyan)
        below = row["pixels"][char]["ink_bbox"][3] - 128
        draw.text((x + 7, 386), f"底边 +{below}px", font=small_font, fill=muted)
    draw.text((36, 429), "红色刻度是共享的西文基线；yMin 是源字体设计单位（1000 单位/em）。", font=label_font, fill=muted)
    draw.text((36, 459), "“底边”计入抗锯齿浅色像素，并不等于字形被额外整体平移。", font=label_font, fill=muted)
    for panel, mode in enumerate(("bitmap", "sdf")):
        phrase = next(r for r in report["runtime"]["phrases"] if r["slot"] == 4 and r["mode"] == mode)
        top = 523 + panel * 179
        draw.text((36, top), "同一行实际文字 · " + ("bitmap 正文" if mode == "bitmap" else "SDF 字芯（描边半径 0）"),
                  font=label_font, fill=white)
        with Image.open(output / phrase["image"]) as image:
            strip = image.convert("RGB").crop((0, 96, 700, 150))
        canvas.paste(strip.resize((1400, 108), Image.Resampling.NEAREST), (36, top + 37))
        draw.line((25, top + 37 + 64, 34, top + 37 + 64), fill=red, width=2)
    draw.text((36, 899), "同源字形的整数原点像素一致；小数原点的采样错位另看 currency 对照，不能据此排除。",
              font=label_font, fill=white)
    draw.text((36, 934), "方法与输入指纹见同次实验的 diagnosis JSON。这里展示实测样本，不代表所有页面。",
              font=small_font, fill=muted)
    canvas.save(destination)


def retain_evidence(output: Path, report: dict, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    suffix = date.today().isoformat()
    if report["inputs"].get("language", "chinese_simplified") != "chinese_simplified":
        suffix = report["inputs"]["region"] + "-" + report["inputs"]["metrics_mode"] + "-" + suffix
    raw_path = directory / f"glyph-baseline-runtime-{suffix}.json"
    shutil.copy2(output / "bf-bitmap-result.json", raw_path)
    png = specimen_path(f"glyph-baseline-comparison-{suffix}.png")
    figure(output, report, png)
    focus = "返回国中水H0123456789g"
    summary = {
        "date": date.today().isoformat(),
        "language": report["runtime"]["language"],
        "config_key": config_key(report["inputs"]["language"]),
        "scope": "Isolated Windows runner. Selected production regional/metrics profile: six slots, "
                 "native source/merged/no-hint/Silver/synthetic controls at eight sizes; "
                 "bitmap/SDF core at 1x/2x and half-pixel bitmap origins. No saved-game entry.",
        "original_input": json.loads((ROOT / "research/inputs.json").read_text())["data_win"],
        "inputs": report["inputs"],
        "source_comparisons": report["source_comparisons"],
        "native_samples": [{"id": row["id"], "requested": row["requested"],
                            "native_baseline": row["native_baseline"],
                            "predicted_baseline": row["predicted_baseline"],
                            "pixels": {c: p for c, p in row["pixels"].items() if c in focus}}
                           for row in report["rows"]
                           if row["id"] in ("merged", "silver", "synthetic")
                           or row["native_baseline"] != row["predicted_baseline"]],
        "production_samples": [{k: v for k, v in row.items() if k not in ("pixels", "render")}
                               | {"pixels": {c: p for c, p in row["pixels"].items() if c in focus}}
                               for row in report["production"]],
        "phrase_checks": report["phrase_checks"],
        "han_corpus": {k: v for k, v in report["design_survey"].items() if k != "bounds"},
        "restoration": json.loads((output / "run-status.json").read_text(encoding="utf-8")),
        "artifacts": {"raw_runtime": {"file": raw_path.name, "sha256": digest(raw_path)},
                      "annotated_pixels": {"file": artifact_reference(png), "sha256": digest(png)}},
        "pixel_method": "Luminance >0 and >=128 bboxes. Right/bottom are exclusive; "
                        "subtract baseline_y=128 from bottom to measure below-baseline ink. "
                        "Cells have fixed origins, not individually vertically fitted. "
                        "Source comparison aligns measured H baselines, not predicted ascent.",
        "limits": "SDF comparison uses radius zero to isolate the core, not every outline width. "
                  "Bbox/ICF centers are geometric metrics, not perceptual centers. A >=128 bbox "
                  "can exclude a thin stem without the glyph moving. No complete UI, font fallback, "
                  "arbitrary transforms, non-SC profile or other-platform acceptance.",
    }
    game = game_directory(require_data=True)
    font_relative = report["inputs"]["profile"]["font"]
    summary["installed_identity"] = {
        "font_sha256": digest(game / font_relative),
        "dist_font_sha256": digest(ROOT / "dist/better-fonts" / font_relative),
        "recipe_font_sha256": report["inputs"]["fonts"]["merged"]["sha256"],
        "runtime_sha256": digest(game / "mods/BetterFonts/runtime.gml"),
        "source_runtime_sha256": digest(ROOT / "src/runtime.gml"),
    }
    path = directory / f"glyph-baseline-diagnosis-{suffix}.json"
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--evidence", type=Path, help="retain raw runtime and measurements; annotated pixels go to research/.cache/specimens")
    args = parser.parse_args()
    output = args.output.resolve()
    report = analyze(output)
    changed = [row for row in report["source_comparisons"] if row["different_pixels"]]
    print(json.dumps({"comparisons": len(report["source_comparisons"]),
                      "glyph_pairs": sum(row["checked"] for row in report["source_comparisons"]),
                      "changed": changed, "phrase_checks": report["phrase_checks"]}, ensure_ascii=False))
    if changed:
        raise ValueError("Source or no-hint glyph pixels differ from the merged asset")
    if args.evidence:
        print(retain_evidence(output, report, args.evidence.resolve()))


if __name__ == "__main__":
    main()

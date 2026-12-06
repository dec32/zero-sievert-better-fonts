"""Inspect any built TOML font recipe against game CSVs and its input fonts.

Requires research/requirements.txt and Pillow with RAQM. Run at repository root:
research/.venv/Scripts/python.exe research/tools/inspect_merged_fonts.py
First generate fonts with the production environment's tools/font_candidates.py recipes/kosugi.toml.
This reads the game but does not build, install or launch the mod.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from datetime import date
from pathlib import Path

from compare_font_styles import specimen
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageDraw, ImageFont, __version__, features

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.game.metrics import load_font_metrics
from tools.game.paths import game_directory
from tools.game.profiles import calculate_profile
from research_paths import specimen_path

SIZES = [12, 16, 32]
LATIN = ["AVATAR To WA  ffi fl  Ammo is running low.  0123456789",
         "ÀÁÂÃÄÅ éàâä  Wẁ Ÿÿ  € × ÷ … — “Medkit”  7.62×39 mm"]
CJK = ["骨直令返雨言青國國語言，裝備與輻射。脱出地点、装備を確認。"]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def raster(path: Path, sample: str, size: int) -> Image.Image:
    font = ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)
    image = Image.new("L", (1600, 120))
    ImageDraw.Draw(image).text((12, 70), sample, font=font, fill=255, anchor="ls")
    return image


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-dir", type=Path,
                        default=ROOT / ".cache/font-candidates/kosugi/fonts")
    parser.add_argument("--game-dir")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "research/.cache/font-inspection/report.json")
    args = parser.parse_args()
    args.font_dir = args.font_dir.resolve()
    args.output = args.output.resolve()
    if not features.check_feature("raqm"):
        parser.error("This inspection requires Pillow with RAQM for shaping checks")
    game = game_directory(args.game_dir)
    languages = json.loads((game / "ZS_vanilla/gamedata/languages.json").read_text(
        encoding="utf-8-sig"))["data"]["languages"]
    csv_inputs = {}
    for language in ("chinese_simplified", "english"):
        data = (game / languages[language]["csv"]).read_bytes()
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
        csv_inputs[language] = {
            "sha256": sha(data), "rows": len(rows),
            "characters": {c for row in rows for c in row["Text"] if not c.isspace()},
        }
    report = {
        "date": date.today().isoformat(),
        "scope": "Built recipe fonts only; no installation or GameMaker probe.",
        "raster_method": {"engine": "Pillow RAQM (FreeType + HarfBuzz), native resolution",
                          "pillow": __version__,
                          "versions": {name: features.version(name)
                                       for name in ("freetype2", "harfbuzz", "raqm")},
                          "sizes_em_px": SIZES, "anchor": "ls", "baseline_xy": [12, 70],
                          "canvas": [1600, 120], "latin_samples": LATIN, "cjk_samples": CJK,
                          "language_or_features_explicitly_set": False},
        "csv_inputs": {lang: {"sha256": item["sha256"], "rows": item["rows"],
                              "unique_nonspace_characters": len(item["characters"])}
                       for lang, item in csv_inputs.items()},
        "fonts": [],
        "limits": "CSV coverage is not complete language-standard coverage. "
                  "Pixel equality applies only to the recorded samples and sizes. "
                  "No full GSUB/GPOS, vertical layout, in-game rendering or mod text acceptance.",
    }
    preview_rows = []
    manifest = args.font_dir / "build.json"
    delivery = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    assets = (delivery["fonts"] if delivery else
              {region: str(args.font_dir / f"{region}.ttf")
               for region in ("sc", "tc", "jp")})
    for region, asset in assets.items():
        path = args.font_dir / asset
        validation = Path(delivery.get("validation", {}).get(region, path.with_suffix(".json")))
        built = (json.loads(validation.read_text(encoding="utf-8"))
                 if validation.is_file() else
                 {"sha256": sha(path.read_bytes()), "inputs": []})
        built = dict(built, requested_region=region, path=str(path))
        if sha(path.read_bytes()) != built["sha256"]:
            raise ValueError(f"Output hash mismatch: {path}")
        source_paths = [Path(item["cache_path"]) for item in built["inputs"]]
        for source, item in zip(source_paths, built["inputs"], strict=True):
            if sha(source.read_bytes()) != item["sha256"]:
                raise ValueError(f"Source hash mismatch: {source}")
        with TTFont(path) as font:
            cmap = font.getBestCmap()
            built["csv_missing"] = {
                lang: sorted(c for c in item["characters"] if ord(c) not in cmap)
                for lang, item in csv_inputs.items()
            }
        pairs = []
        owners = ([(source_paths[1], LATIN + CJK, "overlay"), (source_paths[0], LATIN + CJK, "base")]
                  if len(source_paths) == 2 else
                  [(source_paths[0], LATIN + CJK, "base")] if len(source_paths) == 1 else [])
        built["skipped_raster_samples"] = []
        overlay_points = set()
        if len(source_paths) == 2:
            with TTFont(source_paths[1]) as font:
                overlay_points = set(font.getBestCmap())
        for source, samples, label in owners:
            with TTFont(source) as font:
                owned = set(font.getBestCmap())
                if label == "base":
                    owned -= overlay_points
                supported = []
                for sample in samples:
                    if all(ord(c) in owned for c in sample):
                        supported.append(sample)
                    else:
                        built["skipped_raster_samples"].append({"source": label, "sample": sample,
                            "reason": "sample not fully owned by this input font"})
                samples = supported
            for size in SIZES:
                for sample in samples:
                    equal = ImageChops.difference(raster(source, sample, size),
                                                 raster(path, sample, size)).getbbox() is None
                    if not equal:
                        raise ValueError(f"Raster changed: {region} / {label} / {size}px")
                    pairs.append({"source": label, "size": size, "sample": sample,
                                  "pixels_equal": True})
        built["raster_pairs"] = pairs
        profile = calculate_profile(game, languages["english"], path,
                                    str(path), "cjk")
        built["six_slot_font_sizes"] = profile["font_sizes"]
        report["fonts"].append(built)
        preview_rows.append({"family": region, "weight": 400,
                             "note": f"实际成品 {region} / {path.name}",
                             "path": str(path), "metrics": load_font_metrics(path, "cjk")})
        print(f"{region}: CSV missing {built['csv_missing']}; {len(pairs)} raster pairs match", flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    preview = specimen_path("merged-fonts-comparison.png")
    specimen(preview_rows, preview, Path(preview_rows[0]["path"]), "cjk", "multilingual")
    report["preview"] = {"path": (preview.relative_to(ROOT).as_posix()
                                   if preview.is_relative_to(ROOT) else str(preview)),
                         "sha256": sha(preview.read_bytes()),
                         "method": "Actual recipe outputs, equal em sizes, native-resolution "
                                   "Pillow BASIC; no game rendering or resampling."}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()

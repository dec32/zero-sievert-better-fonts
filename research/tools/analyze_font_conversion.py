"""Audit a local CJK candidate's production sizing and isolated runner results.

Run with research/.venv/Scripts/python.exe research/tools/analyze_font_conversion.py
 --font .cache/fonts/recipes/font_recipe/ZSBetterFonts-sc-Regular.ttf
 --runtime .cache/merged-sc-runtime/chinese/bf-bitmap-result.json
 --isolated-dir <external-game-copy> --output .cache/merged-sc-runtime/chinese/analysis.json
Uses the unchanged production metric functions; reads but never edits game/mod files.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from font_metrics import estimate_size, load_font_metrics, windows_vertical_metrics  # noqa: E402
from game_paths import game_directory  # noqa: E402
from generate_font_config import calculate_profile  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--isolated-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    game = game_directory(require_data=True)
    languages = json.loads((game / "ZS_vanilla/gamedata/languages.json").read_text(
        encoding="utf-8-sig"))["data"]["languages"]
    reference = languages["english"]
    runtime = json.loads(args.runtime.read_text(encoding="utf-8"))
    actual_profile = json.loads(args.runtime.with_name("candidate-profile.json").read_text())
    mode = actual_profile["metrics"]
    paths = {"silver": game / reference["font"], "merged": args.font,
             "swei": ROOT / ".cache/fonts/sources/c2a7116ac53c3921f8656e8ede999d41802e2e0406a184a1924f0ef4f47279fc.ttf",
             "noto": ROOT / ".cache/fonts/noto-sans-sc/400-normal/noto-sans-sc-400-normal.ttf"}
    metrics = {name: load_font_metrics(path, mode) for name, path in paths.items()}
    profiles = {name: calculate_profile(game, reference, path, "candidate", str(path), mode)
                for name, path in paths.items()}
    sizing = estimate_size(reference["font_sizes"][0], metrics["silver"], metrics["merged"], mode)
    ratio = sizing["continuous_size"] / sizing["reference_size"]
    residuals = {key: ratio * metrics["merged"]["normalized"][key]
                / metrics["silver"]["normalized"][key] - 1
                for key in sizing["metric_sizes"]}
    report = {"metrics_mode": mode, "metrics": metrics, "profiles": profiles,
              "first_slot_sizing": sizing, "relative_metric_residuals": residuals,
              "merged_size_change_from_swei": profiles["merged"]["font_sizes"][0]
                  / profiles["swei"]["font_sizes"][0] - 1,
              "merged_size_change_from_noto": profiles["merged"]["font_sizes"][0]
                  / profiles["noto"]["font_sizes"][0] - 1,
              "csv_ink_envelopes": {}, "native_checks": [], "control_checks": [],
              "wrapper_checks": [], "limits": "Controlled menu/surface/outline samples only; "
                  "does not accept all NPC, PDA, tooltip or arbitrary mod text layouts."}
    with TTFont(args.font) as font:
        glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
        for language in ("chinese_simplified", "english"):
            rows = csv.DictReader(io.StringIO((game / languages[language]["csv"]).read_text(
                encoding="utf-8-sig")))
            characters = {c for row in rows for c in row["Text"] if not c.isspace()}
            bounds = []
            for character in sorted(characters):
                if ord(character) not in cmap:
                    continue
                pen = BoundsPen(glyphs)
                glyphs[cmap[ord(character)]].draw(pen)
                if pen.bounds:
                    bounds.append((character, pen.bounds))
            top = max(bound[3] for _, bound in bounds)
            bottom = min(bound[1] for _, bound in bounds)
            heights = [math.ceil((top - bottom) / font["head"].unitsPerEm * size * 96 / 72)
                       for size in actual_profile["font_sizes"]]
            report["csv_ink_envelopes"][language] = {
                "top": top, "bottom": bottom,
                "top_characters": [c for c, bound in bounds if bound[3] == top],
                "bottom_characters": [c for c, bound in bounds if bound[1] == bottom],
                "pixel_heights": heights,
                "explicit_steps_safe": [height <= offset["linebreak_height"]
                                        for height, offset in zip(heights, actual_profile["font_offset"], strict=True)],
                "default_line_boxes_safe": [height <= layout["line_height"]
                                            for height, layout in zip(heights, actual_profile["font_vertical"], strict=True)],
            }
    for row in runtime["conversion"]["rows"]:
        expected = windows_vertical_metrics(metrics["merged"], row["requested"])
        ref_expected = windows_vertical_metrics(metrics["silver"], row["reference"]["requested"])
        report["native_checks"].append({
            "slot": row["slot"], "multiple": row["multiple"], "requested": row["requested"],
            "actual": row["actual"], "predicted": expected,
            "height": row["height"], "baseline_from_H": row["H"]["h"],
            "line_height_matches": row["height"] == expected["line_height"],
            "baseline_matches": row["H"]["h"] == expected["baseline"],
            "reference_matches": row["reference"]["height"] == ref_expected["line_height"]
                and row["reference"]["H"]["h"] == ref_expected["baseline"],
            "aligned_baseline": (actual_profile["font_vertical"][int(row["slot"])]["baseline_shift"]
                + row["H"]["h"]) if row["multiple"] == 1 else None,
            "reference_baseline": ref_expected["baseline"],
        })
    for row in runtime["conversion"]["controls"]:
        control = load_font_metrics(args.isolated_dir / row["path"], mode)
        expected = windows_vertical_metrics(control, row["requested"])
        report["control_checks"].append({"kind": row["kind"], "vertical": control["vertical"],
            "predicted": expected, "height": row["height"], "baseline_from_H": row["H"]["h"],
            "matches": row["height"] == expected["line_height"] and row["H"]["h"] == expected["baseline"]})
    for row in runtime["layout_checks"]:
        line = row["expected_wrapper_height"]
        report["wrapper_checks"].append({
            "slot": row["slot"], "height": row["wrapper_height"], "line_height": line,
            "height2": row["wrapper_height2"], "explicit_height2": row["wrapper_explicit_height2"],
            "single_line_matches": row["wrapper_height"] == line,
            "default_multiline_matches": row["wrapper_height2"] == line * 2,
            "explicit_multiline_matches": row["wrapper_explicit_height2"] == line + row["linebreak_height"],
            "local_surface_layout_consistent": row["local_surface_layout_consistent"],
            "output_width_difference": row["output_width"] - row["layout_width"],
            "wrapped_default": row["wrapped_default"], "wrapped_explicit": row["wrapped_explicit"],
            "sdf_rendered": row["sdf_rendered"], "state_restored": row["state_restored"],
        })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report["passed"] = (
        all(row["line_height_matches"] and row["baseline_matches"] and row["reference_matches"]
            and (row["multiple"] != 1 or row["aligned_baseline"] == row["reference_baseline"])
            for row in report["native_checks"])
        and all(row["matches"] for row in report["control_checks"])
        and all(all(row[key] for key in ("single_line_matches", "default_multiline_matches",
                    "explicit_multiline_matches", "local_surface_layout_consistent",
                    "sdf_rendered", "state_restored")) for row in report["wrapper_checks"])
        and all(all(item[key]) for item in report["csv_ink_envelopes"].values()
                for key in ("explicit_steps_safe", "default_line_boxes_safe"))
    )
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": report["passed"], "native_cases": len(report["native_checks"]),
                      "controls": len(report["control_checks"]),
                      "wrapper_slots": len(report["wrapper_checks"])}))
    if not report["passed"]:
        raise SystemExit("Conversion checks failed; inspect the saved report")


if __name__ == "__main__":
    main()

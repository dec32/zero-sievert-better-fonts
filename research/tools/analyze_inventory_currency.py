"""Compare the real saved-inventory UiText captures, retaining raw pixel bounds.

Run in research/.venv: analyze_inventory_currency.py BEFORE AFTER --screenshot PATH
--evidence research/evidence/inventory-currency-path-2026-12-07.json
The fixed 1280x720 probe loads slot 1 and opens inventory_player.ui. Images remain
in research/.cache; the retained JSON records geometry, draw calls and identity.
"""
import argparse
import json
from pathlib import Path

from analyze_glyph_baselines import currency_pixels, digest
from font_specimens import face, label_path
from PIL import Image, ImageDraw
from research_paths import artifact_reference, specimen_path


def capture(directory: Path) -> dict:
    raw = json.loads((directory / "bf-bitmap-result.json").read_text(encoding="utf-8"))
    status = json.loads((directory / "run-status.json").read_text(encoding="utf-8"))
    assert raw["completed"] and raw["room"] == "r_hub" and status["player_restored_sha256"]
    sample = raw["samples"][0]
    assert sample["native"]["text"] == 581167
    image = directory / "bf-bitmap-inventory-720.png"
    measured = currency_pixels(image, "581167", (350, 645, 427, 675))
    return {"source": raw["source"], "room": raw["room"], "saved_slot": raw["saved_slot"],
            "inventory_open_return": raw["inventory_open_return"],
            "sample": sample, "restoration": status, "pixels": measured,
            "image": artifact_reference(image), "image_sha256": digest(image),
            "bottom_controls": raw.get("bottom_controls", [])}


def figure(before: Path, after: Path, screenshot: Path, output: Path) -> None:
    canvas = Image.new("RGB", (1040, 750), "#10151d")
    draw = ImageDraw.Draw(canvas)
    font = label_path()
    draw.text((24, 18), "同一存档、真实库存窗口：581167", font=face(font, 26), fill="white")
    rows = [("用户截图", screenshot, (275, 33, 346, 56)),
            ("实际库存 · 当前旧运行时", before / "bf-bitmap-inventory-720.png", (355, 649, 426, 672)),
            ("实际库存 · 垂直栅格对齐后", after / "bf-bitmap-inventory-720.png", (355, 649, 426, 672))]
    for index, (title, path, region) in enumerate(rows):
        y = 70 + index * 220
        draw.text((24, y), title + "（原始像素 ×6）", font=face(font, 21), fill="#c2d7e6")
        with Image.open(path) as image:
            crop = image.convert("RGB").crop(region)
        canvas.paste(crop.resize((crop.width * 6, crop.height * 6), Image.Resampling.NEAREST), (24, y + 36))
        measured = currency_pixels(path, "581167", region)
        bottoms = [row["bbox"][3] for row in measured["digits"]]
        marker = y + 36 + (max(bottoms) - region[1]) * 6
        draw.line((24, marker, 24 + crop.width * 6, marker), fill="#ff7388", width=2)
        if index == 2:
            caption = "同一行六个 digit 的可见底边已对齐"
        else:
            caption = "5、7 与 8、1、1、6 的可见底边错开"
        draw.text((490, y + 75), caption, font=face(font, 21), fill="white")
    draw.text((24, 723), "红线为本行最低可见底边；裁剪来自实际画面，没有逐字移动。",
              font=face(font, 17), fill="#a9bacd")
    canvas.save(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--screenshot", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    args = parser.parse_args()
    before, after = capture(args.before), capture(args.after)
    screenshot = currency_pixels(args.screenshot, "581167", (270, 30, 347, 60))
    offsets = {(b["bbox"][0] - a["bbox"][0], b["bbox"][1] - a["bbox"][1],
                b["bbox"][2] - a["bbox"][2], b["bbox"][3] - a["bbox"][3])
               for a, b in zip(screenshot["digits"], before["pixels"]["digits"], strict=True)}
    assert offsets == {(80, 616, 80, 616)}, offsets
    assert before["pixels"]["bottom_spread"] > 0
    assert after["pixels"]["bottom_spread"] == 0
    output = specimen_path("inventory-currency-actual-2026-12-07.png")
    figure(args.before, args.after, args.screenshot, output)
    report = {"scope": "Actual saved bunker, player_action_open_inventory, inventory_player.ui, class_ui_text and native draw tap; 1280x720 output, 1920x1080 GUI.",
              "screenshot": {"filename": args.screenshot.name, "pixels": screenshot},
              "screenshot_bounds_match_actual_translation": [80, 616],
              "before": before, "after": after,
              "figure": {"file": artifact_reference(output), "sha256": digest(output)},
              "limits": ["The capture uses an isolated copy with focus forced true and cloud saves disabled.",
                         "Slot 1 is loaded; player files are backed up and restored, not edited in place permanently.",
                         "No unrelated page or platform acceptance; live installation is unchanged."]}
    args.evidence.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"old_digit_bottoms": [d["bbox"][3] for d in before["pixels"]["digits"]],
                      "new_digit_bottoms": [d["bbox"][3] for d in after["pixels"]["digits"]],
                      "figure": str(output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

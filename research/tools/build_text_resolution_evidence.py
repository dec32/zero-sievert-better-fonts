"""Build reviewed resolution inventory and excerpts from an external export.

python -B research/tools/build_text_resolution_evidence.py EXTERNAL_TEST_DIR \
    --original EXISTING_BACKUP --ui-dir PATH_TO_GAME/ZS_vanilla/ui
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "research/evidence"
GUI480 = {
    "gml_Object_obj_controller_Draw_64", "gml_Object_obj_draw_something_Draw_75",
    "gml_Object_obj_exit_screen_Draw_64", "gml_Object_obj_extraction_point_Draw_64",
    "gml_Object_obj_loading_map_Draw_64", "gml_Object_obj_train_Draw_64",
}
CALLER480 = {"gml_Object_obj_action_prompt_Other_10", "gml_GlobalScript_player_step_personal_stats"}
SHARED = {
    "gml_GlobalScript_scr_draw_text_outlined", "gml_GlobalScript_scr_draw_text_outlined_ext",
    "gml_GlobalScript_ui_draw_input_button",
}


def classify(root: str) -> tuple[str, str]:
    if root in GUI480:
        return "GUI 480x270", "explicit setter; classify native text, not every call in this root"
    if root in CALLER480:
        return "GUI 480x270", "called by controller Draw GUI after/before 1080p onion section"
    if root == "gml_Object_obj_logo_screen_Draw_64":
        return "GUI 1920x1080", "explicit setter; text has additional x2/x4 scale"
    if root.startswith(("gml_GlobalScript_class_ui_", "gml_GlobalScript___class_ui_", "gml_GlobalScript_uiClassText")):
        return "UI host 1920x1080", "standard onion callers; may render inside local-sized scroll surface; base classes may be overridden"
    if root in SHARED:
        return "caller-dependent", "helper does not select GUI size; wrapper scale also applies"
    if root.endswith("_Draw_0") or root == "gml_GlobalScript_scr_draw_text_sopra_character":
        return "world camera", "normal Draw; default view 480x270, dynamic application_surface"
    if root.startswith("gml_Object_"):
        return "inherited GUI; unresolved", "no local GUI setter; object order/room/runtime probe required"
    if root.startswith("gml_GlobalScript_ai_"):
        return "debug world context", "AI debug helpers; details/cover/hearing/tracking caller traced to NPC normal Draw"
    if root == "gml_GlobalScript_scr_barra_testo_draw":
        return "local text surface; caller unresolved", "surface width=testo_surface_w[i], height=string_height_ext(...); no direct caller found"
    return "caller unresolved / legacy candidate", "no direct caller found in native CODE call scan; dynamic dispatch not excluded"


def tsv(path: Path, header: list[str], rows: list) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--original", required=True, type=Path, help="Existing GMLoader backup or matching original; read in place")
    parser.add_argument("--ui-dir", type=Path, required=True)
    args = parser.parse_args()
    summary = json.loads((EVIDENCE / "text-resolution-summary.json").read_text())
    with args.original.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != summary["data_win_sha256"]:
        raise SystemExit("Export input does not match CODE scan")
    source = args.source / "text-resolution"
    expected = set((args.source / "text-resolution-roots.txt").read_text().splitlines())
    actual = {p.stem for p in source.glob("*.gml")}
    if expected - actual:
        raise SystemExit(f"Missing decompiled roots: {sorted(expected - actual)}")
    with (EVIDENCE / "text-resolution-native-sites.tsv").open(encoding="utf-8") as stream:
        sites = list(csv.DictReader(stream, delimiter="\t"))
    counts = Counter(row["root"] for row in sites)
    inventory = [(name, n, *classify(name)) for name, n in sorted(counts.items())]
    tsv(EVIDENCE / "text-resolution-root-inventory.tsv", ["root", "native_text_sites", "space", "basis_and_limits"], inventory)

    # Every exported GUI setter and every native text source line. They are
    # evidence, not a control-flow-aware evaluator of the current GUI state.
    lines = [
        "Text resolution evidence: vanilla 1.4.13, GMLoader 1.1.0.0",
        f"backup.win SHA-256: {digest}",
        "Numbers are decompiler source lines, not patch offsets.",
        "Native draw sites include shadows/debug/legacy code; not counts of visible strings.",
        "GUI sizes are coordinates. Actual surface pixel sizes and local text scales are separate.",
        "",
    ]
    pattern = re.compile(r"\b(?:display_set_gui_size|draw_text(?:_ext|_color|_transformed|_transformed_color|_ext_transformed)?|scr_draw_text\w*|draw_text_outlined_with_control|surface_create|surface_resize|surface_set_target|surface_reset_target|__uiSurfaceCreate|camera_set_view_size)\s*\(|__defaultOnion\.Draw\(|_new_width\s*=|_new_height\s*=|resolution_scale\s*=|static __EnsureSurface|_child\.__Draw\(|draw_surface\(__surface")
    gui_counts = Counter()
    for name in sorted(expected):
        content = (source / f"{name}.gml").read_text(encoding="utf-8-sig").splitlines()
        indices = set()
        for i, line in enumerate(content):
            if pattern.search(line) and not line.lstrip().startswith("function "):
                indices.update(range(max(0, i - 1), min(len(content), i + 2)))
            for match in re.finditer(r"\bdisplay_set_gui_size\(([^;]+)\);", line):
                gui_counts[match.group(1)] += 1
        if indices:
            lines.append(f"CODE {name}")
            previous = -2
            for i in sorted(indices):
                if i != previous + 1:
                    lines.append("...")
                lines.append(f"{i + 1:04}: {content[i]}".rstrip())
                previous = i
            lines.append("")

    ui_rows = []
    text_types = re.compile(r"\bbuild\s+(UiText|UiTextBoxed|UiTextButton|UiTextAction|UiTooltipText|UiTooltipMeter)\b")
    for path in sorted(args.ui_dir.glob("*.ui")):
        data = path.read_bytes()
        content = data.decode("utf-8-sig").splitlines()
        # File-local declarations, excluding full-line // comments. This is not
        # a parser for dynamic builds, includes, block comments or executed UI.
        active = "\n".join(line for line in content if not line.lstrip().startswith("//"))
        root_count = len(re.findall(r"\bbuild\s+UiRoot\b", active))
        bounds = [f"{i}: {line.strip()}" for i, line in enumerate(content, 1)
                  if not line.lstrip().startswith("//") and re.search(r"\bltrb\s*=\s*\[0,\s*0,\s*1920,\s*1080\]", line)]
        scrolls = sorted(set(re.findall(r"\bbuild\s+(UiScrollBox\w*)\b", active)))
        ui_rows.append((path.name, hashlib.sha256(data).hexdigest(), root_count,
                        "; ".join(bounds), len(text_types.findall(active)), ", ".join(scrolls),
                        "legacy filename" if "_OLD" in path.name else "runtime use not enumerated"))
        if bounds or path.name in {"pda_base.ui", "pda_base_preview.ui", "tooltip_skill_specialization.ui"}:
            lines.append(f"UI ZS_vanilla/ui/{path.name}")
            for i, line in enumerate(content, 1):
                if ("build UiRoot" in line or re.search(r"\bltrb\s*=", line)) and not line.lstrip().startswith("//"):
                    lines.append(f"{i:04}: {line}".rstrip())
                    # Only first root bounds; descendants do not set GUI size.
                    if re.search(r"\bltrb\s*=", line):
                        break
            lines.append("")
    tsv(EVIDENCE / "text-resolution-ui-files.tsv",
        ["ui_file", "sha256", "root_declarations", "explicit_1920x1080_bounds", "selected_text_declarations", "scroll_types", "limits"], ui_rows)
    (EVIDENCE / "text-resolution-excerpts.txt").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    reviewed = {
        "gui_setter_arguments": dict(sorted(gui_counts.items())),
        "ui_files": len(ui_rows),
        "ui_files_with_selected_text_declarations": sum(row[4] > 0 for row in ui_rows),
        "selected_text_declarations": sum(row[4] for row in ui_rows),
        "ui_files_with_root_declarations": sum(row[2] > 0 for row in ui_rows),
        "ui_files_with_explicit_1920x1080_bounds": sum(bool(row[3]) for row in ui_rows),
        "root_classifications": dict(sorted(Counter(row[2] for row in inventory).items())),
        "native_sites_by_root_classification": dict(sorted(Counter({space: sum(row[1] for row in inventory if row[2] == space) for space in {row[2] for row in inventory}}).items())),
        "limits": "Manual root classification; UI host dimensions apply only through standard onion callers. No runtime draw-state probes. UI declarations are file-local lexical counts.",
    }
    (EVIDENCE / "text-resolution-reviewed-summary.json").write_text(json.dumps(reviewed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(reviewed, ensure_ascii=False))


if __name__ == "__main__":
    main()

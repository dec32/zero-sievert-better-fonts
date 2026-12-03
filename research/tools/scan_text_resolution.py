"""Scan original CODE instructions and prepare an external decompile manifest.

Set ZS_GAME_DIR to an external directory containing the original data.win, then
run: python -B research/tools/scan_text_resolution.py EXTERNAL_OUTPUT_DIRECTORY
No game data, textures or complete decompiled sources are copied into the repo.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import build_text_evidence as b
import disassemble as d

ROOT = Path(__file__).resolve().parents[2]
STATE_CALLS = {
    "display_set_gui_size", "display_set_gui_maximise", "display_set_gui_maximize",
    "surface_set_target", "surface_reset_target", "surface_create", "surface_resize",
    "camera_set_view_size", "view_set_wport", "view_set_hport",
    "draw_surface_stretched", "application_surface_draw_enable",
    "display_get_gui_width", "display_get_gui_height",
}
EXTRA_TEXT = {"gml_Script_draw_text_outlined_with_control", "gml_Script_ui_draw_input_button"}
EXTRA_ROOT_PARTS = (
    "class_ui", "uiClass", "uiGlobal", "uiOnion", "main_menu", "loading_map",
    "obj_action_prompt", "scr_draw_text", "uiInit", "ui_init", "uiSurface",
    "uiDraw", "uiFile", "scr_player_state_pda", "scr_player_state_talk",
    "surface_ensure", "obj_draw_something", "obj_minimap_Create", "obj_camera_",
)


def write_tsv(path: Path, header: list[str], rows: list[tuple]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    expected = json.loads((ROOT / "research/inputs.json").read_text(encoding="utf-8"))["data_win"]["sha256"]
    digest = hashlib.sha256(d.data).hexdigest()
    if digest != expected:
        raise SystemExit(f"Original input required; actual SHA-256: {digest}")
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    grouped = b.grouped_entries()
    all_calls = []
    selected = set()
    wanted = b.TEXT_CALLS | b.WRAPPER_CALLS | b.FONT_CALLS | STATE_CALLS | EXTRA_TEXT
    for entry in d.entries:
        root = b.root_name(entry, grouped)
        for offset, symbol, argc in b.calls(entry, grouped):
            all_calls.append((root, entry[0], offset, symbol, argc))
            if symbol in wanted:
                selected.add(root)
        if entry[3] == 0 and ("_Draw_" in entry[0] or any(s in entry[0] for s in EXTRA_ROOT_PARTS)):
            selected.add(root)
    (output / "text-resolution-roots.txt").write_text("\n".join(sorted(selected)) + "\n", encoding="utf-8")
    native = [row for row in all_calls if row[3] in b.TEXT_CALLS]
    states = [row for row in all_calls if row[3] in STATE_CALLS]
    native.sort()
    states.sort()
    header = ["root", "entry", "relative_offset", "symbol", "argc"]
    evidence = ROOT / "research/evidence"
    write_tsv(evidence / "text-resolution-native-sites.tsv", header, native)
    write_tsv(evidence / "text-resolution-state-sites.tsv", header, states)
    # Direct callers of every function which contains native text, plus the
    # named helpers. Dynamic method/catspeak dispatch is deliberately not inferred.
    functions = {row[1] for row in native} | b.WRAPPER_CALLS | EXTRA_TEXT | {
        "gml_Script_scr_barra_testo_draw", "gml_Script_scr_draw_skill",
        "gml_Script_scr_draw_skill_trait", "gml_Script_scr_draw_geiger_counter",
        "gml_Script_scr_testo_con_box", "gml_Script_scr_scala_item_stat",
        "gml_Script_scr_draw_text", "gml_Script___uiSurfaceCreate", "gml_Script_uiDraw",
    }
    callers = sorted(row for row in all_calls if row[3] in functions)
    write_tsv(evidence / "text-resolution-direct-callers.tsv", header, callers)
    summary = {
        "game_version": "1.4.13", "data_win_sha256": digest,
        "root_code_count": sum(entry[3] == 0 for entry in d.entries),
        "selected_decompile_roots": len(selected),
        "native_text_sites": len(native),
        "native_text_roots": len({row[0] for row in native}),
        "native_text_symbols": dict(sorted(Counter(row[3] for row in native).items())),
        "state_symbols": dict(sorted(Counter(row[3] for row in states).items())),
        "gui_setter_roots": len({row[0] for row in states if row[3] == "display_set_gui_size"}),
        "scope": "Static CODE call sites, not displayed strings or runtime draw counts; dynamic dispatch is unresolved.",
    }
    (evidence / "text-resolution-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()

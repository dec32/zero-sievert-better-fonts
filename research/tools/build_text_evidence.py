#!/usr/bin/env python3
"""Generate text and UI font evidence for the local ZERO Sievert input.

The game files are read only through ZS_GAME_DIR. Generated reports are kept in
research/evidence and contain function names, relative CODE offsets, and source
file names. They do not copy data.win or font atlases into the repository.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from pathlib import Path

import disassemble as d

TEXT_CALLS = {
    "draw_text",
    "draw_text_ext",
    "draw_text_transformed",
    "draw_text_transformed_color",
    "draw_text_color",
    "draw_text_ext_transformed",
}
FONT_CALLS = {
    "draw_set_font",
    "gml_Script_language_set_font",
    "gml_Script_draw_set_font_language",
    "gml_Script_language_resolve_font",
}
MEASURE_CALLS = {
    "string_width",
    "string_width_ext",
    "string_height",
    "string_height_ext",
}
WRAPPER_CALLS = {
    "gml_Script_scr_draw_text_with_box",
    "gml_Script_scr_draw_text_outlined",
    "gml_Script_scr_draw_text_outlined_ext",
    "gml_Script_scr_draw_text_sopra_character",
}
TEXT_ELEMENT_TYPES = "UiText|UiTextBoxed|UiTextButton|UiTextAction|UiTooltipText|UiTooltipMeter"


def grouped_entries():
    grouped = defaultdict(list)
    for entry in d.entries:
        grouped[entry[1]].append(entry)
    for entries in grouped.values():
        entries.sort(key=lambda item: item[3])
    return grouped


def instruction_size(word: int) -> int:
    opcode = word >> 24
    value_type = (word >> 16) & 15
    if opcode in (0xC0, 0xC1, 0xC2, 0xC3):
        return 12 if value_type in (0, 3) else 8
    if opcode in (0xD9, 0xFF):
        return 8
    return 4


def calls(entry, grouped):
    entries = grouped[entry[1]]
    index = entries.index(entry)
    end = entry[1] + (
        entries[index + 1][3] if index + 1 < len(entries) else entry[2]
    )
    address = entry[1] + entry[3]
    while address < end:
        word = d.u(address)
        if word >> 24 == 0xD9:
            yield address - entry[1], d.refs.get(address), word & 0xFFFF
        address += instruction_size(word)


def root_name(entry, grouped):
    return grouped[entry[1]][0][0]


def text_report() -> str:
    grouped = grouped_entries()
    total = Counter()
    by_root = defaultdict(Counter)
    sites = []
    for entry in d.entries:
        root = root_name(entry, grouped)
        for relative_offset, symbol, argc in calls(entry, grouped):
            if symbol in TEXT_CALLS:
                kind = "text"
            elif symbol in FONT_CALLS:
                kind = "font"
            elif symbol in MEASURE_CALLS:
                kind = "measure"
            elif symbol in WRAPPER_CALLS:
                kind = "wrapper"
            else:
                continue
            total[symbol] += 1
            by_root[root][symbol] += 1
            sites.append((kind, root, entry[0], relative_offset, symbol, argc))

    lines = [
        "# Generated from local data.win",
        "# game_version=1.4.6 mod_api=3",
        "# data_win_sha256=169cdb80a94561b311a6a1e0e9b86f4fcd1235f332829a0693701ccb2e348092",
        "# source=research/tools/disassemble.py, ZS_GAME_DIR",
        "# Site columns: kind, root CODE, containing CODE entry, relative byte offset, called symbol, argc",
        "",
        "TOTAL CALLS",
    ]
    for symbol, count in total.most_common():
        lines.append(f"{symbol}\t{count}")
    lines.extend(["", "ROOTS"])
    for root in sorted(by_root):
        lines.append(root)
        for symbol, count in by_root[root].most_common():
            lines.append(f"  {symbol}\t{count}")
    lines.extend(["", "CALL SITES"])
    for site in sorted(sites, key=lambda item: (item[1], item[2], item[3], item[4])):
        lines.append("\t".join(str(value) for value in site))
    return "\n".join(lines) + "\n"


def ui_report(game_dir: Path) -> tuple[str, str]:
    ui_dir = game_dir / "ZS_vanilla" / "ui"
    counts = Counter()
    elements = Counter()
    refs = []
    for path in sorted(ui_dir.glob("*.ui")):
        relative = path.relative_to(game_dir).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in re.finditer(r"^\s*font\s*=\s*\"([^\"]+)\"", text, re.MULTILINE):
            font = match.group(1)
            line = text.count("\n", 0, match.start()) + 1
            counts[(relative, font)] += 1
            refs.append((relative, line, font))
        for match in re.finditer(r"\bbuild\s+(" + TEXT_ELEMENT_TYPES + r")\b", text):
            elements[(relative, match.group(1))] += 1
    summary_lines = [
        "# Generated from local ZS_vanilla/ui/*.ui",
        "# game_version=1.4.6 mod_api=3",
        "# data_win_sha256=169cdb80a94561b311a6a1e0e9b86f4fcd1235f332829a0693701ccb2e348092",
        "# Font columns: UI file, font value, reference count",
        "",
    ]
    for (relative, font), count in sorted(counts.items()):
        summary_lines.append(f"{relative}\t{font}\t{count}")
    summary_lines.extend(["", "# Text element columns: UI file, element type, count"])
    for (relative, element), count in sorted(elements.items()):
        summary_lines.append(f"{relative}\t{element}\t{count}")
    refs_lines = [
        "# Generated from local ZS_vanilla/ui/*.ui",
        "# game_version=1.4.6 mod_api=3",
        "# data_win_sha256=169cdb80a94561b311a6a1e0e9b86f4fcd1235f332829a0693701ccb2e348092",
        "# Columns: UI file, line, font value",
        "",
    ]
    refs_lines.extend("\t".join(str(value) for value in ref) for ref in refs)
    return "\n".join(summary_lines) + "\n", "\n".join(refs_lines) + "\n"


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    evidence = root / "research" / "evidence"
    evidence.mkdir(parents=True, exist_ok=True)
    game_dir = Path(d.GAME)
    (evidence / "text-paths.tsv").write_text(text_report(), encoding="utf-8")
    summary, refs = ui_report(game_dir)
    (evidence / "ui-font-summary.tsv").write_text(summary, encoding="utf-8")
    (evidence / "ui-font-refs.tsv").write_text(refs, encoding="utf-8")
    print(f"Wrote text-paths.tsv, ui-font-summary.tsv, and ui-font-refs.tsv to {evidence}")


if __name__ == "__main__":
    main()

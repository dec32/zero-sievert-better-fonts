"""Inspect official Chill archives for regional variants and actual Hangul outlines.

Run with research/.venv/Scripts/python.exe research/tools/inspect_chill_regions.py.
Uses cached F/M archives from the youyuan study and downloads the official Gothic
release. Produces evidence and a native-size offline Korean specimen; no game use.
"""
from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

from font_specimens import canvas, face, label_path, textline
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
from research_paths import EVIDENCE as DEST
from research_paths import ROOT, artifact_reference, sha, specimen_path
from study_kosugi_family import CACHE, corpora, request

G_URL = "https://github.com/Warren2060/ChillRoundGothic/releases/download/v3.750/ChillRoundGothic.v3.75.zip"
G_TTF = "https://raw.githubusercontent.com/Warren2060/ChillRoundGothic/53505f0818983d2fcdda00dc66e051ad13e81ffb/ttf/ChillRoundGothic_Regular.ttf"


def locl(font):
    if "GSUB" not in font:
        return {}
    table = font["GSUB"].table
    if not table.ScriptList:
        return {}
    cm = font.getBestCmap()
    results = {}
    for record in table.ScriptList.ScriptRecord:
        if record.ScriptTag != "hani":
            continue
        for language in record.Script.LangSysRecord:
            if language.LangSysTag.strip() not in {"ZHT", "ZHH", "ZHS", "JAN", "KOR"}:
                continue
            indices = set()
            for index in language.LangSys.FeatureIndex:
                feature = table.FeatureList.FeatureRecord[index]
                if feature.FeatureTag == "locl":
                    indices.update(feature.Feature.LookupListIndex)
            mappings = []
            types = set()
            for index in sorted(indices):
                lookup = table.LookupList.Lookup[index]
                for subtable in lookup.SubTable:
                    kind = lookup.LookupType
                    if kind == 7:
                        kind, subtable = subtable.ExtensionLookupType, subtable.ExtSubTable
                    types.add(kind)
                    if kind == 1:
                        mappings.append(subtable.mapping)

            def substitute(glyph, substitutions=tuple(mappings)):
                for mapping in substitutions:
                    glyph = mapping.get(glyph, glyph)
                return glyph

            changes = {chr(code): [glyph, substitute(glyph)] for code, glyph in cm.items()
                       if 0x3400 <= code <= 0x9FFF and glyph != substitute(glyph)}
            results[language.LangSysTag.strip()] = {
                "lookup_indices": sorted(indices), "lookup_types": sorted(types),
                "single_substitution_entries": sum(len(m) for m in mappings),
                "encoded_han_changed": len(changes),
                "changed_samples": dict(list(changes.items())[:20]),
                "probes": {c: changes[c] for c in "骨直令雨言青返回" if c in changes},
                "limit": "Only SingleSubst chains evaluated; no claim of complete shaping or region conformance.",
            }
    return results


def inspect(path, korean_chars=None):
    with TTFont(path) as font:
        cm, glyphs = font.getBestCmap(), font.getGlyphSet()
        counts = {}
        for name, start, end in (("modern_hangul", 0xAC00, 0xD7A3),
                                 ("jamo", 0x1100, 0x11FF),
                                 ("compatibility_jamo", 0x3131, 0x318E)):
            mapped = [cm[c] for c in range(start, end + 1) if c in cm]
            empty = 0
            for glyph in mapped:
                pen = BoundsPen(glyphs)
                glyphs[glyph].draw(pen)
                empty += pen.bounds is None
            counts[name] = {"range": [hex(start), hex(end)], "total": end - start + 1,
                            "mapped": len(mapped), "empty": empty, "drawn": len(mapped) - empty}
        if korean_chars is not None:
            missing = sorted(c for c in korean_chars if ord(c) not in cm)
            empty_chars = []
            for char in korean_chars:
                if ord(char) in cm:
                    pen = BoundsPen(glyphs)
                    glyphs[cm[ord(char)]].draw(pen)
                    if pen.bounds is None:
                        empty_chars.append(char)
            counts["korean_csv"] = {"total": len(korean_chars),
                "drawn": len(korean_chars) - len(missing) - len(empty_chars),
                "unmapped": "".join(missing), "empty": "".join(sorted(empty_chars))}
        return {"path": str(path.relative_to(ROOT)), "sha256": sha(path),
                "family": font["name"].getDebugName(1), "style": font["name"].getDebugName(2),
                "version": font["name"].getDebugName(5), "cmap_count": len(cm),
                "coverage": counts, "hani_locl": locl(font),
                "gsub_languages": sorted({lang.LangSysTag.strip()
                    for script in font["GSUB"].table.ScriptList.ScriptRecord
                    for lang in script.Script.LangSysRecord})
                if "GSUB" in font and font["GSUB"].table.ScriptList else [],
                "gsub_scripts": [r.ScriptTag for r in font["GSUB"].table.ScriptList.ScriptRecord]
                if "GSUB" in font and font["GSUB"].table.ScriptList else []}


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--game-dir", type=Path, help="Optional read-only translation coverage; never launches the game")
    args = parser.parse_args()
    korean_chars, corpus_identity = None, None
    if args.game_dir:
        sets, identities = corpora(args.game_dir)
        korean_chars = sets["korean_csv"]
        corpus_identity = identities["korean_csv"]
    CACHE.mkdir(parents=True, exist_ok=True)
    archive = CACHE / "chill-g-3.750.zip"
    if not archive.exists():
        archive.write_bytes(request(G_URL))
    ttf = CACHE / "ChillRoundGothic-repo-Regular.ttf"
    if not ttf.exists():
        ttf.write_bytes(request(G_TTF))
    report = {"date": "2026-12-06", "method": "Official repository tree and release inventory, font names, cmap plus nonempty BoundsPen outlines, and hani/locl language records. No game launch or font merging.",
              "repositories": {}, "archives": [], "fonts": [], "korean_csv": corpus_identity,
              "limits": "No independent regional filename found is an inventory observation, not a universal claim about all forks. locl tags alone do not prove full region variants. No modern Hangul does not imply no Korean symbols or compatibility jamo."}
    for repo in ("ChillRound", "ChillRoundGothic"):
        api = "https://api.github.com/repos/Warren2060/" + repo
        for suffix, endpoint in (("tree", "/git/trees/main?recursive=1"), ("releases", "/releases?per_page=100")):
            cached = CACHE / f"{repo}-{suffix}.json"
            if not cached.exists():
                cached.write_bytes(request(api + endpoint))
        tree = json.loads((CACHE / f"{repo}-tree.json").read_text(encoding="utf-8"))
        releases = json.loads((CACHE / f"{repo}-releases.json").read_text(encoding="utf-8"))
        report["repositories"][repo] = {"url": "https://github.com/Warren2060/" + repo,
            "tree_sha": tree["sha"], "tree_truncated": tree["truncated"],
            "font_paths": [x["path"] for x in tree["tree"] if x["path"].lower().endswith((".ttf", ".otf", ".ttc"))],
            "releases": [{"tag": r["tag_name"], "assets": [{"name": a["name"], "url": a["browser_download_url"]} for a in r["assets"]]} for r in releases]}
    for archive_path, url in (
        (ROOT / "research/.cache/font-style-study/youyuan/chill-f.zip", "https://github.com/Warren2060/ChillRound/releases/download/v3.200/ChillRoundF_v3.200.zip"),
        (ROOT / "research/.cache/font-style-study/youyuan/chill-m.zip", "https://github.com/Warren2060/ChillRound/releases/download/v1.805/ChillRoundM_v1.805.zip"),
        (archive, G_URL),
    ):
        with zipfile.ZipFile(archive_path) as stream:
            members = [n for n in stream.namelist() if not n.startswith("__MACOSX/")]
            report["archives"].append({"url": url, "sha256": sha(archive_path), "members": members})
            for member in members:
                if not member.lower().endswith((".ttf", ".otf")):
                    continue
                path = CACHE / Path(member).name
                path.write_bytes(stream.read(member))
                row = inspect(path, korean_chars)
                row.update({"url": url, "member": member})
                report["fonts"].append(row)
                print(path.name, row["version"], row["coverage"]["modern_hangul"],
                      {k: v["encoded_han_changed"] for k, v in row["hani_locl"].items()}, flush=True)
    row = inspect(ttf, korean_chars)
    row["url"] = G_TTF
    report["fonts"].append(row)
    print(ttf.name, row["version"], row["coverage"]["modern_hangul"], flush=True)
    label = label_path()
    choices = [("ChillRoundGothic 3.750 / release OTF", CACHE / "ChillRoundGothic_Regular.otf"),
               ("ChillRoundGothic / repository TTF", ttf),
               ("LINE Seed KR Regular / control", CACHE / "LINESeedKR-Rg.ttf")]
    image, draw = canvas("寒蝉圆黑体 · 韩文原生样张", "14 / 20 / 28 em px；原字体直出，共同基线，不回退。存在韩文字形不等于全音节覆盖。", 1580, 650)
    for i, (title, path) in enumerate(choices):
        y = 90 + i * 185
        draw.text((24, y), title, font=face(label, 19), fill="#b5e6ed")
        for j, size in enumerate((14, 20, 28)):
            x = 24 + j * 520
            draw.text((x, y + 32), f"{size}px", font=face(label, 13), fill="#a8bacb")
            textline(draw, path, "임무 완료, 기지로 복귀하세요.", x, y + 87, size, 485)
            textline(draw, path, "가각간갇갈 0123456789", x, y + 135, size, 485)
    output = specimen_path("chill-korean-native-2026-12-06.png")
    image.save(output)
    report["specimen"] = {"file": artifact_reference(output), "sha256": sha(output)}
    (DEST / "chill-region-inventory-2026-12-06.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

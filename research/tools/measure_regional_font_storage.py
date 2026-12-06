"""Measure storage of regional TrueType fonts; does not change game resources.

Requires research/requirements.txt and 7-Zip. At the repository root:
research/.venv/Scripts/python.exe research/tools/measure_regional_font_storage.py
  --inputs research/.cache/font-style-study/regional-storage/inputs.json
  --output-dir research/.cache/font-style-study/regional-storage/results
The input JSON lists region, path, url and pinned sha256 for each local font.
TTC conversion only shares identical complete tables; it does not unify glyph IDs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

import fontTools
from fontTools.ttLib import TTCollection, TTFont


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    inputs = json.loads(args.inputs.read_text(encoding="utf-8"))
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    table_variants: dict[str, dict[str, int]] = {}
    paths = []
    for item in inputs:
        path = Path(item["path"]).resolve()
        data = path.read_bytes()
        if sha(data) != item["sha256"]:
            raise ValueError(f"Input hash mismatch: {path}")
        paths.append(path)
        with TTFont(path, lazy=True) as font:
            item["bytes"] = len(data)
            item["version"] = font["name"].getDebugName(5)
            item["glyphs"] = font["maxp"].numGlyphs
            item["unicode_codepoints"] = len(font.getBestCmap())
            for tag in font.reader.keys():
                raw = font.reader[tag]
                table_variants.setdefault(tag, {})[sha(raw)] = len(raw)

    collection_path = output / "swei-regions-simple.ttc"
    collection = TTCollection()
    collection.fonts = [TTFont(path, lazy=True, recalcBBoxes=False,
                               recalcTimestamp=False) for path in paths]
    collection.save(collection_path, shareTables=True)
    collection.close()

    # Compare every stored table with the original, except the head checksum
    # adjustment, which is different for fonts stored inside a collection.
    verified = []
    for index, path in enumerate(paths):
        with TTFont(path, lazy=True) as original, TTFont(
            collection_path, fontNumber=index, lazy=True
        ) as restored:
            assert set(original.reader.keys()) == set(restored.reader.keys())
            for tag in original.reader.keys():
                left, right = original.reader[tag], restored.reader[tag]
                if tag == "head":
                    left = left[:8] + b"\0" * 4 + left[12:]
                    right = right[:8] + b"\0" * 4 + right[12:]
                assert left == right, (index, tag)
            verified.append(inputs[index]["region"])

    seven_zip = shutil.which("7z") or shutil.which("7zz")
    if not seven_zip:
        fallback = Path("C:/Program Files/7-Zip/7z.exe")
        if fallback.is_file():
            seven_zip = str(fallback)
    if not seven_zip:
        raise RuntimeError("7-Zip is required for the solid-compression comparison")
    version = next(line.strip() for line in subprocess.check_output(
        [seven_zip, "i"], text=True, encoding="utf-8"
    ).splitlines() if line.strip())
    compressed = output / "swei-regions-solid.7z"
    # Only remove this script's exact generated output; repeated runs must not
    # update an archive containing stale members.
    compressed.unlink(missing_ok=True)
    command = [seven_zip, "a", "-t7z", "-m0=lzma2", "-md=64m", "-ms=on",
               "-mx=5", "-mmt=2", str(compressed), *map(str, paths)]
    subprocess.run(command, check=True, capture_output=True)
    subprocess.run([seven_zip, "t", str(compressed)], check=True,
                   capture_output=True)
    for item, path in zip(inputs, paths):
        restored = subprocess.check_output(
            [seven_zip, "x", "-so", str(compressed), path.name]
        )
        assert sha(restored) == item["sha256"], path.name

    report = {
        "inputs": inputs,
        "fonttools_version": fontTools.__version__,
        "seven_zip_version": version,
        "bytes": {
            "three_standalone_ttf": sum(p.stat().st_size for p in paths),
            "simple_ttc": collection_path.stat().st_size,
            "solid_7z": compressed.stat().st_size,
        },
        "complete_table_variants": {
            tag: {"unique_tables": len(variants),
                  "unique_bytes": sum(variants.values())}
            for tag, variants in sorted(table_variants.items())
        },
        "checks": {"ttc_raw_tables_match_original": verified,
                   "solid_7z_integrity": "passed",
                   "solid_7z_extracted_sha256_match": verified},
        "compression": "7z LZMA2, 64 MiB dictionary, solid, level 5, 2 threads",
        "scope": "Unmodified Swei Regular inputs; no Titillium merge, glyph-ID "
                 "unification, subsetting, archive-plus-runtime-cache accounting "
                 "or GameMaker loading test. Simple TTC result is not a lower "
                 "bound for an optimized collection.",
    }
    (output / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"bytes": report["bytes"], "checks": report["checks"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()

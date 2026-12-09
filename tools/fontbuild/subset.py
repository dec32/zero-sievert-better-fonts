"""Reduce finished regional fonts to the characters used by the game inputs."""
from __future__ import annotations

import csv
import hashlib
import json
import string
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
import fontTools

from tools.fontbuild.sources import CACHE, _atomic_write

COMMON_CHARACTERS = set(string.ascii_letters + string.digits + string.punctuation + " Hx0g水")
ROUTED_LANGUAGE_FILES = {
    "sc": {"chinese_simplified"},
    "jp": {"japanese"},
}


def _characters_by_region(game_dir: Path) -> dict[str, set[str]]:
    language_root = game_dir / "ZS_vanilla/languages"
    files = sorted(language_root.glob("*/**.csv"))
    if not files:
        return {}
    texts: dict[str, set[str]] = {}
    for path in files:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            characters: set[str] = set()
            for row in csv.DictReader(stream):
                characters.update(character for character in row.get("Text", "")
                                  if not character.isspace())
        texts[path.parent.name] = characters
    regions: dict[str, set[str]] = {}
    for region, names in ROUTED_LANGUAGE_FILES.items():
        regions[region] = set().union(*(texts[name] for name in names if name in texts))
    regions["tc"] = set().union(*(characters for name, characters in texts.items()
                                   if name not in ROUTED_LANGUAGE_FILES["sc"] | ROUTED_LANGUAGE_FILES["jp"]))
    for characters in regions.values():
        characters.update(COMMON_CHARACTERS)
    return regions


def _key(font: Path, characters: set[str]) -> str:
    digest = hashlib.sha256()
    digest.update(font.read_bytes())
    digest.update("".join(sorted(characters)).encode("utf-8"))
    digest.update(fontTools.__version__.encode("ascii"))
    return digest.hexdigest()


def subset_fonts(game_dir: Path, fonts: dict[str, Path]) -> tuple[dict[str, Path], dict]:
    """Subset finished fonts using the original language CSVs.

    If no language CSVs are available, return the original assets. This keeps
    isolated package unit tests independent of a complete game installation.
    """
    requested = _characters_by_region(game_dir)
    if not requested:
        return fonts, {"enabled": False, "reason": "no language CSVs"}

    result: dict[str, Path] = {}
    report: dict[str, object] = {"enabled": True, "regions": {}}
    for region, source in fonts.items():
        characters = requested[region]
        key = _key(source, characters)
        folder = CACHE / "subset" / key
        output = folder / source.name
        metadata = folder / "subset.json"
        if not output.is_file() or not metadata.is_file():
            with TTFont(source, recalcTimestamp=False) as font:
                worker_options = subset.Options(
                    layout_features=["*"],
                    notdef_outline=True,
                    glyph_names=True,
                    bidi_closure=False,
                    retain_all_variation_sequences=True,
                )
                worker_options.drop_tables += ["FFTM", "DSIG"]
                worker = subset.Subsetter(options=worker_options)
                worker.populate(unicodes={ord(character) for character in characters})
                worker.subset(font)
                output.parent.mkdir(parents=True, exist_ok=True)
                temporary = output.with_suffix(output.suffix + ".tmp")
                font.save(temporary)
                temporary.replace(output)
            with TTFont(output) as subset_font:
                mapped = len(subset_font.getBestCmap())
                missing = [character for character in characters
                           if ord(character) not in subset_font.getBestCmap()]
            if missing:
                raise ValueError(
                    f"Subset removed requested characters from {region}: {''.join(missing[:20])}")
            output_characters = mapped
            output_sha256 = hashlib.sha256(output.read_bytes()).hexdigest()
            _atomic_write(metadata, (json.dumps({
                "source": str(source.resolve()),
                "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "requested_characters": len(characters),
                "output_characters": output_characters,
                "output_sha256": output_sha256,
            }, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        result[region] = output
        with TTFont(output) as font:
            report["regions"][region] = {
                "source": str(source),
                "output": str(output),
                "requested_characters": len(characters),
                "mapped_characters": len(font.getBestCmap()),
                "bytes": output.stat().st_size,
            }
    return result, report

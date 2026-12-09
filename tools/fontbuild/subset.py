"""Prune explicit character ranges while retaining general-purpose coverage."""
from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import fontTools
from fontTools import subset
from fontTools.ttLib import TTFont

from tools.fontbuild.compatibility import ensure_windows_cmap
from tools.fontbuild.sources import CACHE, _atomic_write, fetch
from tools.game.metrics import CJK_FALLBACK_CHARACTERS, STANDARD_CHARACTERS


def validate_policy(policy: dict | None) -> dict | None:
    if policy is None:
        return None
    if not isinstance(policy, dict) or set(policy) - {"exclude", "hangul", "han", "iicore"}:
        raise ValueError("subset accepts only exclude, hangul, han and iicore")
    if policy.get("hangul", "all") not in ("all", "ksx1001"):
        raise ValueError("subset.hangul must be all or ksx1001")
    if policy.get("han", "all") not in ("all", "iicore"):
        raise ValueError("subset.han must be all or iicore")
    if policy.get("han") == "iicore":
        data = policy.get("iicore")
        if (not isinstance(data, dict) or set(data) != {"url", "sha256"}
                or not isinstance(data["url"], str) or not data["url"].startswith("https://")
                or not isinstance(data["sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", data["sha256"])):
            raise ValueError("subset.iicore requires an HTTPS Unihan ZIP url and SHA-256")
    elif "iicore" in policy:
        raise ValueError("subset.iicore requires han = iicore")
    ranges = policy.get("exclude", [])
    if not isinstance(ranges, list):
        raise ValueError("subset.exclude must be an array of Unicode ranges")
    for value in ranges:
        match = re.fullmatch(r"U\+([0-9A-Fa-f]{4,6})(?:-([0-9A-Fa-f]{4,6}))?", value) if isinstance(value, str) else None
        if not match:
            raise ValueError(f"Invalid subset Unicode range: {value}")
        start = int(match[1], 16)
        end = int(match[2] or match[1], 16)
        if not 0 <= start <= end <= 0x10FFFF or start <= 0xDFFF and end >= 0xD800:
            raise ValueError(f"Invalid subset Unicode range: {value}")
    return policy


def _protected_points(game_dir: Path) -> set[int]:
    # These inputs are a safety net, never the general-purpose coverage limit.
    characters = set(STANDARD_CHARACTERS) | set(CJK_FALLBACK_CHARACTERS)
    for path in sorted((game_dir / "ZS_vanilla/languages").glob("*/*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                characters.update(row.get("Text") or "")
    metadata = game_dir / "ZS_vanilla/gamedata/languages.json"
    if metadata.is_file():
        languages = json.loads(metadata.read_text(encoding="utf-8-sig"))["data"]["languages"]
        for language in languages.values():
            characters.update(language.get("display_name", ""))
    return {ord(character) for character in characters}


def _iicore_points(data: dict) -> set[int]:
    archive = fetch(data["url"])
    if hashlib.sha256(archive.read_bytes()).hexdigest() != data["sha256"]:
        raise ValueError("IICore Unihan archive SHA-256 mismatch")
    try:
        with ZipFile(archive) as source:
            text = source.read("Unihan_IRGSources.txt").decode("utf-8-sig")
    except (BadZipFile, KeyError, UnicodeError) as error:
        raise ValueError("Invalid IICore Unihan archive") from error
    points = {int(line.split("\t")[0].removeprefix("U+"), 16)
              for line in text.splitlines() if not line.startswith("#") and "\tkIICore\t" in line}
    if not points:
        raise ValueError("Unihan archive has no kIICore entries")
    return points


def _excluded_points(points: set[int], policy: dict, han_points: set[int] | None = None) -> set[int]:
    excluded = set()
    if han_points is not None:
        # Apply only to unified ideographs; preserve punctuation, radicals,
        # compatibility ideographs and every other script independently.
        excluded.update(cp for cp in points - han_points
                        if 0x3400 <= cp <= 0x4DBF or 0x4E00 <= cp <= 0x9FFF
                        or 0x20000 <= cp <= 0x2F7FF or 0x30000 <= cp <= 0x3FFFF)
    for value in policy.get("exclude", []):
        bounds = value.removeprefix("U+").split("-")
        start, end = int(bounds[0], 16), int(bounds[-1], 16)
        excluded.update(cp for cp in points if start <= cp <= end)
    if policy.get("hangul", "all") == "ksx1001":
        for cp in points:
            if 0xAC00 <= cp <= 0xD7A3:
                # EUC-KR also encodes other syllables as eight-byte jamo
                # sequences; only two-byte mappings belong to KS X 1001.
                if len(chr(cp).encode("euc_kr")) != 2:
                    excluded.add(cp)
    return excluded


def _key(source_hash: str, points: set[int], policy: dict) -> str:
    digest = hashlib.sha256()
    digest.update(source_hash.encode("ascii"))
    digest.update("".join(chr(cp) for cp in sorted(points)).encode("utf-8"))
    digest.update(json.dumps(policy, sort_keys=True).encode("utf-8"))
    digest.update(Path(__file__).read_bytes())
    digest.update(Path(__file__).with_name("compatibility.py").read_bytes())
    digest.update(fontTools.__version__.encode("ascii"))
    return digest.hexdigest()


def subset_fonts(game_dir: Path, fonts: dict[str, Path], policy: dict | None = None
                 ) -> tuple[dict[str, Path], dict]:
    """Apply a recipe's exclusions uniformly to every region's existing cmap."""
    policy = validate_policy(policy)
    if policy is None:
        return fonts, {"enabled": False, "reason": "no subset policy"}
    protected = _protected_points(game_dir)
    han_points = _iicore_points(policy["iicore"]) if policy.get("han") == "iicore" else None
    result = {}
    report = {"enabled": True, "policy": policy, "regions": {}}
    for region, source in fonts.items():
        source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        with TTFont(source) as font:
            original = set(font.getBestCmap())
        excluded = _excluded_points(original, policy, han_points)
        retained = original - (excluded - protected)
        folder = CACHE / "subset" / _key(source_hash, retained, policy)
        output = folder / source.name
        metadata = folder / "subset.json"
        valid_cache = False
        try:
            cached = json.loads(metadata.read_text(encoding="utf-8"))
            valid_cache = cached["output_sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
        except (OSError, ValueError, KeyError, TypeError):
            pass
        if not valid_cache:
            with TTFont(source, recalcTimestamp=False) as font:
                options = subset.Options(layout_features=["*"], notdef_outline=True,
                                         glyph_names=True, bidi_closure=False,
                                         retain_all_variation_sequences=True)
                options.drop_tables += ["FFTM", "DSIG"]
                worker = subset.Subsetter(options=options)
                worker.populate(unicodes=retained)
                worker.subset(font)
                if set(font.getBestCmap()) != retained:
                    raise ValueError(f"Subsetting changed the requested coverage: {region}")
                ensure_windows_cmap(font)
                output.parent.mkdir(parents=True, exist_ok=True)
                temporary = output.with_suffix(output.suffix + ".tmp")
                font.save(temporary)
                temporary.replace(output)
            _atomic_write(metadata, (json.dumps({
                "policy": policy,
                "source_sha256": source_hash,
                "output_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
                "retained_characters": len(retained),
                "removed_codepoints": [f"U+{cp:04X}" for cp in sorted(original - retained)],
                "removed_characters": "".join(chr(cp) for cp in sorted(original - retained)),
            }, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        result[region] = output
        report["regions"][region] = {
            "source": str(source), "output": str(output), "report": str(metadata),
            "mapped_characters": len(retained), "removed_characters": len(original - retained),
            "protected_exclusions": len(excluded & protected), "bytes": output.stat().st_size,
        }
    return result, report

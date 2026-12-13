"""Select shared and regional repertoires with routed game-text exceptions."""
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
from fontTools.unicodedata import script

from tools.fontbuild.compatibility import ensure_windows_cmap
from tools.fontbuild.sources import CACHE, _atomic_write, fetch
from tools.game.metrics import CJK_FALLBACK_CHARACTERS, STANDARD_CHARACTERS
from tools.game.languages import font_policy


def validate_policy(policy: dict | None) -> dict | None:
    if policy is None:
        return None
    if not isinstance(policy, dict) or set(policy) - {"exclude", "hangul", "han", "iicore",
                                                     "shared_scripts", "shared_ranges", "regions"}:
        raise ValueError("Unknown subset policy fields")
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
    _validate_ranges(policy.get("exclude", []))
    _validate_ranges(policy.get("shared_ranges", []))
    _validate_scripts(policy.get("shared_scripts", []))
    if "regions" not in policy and ("shared_scripts" in policy or "shared_ranges" in policy):
        raise ValueError("Shared subset coverage requires regions")
    if "regions" in policy:
        regions = policy["regions"]
        if not isinstance(regions, dict) or not regions:
            raise ValueError("subset.regions must be a nonempty table")
        for region, spec in regions.items():
            if not isinstance(spec, dict) or set(spec) - {"han", "scripts", "ranges"}:
                raise ValueError(f"Invalid subset region: {region}")
            _validate_scripts(spec.get("scripts", []))
            _validate_ranges(spec.get("ranges", []))
            if "han" in spec and (policy.get("han") != "iicore" or not isinstance(spec["han"], str)
                                  or spec["han"] not in "GTHJKMP"
                                  or len(spec["han"]) != 1):
                raise ValueError("Regional Han requires iicore and one G/T/H/J/K/M/P source")
    return policy


def _validate_scripts(values: list) -> None:
    supported = {"Latn", "Grek", "Cyrl", "Hira", "Kana", "Bopo", "Hang"}
    if not isinstance(values, list) or any(not isinstance(value, str) or value not in supported
                                          for value in values):
        raise ValueError("Invalid subset scripts")


def _validate_ranges(ranges: list) -> None:
    if not isinstance(ranges, list):
        raise ValueError("Subset ranges must be an array of Unicode ranges")
    for value in ranges:
        match = re.fullmatch(r"U\+([0-9A-Fa-f]{4,6})(?:-([0-9A-Fa-f]{4,6}))?", value) if isinstance(value, str) else None
        if not match:
            raise ValueError(f"Invalid subset Unicode range: {value}")
        start = int(match[1], 16)
        end = int(match[2] or match[1], 16)
        if not 0 <= start <= end <= 0x10FFFF or start <= 0xDFFF and end >= 0xD800:
            raise ValueError(f"Invalid subset Unicode range: {value}")


def _range_points(points: set[int], ranges: list[str]) -> set[int]:
    selected = set()
    for value in ranges:
        bounds = value.removeprefix("U+").split("-")
        start, end = int(bounds[0], 16), int(bounds[-1], 16)
        selected.update(cp for cp in points if start <= cp <= end)
    return selected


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


def _language_names(game_dir: Path) -> set[int]:
    metadata = game_dir / "ZS_vanilla/gamedata/languages.json"
    if not metadata.is_file():
        return set()
    languages = json.loads(metadata.read_text(encoding="utf-8-sig"))["data"]["languages"]
    return {ord(c) for language in languages.values() for c in language.get("display_name", "")}


def validate_language_names(game_dir: Path, fonts: dict[str, Path]) -> None:
    """Every selected font must draw all language labels without fallback."""
    from fontTools.pens.boundsPen import BoundsPen

    required = _language_names(game_dir)
    if not required:
        return
    for region, path in fonts.items():
        with TTFont(path) as font:
            cmap, glyphs = font.getBestCmap(), font.getGlyphSet()
            missing = required - set(cmap)
            for cp in required & set(cmap):
                if chr(cp).isspace():
                    continue
                pen = BoundsPen(glyphs)
                glyphs[cmap[cp]].draw(pen)
                if pen.bounds is None:
                    missing.add(cp)
        if missing:
            raise ValueError(f"Language names missing in {region}: " + ", ".join(
                f"U+{cp:04X} {chr(cp)}" for cp in sorted(missing)))


def _regional_protected_points(game_dir: Path, regions: set[str]) -> dict[str, set[int]]:
    labels = _language_names(game_dir)
    result = {region: labels | {ord(c) for c in "Hx0g"} for region in regions}
    for region in regions & {"sc", "tc", "jp"}:
        result[region].update(ord(c) for c in CJK_FALLBACK_CHARACTERS)
    metadata = game_dir / "ZS_vanilla/gamedata/languages.json"
    routed = {}
    if metadata.is_file():
        languages = json.loads(metadata.read_text(encoding="utf-8-sig"))["data"]["languages"]
        for language, entry in languages.items():
            if entry.get("csv"):
                path = (game_dir / entry["csv"]).resolve()
                routed.setdefault(path, set()).add(font_policy(language)[0])
    for path in sorted((game_dir / "ZS_vanilla/languages").glob("*/*.csv")):
        routed.setdefault(path.resolve(), {font_policy(path.parent.name)[0]})
    for path, targets in routed.items():
        if not path.is_file():
            continue
        with path.open(encoding="utf-8-sig", newline="") as stream:
            points = {ord(c) for row in csv.DictReader(stream) for c in (row.get("Text") or "")}
        for region in targets & regions:
            result[region].update(points)
    return result


def _iicore_sources(data: dict) -> dict[int, str]:
    archive = fetch(data["url"])
    if hashlib.sha256(archive.read_bytes()).hexdigest() != data["sha256"]:
        raise ValueError("IICore Unihan archive SHA-256 mismatch")
    try:
        with ZipFile(archive) as source:
            text = source.read("Unihan_IRGSources.txt").decode("utf-8-sig")
    except (BadZipFile, KeyError, UnicodeError) as error:
        raise ValueError("Invalid IICore Unihan archive") from error
    points = {int(parts[0].removeprefix("U+"), 16): parts[2][1:]
              for line in text.splitlines() if not line.startswith("#") and "\tkIICore\t" in line
              for parts in [line.split("\t")]}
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
    digest.update(Path(__file__).parents[1].joinpath("game/languages.py").read_bytes())
    digest.update(fontTools.__version__.encode("ascii"))
    return digest.hexdigest()


def subset_fonts(game_dir: Path, fonts: dict[str, Path], policy: dict | None = None
                 ) -> tuple[dict[str, Path], dict]:
    """Apply shared/region repertoires and protect only the routed game's text."""
    policy = validate_policy(policy)
    if policy is None:
        return fonts, {"enabled": False, "reason": "no subset policy"}
    regional = policy.get("regions")
    if regional is not None and set(regional) != set(fonts):
        raise ValueError("subset.regions must match the recipe font labels")
    protected_by_region = (_regional_protected_points(game_dir, set(fonts)) if regional is not None
                           else dict.fromkeys(fonts, _protected_points(game_dir)))
    han_sources = _iicore_sources(policy["iicore"]) if policy.get("han") == "iicore" else None
    han_points = set(han_sources) if han_sources is not None else None
    result = {}
    report = {"enabled": True, "policy": policy, "regions": {}}
    for region, source in fonts.items():
        source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
        with TTFont(source) as font:
            original = set(font.getBestCmap())
        excluded = _excluded_points(original, policy, han_points)
        if regional is not None:
            spec = regional[region]
            scripts = set(policy.get("shared_scripts", [])) | set(spec.get("scripts", []))
            allowed = {cp for cp in original if script(cp) in scripts}
            allowed |= _range_points(original, policy.get("shared_ranges", []) + spec.get("ranges", []))
            if "han" in spec:
                allowed.update(cp for cp in original if spec["han"] in han_sources.get(cp, ""))
            excluded |= original - allowed
        protected = protected_by_region[region]
        retained = original - (excluded - protected)
        folder = CACHE / "subset" / _key(source_hash, retained, policy)
        output = folder / (f"{region}{source.suffix}" if regional is not None else source.name)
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

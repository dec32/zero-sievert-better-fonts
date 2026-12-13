"""Resolve a family into disjoint Unicode assignments before touching outlines."""
from __future__ import annotations

import tomllib
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from fontTools.unicodedata import Blocks, block, script

from tools.fontbuild.subset import (
    _excluded_points, _iicore_sources, _range_points, _regional_protected_points,
    _validate_ranges, _validate_scripts, validate_policy,
)
from tools.game.languages import FONT_REGIONS
from tools.game.metrics import CJK_FALLBACK_CHARACTERS

HANGUL = "가나다라마바사아자차카타파하"
PROBES = {"han": CJK_FALLBACK_CHARACTERS, "hangul": HANGUL}
BLOCK_NAMES = frozenset(Blocks.VALUES) - {"No_Block", "High Surrogates",
                                        "High Private Use Surrogates", "Low Surrogates"}


@dataclass
class FamilyRecipe:
    path: Path
    fonts: dict[str, str]
    sources: dict[str, dict]
    fallback: tuple[str, ...]
    coverage: dict
    specimen: dict | None

    def chain(self, region: str) -> tuple[str, ...]:
        return tuple(dict.fromkeys(self.fonts[k] for k in (region, *self.fallback)))


def load_coverage(path: Path) -> dict:
    if path.suffix.lower() != ".toml":
        raise ValueError("coverage must be a TOML file")
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    variants = data.get("variants")
    if (set(data) - {"lgc", "variants", "data", "required"} or "lgc" not in data
            or not isinstance(variants, dict) or set(variants) != set(FONT_REGIONS) - {"lgc"}):
        raise ValueError("coverage requires lgc and exactly four regional variants")
    required = data.get("required", {})
    if not isinstance(required, dict) or set(required) - {"shared", *FONT_REGIONS}:
        raise ValueError("Invalid required text table or role")
    for role, texts in required.items():
        if not isinstance(texts, list) or any(not isinstance(s, str) or not s for s in texts):
            raise ValueError(f"Expected an array of nonempty strings for required.{role}")
    pins = data.get("data", {})
    if not isinstance(pins, dict) or set(pins) - {"iicore"}:
        raise ValueError("Unknown coverage data")
    if "iicore" in pins:
        validate_policy({"han": "iicore", "iicore": pins["iicore"]})
    for role, spec in {"lgc": data["lgc"], **variants}.items():
        if not isinstance(spec, dict) or set(spec) - {"blocks", "ranges", "exclude", "scripts", "iicore", "hangul"}:
            raise ValueError(f"Invalid coverage for {role}")
        _validate_scripts(spec.get("scripts", []))
        blocks = spec.get("blocks", [])
        if not isinstance(blocks, list):
            raise ValueError(f"Expected an array of Unicode blocks for {role}")
        for name in blocks:
            if not isinstance(name, str) or name not in BLOCK_NAMES:
                raise ValueError(f"Unknown Unicode block for {role}: {name!r}")
        for key in ("ranges", "exclude"):
            _validate_ranges(spec.get(key, []))
        if spec.get("hangul", "all") not in ("all", "ksx1001"):
            raise ValueError(f"Invalid Hangul filter for {role}")
        if "iicore" in spec and ("iicore" not in pins or spec["iicore"] not in tuple("GTHJKMP")):
            raise ValueError(f"Expected pinned IICore data and one source letter for {role}")
    return data


def repertoire(spec: dict, available: set[int], han: dict[int, str]) -> set[int]:
    scripts = spec.get("scripts", [])
    blocks = set(spec.get("blocks", []))
    selected = _range_points(available, spec.get("ranges", []))
    if blocks:
        selected.update(cp for cp in available if block(cp) in blocks)
    if scripts:
        selected.update(cp for cp in available if script(cp) in scripts)
    if "iicore" in spec:
        selected.update(cp for cp, members in han.items() if spec["iicore"] in members)
    return selected - _excluded_points(selected, spec)


def required_text(game: Path) -> dict[str, set[int]]:
    text = _regional_protected_points(game, set(FONT_REGIONS))
    text["kr"].update(map(ord, HANGUL))
    return {role: {cp for cp in points if unicodedata.category(chr(cp)) != "Cc"}
            for role, points in text.items()}


def category(cp: int) -> str:
    """Classify exceptions and unrestricted inputs, including Common punctuation."""
    tag = script(cp)
    if tag == "Hang":
        return "hangul"
    if (tag in {"Hani", "Hira", "Kana", "Bopo"} or 0x3000 <= cp <= 0x30FF
            or 0xFE10 <= cp <= 0xFE4F or 0xFF00 <= cp <= 0xFFEF):
        return "han"
    return "lgc"


@dataclass
class Plan:
    layers: dict[tuple[str, str], set[int]]
    missing: list[int]
    required: set[int]


def plan_family(recipe: FamilyRecipe, maps: dict[str, set[int]], required: dict[str, set[int]],
                *, full: bool = False) -> dict[str, Plan]:
    coverage = recipe.coverage
    pin = coverage.get("data", {}).get("iicore")
    han = _iicore_sources(pin) if pin and not full else {}
    available = set.union(*maps.values())
    probes = set(map(ord, "Hx0g"))
    common = repertoire(coverage["lgc"], available, han) | probes
    extra = coverage.get("required", {})
    plans = {}
    primary = recipe.chain("lgc")
    for role in recipe.fonts:
        local = set()
        if role != "lgc":
            local = repertoire(coverage["variants"][role], available, han)
        regional = recipe.chain(role)
        ordinary = set.union(*(maps[a] for a in primary + regional)) if full else common | local
        texts = extra.get("shared", []) + extra.get(role, [])
        mandatory = required[role] | {ord(c) for s in texts for c in s if unicodedata.category(c) != "Cc"}
        wanted = ordinary | mandatory
        layers = defaultdict(set)
        missing = []
        for cp in sorted(wanted):
            kind = category(cp)
            # Regional selectors own overlaps (notably fullwidth Latin).
            if cp in local and cp not in probes:
                kind = "hangul" if role == "kr" else "han"
            elif cp in common:
                kind = "lgc"
            chain = primary if kind == "lgc" else regional
            if cp in mandatory or full:
                chain += regional if kind == "lgc" else primary
            source = next((a for a in chain if cp in maps[a]), None)
            if source is None:
                missing.append(cp)
            else:
                layers[source, kind].add(cp)
        failures = mandatory.intersection(missing)
        if failures:
            detail = ", ".join(f"U+{cp:04X} {chr(cp)}" for cp in sorted(failures))
            raise ValueError(f"Missing required characters in {role}: {detail}")
        plans[role] = Plan(dict(layers), missing, mandatory)
    return plans

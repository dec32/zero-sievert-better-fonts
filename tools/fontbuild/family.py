"""Calibrate all family members against Silver and merge only assigned glyphs."""
from __future__ import annotations

import io
import json
import unicodedata
from contextlib import ExitStack
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import median

import fontTools
from fontTools.merge import Merger
from fontTools.merge.options import Options
from fontTools.ttLib import TTFont

from tools.fontbuild.coverage import FamilyRecipe, PROBES, Plan, plan_family, required_text
from tools.fontbuild.overlays import _bounds, transform_glyphs
from tools.fontbuild.processing import _rename, _subset, prepare_font, sha
from tools.fontbuild.recipe import obtain_source
from tools.fontbuild.sources import CACHE, _atomic_write
from tools.game.metrics import estimate_size, load_font_metrics


@dataclass(frozen=True)
class Transform:
    scale: float
    shift: float
    probe: str


def regional_fit(source: TTFont, silver: TTFont, kind: str, upem: int, lgc_size: float) -> Transform:
    """Compare the same ink envelope and median advance in both original fonts."""
    text = PROBES[kind]
    bottom, top = _bounds(source, text)
    low, high = _bounds(silver, text)

    def width(font: TTFont) -> float:
        cmap = font.getBestCmap()
        return median(font["hmtx"][cmap[ord(c)]][0] for c in text)

    advance, reference = width(source), width(silver)
    if min(advance, reference, top - bottom, high - low) <= 0:
        raise ValueError(f"Invalid {kind} fitting probes")
    # Existing 35:25 face/advance weights, renormalized within the region.
    units = upem / (silver["head"].unitsPerEm * lgc_size)
    scale = units * ((high - low) / (top - bottom)) ** (35 / 60) * (reference / advance) ** (25 / 60)
    shift = ((low + high) * units - (bottom + top) * scale) / 2
    return Transform(scale, shift, kind)


def calibrate(paths: dict[str, Path], lgc_source: str, reference: Path, plans: dict[str, Plan]
              ) -> tuple[dict[tuple[str, str], Transform], int, float]:
    size = estimate_size(1, load_font_metrics(reference, "lgc"),
                         load_font_metrics(paths[lgc_source], "lgc"), "lgc")["continuous_size"]
    fits = {}
    with ExitStack() as stack:
        fonts = {a: stack.enter_context(TTFont(p)) for a, p in paths.items()}
        silver = stack.enter_context(TTFont(reference))
        base = fonts[lgc_source]
        upem = base["head"].unitsPerEm
        low, high = _bounds(base, "H")
        for alias, kind in sorted(set().union(*(plan.layers for plan in plans.values()))):
            source = fonts[alias]
            cmap = source.getBestCmap()
            if kind == "lgc":
                if alias == lgc_source:
                    fit = Transform(1, 0, "native")
                elif ord("H") in cmap:
                    bottom, top = _bounds(source, "H")
                    if top <= bottom or high <= low:
                        raise ValueError(f"Invalid capital height for {alias} or {lgc_source}")
                    scale = (high - low) / (top - bottom)
                    fit = Transform(scale, low - bottom * scale, "H")
                else:
                    fit = Transform(upem / source["head"].unitsPerEm, 0, "em")
            else:
                # A punctuation donor may have Hangul but no Han, or vice versa.
                alternate = "han" if kind == "hangul" else "hangul"
                probe = next((k for k in (kind, alternate)
                              if all(ord(c) in cmap for c in PROBES[k])), None)
                if probe is None:
                    raise ValueError(f"{alias} lacks usable regional probes for {kind}")
                fit = regional_fit(source, silver, probe, upem, size)
            fits[alias, kind] = fit
    return fits, upem, size


def _merge(role: str, layers: list[TTFont]) -> TTFont:
    base = layers[0]
    merged = Merger(Options(drop_tables=["BASE", "DSIG", "FFTM", "vhea", "vmtx", "VORG"])).merge(layers)
    merged.recalcTimestamp = False
    merged["head"].created = base["head"].created
    merged["head"].modified = max(font["head"].modified for font in layers)
    for tag, fields in (("hhea", ("ascent", "descent", "lineGap")),
                        ("OS/2", ("sTypoAscender", "sTypoDescender", "sTypoLineGap",
                                  "fsSelection", "sxHeight", "sCapHeight"))):
        for field in fields:
            if hasattr(base[tag], field):
                setattr(merged[tag], field, getattr(base[tag], field))
    names = [font["name"] for font in layers]

    def values(field):
        return list(dict.fromkeys(t.getDebugName(field) for t in names if t.getDebugName(field)))

    _rename(merged, role, values(0), "\n".join(values(13)), values(1))
    merged["name"].setName("Derived from " + ", ".join(values(1)), 10, 3, 1, 0x409)
    merged["name"].setName("\n".join(values(14)), 14, 3, 1, 0x409)
    # Include all fitted outlines, even unmapped layout/composite helpers.
    merged["maxp"].recalc(merged)
    os2 = merged["OS/2"]
    os2.usWinAscent = max(os2.usWinAscent, merged["head"].yMax)
    os2.usWinDescent = max(os2.usWinDescent, -merged["head"].yMin)
    return merged


def _compose(role: str, plan: Plan, paths: dict[str, Path], prepared: dict[str, Path],
             fits: dict[tuple[str, str], Transform], upem: int, lgc_source: str) -> bytes:
    with ExitStack() as stack:
        layers = []
        base = (lgc_source, "lgc")
        for key in [base, *sorted(plan.layers.keys() - {base})]:
            points = plan.layers[key]
            alias, _ = key
            fit = fits[key]
            if alias not in prepared:
                prepared[alias] = prepare_font(paths[alias], truetype=True, drop_hints=True)
            font = stack.enter_context(TTFont(prepared[alias], recalcTimestamp=False))
            _subset(font, points)
            if fit.probe != "native":
                transform_glyphs(font, fit.scale, fit.shift, upem)
            layers.append(font)
        result = stack.enter_context(_merge(role, layers))
        if len(result.getGlyphOrder()) > 65535:
            raise ValueError(f"Too many glyphs in {role}")
        stream = io.BytesIO()
        result.save(stream)
        data = stream.getvalue()
    with TTFont(io.BytesIO(data)) as font:
        cmap = font.getBestCmap()
        if set(cmap) != set.union(*plan.layers.values()):
            raise ValueError(f"Unexpected Unicode coverage after merging {role}")
        invisible = [cp for cp in plan.required if not chr(cp).isspace()
                     and unicodedata.category(chr(cp)) != "Cf"
                     and not font["glyf"][cmap[cp]].numberOfContours]
        if invisible:
            raise ValueError(f"Empty required glyphs in {role}: {sorted(invisible)}")
    return data


def build_family(recipe: FamilyRecipe, game: Path, *, full: bool, refresh: bool
                 ) -> tuple[dict[str, Path], dict]:
    metadata = game / "ZS_vanilla/gamedata/languages.json"
    english = json.loads(metadata.read_text(encoding="utf-8-sig"))["data"]["languages"]["english"]
    reference = game / english["font"]
    paths = {a: obtain_source(recipe.sources[a], refresh=refresh) for a in sorted(set(recipe.fonts.values()))}
    maps = {}
    for alias, path in paths.items():
        with TTFont(path) as font:
            maps[alias] = set(font.getBestCmap())
    lgc_source = recipe.fonts["lgc"]
    if not set(map(ord, "Hx0g")) <= maps[lgc_source]:
        raise ValueError(f"LGC source {lgc_source} needs Hx0g")
    plans = plan_family(recipe, maps, required_text(game), full=full)
    fits, upem, size = calibrate(paths, lgc_source, reference, plans)
    engine = sha(b"".join(p.read_bytes() for p in sorted(Path(__file__).parent.glob("*.py")))
                 + fontTools.__version__.encode())
    inputs = {a: {"cache_path": str(p), "sha256": sha(p.read_bytes())} for a, p in paths.items()}
    assets, prepared, summary = {}, {}, {}
    reference_hash = sha(reference.read_bytes())
    for role, plan in plans.items():
        layers = [{"source": a, "category": k, "points": sorted(points), **asdict(fits[a, k])}
                  for (a, k), points in plan.layers.items()]
        report = {"role": role, "lgc": lgc_source, "engine": engine, "inputs": inputs,
                  "reference": reference_hash, "layers": layers, "required": sorted(plan.required),
                  "missing": plan.missing, "full": full, "coverage": recipe.coverage}
        key = sha(json.dumps(report, sort_keys=True).encode())
        path = CACHE / "family" / key / (role + ".ttf")
        manifest = path.with_suffix(".json")
        try:
            saved = json.loads(manifest.read_text(encoding="utf-8"))
            valid = isinstance(saved, dict) and saved.pop("sha256", None) == sha(path.read_bytes()) and saved == report
        except (OSError, ValueError):
            valid = False
        if not valid:
            print(f"Building {role}...", flush=True)
            data = _compose(role, plan, paths, prepared, fits, upem, lgc_source)
            _atomic_write(path, data)
            _atomic_write(manifest, json.dumps(dict(report, sha256=sha(data))).encode())
        assets[role] = path
        summary[role] = {"mapped": sum(map(len, plan.layers.values())), "missing": len(plan.missing)}
        print(f"{role}: {summary[role]['mapped']} mapped, {len(plan.missing)} unavailable", flush=True)
    return assets, {"sources": recipe.fonts, "fallback": recipe.fallback, "coverage": summary,
                    "units_per_em": upem, "size_ratio": size, "full": full}

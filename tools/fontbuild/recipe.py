"""Declarative font sources and ordered overlay recipes."""
from __future__ import annotations

import json
import math
import re
import tomllib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import fontTools
from fontTools.ttLib import TTFont

from tools.fontbuild.overlays import PROBES, fit_overlay, select_points
from tools.fontbuild.processing import build_font, prepare_font, sha
from tools.fontbuild.sources import CACHE, _atomic_write, download_font, fetch
from tools.fontbuild.subset import validate_policy
from tools.preview.settings import _settings

ROOT = Path(__file__).resolve().parents[2]
SOURCE_FIELDS = {"name", "url", "path", "member", "face", "axes", "truetype", "upem", "drop_hints"}
LAYER_FIELDS = {"source", "mode", "characters", "fit", "scale", "shift_em", "targets"}


def _read(path: Path) -> dict:
    with path.open("rb") as stream:
        return tomllib.load(stream)


def _sources(values: dict, directory: Path) -> dict:
    if not isinstance(values, dict):
        raise ValueError("sources must be a table")
    result = {}
    for alias, original in values.items():
        if not isinstance(original, dict) or set(original) - SOURCE_FIELDS:
            raise ValueError(f"Unknown source fields: {alias}")
        spec = dict(original)
        for field in ("name", "url", "path", "member"):
            if field in spec and (not isinstance(spec[field], str) or not spec[field]):
                raise ValueError(f"Source {alias}.{field} must be a nonempty string")
        if "axes" in spec and (not isinstance(spec["axes"], dict)
                               or any(type(v) not in (int, float) or not math.isfinite(v)
                                      for v in spec["axes"].values())):
            raise ValueError(f"Invalid source axes: {alias}")
        for field in ("truetype", "drop_hints"):
            if field in spec and type(spec[field]) is not bool:
                raise ValueError(f"Source {alias}.{field} must be a boolean")
        if "path" in spec:
            spec["path"] = str((directory / spec["path"]).resolve())
        result[alias] = spec
    return result


def _engine_key() -> str:
    files = ("recipe.py", "overlays.py", "processing.py", "sources.py")
    return sha(b"".join((Path(__file__).parent / file).read_bytes() for file in files)
               + fontTools.__version__.encode())


def _key(value: dict) -> str:
    return sha(json.dumps(value, sort_keys=True, ensure_ascii=False).encode())


@dataclass
class Recipe:
    path: Path
    fonts: dict[str, str]
    sources: dict[str, dict]
    overlays: list[dict]
    specimen: dict | None
    subset: dict | None

    def construct(self, *, refresh: bool = False) -> tuple[dict[str, Path], dict]:
        engine = _engine_key()
        obtained: dict[str, Path] = {}
        prepared_overlays: dict[str, Path] = {}
        used = set(self.fonts.values())
        applied = [dict(layer, applied_to=[]) for layer in self.overlays]

        def source(alias: str) -> Path:
            if alias in obtained:
                return obtained[alias]
            spec = self.sources[alias]
            options = {key: spec[key] for key in
                       ("member", "face", "axes", "truetype", "upem", "drop_hints") if key in spec}
            if "url" in spec:
                # Collections need face selection before validation as a standalone font.
                collection = ("face" in spec or spec["url"].split("?")[0].lower().endswith((".ttc", ".otc"))
                              or str(spec.get("member", "")).lower().endswith((".ttc", ".otc")))
                if collection:
                    path = fetch(spec["url"], refresh=refresh)
                else:
                    path = download_font(spec["url"], member=options.pop("member", None), refresh=refresh)
            else:
                path = Path(spec["path"])
            if options or path.read_bytes()[:4] == b"ttcf":
                path = prepare_font(path, **options)
            else:
                with TTFont(path) as font:
                    needs_preparation = "fvar" in font or font.flavor is not None
                if needs_preparation:
                    path = prepare_font(path)
            obtained[alias] = path
            return path

        def compose(base: Path, donor: Path | None, label: str) -> Path:
            plan = {"base": sha(base.read_bytes()), "overlay": sha(donor.read_bytes()) if donor else None,
                    "name": label, "engine": engine}
            folder = CACHE / "composed" / _key(plan)
            plan_path = folder / "plan.json"
            _atomic_write(plan_path, (json.dumps(plan, sort_keys=True) + "\n").encode())
            with TTFont(base) as font:
                suffix = ".ttf" if "glyf" in font else ".otf"
            return build_font(base, folder / (label + suffix), overlay=donor,
                              region=label, recipe=plan_path)

        assets, identical = {}, {}
        groups: dict[str, list[tuple[str, str]]] = {}
        for label, alias in self.fonts.items():
            layers = [(i, layer) for i, layer in enumerate(self.overlays)
                      if label in layer.get("targets", self.fonts)]
            signature = _key({"base": alias, "layers": [{k: v for k, v in layer.items() if k != "targets"}
                                                        for _, layer in layers]})
            groups.setdefault(signature, []).append((label, alias))

        prepared_overlays = {
            layer["source"]: prepare_font(source(layer["source"]), truetype=True, drop_hints=True)
            for layer in self.overlays
        }

        def compose_label(label: str, alias: str) -> tuple[Path, list[int]]:
            layers = [(i, layer) for i, layer in enumerate(self.overlays)
                      if label in layer.get("targets", self.fonts)]
            base = source(alias)
            successful = []
            for i, layer in layers:
                donor = source(layer["source"])
                with TTFont(base) as font, TTFont(donor) as donor_font:
                    is_truetype = "glyf" in font
                    points = select_points(set(donor_font.getBestCmap()), layer.get("characters", "all"))
                    if layer.get("mode", "replace") == "missing":
                        points -= set(font.getBestCmap())
                if not points:
                    continue
                if not is_truetype:
                    base = prepare_font(base, truetype=True)
                options = {k: v for k, v in layer.items() if k not in {"source", "targets"}}
                fit_key = _key({"base": sha(base.read_bytes()), "donor": sha(donor.read_bytes()),
                                "options": options, "engine": engine})
                fitted = CACHE / "fitted" / (fit_key + ".ttf")
                try:
                    report = json.loads(fitted.with_suffix(".fit.json").read_text(encoding="utf-8"))
                    cached = report["sha256"] == sha(fitted.read_bytes())
                except (OSError, ValueError, KeyError, TypeError):
                    cached = False
                if not cached:
                    fitted = fit_overlay(
                        donor, base, fitted,
                        prepared_source=prepared_overlays[layer["source"]], **options)
                if fitted is None:
                    continue
                successful.append(i)
                base = compose(base, fitted, label)
            return base if successful else compose(base, None, label), successful

        def build_group(items: list[tuple[str, str]]) -> list[tuple[str, str, Path, list[int]]]:
            label, alias = items[0]
            asset, successful = compose_label(label, alias)
            return [(current_label, current_alias, asset, successful)
                    for current_label, current_alias in items]

        with ThreadPoolExecutor(max_workers=min(4, len(groups))) as executor:
            results = [item for group in executor.map(build_group, groups.values()) for item in group]
        for label, alias, asset, successful in results:
            assets[label] = asset
            used.add(alias)
            for i in successful:
                used.add(self.overlays[i]["source"])
                applied[i]["applied_to"].append(label)
        names = {}
        for alias in sorted(used):
            spec = self.sources[alias]
            name = spec.get("name", alias)
            if spec.get("axes"):
                name += " (" + ", ".join(f"{tag}={value}" for tag, value in sorted(spec["axes"].items())) + ")"
            names[alias] = name
        return assets, {"bases": self.fonts, "overlays": [layer for layer in applied if layer["applied_to"]],
                        "sources": names}


def load_recipe(path: Path) -> Recipe:
    path = Path(path).resolve()
    if path.suffix.lower() != ".toml":
        raise ValueError("Recipes are TOML files, e.g. recipes/kosugi.toml")
    data = _read(path)
    if set(data) - {"fonts", "sources", "overlays", "specimen", "subset"}:
        raise ValueError(f"Unknown recipe fields: {set(data) - {'fonts', 'sources', 'overlays', 'specimen', 'subset'}}")
    fonts = data.get("fonts")
    if (not isinstance(fonts, dict) or not fonts
            or any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", label)
                   or not isinstance(alias, str) for label, alias in fonts.items())):
        raise ValueError("fonts must be a nonempty mapping of filename labels to source names")
    if len({label.casefold() for label in fonts}) != len(fonts):
        raise ValueError("Font labels must be distinct on case-insensitive filesystems")
    catalog = _sources(_read(ROOT / "sources.toml"), ROOT)
    for alias, override in _sources(data.get("sources", {}), path.parent).items():
        original = catalog.get(alias, {})
        merged = original | override
        if "url" in override:
            merged.pop("path", None)
        if "path" in override:
            merged.pop("url", None)
        if "axes" in override and isinstance(override["axes"], dict):
            merged["axes"] = original.get("axes", {}) | override["axes"]
        catalog[alias] = merged
    layers = data.get("overlays", [])
    if not isinstance(layers, list):
        raise ValueError("overlays must be an array of tables")
    referenced = set(fonts.values())
    for layer in layers:
        if (not isinstance(layer, dict) or set(layer) - LAYER_FIELDS
                or not isinstance(layer.get("source"), str)):
            raise ValueError("Each overlay needs source and only known overlay fields")
        referenced.add(layer["source"])
        if not isinstance(layer.get("mode", "replace"), str) or layer.get("mode", "replace") not in {"replace", "missing"}:
            raise ValueError("Overlay mode must be replace or missing")
        select_points(set(), layer.get("characters", "all"))
        fit = layer.get("fit", "none")
        if isinstance(fit, dict):
            if set(fit) != {"source", "target"} or any(not isinstance(s, str) or not s for s in fit.values()):
                raise ValueError("Custom fit requires nonempty source and target sample strings")
        elif not isinstance(fit, str) or fit not in {"none", *PROBES}:
            raise ValueError(f"Unknown fitting rule: {fit}")
        for key, default in (("scale", 1), ("shift_em", 0)):
            value = layer.get(key, default)
            if type(value) not in (int, float) or not math.isfinite(value) or (key == "scale" and value <= 0):
                raise ValueError(f"Invalid overlay {key}: {value}")
        targets = layer.get("targets", list(fonts))
        if (not isinstance(targets, list) or not targets
                or any(not isinstance(label, str) or label not in fonts for label in targets)):
            raise ValueError("Overlay targets must name existing font labels")
    for alias in referenced:
        if alias not in catalog:
            raise ValueError(f"Unknown source: {alias}")
        spec = catalog[alias]
        if ("url" in spec) == ("path" in spec):
            raise ValueError(f"Source {alias} needs exactly one of url or path")
        if not isinstance(spec.get("url", spec.get("path")), str):
            raise ValueError(f"Invalid source location: {alias}")
        if "axes" in spec and not isinstance(spec["axes"], dict):
            raise ValueError(f"Source axes must be a table: {alias}")
    _settings(data.get("specimen"))
    return Recipe(path, fonts, catalog, layers, data.get("specimen"), validate_policy(data.get("subset")))

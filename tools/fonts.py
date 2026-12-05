"""Fetch full-coverage fonts from Fontsource and cache static TTF instances."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache/fonts"
API = "https://api.fontsource.org/v1/registry"
sys.path.insert(0, str(ROOT / ".cache/font-research"))


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _request(url: str, limit: int = 128 * 1024 * 1024) -> bytes:
    for attempt in range(3):
        try:
            request = Request(url, headers={"User-Agent": "better-fonts/1.0"})
            with urlopen(request, timeout=30) as response:
                data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError("Fontsource response exceeds the download size limit")
            return data
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise ValueError(f"Fontsource HTTP {error.code}: {url}") from error
        except (URLError, TimeoutError, OSError) as error:
            if attempt == 2:
                raise ValueError(f"Fontsource download failed: {url}: {error}") from error
        time.sleep(attempt + 1)
    raise AssertionError("unreachable")


def _identity(declaration: dict) -> tuple[str, int, str]:
    if not isinstance(declaration, dict) or set(declaration) - {"family", "weight", "style"}:
        raise ValueError("font declarations accept only family, weight and style")
    family = declaration.get("family")
    weight = declaration.get("weight", 400)
    style = declaration.get("style", "normal")
    if not isinstance(family, str) or not re.fullmatch(r"[A-Za-z0-9]+(?:[ -][A-Za-z0-9]+)*", family):
        raise ValueError("family must be a Fontsource family name or slug")
    if type(weight) is not int or not 1 <= weight <= 1000 or style not in ("normal", "italic"):
        raise ValueError("invalid font weight or style")
    return family.lower().replace(" ", "-"), weight, style


def _select_source(metadata: dict, weight: int, style: str) -> dict:
    sources = {source["sha256"]: source for source in metadata["sources"]}
    distribution = metadata["distribution"]
    for variant in distribution.get("static", []):
        if variant["weight"] == weight and variant["style"] == style:
            source = sources[variant["source"]]
            if source["format"] != "ttf":
                raise ValueError("This font exposes an OTF source; only TTF is currently supported")
            return source
    for variant in distribution.get("variable", []):
        source = sources[variant["source"]]
        axes = {axis["tag"]: axis for axis in source.get("axes", [])}
        axis = axes.get("wght")
        if (variant["style"] == style and source["format"] == "ttf" and axis
                and axis["min"] <= weight <= axis["max"]):
            return source
    raise ValueError(f"Fontsource has no supported TTF for weight={weight}, style={style}")


def _static_ttf(data: bytes, weight: int) -> bytes:
    from fontTools.ttLib import TTFont, TTLibError
    from fontTools.varLib.instancer import instantiateVariableFont

    try:
        with TTFont(io.BytesIO(data), recalcTimestamp=False) as font:
            if font.flavor is not None or "glyf" not in font:
                raise ValueError("Fontsource source must be an uncompressed TrueType outline font")
            coverage = set(font.getBestCmap() or {})
            if not coverage:
                raise ValueError("Fontsource font has no Unicode character map")
            if "fvar" not in font:
                if font["OS/2"].usWeightClass != weight:
                    raise ValueError("Fontsource static font weight does not match the declaration")
                return data
            axes = {axis.axisTag: axis.defaultValue for axis in font["fvar"].axes}
            if "wght" in axes:
                axis = next(axis for axis in font["fvar"].axes if axis.axisTag == "wght")
                if not axis.minValue <= weight <= axis.maxValue:
                    raise ValueError("Fontsource variable font weight is outside its supported range")
                axes["wght"] = weight
            instance = instantiateVariableFont(font, axes, inplace=False)
            try:
                if "fvar" in instance or set(instance.getBestCmap() or {}) != coverage:
                    raise ValueError("Static conversion did not preserve full source character coverage")
                output = io.BytesIO()
                instance.save(output)
                return output.getvalue()
            finally:
                instance.close()
    except TTLibError as error:
        raise ValueError(f"Invalid Fontsource TTF: {error}") from error


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def cached_font(declaration: dict, *, refresh: bool = False) -> tuple[Path, str]:
    """Reuse a verified local instance, or fetch its full source from Fontsource.

    Provenance is local cache metadata, not a repository lockfile. Refresh is
    explicit; ordinary builds neither query latest metadata nor upgrade fonts.
    """
    import fontTools

    slug, weight, style = _identity(declaration)
    asset_id = f"{slug}/{weight}-{style}"
    directory = CACHE / asset_id
    font_file = directory / f"{slug}-{weight}-{style}.ttf"
    state_file = directory / "fontsource.json"
    if not refresh:
        try:
            state = json.loads(state_file.read_text(encoding="utf-8"))
            if (state["schema_version"] == 1 and state["id"] == slug
                    and state["weight"] == weight and state["style"] == style
                    and state["fonttools"] == fontTools.__version__
                    and state["sha256"] == _sha256(font_file.read_bytes())):
                return font_file, asset_id
        except (OSError, ValueError, KeyError, TypeError):
            pass

    print(f"Resolving Fontsource font: {slug} {weight} {style}")
    try:
        metadata = json.loads(_request(f"{API}/families/{slug}", 4 * 1024 * 1024))
        if metadata["id"] != slug:
            raise ValueError("Fontsource returned a different font family")
        source = _select_source(metadata, weight, style)
        digest = source["sha256"]
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError("Fontsource source SHA-256 is missing or invalid")
    except (KeyError, TypeError) as error:
        raise ValueError(f"Unsupported Fontsource registry response for {slug}: {error}") from error
    source_url = f"{API}/sources/{digest}"
    source_file = CACHE / "sources" / f"{digest}.ttf"
    try:
        data = source_file.read_bytes()
    except FileNotFoundError:
        data = b""
    if _sha256(data) != digest:
        print(f"Downloading full Fontsource TTF: {slug}")
        data = _request(source_url)
        if _sha256(data) != digest:
            raise ValueError(f"Fontsource source SHA-256 mismatch for {slug}")
        _atomic_write(source_file, data)
    result = _static_ttf(data, weight)
    state = {
        "schema_version": 1, "id": slug, "family": metadata["family"],
        "weight": weight, "style": style, "source_url": source_url,
        "source_sha256": digest, "font_version": source.get("fontVersion"),
        "source_modified": metadata.get("sourceModified"),
        "fonttools": fontTools.__version__, "sha256": _sha256(result),
    }
    # Commit only after downloading, validating and converting successfully.
    _atomic_write(font_file, result)
    _atomic_write(state_file, (json.dumps(state, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return font_file, asset_id


def main() -> None:
    from language_rules import font_declaration
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="resolve the latest Fontsource sources again")
    args = parser.parse_args()
    try:
        declaration = json.loads((ROOT / "src/config.json").read_text(encoding="utf-8"))
        seen = set()
        for font in declaration["languages"].values():
            font = font_declaration(font)
            identity = _identity(font)
            if identity not in seen:
                path, _ = cached_font(font, refresh=args.refresh)
                print(path)
                seen.add(identity)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Font download failed: {error}\n")


if __name__ == "__main__":
    main()

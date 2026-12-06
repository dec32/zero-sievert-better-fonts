"""Cache fonts by URL, with Fontsource helpers for research comparisons."""
from __future__ import annotations

import hashlib
import io
import json
import lzma
import os
import re
import struct
import tarfile
import tempfile
import time
import zlib
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile, is_zipfile

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache/fonts"
API = "https://api.fontsource.org/v1/registry"
FONT_LIMIT = 128 * 1024 * 1024


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _request(url: str, limit: int = 128 * 1024 * 1024) -> bytes:
    for attempt in range(3):
        try:
            request = Request(url, headers={"User-Agent": "better-fonts/1.0"})
            with urlopen(request, timeout=30) as response:
                data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError("Font response exceeds the download size limit")
            return data
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise ValueError(f"Font download HTTP {error.code}: {url}") from error
        except (URLError, TimeoutError, OSError) as error:
            if attempt == 2:
                raise ValueError(f"Font download failed: {url}: {error}") from error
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


def fetch(url: str, *, refresh: bool = False, cache_dir: Path | None = None,
          limit: int = FONT_LIMIT) -> Path:
    """Fetch an arbitrary recipe input, including archives and font collections."""
    directory = cache_dir if cache_dir is not None else CACHE / "downloads"
    path = directory / f"{_sha256(url.encode('utf-8'))}.source"
    if refresh or not path.is_file():
        print(f"Downloading recipe input: {url}", flush=True)
        _atomic_write(path, _request(url, limit))
    return path


def _archive_font(data: bytes, member: str) -> bytes:
    """Read one exact archive member in memory, never extract paths to disk."""
    stream = io.BytesIO(data)
    try:
        if is_zipfile(stream):
            with ZipFile(stream) as archive:
                entries = [entry for entry in archive.infolist() if entry.filename == member]
                if len(entries) != 1 or entries[0].is_dir():
                    raise ValueError(f"Archive needs exactly one file named {member!r}")
                if entries[0].file_size > FONT_LIMIT:
                    raise ValueError("Archived font exceeds the size limit")
                with archive.open(entries[0]) as source:
                    result = source.read(FONT_LIMIT + 1)
        else:
            stream.seek(0)
            with tarfile.open(fileobj=stream, mode="r:*") as archive:
                entries = [entry for entry in archive.getmembers() if entry.name == member]
                if len(entries) != 1 or not entries[0].isfile():
                    raise ValueError(f"Archive needs exactly one regular file named {member!r}")
                if entries[0].size > FONT_LIMIT:
                    raise ValueError("Archived font exceeds the size limit")
                with archive.extractfile(entries[0]) as source:
                    result = source.read(FONT_LIMIT + 1)
        if len(result) > FONT_LIMIT:
            raise ValueError("Archived font exceeds the size limit")
        return result
    except (BadZipFile, tarfile.TarError, RuntimeError, NotImplementedError,
            EOFError, OSError, lzma.LZMAError, zlib.error) as error:
        raise ValueError(f"Cannot read font archive member {member!r}: {error}") from error


def download_font(url: str, *, member: str | None = None,
                  cache_dir: Path | None = None, refresh: bool = False) -> Path:
    """Cache a direct font or one member of a ZIP/tar archive; no expected digest."""
    from fontTools.ttLib import TTFont, TTLibError

    def usable(data: bytes) -> bool:
        try:
            with TTFont(io.BytesIO(data), lazy=True) as font:
                return "head" in font and bool(font.getBestCmap())
        except (TTLibError, KeyError, ValueError, EOFError, AssertionError, struct.error):
            return False

    if member is not None and (not isinstance(member, str) or not member):
        raise ValueError("Archive member must be a nonempty string")
    def cached(path: Path) -> bool:
        try:
            return usable(path.read_bytes())
        except FileNotFoundError:
            return False

    # Digests name cache entries, not externally maintained content checksums.
    url_key = _sha256(url.encode("utf-8"))
    directory = cache_dir if cache_dir is not None else CACHE / "downloads"
    path = directory / f"{url_key}.ttf"
    if member is None and not refresh and cached(path):
        return path
    archive_path = directory / f"{url_key}.archive"
    payload = None
    if member is not None and not refresh:
        try:
            payload = archive_path.read_bytes()
        except FileNotFoundError:
            pass
    downloaded = payload is None
    if downloaded:
        print(f"Downloading font source: {url}")
        payload = _request(url)
    if member is not None:
        # A refreshed archive invalidates every extracted member, including ones
        # not selected by this call. Different members never share a TTF entry.
        key = _sha256(json.dumps([url, member, _sha256(payload)]).encode("utf-8"))
        path = directory / f"{key}.ttf"
        if not downloaded and cached(path):
            return path
    data = payload if member is None else _archive_font(payload, member)
    if not usable(data):
        raise ValueError(f"Download is not a readable font: {url}" +
                         (f" member {member!r}" if member is not None else ""))
    if member is not None and downloaded:
        _atomic_write(archive_path, payload)
    _atomic_write(path, data)
    return path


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

"""Execute a custom recipe, validate its fonts and export a clean delivery."""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from fontTools.ttLib import TTFont, TTLibError

from tools.fontbuild.compatibility import ensure_windows_cmap
from tools.fontbuild.recipe import load_recipe
from tools.fontbuild.coverage import FamilyRecipe
from tools.fontbuild.family import build_family
from tools.game.paths import game_directory
from tools.fontbuild.sources import CACHE, _atomic_write

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RECIPE = ROOT / "recipes/kosugi.toml"


def build_fonts(recipe: Path = DEFAULT_RECIPE, output_dir: Path | None = None, *, refresh: bool = False,
                preview_dir: Path | None = None, game_dir: Path | None = None,
                full: bool = False) -> dict[str, Path]:
    recipe = Path(recipe).resolve()
    output_dir = (Path(output_dir) if output_dir is not None else
                  ROOT / ".cache/font-candidates" / recipe.stem / "fonts").resolve()
    if (ROOT.is_relative_to(output_dir) or recipe.is_relative_to(output_dir)
            or CACHE.resolve().is_relative_to(output_dir)
            or output_dir.is_relative_to(CACHE.resolve())):
        raise ValueError("Output must be separate from the repository root and recipe cache")
    definition = load_recipe(recipe)
    if isinstance(definition, FamilyRecipe):
        assets, construction = build_family(definition, game_dir or game_directory(), full=full, refresh=refresh)
    elif game_dir is not None or full:
        raise ValueError("Game builds require a family recipe with lgc and variants")
    else:
        assets, construction = definition.construct(refresh=refresh)
    for path in set(assets.values()):
        try:
            with TTFont(path) as font:
                suffix = ".ttf" if "glyf" in font else ".otf"
                if (path.suffix.lower() != suffix or font.flavor is not None
                        or "fvar" in font or not font.getBestCmap()
                        or not ("glyf" in font or "CFF " in font)
                        or font["maxp"].numGlyphs > 65535):
                    raise ValueError(f"Recipe output must be a standalone static TTF/OTF: {path}")
        except TTLibError as error:
            raise ValueError(f"Invalid recipe output {path}: {error}") from error
    files: dict[str, Path] = {}
    for path in assets.values():
        key = path.name.casefold()
        if key == "build.json" or (key in files and files[key] != path):
            raise ValueError(f"Recipe outputs have conflicting filenames: {path.name}")
        files[key] = path
    report = {
        "recipe": recipe.name,
        "fonts": {label: path.name for label, path in assets.items()},
        "construction": construction,
        "validation": {label: str(path.with_suffix(".json")) for label, path in assets.items()},
        "compatibility": {},
    }
    # Build privately, then replace the managed output directory as a whole.
    # A failed recipe/export keeps the previous successful delivery intact.
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".{output_dir.name}-", dir=output_dir.parent) as temp:
        staging = Path(temp).resolve()
        ready = staging / "ready"
        assert ready.is_relative_to(staging)
        ready.mkdir()
        for path in files.values():
            target = ready / path.name
            shutil.copyfile(path, target)
            with TTFont(target, recalcTimestamp=False) as font:
                status = ensure_windows_cmap(font)
                if status["bmp_cmap_rebuilt"]:
                    font.save(target)
            report["compatibility"][path.name] = status
        _atomic_write(ready / "build.json",
                      (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode())
        publish_directory(ready, output_dir)
    if preview_dir is not None:
        from tools.preview.render import render_previews
        render_previews(output_dir, preview_dir, definition.specimen)
    return {label: output_dir / path.name for label, path in assets.items()}


def publish_directory(ready: Path, target: Path) -> None:
    """Publish a prepared directory; its parent is a temporary staging area."""
    previous = ready.parent / "previous"
    if target.exists():
        target.rename(previous)
    try:
        ready.rename(target)
    except OSError:
        if previous.exists():
            previous.rename(target)
        raise

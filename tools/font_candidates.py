"""Build a custom font recipe and render local specimens."""
from __future__ import annotations

import argparse
import glob
import sys
import tempfile
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.fontbuild.builder import build_fonts, publish_directory
from tools.fontbuild.recipe import load_recipe
from tools.fontbuild.sources import CACHE
from tools.preview.render import render_comparison, render_previews


def build(recipe: Path, output: Path | None = None, *, refresh: bool = False,
          preview_only: bool = False, game_dir: Path | None = None) -> Path:
    recipe = Path(recipe).resolve()
    if not recipe.is_file():
        raise ValueError(f"Recipe does not exist: {recipe}")
    output = (Path(output) if output is not None else ROOT / ".cache/font-candidates" / recipe.stem).resolve()
    if (ROOT.is_relative_to(output) or recipe.is_relative_to(output)
            or output.is_relative_to(CACHE.resolve()) or CACHE.resolve().is_relative_to(output)):
        raise ValueError("Output must be separate from source files and the cache")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Fonts and previews are published together only after both succeed.
    with tempfile.TemporaryDirectory(prefix=f".{output.name}-", dir=output.parent) as temp:
        staging = Path(temp).resolve()
        ready = staging / "ready"
        assert ready.is_relative_to(staging)
        if preview_only:
            definition = load_recipe(recipe)
            render_previews(output / "fonts", ready, definition.specimen)
            publish_directory(ready, output / "preview")
        else:
            ready.mkdir()
            build_fonts(recipe, ready / "fonts", refresh=refresh, game_dir=game_dir,
                        preview_dir=ready / "preview")
            publish_directory(ready, output)
    return output / "preview" / "index.html"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipes", nargs="+", help="TOML recipes or glob patterns, e.g. recipes/*.toml")
    parser.add_argument("--output", type=Path,
                        help="single recipe: run directory; multiple recipes: parent directory")
    parser.add_argument("--game-dir", type=Path, help="game reference and language inputs")
    parser.add_argument("--refresh", action="store_true", help="refetch recipe inputs")
    parser.add_argument("--preview-only", action="store_true", help="redraw specimens without building fonts")
    parser.add_argument("--open", action="store_true", help="open the generated local preview page")
    args = parser.parse_args()
    if args.refresh and args.preview_only:
        parser.error("--refresh and --preview-only cannot be combined")
    try:
        recipes = list(dict.fromkeys(Path(name).resolve() for pattern in args.recipes
                                     for name in (sorted(glob.glob(pattern)) or [pattern])))
        if len({path.stem.casefold() for path in recipes}) != len(recipes):
            raise ValueError("Recipes in one comparison must have distinct filenames")
        if len(recipes) == 1:
            index = build(recipes[0], args.output, refresh=args.refresh, preview_only=args.preview_only,
                              game_dir=args.game_dir)
        else:
            if any(path.stem.casefold() == "compare" for path in recipes):
                raise ValueError("The name compare is reserved for the comparison output")
            parent = (args.output or ROOT / ".cache/font-candidates").resolve()
            runs = {}
            for recipe in recipes:
                build(recipe, parent / recipe.stem, refresh=args.refresh, preview_only=args.preview_only,
                              game_dir=args.game_dir)
                runs[recipe.stem] = parent / recipe.stem
            with tempfile.TemporaryDirectory(prefix=".compare-", dir=parent) as temp:
                ready = Path(temp).resolve() / "ready"
                render_comparison(runs, ready, link_dir=parent / "compare")
                publish_directory(ready, parent / "compare")
            index = parent / "compare/index.html"
    except (OSError, ValueError) as error:
        parser.exit(1, f"Build failed: {error}\n")
    print(f"Preview: {index}")
    if args.open:
        webbrowser.open(index.as_uri())


if __name__ == "__main__":
    main()

"""Run a Python font recipe and return its regional font files."""
from __future__ import annotations

import argparse
import json
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Recipes use normal imports from tools, even when this file is run directly.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fontTools.ttLib import TTFont, TTLibError  # noqa: E402

from tools.fonts import CACHE, _atomic_write  # noqa: E402

DEFAULT_RECIPE = ROOT / "font_recipe.py"
REGIONS = ("sc", "tc", "jp", "kr")


def build_fonts(recipe: Path = DEFAULT_RECIPE, output_dir: Path | None = None, *,
                regions: tuple[str, ...] = REGIONS, refresh: bool = False) -> dict[str, Path]:
    recipe = Path(recipe).resolve()
    regions = tuple(dict.fromkeys(regions))
    if not regions or set(regions) - set(REGIONS):
        raise ValueError("Choose one or more regions: sc, tc, jp, kr")
    output_dir = (Path(output_dir) if output_dir is not None
                  else CACHE / "recipes" / recipe.stem).resolve()
    namespace = runpy.run_path(str(recipe))
    builder = namespace.get("build")
    if not callable(builder):
        raise ValueError(f"Recipe must define build(output_dir, regions, refresh): {recipe}")
    output_dir.mkdir(parents=True, exist_ok=True)
    result = builder(output_dir=output_dir, regions=regions, refresh=refresh)
    if not isinstance(result, dict) or set(result) != set(regions):
        raise ValueError(f"Recipe must return exactly the requested regions: {regions}")
    assets = {region: Path(result[region]).resolve() for region in regions}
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
    # Derived report for inspection tools, never a hand-maintained source manifest.
    _atomic_write(output_dir / "build.json", (json.dumps({
        "recipe": str(recipe), "fonts": {region: str(path) for region, path in assets.items()},
    }, ensure_ascii=False, indent=2) + "\n").encode())
    return assets


def main(default_recipe: Path = DEFAULT_RECIPE) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recipe", type=Path, default=default_recipe,
                        help="Python script defining build; defaults to font_recipe.py")
    parser.add_argument("--region", choices=REGIONS, action="append")
    parser.add_argument("--output", type=Path, help="font output directory")
    parser.add_argument("--refresh", action="store_true", help="refetch recipe inputs")
    args = parser.parse_args()
    try:
        assets = build_fonts(args.recipe, args.output, regions=tuple(args.region or REGIONS),
                             refresh=args.refresh)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Font recipe failed: {error}\n")
    for region, path in assets.items():
        print(f"{region}: {path}")


if __name__ == "__main__":
    main()

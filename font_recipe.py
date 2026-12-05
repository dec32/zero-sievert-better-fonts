"""Default font recipe. Alternative candidates can be ordinary Python scripts.

Run: .venv/Scripts/python.exe font_recipe.py [--region sc] [--refresh]
Return paths for the requested sc/tc/jp entries; entries may share one file.
"""
from pathlib import Path

from tools.font_processing import build_font
from tools.fonts import download_font


def build(output_dir: Path, regions: tuple[str, ...], refresh: bool = False) -> dict[str, Path]:
    # Acquisition and composition belong here, alongside candidate-specific fixes.
    lgc = download_font(
        "https://raw.githubusercontent.com/google/fonts/"
        "93550bd32b353b74c90d683d0f00251a3f7b314d/ofl/titilliumweb/TitilliumWeb-Regular.ttf",
        refresh=refresh,
    )
    fonts = {}
    for region in regions:
        cjk = download_font(
            "https://raw.githubusercontent.com/max32002/swei-gothic/"
            "c363a1d845aa782a71b7a068b5db0aff3f83ee86/"
            f"CJK%20{region.upper()}/SweiGothicCJK{region}-Regular.ttf",
            refresh=refresh,
        )
        fonts[region] = build_font(
            cjk, output_dir / f"ZSBetterFonts-{region}-Regular.ttf",
            overlay=lgc, region=region, recipe=Path(__file__),
        )
    return fonts


if __name__ == "__main__":
    from tools.build_fonts import main
    main(default_recipe=Path(__file__))

"""Pure SC WenYuan Rounded 1.110 Regular; all requested regions reuse SC.

Build with production tools/build_fonts.py --recipe research/font-recipes/wenyuan-rounded.py.
No Latin overlay, outline conversion or research-environment dependency.
"""
from pathlib import Path

from tools.font_processing import build_font, prepare_font
from tools.fonts import download_font


def build(output_dir: Path, regions: tuple[str, ...], refresh: bool = False) -> dict[str, Path]:
    source = download_font(
        "https://github.com/takushun-wu/WenYuanFonts/releases/download/"
        "v1.110/WenYuanRoundedSCVF.ttf", refresh=refresh)
    static = prepare_font(source, axes={"wght": 400, "ital": 0})
    result = build_font(static, output_dir / "WenYuanRoundedSC-Regular.ttf", recipe=Path(__file__))
    return {region: result for region in regions}

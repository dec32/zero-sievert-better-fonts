"""Pure SC 975 Yuan 26.07.26 400W; all requested regions reuse SC explicitly."""
from pathlib import Path

from tools.font_processing import build_font
from tools.fonts import download_font


def build(output_dir: Path, regions: tuple[str, ...], refresh: bool = False) -> dict[str, Path]:
    source = download_font(
        "https://raw.githubusercontent.com/lxgw/975Yuan/"
        "37b753f408b25d3ab3d25cbddb5dd9dacca0289a/TTF/LXGW975YuanSC-400W.ttf",
        refresh=refresh)
    result = build_font(source, output_dir / "LXGW975YuanSC-400W.ttf", recipe=Path(__file__))
    return {region: result for region in regions}

"""Shared native-size FreeType drawing; no dependency on a past font study."""
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont
from research_paths import ROOT

BG, INK, MUTED, RULE = "#141a22", "#f0f3f7", "#a8bacb", "#984e5d"


def label_path():
    for path in (ROOT / ".cache/font-candidates/kosugi/fonts/sc.ttf",
                 ROOT / ".cache/fonts/noto-sans-sc/400-normal/noto-sans-sc-400-normal.ttf"):
        if path.is_file():
            return path
    raise FileNotFoundError("Build the SC font with tools/font_candidates.py recipes/kosugi.toml for specimen labels")


@lru_cache(None)
def face(path, size):
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.BASIC)


def canvas(title, subtitle, width, height):
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)
    label = label_path()
    draw.text((24, 16), title, font=face(label, 23), fill=INK)
    draw.text((24, 51), subtitle, font=face(label, 15), fill=MUTED)
    return image, draw


def textline(draw, path, text, x, baseline, size, width):
    draw.line((x, baseline, x + width, baseline), fill=RULE)
    draw.text((x, baseline), text, font=face(path, size), fill=INK, anchor="ls")

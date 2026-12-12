"""Shared native-size FreeType drawing; no dependency on a past font study."""
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

BG, INK, MUTED, RULE = "#141a22", "#f0f3f7", "#a8bacb", "#984e5d"


@lru_cache(None)
def face(path, size):
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.BASIC)


def canvas(title, subtitle, width, height, *, label_font):
    image = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(image)
    label = label_font
    draw.text((24, 16), title, font=face(label, 23), fill=INK)
    draw.text((24, 51), subtitle, font=face(label, 15), fill=MUTED)
    return image, draw


def textline(draw, path, text, x, baseline, size, width):
    draw.line((x, baseline, x + width, baseline), fill=RULE)
    draw.text((x, baseline), text, font=face(path, size), fill=INK, anchor="ls")

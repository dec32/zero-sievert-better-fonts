"""Export Windows-compatible Unicode maps and check native font loading."""
from __future__ import annotations

import ctypes
import struct
import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.reorderGlyphs import reorderGlyphs
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable


def ensure_windows_cmap(font: TTFont) -> dict[str, bool]:
    """Restore a complete Windows format 4 map without sacrificing coverage.

    A merge may discard format 4 when fragmented glyph IDs overflow its 16-bit
    size limit. Unicode-order glyph IDs compress the map, while FontTools
    updates layout coverages and glyph references to match the new IDs.
    """
    mapping = dict(font.getBestCmap())
    bmp_mapping = {cp: name for cp, name in mapping.items() if cp < 0xFFFF}
    existing = font["cmap"].getcmap(3, 1)
    status = {"bmp_cmap_rebuilt": False, "glyph_order_changed": False}
    if existing is not None and existing.format == 4 and existing.cmap == bmp_mapping:
        existing.compile(font)
        return status
    bmp = CmapSubtable.newSubtable(4)
    bmp.platformID, bmp.platEncID, bmp.language = 3, 1, 0
    bmp.cmap = bmp_mapping
    try:
        bmp.compile(font)
    except (struct.error, OverflowError):
        old_order = font.getGlyphOrder()
        order, seen = [old_order[0]], {old_order[0]}
        for _, name in sorted(mapping.items()):
            if name not in seen:
                order.append(name)
                seen.add(name)
        order.extend(name for name in old_order if name not in seen)
        reorderGlyphs(font, order)
        try:
            bmp.compile(font)
        except (struct.error, OverflowError) as error:
            raise ValueError("Complete Windows BMP cmap still exceeds format 4 limits") from error
        status["glyph_order_changed"] = True
    font["cmap"].tables = [table for table in font["cmap"].tables
                           if (table.platformID, table.platEncID) != (3, 1)] + [bmp]
    status["bmp_cmap_rebuilt"] = True
    if font.getBestCmap() != mapping:
        raise ValueError("Windows cmap repair changed Unicode coverage")
    return status


def validate_windows_font(path: Path) -> None:
    """On Windows, require GDI to load the font privately, then unload it."""
    if sys.platform != "win32":
        return
    gdi = ctypes.WinDLL("gdi32", use_last_error=True)
    arguments = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_void_p]
    gdi.AddFontResourceExW.argtypes = arguments
    gdi.AddFontResourceExW.restype = ctypes.c_int
    gdi.RemoveFontResourceExW.argtypes = arguments
    gdi.RemoveFontResourceExW.restype = ctypes.c_int
    filename = str(path.resolve())
    private = 0x10  # FR_PRIVATE: never install into the user's font collection.
    if not gdi.AddFontResourceExW(filename, private, None):
        raise ValueError(f"Windows GDI rejected font: {path}")
    if not gdi.RemoveFontResourceExW(filename, private, None):
        raise OSError(f"Could not unload private validation font: {path}")

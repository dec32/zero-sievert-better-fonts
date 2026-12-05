"""Compare probe screenshots with box averages of its 1:1 glyph reference.

Uses only Python's standard library. Run with the output directory from
run_text_sampling_probe.py. This measures the fixed samples, not readability.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import statistics
import struct
import zlib


def read_png(path: Path) -> tuple[int, int, int, bytearray]:
    content = path.read_bytes()
    if content[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Expected PNG")
    pos, compressed = 8, bytearray()
    while pos < len(content):
        length = struct.unpack_from(">I", content, pos)[0]
        kind, chunk = content[pos + 4:pos + 8], content[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", chunk)
            if depth != 8 or color not in (2, 6) or compression or filtering or interlace:
                raise ValueError("Only noninterlaced 8-bit RGB/RGBA probe PNGs are supported")
            channels = 3 if color == 2 else 4
        elif kind == b"IDAT":
            compressed.extend(chunk)
        pos += length + 12
    raw = zlib.decompress(compressed)
    stride = width * channels
    output, previous = bytearray(), bytearray(stride)
    if len(raw) != height * (stride + 1):
        raise ValueError("Invalid scanline size")
    for y in range(height):
        start = y * (stride + 1)
        mode, row = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        if mode not in range(5):
            raise ValueError("Unknown PNG filter")
        for i in range(stride) if mode else ():
            left = row[i - channels] if i >= channels else 0
            above = previous[i]
            corner = previous[i - channels] if i >= channels else 0
            if mode == 1:
                predictor = left
            elif mode == 2:
                predictor = above
            elif mode == 3:
                predictor = (left + above) // 2
            else:
                p = left + above - corner
                a, b, c = abs(p - left), abs(p - above), abs(p - corner)
                predictor = left if a <= b and a <= c else (above if b <= c else corner)
            row[i] = (row[i] + predictor) & 255
        output.extend(row)
        previous = row
    return width, height, channels, output


def analyze(directory: Path) -> dict:
    runtime = json.loads((directory / "bf-bitmap-result.json").read_text())
    renderer = runtime.get("renderer", "coverage")
    rw, rh, rc, reference = read_png(directory / "bf-bitmap-reference.png")
    assert (rw, rh) == (2400, 720)
    report = {"reference": "Box-average RGB of a 1:1 rendering of the same bitmap glyphs; no size/position fitting",
              "direct_samples": []}
    for height, step in ((720, 6), (1080, 4)):
        width, actual_height, channels, pixels = read_png(directory / f"bf-bitmap-{height}.png")
        assert (width, actual_height) == (height * 16 // 9, height)
        scale = height / 1080
        rows = [(y * step + dy) * rw * rc for y in range(720 // step) for dy in range(step)]
        expected = []
        for y in range(720 // step):
            for x in range(2400 // step):
                expected.append(sum(reference[rows[y * step + dy] + (x * step + dx) * rc]
                    for dy in range(step) for dx in range(step)) / (step * step))
        for name, xlogical in (("nearest", 30), ("linear", 660), ("coverage", 1290)):
            x0, y0 = round(xlogical * scale), round(120 * scale)
            errors, squared, visible, aa = [], [], 0, 0
            for i, ideal in enumerate(expected):
                y, x = divmod(i, rw // step)
                value = pixels[((y + y0) * width + x + x0) * channels]
                errors.append(abs(value - ideal))
                squared.append((value - ideal) ** 2)
                visible += value > 0
                aa += 0 < value < 255
            report["direct_samples"].append({"output_height": height, "sampling": name,
                "mean_absolute_error_0_255": statistics.mean(errors),
                "root_mean_square_error_0_255": math.sqrt(statistics.mean(squared)),
                "visible_pixels": visible, "gray_edge_pixels": aa})
    if renderer == "native":
        for row in report["direct_samples"]:
            if row["sampling"] == "coverage": row["sampling"] = "native_font"
        report["reference_limit"] = "Native output uses a different raster size/hinting grid. Difference from a downsampled large font is not a quality ranking."
    if (directory / "bf-bitmap-native-cascade.png").exists():
        report["native_surface_reduction"] = []
        for name in ("direct", "cascade"):
            w, h, c, data = read_png(directory / f"bf-bitmap-native-{name}.png")
            assert (w, h) == (600, 180)
            errors = []
            for y in range(h):
                for x in range(w):
                    ideal = sum(reference[((y * 4 + dy) * rw + x * 4 + dx) * rc]
                        for dy in range(4) for dx in range(4)) / 16
                    errors.append(data[(y * w + x) * c] - ideal)
            report["native_surface_reduction"].append({"method": name,
                "mean_absolute_error_0_255": statistics.mean(abs(e) for e in errors),
                "root_mean_square_error_0_255": math.sqrt(statistics.mean(e * e for e in errors))})
        report["native_cascade_alpha"] = runtime["native_cascade_alpha"]
        report["native_cascade_shader"] = runtime["native_cascade_shader"]
    report["native_surface_checks"] = runtime["native"]
    report["menu"] = {"samples": len(runtime["menu"]),
        "median_frame_us": statistics.median(r["frame_us"] for r in runtime["menu"]),
        "mean_frame_us": statistics.mean(r["frame_us"] for r in runtime["menu"]),
        "median_draw_us": statistics.median(r["draw_us"] for r in runtime["menu"])}
    report["panel"] = {height: statistics.median(r["draw_us"] for r in runtime["samples"]
        if lo <= r["frame"] <= hi) for height, lo, hi in (("720", 40, 59), ("1080", 80, 99))}
    if runtime["menu"] and "phase" in runtime["menu"][0]:
        report["menu_ab"] = []
        names = ("logical_size_font", "output_size_font", "logical_size_repeat", "output_size_repeat") if renderer == "native" else ("linear", "coverage", "linear_repeat", "coverage_repeat")
        for phase, name in enumerate(names):
            rows = [r for r in runtime["menu"] if r["phase"] == phase]
            report["menu_ab"].append({"sampling": name, "samples": len(rows),
                "median_frame_us": statistics.median(r["frame_us"] for r in rows),
                "mean_frame_us": statistics.mean(r["frame_us"] for r in rows),
                "median_draw_us": statistics.median(r["draw_us"] for r in rows)})
            allocations = [r["native_allocations"] for r in rows if "native_allocations" in r]
            if allocations: report["menu_ab"][-1]["font_allocations_during_samples"] = max(allocations) - min(allocations)
    report["limits"] = ["Fixed glyphs, font slot, positions and black background only.",
        "Reference compares raster sampling; it is not a perceptual quality or full game acceptance score."]
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    result = analyze(args.directory)
    (args.directory / "analysis.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))

"""Calculate six-slot game layout profiles from actual font metrics."""
from pathlib import Path

from tools.game.metrics import (
    estimate_offset,
    estimate_size,
    estimate_vertical_layout,
    load_font_metrics,
)


def calculate_profile(game_dir: Path, reference_config: dict, font: Path,
                      font_path: str, script: str = "cjk") -> dict:
    """Calculate the production layout with the calibrated, fixed policy."""
    reference_path = game_dir / reference_config["font"]
    custom_path = font.resolve()
    reference_metrics = load_font_metrics(reference_path, script)
    custom_metrics = load_font_metrics(custom_path, script)
    estimates = [
        estimate_size(size, reference_metrics, custom_metrics, script)
        for size in reference_config["font_sizes"]
    ]
    logical_sizes = [estimate["continuous_size"] for estimate in estimates]
    offsets = [
        estimate_offset(
            reference_metrics,
            custom_metrics,
            reference_size,
            logical_size,
            old_offset,
            "reference",
        )
        for reference_size, logical_size, old_offset in zip(
            reference_config["font_sizes"], logical_sizes, reference_config["font_offset"], strict=True
        )
    ]

    vertical = [
        estimate_vertical_layout(reference_metrics, custom_metrics, reference_size,
                                 logical_size, 1.0, offset, 96.0)
        for reference_size, logical_size, offset in zip(
            reference_config["font_sizes"], logical_sizes, reference_config["font_offset"], strict=True)
    ]
    for offset, layout in zip(offsets, vertical, strict=True):
        offset["linebreak_height"] = layout.pop("linebreak_height")

    return {
        "font": font_path,
        "font_sizes": logical_sizes,
        "font_offset": offsets,
        "font_vertical": vertical,
        "font_ascent": custom_metrics["vertical"]["ascent"] * 96 / 72 / custom_metrics["units_per_em"],
        "antialias": True,
    }

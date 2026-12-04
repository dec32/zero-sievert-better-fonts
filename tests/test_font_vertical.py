"""Regression checks against measurements from the Windows game runner."""
import json
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / ".cache/font-research"), str(ROOT / "tools")]
from font_metrics import estimate_vertical_layout, windows_vertical_metrics


class VerticalMetricsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = json.loads(
            (ROOT / "research/evidence/font-baseline-metrics-2026-12-04.json").read_text(encoding="utf-8")
        )

    def test_model_matches_twelve_actual_file_fonts(self):
        for measured in self.evidence["runtime_before"]:
            with self.subTest(kind=measured["kind"], slot=measured["slot"]):
                model = windows_vertical_metrics(self.evidence[measured["kind"]], measured["size"])
                self.assertEqual(model["line_height"], measured["height"])
                # In this runner, the H glyph cell ends exactly at its baseline.
                self.assertEqual(model["baseline"], measured["glyphs"]["H"]["h"])

    def test_replacing_a_font_with_itself_preserves_layout(self):
        reference = self.evidence["reference"]
        for size, leading in zip([13, 15, 18, 27, 36, 68], [18, 20, 23, 32, 41, 73]):
            with self.subTest(size=size):
                layout = estimate_vertical_layout(reference, reference, size, size, 1,
                                                  {"linebreak_height": leading})
                self.assertEqual(layout["baseline_shift"], 0)
                self.assertEqual(layout["linebreak_height"], leading)

    def test_table_selection_and_line_gap_match_controlled_game_probes(self):
        for measured in self.evidence["table_probes"]:
            with self.subTest(variant=measured["variant"]):
                model = windows_vertical_metrics(measured["metrics"], 33)
                self.assertEqual(model["baseline"], measured["baseline"])
                self.assertEqual(model["line_height"], measured["height"])

    def test_line_break_grows_when_the_design_envelope_would_overlap(self):
        layout = estimate_vertical_layout(self.evidence["reference"], self.evidence["custom"],
                                          13, 172, 1, {"linebreak_height": 18})
        self.assertGreater(layout["linebreak_height"], 200)
        self.assertGreater(layout["line_height"], 200)

    def test_invalid_size_or_dpi_cannot_generate_a_profile(self):
        for value in (0, -1, math.inf, math.nan):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    windows_vertical_metrics(self.evidence["custom"], value)
                with self.assertRaises(ValueError):
                    windows_vertical_metrics(self.evidence["custom"], 33, value)


if __name__ == "__main__":
    unittest.main()

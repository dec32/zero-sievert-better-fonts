"""Offline SDF contracts; never install, compile game data, or start the game."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
if NODE is None and (ROOT / '.venv/node/node.exe').is_file():
    NODE = str(ROOT / '.venv/node/node.exe')


def ui_fixture(action=False):
    # Authored control-flow fixtures, not copied game scripts. The branch shapes
    # match the UI contract: shadow wins over outline, cleanup always executes.
    draw = "draw_text_ext(x, y, _label, sep, width);"
    if action:
        draw = "if (__wrap && __wrapWidth > 0) " + draw + " else draw_text(x, y, _label);"
        border = ("if (__wrap && __wrapWidth > 0) {"
                  + "draw_text_ext(x, y, _label, -1, __wrapWidth);" * 4
                  + "} else {" + "draw_text(x, y, _label);" * 4 + "}")
    else:
        border = "draw_text_ext(x, y, _label, sep, width);" * 4
    return ("if (dropShadow) { draw_shadow(); } else if (outlineThickness > 0) {"
            + border + "}" + draw
            + "draw_set_color(_oldColor); draw_set_alpha(_oldAlpha); restore_font();")


class SdfTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("pwsh"), "PowerShell required for production C# patch tests")
    def test_bytecode_redirection_preserves_operands_and_dynamic_calls(self):
        result = subprocess.run(["pwsh", "-NoProfile", "-File",
                                 str(ROOT / "tests/support/bytecode_patch.ps1"),
                                 str(ROOT / "src/better_fonts.csx")], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.skipUnless(shutil.which("pwsh"), "PowerShell required for production C# patch tests")
    def test_language_adapter_preserves_sibling_title_font(self):
        result = subprocess.run(["pwsh", "-NoProfile", "-File",
                                 str(ROOT / "tests/support/language_patch.ps1"),
                                 str(ROOT / "src/better_fonts.csx")], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.skipUnless(NODE, "Node.js required for offline GML render mocks")
    def test_runtime_render_contracts(self):
        result = subprocess.run([NODE, str(ROOT / "tests/support/sdf_runtime.js")],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertGreaterEqual(json.loads(result.stdout)["checks"], 20)

    @unittest.skipUnless(shutil.which("pwsh"), "PowerShell required for production C# patch tests")
    def test_outline_group_injection_and_fallback(self):
        cases = []
        for action in (False, True):
            root = "gml_GlobalScript_class_ui_text" + ("_action" if action else "")
            source = ui_fixture(action)
            cases.extend([
                {"name": root, "root": root, "source": source},
                {"name": root + "_missing", "root": root,
                 "source": source.replace("outlineThickness > 0", "outlineThickness > 1")},
                {"name": root + "_duplicate", "root": root, "source": source + source},
            ])
            if action:
                braced = source.replace(
                    "if (__wrap && __wrapWidth > 0) draw_text_ext(x, y, _label, sep, width); else draw_text(x, y, _label);",
                    "if (__wrap && __wrapWidth > 0) { draw_text_ext(x, y, _label, sep, width); } else { draw_text(x, y, _label); }")
                cases.append({"name": root + "_braced", "root": root, "source": braced})
        plain = ui_fixture()
        foreground = "draw_text_ext(x, y, _label, sep, width);draw_set_color(_oldColor);"
        keyed = ("if (!dropShadow && outlineThickness <= 0 && has_keys) { draw_keys(); } "
                 "else if (!dropShadow && outlineThickness <= 0 && has_dots) { draw_dots(); } "
                 "else { draw_text_ext(x, y, _label, sep, width); } draw_set_color(_oldColor);")
        self.assertIn(foreground, plain)
        cases.append({"name": "gml_GlobalScript_class_ui_text_keyed",
                      "root": "gml_GlobalScript_class_ui_text", "source": plain.replace(foreground, keyed)})
        offsets = ["_x + 2, _y", "_x - 2, _y", "_x - 2, _y - 2", "_x + 2, _y - 2",
                   "_x - 2, _y + 2", "_x + 2, _y + 2", "_x, _y + 2", "_x, _y - 2"]
        countdown = ("display_set_gui_size(480, 270); draw_set_colour(1645337);"
                     + "".join(f"draw_text_transformed({xy}, _text, 2, 2, 0);" for xy in offsets)
                     + "draw_set_colour(65280); draw_text_transformed(_x, _y, _text, 2, 2, 0);"
                     + "draw_set_colour(16777215);")
        cases.extend([
            {"name": "countdown", "root": "gml_Object_obj_extraction_point_Draw_64", "source": countdown},
            {"name": "scroll_black", "root": "gml_GlobalScript_uiClassScrollBox",
             "source": "surface_set_target(__surface); draw_clear_alpha(c_black, 0); children(); "
                       "surface_reset_target(); draw_surface(__surface, __drawLeft, __drawTop); cleanup();"},
            {"name": "scroll_hex", "root": "gml_GlobalScript_uiClassScrollBox",
             "source": "surface_set_target(__surface); draw_clear_alpha(#000000, 0); children(); "
                       "surface_reset_target(); draw_surface(__surface, __drawLeft, __drawTop); cleanup();"},
            {"name": "scroll_clear_missing", "root": "gml_GlobalScript_uiClassScrollBox",
             "source": "surface_set_target(__surface); draw_clear_alpha(c_red, 0); children(); "
                       "surface_reset_target(); draw_surface(__surface, __drawLeft, __drawTop); cleanup();"},
            {"name": "scroll_matrices", "root": "gml_GlobalScript_uiClassScrollBox",
             "source": "surface_set_target(__surface); draw_clear_alpha(0, 0); children(); "
                       "surface_reset_target(); matrix_set(0, _guiView); matrix_set(1, _guiProj); "
                       "draw_surface(__surface, __drawLeft, __drawTop); cleanup();"},
            {"name": "scroll_composite_missing", "root": "gml_GlobalScript_uiClassScrollBox",
             "source": "surface_set_target(__surface); draw_clear_alpha(0, 0); children(); "
                       "surface_reset_target(); cleanup();"},
            {"name": "countdown_missing", "root": "gml_Object_obj_extraction_point_Draw_64",
             "source": countdown.replace("draw_set_colour(1645337);", "")},
            {"name": "countdown_color", "root": "gml_Object_obj_extraction_point_Draw_64",
             "source": countdown.replace("draw_set_colour", "draw_set_color")},
            {"name": "countdown_hex", "root": "gml_Object_obj_extraction_point_Draw_64",
             "source": countdown.replace("1645337", "0x191b19").replace("65280", "c_lime")},
            {"name": "countdown_gamemaker_color", "root": "gml_Object_obj_extraction_point_Draw_64",
             "source": countdown.replace("1645337", "#191B19").replace("65280", "c_lime")
                                .replace("16777215", "c_white")},
            {"name": "countdown_spacing", "root": "gml_Object_obj_extraction_point_Draw_64",
             "source": countdown.replace("draw_set_colour(", "draw_set_colour ( ")
                                .replace("draw_text_transformed(", "draw_text_transformed ( ")},
            {"name": "countdown_geometry_missing", "root": "gml_Object_obj_extraction_point_Draw_64",
             "source": countdown.replace("_x - 2, _y - 2", "_x - 3, _y - 2")},
        ])
        surface_fixture = ("surface_set_target(__surface); draw_clear_alpha(0, 0); children(); "
                           "surface_reset_target(); draw_surface(__surface, __drawLeft, __drawTop); cleanup();")
        for kind in ("Credits", "Map"):
            root = "gml_GlobalScript_uiClassScrollBox" + kind
            cases.extend([
                {"name": "scroll_" + kind, "root": root, "source": surface_fixture},
                {"name": "scroll_" + kind + "_missing", "root": root,
                 "source": surface_fixture.replace("draw_clear_alpha(0, 0);", "")},
            ])
        with tempfile.TemporaryDirectory(prefix="bf-sdf-contract-") as temp:
            request = Path(temp) / "cases.json"
            request.write_text(json.dumps(cases), encoding="utf-8")
            result = subprocess.run(["pwsh", "-NoProfile", "-File",
                                     str(ROOT / "tests/support/outline_patch.ps1"),
                                     str(ROOT / "src/better_fonts.csx"), str(request)],
                                    capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        reports = {row["name"]: row for row in json.loads(result.stdout)}
        for case in cases:
            with self.subTest(case=case["name"]):
                report = reports[case["name"]]
                if case["name"].endswith(("_missing", "_duplicate")):
                    self.assertIn("error", report)
                    continue
                self.assertNotIn("error", report)
                self.assertEqual(report["count"], 1)
                output = report["output"]
                if case["name"].startswith("scroll"):
                    self.assertEqual(output.count("bf_ui_surface_begin()"), 1)
                    self.assertEqual(output.count("bf_ui_surface_draw("), 1)
                    self.assertLess(output.index("bf_ui_surface_begin()"), output.index("surface_set_target("))
                    self.assertLess(output.index("surface_reset_target()"), output.index("bf_ui_surface_draw("))
                    self.assertTrue(output.endswith("cleanup();"))
                    if case["name"] == "scroll_matrices":
                        self.assertLess(output.index("surface_reset_target()"), output.index("matrix_set(0, _guiView)"))
                        self.assertLess(output.index("matrix_set(1, _guiProj)"), output.index("bf_ui_surface_draw("))
                elif case["name"].startswith("countdown"):
                    self.assertEqual(output.count("bf_try_draw_outline("), 1)
                    self.assertEqual(output.count("draw_text_transformed"), 9)
                    restore = case["source"][case["source"].rfind("draw_set_colo"):]
                    self.assertTrue(output.rstrip().endswith(restore))
                    if case["name"] == "countdown_hex":
                        self.assertIn("_text, c_lime, 0x191b19, 2, 2,", output)
                    if case["name"] == "countdown_gamemaker_color":
                        self.assertIn("_text, c_lime, #191B19, 2, 2,", output)
                else:
                    self.assertEqual(output.count("bf_try_draw_ui_outline("), 1)
                    self.assertEqual(output.count("if (!_bf_outline_drawn)"), 2)
                    self.assertIn("if (dropShadow) { draw_shadow(); }", output)
                    self.assertIn("4 * outlineThickness", output)
                    self.assertTrue(output.endswith("draw_set_color(_oldColor); draw_set_alpha(_oldAlpha); restore_font();"))
        if NODE:
            outputs = [row for name, row in reports.items()
                       if "error" not in row and name.startswith("gml_GlobalScript_class_ui_text")]
            checked = subprocess.run([NODE, str(ROOT / "tests/support/outline_control_flow.js")],
                                     input=json.dumps(outputs), capture_output=True, text=True, timeout=30)
            self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)


if __name__ == "__main__":
    unittest.main()

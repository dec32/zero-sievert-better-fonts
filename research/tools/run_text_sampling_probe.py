"""Run bitmap/surface checks in a prepared external game copy, restoring player files.

Requires the production build, a matching backup.win, AutoGameStart=false and
CheckHash=true. Default probes never load a save; --inventory-currency explicitly
loads slot 1 to exercise the real inventory UI. Refuses to coexist with another game process.
Example: research/.venv/Scripts/python.exe research/tools/run_text_sampling_probe.py
  --isolated-dir C:/external/game-copy --output research/.cache/text-sampling-runtime
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.game.paths import game_directory
from tools.game.gmloader import run_gmloader
from probe_errors import capture_script, check_exit, clear_crash, copy_crash
from run_sdf_menu_probe import hashes


def running_games() -> bool:
    result = subprocess.run(["pwsh", "-NoProfile", "-Command",
        "@(Get-Process 'ZERO Sievert' -ErrorAction SilentlyContinue).Count"],
        capture_output=True, text=True, check=True)
    return int(result.stdout.strip()) != 0


def validate(result: dict) -> None:
    if "error" in result:
        raise RuntimeError(result["error"])
    if len(result["menu"]) != 240:
        raise RuntimeError("Probe did not complete all four menu timing stages")
    native = result["native"]
    for key, expected in (("premultiplied_edge", [127, 127, 127, 127]),
                          ("composited_edge", [127, 127, 127, 255]),
                          ("faded_edge", [63, 63, 63, 255]),
                          ("nested_edge", [127, 127, 127, 255])):
        if native[key] != expected:
            raise RuntimeError("Unexpected surface coverage: " + key)
    if result.get("renderer") == "native":
        if result["bitmap_shader_compiled"] or result["sdf_fonts"] != [-1] * 6:
            raise RuntimeError("Ordinary bitmap draws unexpectedly used a font shader or SDF")
        checks = result["layout_checks"]
        if len(checks) != 6 or not all(row["local_surface_layout_consistent"]
                and row["sdf_rendered"] and row["state_restored"]
                and abs(row["sdf_size"] - row["expected_sdf_size"])
                    <= max(1, row["expected_sdf_size"]) * 0.000001 for row in checks):
            raise RuntimeError("Native layout or SDF compatibility check failed")
    if "container_checks" in result and not all(row["blend_restored"] and row["filter_restored"]
            and row["shader_restored"] for row in result["container_checks"]):
        raise RuntimeError("UI container state restoration failed")


def prepare_candidate(isolated: Path, output: Path, font: Path, language: str) -> str:
    """Override only the isolated package and create metadata controls for the runner."""
    from fontTools.ttLib import TTFont
    from tools.game.profiles import calculate_profile
    from tools.game.languages import config_key, font_policy

    game = game_directory(require_data=True)
    reference = json.loads((game / "ZS_vanilla/gamedata/languages.json").read_text(
        encoding="utf-8-sig"))["data"]["languages"]["english"]
    config_path = isolated / "mods/BetterFonts/font-config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    selected = config["default"] if config_key(language) == "default" else config["languages"][language]
    folder = isolated / "mods/BetterFonts/fonts/conversion-probe"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / font.name
    shutil.copy2(font, target)
    relative = target.relative_to(isolated).as_posix()
    _, script = font_policy(language)
    profile = calculate_profile(game, reference, font, relative, script)
    selected.update(profile)
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "candidate-profile.json").write_text(json.dumps(
        {**profile, "language": language, "metrics_mode": script}, indent=2), encoding="utf-8")
    controls = [{"kind": "unchanged", "path": relative}]
    for kind in ("win", "hhea", "typo"):
        path = folder / f"control-{kind}.ttf"
        with TTFont(font, recalcTimestamp=False) as control:
            # Unique names avoid any platform-level family cache aliasing.
            for name_id in (1, 3, 4, 6, 16):
                control["name"].setName(f"BFConversion-{kind}", name_id, 3, 1, 0x409)
            if kind == "win":
                control["OS/2"].usWinAscent, control["OS/2"].usWinDescent = 2200, 1100
            elif kind == "hhea":
                control["hhea"].ascent, control["hhea"].descent, control["hhea"].lineGap = 1500, -500, 200
            else:
                control["OS/2"].version = max(4, control["OS/2"].version)
                control["OS/2"].fsSelection |= 1 << 7
                control["OS/2"].sTypoAscender = 900
                control["OS/2"].sTypoDescender = -300
                control["OS/2"].sTypoLineGap = 100
            control.save(path)
        controls.append({"kind": kind, "path": path.relative_to(isolated).as_posix()})
    (output / "control-fonts.json").write_text(json.dumps(controls, indent=2), encoding="utf-8")
    return ("\nglobal.bf_conversion_reference = " + json.dumps(reference["font"]) + ";\n"
            + "global.bf_conversion_reference_sizes = " + json.dumps(reference["font_sizes"]) + ";\n"
            + "global.bf_conversion_controls = json_parse(" + json.dumps(json.dumps(controls)) + ");\n")


def run(isolated: Path, output: Path, language: str, font: Path | None = None,
        routing: bool = False, glyph_baselines: bool = False,
        runtime_source: Path | None = None, inventory_currency: bool = False) -> None:
    game = game_directory(require_data=True).resolve()
    isolated, output = isolated.resolve(), output.resolve()
    if isolated == game or isolated.is_relative_to(ROOT) or output.is_relative_to(isolated):
        raise ValueError("Use a prepared external game copy and a separate output directory")
    if runtime_source is not None:
        runtime_source = runtime_source.resolve()
        if not runtime_source.is_file() or runtime_source.is_relative_to(isolated):
            raise ValueError("The runtime comparison source must be a separate readable GML file")
    config = (isolated / "GMLoader.ini").read_text(encoding="utf-8-sig")
    if "CheckHash=true" not in config or "AutoGameStart=false" not in config:
        raise ValueError("Require hash checking and disabled automatic game launch")
    import hashlib
    with (isolated / "backup.win").open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    expected = json.loads((ROOT / "research/inputs.json").read_text())["data_win"]["sha256"]
    if actual != expected or running_games():
        raise ValueError("Require a matching original and no running game")
    output.mkdir(parents=True, exist_ok=True)
    player = Path(os.environ["LOCALAPPDATA"]) / "ZERO_Sievert"
    process = None
    originals = {p: p.read_bytes() for phase in ("post", "after")
                 for p in (isolated / "mods/csx" / phase).glob("*.csx")}
    hook = isolated / "mods/csx/post/zz_bitmap_probe.csx"
    if hook.exists():
        raise ValueError("Probe hook already exists")
    with tempfile.TemporaryDirectory(prefix="bf-sampling-player-", dir=output) as temp:
        backup = Path(temp) / "player"
        shutil.copytree(player, backup)
        before = hashes(player)
        status = {"started_utc": datetime.now(timezone.utc).isoformat(),
                  "probe": "inventory-currency" if inventory_currency else "glyph-baselines" if glyph_baselines else "language" if routing else "sampling",
                  "language": language, "state": "running", "player_files": len(before)}
        try:
            clear_crash(player)
            clear_crash(output)
            shutil.copytree(ROOT / "dist/better-fonts/mods", isolated / "mods", dirs_exist_ok=True)
            candidate_globals = prepare_candidate(isolated, output, font.resolve(), language) if font else ""
            if glyph_baselines:
                from analyze_glyph_baselines import prepare_assets
                candidate_globals += prepare_assets(isolated, output, language)
            runtime = isolated / "mods/BetterFonts/runtime.gml"
            if runtime_source is not None:
                runtime.write_bytes(runtime_source.read_bytes())
            source = runtime.read_text()
            status["runtime_sha256"] = hashlib.sha256(runtime.read_bytes()).hexdigest()
            if inventory_currency:
                import re
                inventory_source = Path(__file__).with_name("inventory_currency_probe.gml").read_text(encoding="utf-8")
                tap_start = inventory_source.index("function bf_inventory_native_draw(")
                tap_end = inventory_source.index("\nfunction bf_inventory_after_draw()", tap_start)
                native_tap = inventory_source[tap_start:tap_end]
                start = source.index("function bf_draw_text_ext_transformed_color(")
                end = source.index("\nfunction bf_draw_text(", start)
                body = re.sub(r"(?<![\w])draw_text_ext_transformed_color\(",
                              "bf_inventory_native_draw(", source[start:end])
                source = source[:start] + body + source[end:]
                source += "\n" + native_tap + "\n"
            needle = "_sample && shader_is_compiled(shd_better_fonts_bitmap)"
            condition = "(!variable_global_exists(\"bf_bitmap_probe_area\") || global.bf_bitmap_probe_area)"
            if source.count(needle) == 1:
                source = source.replace(needle, "_sample && " + condition + " && shader_is_compiled(shd_better_fonts_bitmap)")
            elif source.count("var _render = _sample ? bf_bitmap_font") == 1:
                source = source.replace("var _render = _sample ? bf_bitmap_font",
                    "var _render = _sample && " + condition + " ? bf_bitmap_font")
            else:
                raise ValueError("Sampling performance instrumentation no longer matches runtime.gml")
            runtime.write_text(source)
            if "function bf_bitmap_font(" in source:
                source = source.replace("var _font = font_add(_name, _size, _bold, _italic, _first, _last);",
                    "global.bf_native_allocations++;\n    var _font = font_add(_name, _size, _bold, _italic, _first, _last);")
                source += "\nglobal.bf_native_allocations = 0;\n"
                runtime.write_text(source)
            shutil.copytree(game / "GameSpecificData", isolated / "GameSpecificData", dirs_exist_ok=True)
            for path in originals:
                if path.name not in ("better_fonts.csx", "SanityCheck.csx"):
                    path.write_text("// Disabled during the sampling probe.\n")
            hook.write_bytes(Path(__file__).with_name(
                "inventory_currency_probe.csx" if inventory_currency else "language_probe.csx" if routing else "text_sampling_probe.csx").read_bytes()
                + b"\n" + capture_script().encode("utf-8"))
            probe = output / "probe.gml"
            policy = "target_pixels" if "function bf_texfilter(" in source else "legacy"
            probe_source = Path(__file__).with_name(
                "inventory_currency_probe.gml" if inventory_currency else "glyph_baseline_probe.gml" if glyph_baselines else
                "language_probe.gml" if routing else "text_sampling_probe.gml").read_text(encoding="utf-8")
            if inventory_currency:
                probe_source = probe_source.replace(native_tap, "")
            if font and not inventory_currency:
                if probe_source.count("bf_bitmap_layout_checks();") != 1:
                    raise ValueError("Candidate conversion hook no longer matches")
                probe_source = probe_source.replace("bf_bitmap_layout_checks();",
                    "bf_bitmap_layout_checks();\n            bf_font_conversion_probe();")
                probe_source += Path(__file__).with_name("font_conversion_probe.gml").read_text(encoding="utf-8")
            probe.write_text(probe_source
                + "\nglobal.bf_bitmap_probe_language = " + json.dumps(language) + ";\n"
                + "global.bf_bitmap_probe_policy = " + json.dumps(policy) + ";\n"
                + candidate_globals, encoding="utf-8")
            os.environ["ZS_LANGUAGE_PROBE_GML" if routing else "ZS_OUTLINE_PROBE_GML"] = str(probe)
            os.environ.pop("ZS_OUTLINE_PROBE_BUNKER", None)
            try:
                log = run_gmloader(isolated)
                (output / "compile.log").write_text(log, encoding="utf-8")
            finally:
                if (isolated / "GMLoader.log").is_file():
                    shutil.copy2(isolated / "GMLoader.log", output / "GMLoader.log")
            if running_games():
                raise ValueError("A game started during compilation; probe launch cancelled")
            prefix = "bf-language-" if routing else "bf-bitmap-"
            (player / (prefix + "result.json")).unlink(missing_ok=True)
            env = os.environ.copy()
            env.update(SteamAppId="1782120", SteamGameId="1782120")
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = subprocess.SW_HIDE
            with (output / "runner-console.log").open("wb") as console:
                process = subprocess.Popen([str(isolated / "ZERO Sievert.exe")], cwd=isolated,
                                           env=env, startupinfo=startup,
                                           stdout=console, stderr=subprocess.STDOUT)
                print(f"Sampling probe PID {process.pid}", flush=True)
                returncode = process.wait(timeout=120)
                check_exit(player, returncode)
            result = json.loads((player / (prefix + "result.json")).read_text())
            if inventory_currency:
                if result.get("error") or not result.get("completed") or not result.get("samples"):
                    raise RuntimeError("Actual inventory currency capture failed: " + str(result))
                print(f"Captured actual inventory UiText: {len(result['samples'])} draws", flush=True)
            elif glyph_baselines:
                if "error" in result or not result.get("completed") or not result.get("rows"):
                    raise RuntimeError("Glyph baseline probe failed: " + str(result))
                print(f"Captured {len(result['rows'])} glyph baseline rows", flush=True)
            elif routing:
                from tools.game.languages import config_key
                config = json.loads((isolated / "mods/BetterFonts/font-config.json").read_text())
                profiles = {**config["languages"], "default": config["default"]}
                if not result["empty_profile"] or len(result["samples"]) != 8:
                    raise RuntimeError("Language routing probe did not complete")
                for sample in result["samples"]:
                    if (sample["configuration"] != config_key(sample["language"])
                            or len(sample["rows"]) != 6
                            or not all(profiles[config_key(sample["language"])]["font"].replace("\\", "/")
                                       == row["path"].replace("\\", "/") for row in sample["rows"])):
                        raise RuntimeError("Fixed language routing mismatch: " + sample["language"])
                print("Fixed routing and six font handles passed for eight language IDs", flush=True)
            else:
                validate(result)
                print(json.dumps({"language": result["language"],
                "native": result["native"], "menu_samples": len(result["menu"]),
                "bitmap_shader_compiled": result["bitmap_shader_compiled"],
                "sdf_fonts": result["sdf_fonts"]}, ensure_ascii=False), flush=True)
            status["state"] = "passed"
        except Exception as error:
            status.update(state="failed", error_type=type(error).__name__, error=str(error))
            raise
        finally:
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()
            # Only the probe's own outputs and the captured local player files.
            for file in player.glob("bf-language-*" if routing else "bf-bitmap-*"):
                if file.is_file():
                    shutil.copy2(file, output / file.name)
            copy_crash(player, output)
            for file in player.rglob("*"):
                if file.is_file() and file.relative_to(player).as_posix() not in before:
                    if not file.resolve().is_relative_to(player.resolve()):
                        raise ValueError("Player cleanup escaped the save directory")
                    file.unlink()
            shutil.copytree(backup, player, dirs_exist_ok=True)
            status["player_restored_sha256"] = hashes(player) == before
            status["finished_utc"] = datetime.now(timezone.utc).isoformat()
            if process is not None:
                status["runner_exit_code"] = process.poll()
            (output / "run-status.json").write_text(json.dumps(status, ensure_ascii=False, indent=2)
                                                   + "\n", encoding="utf-8")
            hook.unlink(missing_ok=True)
            for path, content in originals.items():
                path.write_bytes(content)
            shutil.copy2(ROOT / "src/runtime.gml", isolated / "mods/BetterFonts/runtime.gml")
            if not status["player_restored_sha256"]:
                raise RuntimeError("Player restoration failed hash verification")
            print(f"Restored and SHA256-verified {len(before)} player files", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isolated-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--language-id", default="chinese_simplified")
    parser.add_argument("--font", type=Path, help="local TTF; overrides the isolated package only and enables conversion checks")
    parser.add_argument("--routing", action="store_true", help="check the fixed language policy instead of sampling")
    parser.add_argument("--glyph-baselines", action="store_true",
                        help="compare source, merged and control glyphs instead of sampling")
    parser.add_argument("--runtime-source", type=Path,
                        help="test-only runtime.gml override for isolated before/after comparisons")
    parser.add_argument("--inventory-currency", action="store_true",
                        help="load saved slot 1 and capture the actual inventory UiText draw path")
    args = parser.parse_args()
    if args.routing and args.font:
        parser.error("--routing uses the production profiles; omit --font")
    if args.glyph_baselines and (args.routing or args.font):
        parser.error("--glyph-baselines supplies its own source/control fonts")
    if args.inventory_currency and (args.routing or args.glyph_baselines):
        parser.error("--inventory-currency uses the actual saved inventory")
    run(args.isolated_dir, args.output, args.language_id, args.font, args.routing,
        args.glyph_baselines, args.runtime_source, args.inventory_currency)

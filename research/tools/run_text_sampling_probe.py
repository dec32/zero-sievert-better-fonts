"""Run bitmap/surface checks in a prepared external game copy, restoring player files.

Requires the production build, a matching backup.win, AutoGameStart=false and
CheckHash=true. Never runs a save. Refuses to coexist with another game process.
Example: research/.venv/Scripts/python.exe research/tools/run_text_sampling_probe.py
  --isolated-dir C:/external/game-copy --output .cache/text-sampling-runtime
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from game_paths import game_directory
from gmloader import run_gmloader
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


def run(isolated: Path, output: Path, language: str) -> None:
    game = game_directory(require_data=True).resolve()
    isolated, output = isolated.resolve(), output.resolve()
    if isolated == game or isolated.is_relative_to(ROOT) or output.is_relative_to(isolated):
        raise ValueError("Use a prepared external game copy and a separate output directory")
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
        try:
            shutil.copytree(ROOT / "dist/better-fonts/mods", isolated / "mods", dirs_exist_ok=True)
            runtime = isolated / "mods/BetterFonts/runtime.gml"
            source = runtime.read_text()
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
            hook.write_bytes(Path(__file__).with_name("text_sampling_probe.csx").read_bytes())
            probe = output / "probe.gml"
            policy = "target_pixels" if "function bf_texfilter(" in source else "legacy"
            probe.write_text(Path(__file__).with_name("text_sampling_probe.gml").read_text()
                + "\nglobal.bf_bitmap_probe_language = " + json.dumps(language) + ";\n"
                + "global.bf_bitmap_probe_policy = " + json.dumps(policy) + ";\n", encoding="utf-8")
            os.environ["ZS_OUTLINE_PROBE_GML"] = str(probe)
            os.environ.pop("ZS_OUTLINE_PROBE_BUNKER", None)
            try:
                log = run_gmloader(isolated)
                (output / "compile.log").write_text(log, encoding="utf-8")
            finally:
                if (isolated / "GMLoader.log").is_file():
                    shutil.copy2(isolated / "GMLoader.log", output / "GMLoader.log")
            if running_games():
                raise ValueError("A game started during compilation; probe launch cancelled")
            (player / "bf-bitmap-result.json").unlink(missing_ok=True)
            env = os.environ.copy()
            env.update(SteamAppId="1782120", SteamGameId="1782120")
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = subprocess.SW_HIDE
            process = subprocess.Popen([str(isolated / "ZERO Sievert.exe")], cwd=isolated,
                                       env=env, startupinfo=startup)
            print(f"Sampling probe PID {process.pid}", flush=True)
            if process.wait(timeout=120) != 0:
                raise RuntimeError("Isolated runner did not exit normally")
            result = json.loads((player / "bf-bitmap-result.json").read_text())
            validate(result)
            print(json.dumps({"language": result["language"],
                "native": result["native"], "menu_samples": len(result["menu"]),
                "bitmap_shader_compiled": result["bitmap_shader_compiled"],
                "sdf_fonts": result["sdf_fonts"]}, ensure_ascii=False), flush=True)
        finally:
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()
            # Only the probe's own outputs and the captured local player files.
            for file in player.glob("bf-bitmap-*"):
                if file.is_file():
                    shutil.copy2(file, output / file.name)
            for file in player.rglob("*"):
                if file.is_file() and file.relative_to(player).as_posix() not in before:
                    if not file.resolve().is_relative_to(player.resolve()):
                        raise ValueError("Player cleanup escaped the save directory")
                    file.unlink()
            shutil.copytree(backup, player, dirs_exist_ok=True)
            if hashes(player) != before:
                raise RuntimeError("Player restoration failed hash verification")
            hook.unlink(missing_ok=True)
            for path, content in originals.items():
                path.write_bytes(content)
            shutil.copy2(ROOT / "src/runtime.gml", isolated / "mods/BetterFonts/runtime.gml")
            print(f"Restored and SHA256-verified {len(before)} player files", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isolated-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--language-id", default="chinese_simplified")
    args = parser.parse_args()
    run(args.isolated_dir, args.output, args.language_id)

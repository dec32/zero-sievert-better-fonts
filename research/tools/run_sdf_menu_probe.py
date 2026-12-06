"""Time a menu in an external copy; optionally reproduce the historical all-SDF route."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from game_paths import game_directory  # noqa: E402
from gmloader import run_gmloader  # noqa: E402
from probe_errors import capture_script, check_exit, clear_crash, copy_crash  # noqa: E402


def instrument(source: str, language: str, all_text_sdf: bool = False) -> str:
    def replace(old: str, new: str) -> None:
        nonlocal source
        if source.count(old) != 1:
            raise ValueError("Performance instrumentation no longer matches runtime.gml: " + old)
        source = source.replace(old, new, 1)

    replace("global.better_fonts_config = _config;", """global.better_fonts_config = _config;
    global.bf_perf = { frame: 0, page: 0, rows: [], creates: [], draws: 0, draw_us: 0,
        counts: array_create(6, 0), times: array_create(6, 0), gui1920: 0, gui480: 0,
        start: 0, language: """ + json.dumps(language) + " };")
    replace("font_texture_page_size = max(_old_page_size, _page_size);\n    _font = font_add", """font_texture_page_size = max(_old_page_size,
        (global.bf_perf.page < 0) ? _page_size : global.bf_perf.page);
    var _effective_page = font_texture_page_size;
    var _create_start = get_timer();
    _font = font_add""")
    replace("global.better_fonts_outline_fonts[_slot] = _font;", """array_push(global.bf_perf.creates, {
        frame: global.bf_perf.frame, slot: _slot, original_limit: _old_page_size,
        page: _effective_page, creation_us: get_timer() - _create_start,
        size: _raster_size});
    global.better_fonts_outline_fonts[_slot] = _font;""")
    replace("var _slot = bf_text_slot();\n    if (_slot < 0 || _xscale", """var _perf_start = get_timer();
    var _slot = bf_text_slot();
    if (_slot < 0 || _xscale""")
    replace("gpu_set_texfilter(_filter);\n    return true;", """gpu_set_texfilter(_filter);
    var _elapsed = get_timer() - _perf_start;
    global.bf_perf.draws++;
    global.bf_perf.draw_us += _elapsed;
    global.bf_perf.counts[_slot]++;
    global.bf_perf.times[_slot] += _elapsed;
    if (display_get_gui_width() == 1920) global.bf_perf.gui1920++;
    if (display_get_gui_width() == 480) global.bf_perf.gui480++;
    return true;""")
    if all_text_sdf:
        replace("function bf_draw_text_ext_transformed_color(_x, _y, _text, _sep, _width,\n"
                "        _xscale, _yscale, _angle, _c1, _c2, _c3, _c4, _alpha) {",
                "function bf_draw_text_ext_transformed_color(_x, _y, _text, _sep, _width,\n"
                "        _xscale, _yscale, _angle, _c1, _c2, _c3, _c4, _alpha) {\n"
                "    if (bf_try_draw_sdf(_x, _y, _text, _sep, _width, _xscale, _yscale, _angle,\n"
                "        _c1, _c2, _c3, _c4, _alpha, c_black, 0, 0)) return;")
    return source


def hashes(directory: Path) -> dict:
    return {p.relative_to(directory).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in directory.rglob("*") if p.is_file()}


def run(isolated: Path, output: Path, language: str, all_text_sdf: bool = False) -> None:
    game = game_directory(require_data=True)
    isolated, output = isolated.resolve(), output.resolve()
    if isolated == game.resolve() or isolated.is_relative_to(ROOT):
        raise ValueError("Use a prepared external game copy, not the installation or repository")
    if output.is_relative_to(isolated):
        raise ValueError("Keep probe results outside the isolated game directory")
    config = (isolated / "GMLoader.ini").read_text()
    if "CheckHash=true" not in config or "AutoGameStart=false" not in config:
        raise ValueError("Require CheckHash=true and AutoGameStart=false")
    original = isolated / "backup.win"
    expected = json.loads((ROOT / "research/inputs.json").read_text())["data_win"]["sha256"]
    with original.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Original backup.win does not match the research input")
    output.mkdir(parents=True, exist_ok=True)
    player = Path(os.environ["LOCALAPPDATA"]) / "ZERO_Sievert"
    result = player / "bf-sdf-perf-result.json"
    process = None
    hook = isolated / "mods/csx/after/zz_verify.csx"
    hook_source = hook.read_bytes() if hook.exists() else None
    with tempfile.TemporaryDirectory(prefix="bf-sdf-menu-player-") as temporary:
        backup = Path(temporary) / "player"
        shutil.copytree(player, backup)
        before = hashes(player)
        try:
            clear_crash(player)
            clear_crash(output)
            shutil.copytree(ROOT / "dist/better-fonts/mods", isolated / "mods", dirs_exist_ok=True)
            shutil.copytree(game / "GameSpecificData", isolated / "GameSpecificData", dirs_exist_ok=True)
            (isolated / "mods/BetterFonts/runtime.gml").write_text(
                instrument((ROOT / "src/runtime.gml").read_text(), language, all_text_sdf))
            (isolated / "mods/csx/post/better_fonts.csx").write_text(
                (ROOT / "src/better_fonts.csx").read_text() + "\n"
                + Path(__file__).with_name("sdf_menu_probe.csx").read_text()
                + "\n" + capture_script())
            if hook_source is not None:
                hook.write_text('// Disabled only during the test-only runtime probe.\n')
            os.environ["ZS_SDF_PERF_PROBE_GML"] = str(Path(__file__).with_name("sdf_menu_probe.gml"))
            log = run_gmloader(isolated)
            (output / "compile.log").write_text(log)
            if "[sdf-perf] performance hooks installed" not in log:
                raise RuntimeError("Performance hook did not compile")
            result.unlink(missing_ok=True)
            env = os.environ.copy()
            env.update(SteamAppId="1782120", SteamGameId="1782120")
            with (output / "runner-console.log").open("wb") as console:
                process = subprocess.Popen([str(isolated / "ZERO Sievert.exe")], cwd=isolated,
                                           env=env, stdout=console, stderr=subprocess.STDOUT)
                print(f"Started isolated menu probe, PID {process.pid}", flush=True)
                check_exit(player, process.wait(timeout=180))
            report = json.loads(result.read_text())
            if len(report["rows"]) != 120:
                raise RuntimeError("Menu probe did not complete all timing stages")
        finally:
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()
            copy_crash(player, output)
            for name in ("bf-sdf-perf-result.json", "bf-sdf-perf-baseline.png", "bf-sdf-perf-fixed.png"):
                if (player / name).exists():
                    shutil.copy2(player / name, output / name)
            for file in player.rglob("*"):
                if file.is_file() and file.relative_to(player).as_posix() not in before:
                    if not file.resolve().is_relative_to(player.resolve()):
                        raise ValueError("Player cleanup path escaped the save directory")
                    file.unlink()
            shutil.copytree(backup, player, dirs_exist_ok=True)
            if hashes(player) != before:
                raise RuntimeError("Player-file restoration differs from the backup")
            shutil.copy2(ROOT / "src/better_fonts.csx", isolated / "mods/csx/post/better_fonts.csx")
            shutil.copy2(ROOT / "src/runtime.gml", isolated / "mods/BetterFonts/runtime.gml")
            if hook_source is not None:
                hook.write_bytes(hook_source)
            print(f"Restored and verified {len(before)} player files; results: {output}", flush=True)
    # Remove test CODE from the isolated data as well as from its input scripts.
    (output / "clean-compile.log").write_text(run_gmloader(isolated))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isolated-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--language-id", default="chinese_simplified")
    parser.add_argument("--all-text-sdf", action="store_true",
                        help="test-only: restore the former ordinary-text SDF route for comparison")
    args = parser.parse_args()
    run(args.isolated_dir, args.output, args.language_id, args.all_text_sdf)

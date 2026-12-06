"""Compile and run the AI regression in an already prepared external game copy.

Requires Windows, GMLoader, original backup.win, complete game resources, and
a built dist/better-fonts. Close the game first. Player files are restored.
"""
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
from probe_errors import capture_script, check_exit, clear_crash, copy_crash


def run(isolated):
    isolated = isolated.resolve()
    if isolated == game_directory(require_data=True).resolve() or isolated.is_relative_to(ROOT):
        raise ValueError("Use an external isolated game copy, not the installed game or repository")
    ini = isolated / "GMLoader.ini"
    settings = ini.read_text()
    if "AutoGameStart=false" not in settings or "CheckHash=true" not in settings:
        raise ValueError("Require AutoGameStart=false and CheckHash=true in the isolated copy")
    if not (isolated / "backup.win").is_file():
        raise ValueError("Prepare a matching original backup.win in the isolated copy")
    player = Path(os.environ["LOCALAPPDATA"]) / "ZERO_Sievert"
    result = player / "bf-ai-until-result.json"
    with tempfile.TemporaryDirectory(prefix="bf-ai-player-backup-") as temp:
        backup = Path(temp) / "player"
        shutil.copytree(player, backup)
        process = None
        try:
            result.unlink(missing_ok=True)
            clear_crash(player)
            clear_crash(isolated)
            shutil.copytree(ROOT / "dist/better-fonts/mods", isolated / "mods", dirs_exist_ok=True)
            post = isolated / "mods/csx/post/better_fonts.csx"
            post.write_text((ROOT / "src/better_fonts.csx").read_text()
                            + "\n" + Path(__file__).with_name("ai_until_probe.csx").read_text()
                            + "\n" + capture_script())
            env = os.environ.copy()
            env["ZS_AI_UNTIL_PROBE_GML"] = str(Path(__file__).with_name("ai_until_probe.gml"))
            compiled = subprocess.run([str(isolated / "GMLoader.exe")], cwd=isolated,
                                      env=env, capture_output=True, text=True, timeout=60)
            log = compiled.stdout + compiled.stderr
            (isolated / "ai-until-compile.txt").write_text(log)
            # The loader's final Console.ReadKey fails with redirected stdin;
            # require the actual successful compilation stages instead.
            if ("[ERR]" in log.split("Press any key to close")[0]
                    or "[ai-until-probe] runtime regression hooks installed" not in log
                    or "Finished executing 'better_fonts.csx'" not in log
                    or "Game Data has been recompiled" not in log):
                raise RuntimeError("Compilation failed; see ai-until-compile.txt")
            env.update(SteamAppId="1782120", SteamGameId="1782120")
            with (isolated / "runner-console.log").open("wb") as console:
                process = subprocess.Popen([str(isolated / "ZERO Sievert.exe")], cwd=isolated,
                                           env=env, stdout=console, stderr=subprocess.STDOUT)
                check_exit(player, process.wait(timeout=45))
            report = json.loads(result.read_text())
            (isolated / "ai-until-result.json").write_text(json.dumps(report, indent=2))
            if not report.get("passed") or report.get("checks") != 10:
                raise AssertionError(report)
            print(json.dumps(report))
        finally:
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()
            copy_crash(player, isolated)
            # Only files created during this no-save menu probe are removed.
            for file in player.rglob("*"):
                if file.is_file() and not (backup / file.relative_to(player)).exists():
                    file.unlink()
            shutil.copytree(backup, player, dirs_exist_ok=True)
            # The directory remains test data until rebuilt; remove the hook.
            shutil.copy2(ROOT / "src/better_fonts.csx", isolated / "mods/csx/post/better_fonts.csx")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isolated-dir", required=True, type=Path)
    run(parser.parse_args().isolated_dir)

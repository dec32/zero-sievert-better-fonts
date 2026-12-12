"""Probe installed GMLoader against native/VM inputs in managed disposable copies.

Run with research/.venv/Scripts/python.exe research/tools/probe_gmloader_distributions.py
Requires Windows, pwsh, the installed loader and an existing dist/better-fonts payload.
Matched-hash cases are format diagnostics, not declarations of version support.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime

from workspace import experiment, sandbox as new_sandbox, copy_file

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.game.paths import game_directory
from tools.game.gmloader import installation_game_directory, loader_directory
from loader_sandbox import prepare, use_backup



def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def xxhash(loader, path):
    def quote(value):
        return "'" + str(value).replace("'", "''") + "'"
    library = next((p for p in (loader / "Standart.Hash.xxHash.dll", loader / "mods/lib/Standart.Hash.xxHash.dll") if p.is_file()), None)
    if library is None:
        raise FileNotFoundError("Loader xxHash dependency not found")
    command = (
        "[void][Reflection.Assembly]::LoadFrom(" + quote(library) + "); "
        "$stream=[IO.File]::OpenRead(" + quote(path) + "); "
        "try { [Standart.Hash.xxHash.xxHash64]::ComputeHash($stream,8192,0) } finally { $stream.Dispose() }"
    )
    result = subprocess.run(["pwsh", "-NoProfile", "-Command", command],
                            capture_output=True, text=True, check=True)
    return result.stdout.strip()


@experiment
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir")
    args = parser.parse_args()
    game = installation_game_directory(game_directory(args.game_dir))
    loader = loader_directory(game)
    package = ROOT / "dist/better-fonts"
    report_dir = ROOT / "research/.cache/gmloader-distributions" / datetime.now().strftime("%Y%m%d-%H%M%S")
    report_dir.mkdir(parents=True)
    originals = {"native": game / "data.win",
                 "vm": next(p for p in (game / "VM/backup.win", game / "VM/data.win") if p.is_file())}
    hashes = {kind: {"sha256": sha(path), "xxhash64": xxhash(loader, path)}
              for kind, path in originals.items()}
    report = {"date": datetime.now().isoformat(), "loader_sha256": sha(loader / "GMLoader.dll"),
              "modlib_sha256": sha(next(p for p in (loader / "UndertaleModLib.dll", loader / "mods/lib/UndertaleModLib.dll") if p.is_file())),
              "package_entry_sha256": sha(package / "mods/csx/post/better_fonts.csx"),
              "originals": hashes, "game_launched": False, "cases": []}
    for kind, matched in [("native", False), ("vm", False), ("native", True), ("vm", True)]:
        name = kind + ("-matched-hash-diagnostic" if matched else "-installed-hash")
        workspace = new_sandbox("distribution-probe")
        sandbox = workspace.path
        prepare(game, package, sandbox, originals[kind], loader=loader, seed_data=True)
        ini = sandbox / "GMLoader.ini"
        config = ini.read_text(encoding="utf-8")
        if kind == "vm":
            (sandbox / "VM").mkdir()
            (sandbox / "data.win").rename(sandbox / "VM/data.win")
            copy_file(originals["native"], sandbox / "data.win")
            for key, value in {"GameData": "VM/data.win"}.items():
                config = re.sub(r"(?m)^" + key + r"=.*$", key + "=" + value, config)
        if matched:
            config = re.sub(r"(?m)^SupportedDataHash=.*$", "SupportedDataHash=" + hashes[kind]["xxhash64"], config)
        ini.write_text(config, encoding="utf-8")
        target = sandbox / ("VM/data.win" if kind == "vm" else "data.win")
        before = sha(target)
        print("Running " + name + " in " + str(sandbox), flush=True)
        try:
            process = subprocess.run([str(sandbox / "GMLoader.exe")], cwd=sandbox,
                                     stdin=subprocess.DEVNULL, capture_output=True,
                                     text=True, encoding="utf-8", errors="replace", timeout=90)
            output = process.stdout + "\n" + process.stderr
            code = process.returncode
        except subprocess.TimeoutExpired as error:
            output = str(error)
            code = "timeout"
        (report_dir / (name + ".console.log")).write_text(output, encoding="utf-8")
        if (sandbox / "GMLoader.log").exists():
            copy_file(sandbox / "GMLoader.log", report_dir / (name + ".loader.log"))
        case = {"name": name, "sandbox": str(sandbox), "exit_code": code,
                "config": config, "input_sha256": before, "output_sha256": sha(target),
                "root_untouched": sha(sandbox / "data.win") == hashes["native"]["sha256"] if kind == "vm" else None,
                "backup_created": (sandbox / ("VM/backup.win" if kind == "vm" else "backup.win")).exists(),
                "log": str(report_dir / (name + ".console.log"))}
        report["cases"].append(case)
        (report_dir / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in case.items() if k != "config"}), flush=True)
        workspace.close()
    report["live_inputs_unchanged"] = {kind: sha(path) == hashes[kind]["sha256"] for kind, path in originals.items()}
    (report_dir / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Report: " + str(report_dir), flush=True)


if __name__ == "__main__":
    main()

"""Run the real GMLoader in a disposable copy; never launch or install the game."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime
from pathlib import Path, PureWindowsPath

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.game.paths import game_directory
from tools.game.gmloader import run_gmloader


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def isolated_config(source: str) -> str:
    overrides = {
        "AutoGameStart": "false", "AutoDeleteBackup": "false", "CheckHash": "true",
        "ConvertMode": "false", "ProcessIsolatedMods": "false",
        "GameExecutable": "__game_launch_disabled__.exe",
        "GameData": "data.win", "BackupData": "backup.win", "ModsDirectory": "mods",
        "ImportPreCSX": "mods/csx/pre", "ImportBuiltinCSX": "mods/csx/builtin",
        "ImportPostCSX": "mods/csx/post", "ImportAfterCSX": "mods/csx/after",
    }
    for key, value in overrides.items():
        source, count = re.subn(r"(?m)^\s*" + key + r"\s*=.*$", key + "=" + value, source)
        if count != 1:
            raise ValueError(f"Expected exactly one GMLoader setting: {key}")
    for key, value in re.findall(r"(?m)^\s*([A-Za-z_][A-Za-z_0-9]*)\s*=([^\r\n]*)", source):
        if key.lower().endswith(("path", "directory", "csx", "data", "executable")):
            value = value.split(";", 1)[0].strip()
            path = PureWindowsPath(value)
            if path.drive or path.root or ".." in path.parts or any(c in value for c in "%$"):
                raise ValueError(f"External/config-expanded path forbidden in sandbox: {key}")
    return source


def prepare(game: Path, package: Path, sandbox: Path, original: Path) -> None:
    for file in game.iterdir():
        if file.is_file() and (file.suffix.lower() == ".dll" or file.name in {
            "GMLoader.exe", "GMLoader.deps.json", "GMLoader.runtimeconfig.json", "GMLoader.ini"
        }):
            shutil.copy2(file, sandbox / file.name)
    # Definitions affect the decompiler's source text (e.g. #RRGGBB colours and
    # named constants). Omitting them tests a different pipeline from installation.
    for relative in ("GameSpecificData", "mods/lib", "mods/csx/builtin"):
        shutil.copytree(game / relative, sandbox / relative)
    # These are ZERO Sievert loader support files, not third-party installed mods.
    for relative in ("mods/csx/after/SanityCheck.csx", "mods/code/gml_GlobalScript_trace_error.gml",
                     "mods/code/gml_GlobalScript___SplatError.gml",
                     "mods/config/code_patch/1_Skip mods check.yaml"):
        target = sandbox / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(game / relative, target)
    for phase in ("pre", "post"):
        (sandbox / "mods/csx" / phase).mkdir(parents=True, exist_ok=True)
    ini = sandbox / "GMLoader.ini"
    ini.write_text(isolated_config(ini.read_text(encoding="utf-8-sig")), encoding="utf-8")
    # Test the release payload without copying any game executable or save data.
    if not (package / "mods/csx/post/better_fonts.csx").is_file():
        raise ValueError("Build the release package before running the integration check")
    shutil.copytree(package / "mods", sandbox / "mods", dirs_exist_ok=True)
    shutil.copy2(original, sandbox / "data.win")


def run(game: Path, package: Path, keep: bool = False) -> dict:
    game, package = game.resolve(), package.resolve()
    expected = json.loads((ROOT / "research/inputs.json").read_text())["data_win"]["sha256"]
    original = game / "backup.win"
    if not original.is_file() or digest(original) != expected:
        raise ValueError("Require a matching original backup.win; never test a patched data.win")
    if not shutil.which("pwsh"):
        raise ValueError("PowerShell is required to re-read and verify the serialized output")
    report_dir = ROOT / ".cache/gmloader-tests" / (datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8])
    report_dir.mkdir(parents=True)
    sandbox = Path(tempfile.mkdtemp(prefix="bf-gmloader-check-")).resolve()
    # Verify the actual recursive-cleanup target before creating or deleting data.
    if sandbox.parent != Path(tempfile.gettempdir()).resolve() or not sandbox.name.startswith("bf-gmloader-check-"):
        raise ValueError("Unexpected sandbox location")
    report = {"passed": False, "original_sha256": expected, "sandbox": str(sandbox),
              "reports": str(report_dir), "cases": [], "game_launched": False}
    succeeded = False
    try:
        prepare(game, package, sandbox, original)
        report["loader_sha256"] = digest(sandbox / "GMLoader.dll")
        report["entry_sha256"] = digest(package / "mods/csx/post/better_fonts.csx")
        report["definition_files"] = {
            file.relative_to(sandbox / "GameSpecificData").as_posix(): digest(file)
            for file in sorted((sandbox / "GameSpecificData").rglob("*")) if file.is_file()
        }
        for case in ("standard", "color-alias"):
            alias = sandbox / "mods/csx/post/00_color_alias_fixture.csx"
            if case == "color-alias":
                alias.write_text('''foreach (var function in Data.Functions) {
    if (function.Name.Content == "draw_set_colour")
        function.Name = Data.Strings.MakeString("draw_set_color");
}
Log.Information("[gmloader-test] color alias fixture applied");
''')
            else:
                alias.unlink(missing_ok=True)
            (sandbox / "GMLoader.log").unlink(missing_ok=True)
            try:
                log = run_gmloader(sandbox)
            except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
                if (sandbox / "GMLoader.log").exists():
                    shutil.copy2(sandbox / "GMLoader.log", report_dir / (case + ".log"))
                raise
            (report_dir / (case + ".log")).write_text(log, encoding="utf-8")
            verification = subprocess.run([
                "pwsh", "-NoProfile", "-File", str(ROOT / "research/tools/check_font_patch.ps1"),
                "-PatchedData", str(sandbox / "data.win"), "-LibraryDirectory", str(sandbox / "mods/lib")
            ], capture_output=True, text=True, timeout=60)
            if verification.returncode:
                raise RuntimeError(verification.stdout + verification.stderr)
            verified = json.loads(verification.stdout)
            if not verified.get("verified") or verified.get("mode") != "serialized_output":
                raise RuntimeError("Serialized output verification did not complete")
            report["cases"].append({"name": case, "verified": verified,
                                     "output_sha256": digest(sandbox / "data.win")})
        report["passed"] = succeeded = True
        return report
    except Exception as error:
        report["error"] = str(error)
        raise
    finally:
        (report_dir / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if succeeded and not keep:
            # Only the newly created, verified temporary directory is removed.
            shutil.rmtree(sandbox)
        print(f"GMLoader check reports: {report_dir}", file=sys.stderr)
        if not succeeded or keep:
            print(f"Sandbox retained: {sandbox}", file=sys.stderr)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir")
    parser.add_argument("--package", type=Path, default=ROOT / "dist/better-fonts")
    parser.add_argument("--keep-sandbox", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(run(game_directory(args.game_dir, require_data=True), args.package, args.keep_sandbox)))
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"GMLoader check failed: {error}\n")

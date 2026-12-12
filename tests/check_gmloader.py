"""Run the real GMLoader in a disposable copy; never launch or install the game."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.game.paths import game_directory
from tools.game.sandbox import isolated_config, prepare
from tools.game.gmloader import (
    installation_game_directory, loader_directory, loader_settings,
    mod_installation_paths, run_gmloader,
)

ORIGINAL_INPUTS = {
    "169cdb80a94561b311a6a1e0e9b86f4fcd1235f332829a0693701ccb2e348092": ("1.4.13", "8496981219463214585"),
    "23b50da0f238c42267d3892ceac903e5ff5853bfb60f08609c558158049b5165": ("1.5.0 VM", "10221212490675569913"),
}


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()



def run(game: Path, package: Path, keep: bool = False) -> dict:
    game, package = installation_game_directory(game.resolve()), package.resolve()
    loader = loader_directory(game)
    settings = loader_settings(loader)
    original = (loader / settings.get("backupdata", "backup.win")).resolve()
    if not original.is_file() or digest(original) not in ORIGINAL_INPUTS:
        raise ValueError("Require a recognized original backup.win; never test a patched data.win")
    expected = digest(original)
    version, supported_hash = ORIGINAL_INPUTS[expected]
    if settings.get("supporteddatahash") != supported_hash:
        raise ValueError("Loader hash setting does not match the recognized original input")
    if not shutil.which("pwsh"):
        raise ValueError("PowerShell is required to re-read and verify the serialized output")
    report_dir = ROOT / ".cache/gmloader-tests" / (datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8])
    report_dir.mkdir(parents=True)
    sandbox = Path(tempfile.mkdtemp(prefix="sandbox-", dir=report_dir)).resolve()
    # Verify the actual recursive-cleanup target before creating or deleting data.
    if sandbox.parent != report_dir.resolve() or not sandbox.name.startswith("sandbox-"):
        raise ValueError("Unexpected sandbox location")
    report = {"passed": False, "original_sha256": expected, "game_version": version, "sandbox": str(sandbox),
              "reports": str(report_dir), "cases": [], "game_launched": False}
    try:
        prepare(mod_installation_paths(game), package, sandbox, original, loader=loader)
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
            libraries = sandbox / "mods/lib" if (sandbox / "mods/lib/UndertaleModLib.dll").is_file() else sandbox
            verification = subprocess.run([
                "pwsh", "-NoProfile", "-File", str(ROOT / "tests/support/check_font_patch.ps1"),
                "-PatchedData", str(sandbox / "data.win"), "-LibraryDirectory", str(libraries)
            ], capture_output=True, text=True, timeout=60)
            if verification.returncode:
                raise RuntimeError(verification.stdout + verification.stderr)
            verified = json.loads(verification.stdout)
            if not verified.get("verified") or verified.get("mode") != "serialized_output":
                raise RuntimeError("Serialized output verification did not complete")
            semantics_path = report_dir / (case + "-semantics.json")
            command = [sys.executable, str(ROOT / "tests/support/audit_patch_semantics.py"),
                       "--original", str(original), "--patched", str(sandbox / "data.win"),
                       "--output", str(semantics_path)]
            if case == "color-alias":
                command.append("--color-alias")
            audit = subprocess.run(command, capture_output=True, text=True, timeout=90)
            if audit.returncode:
                raise RuntimeError(audit.stdout + audit.stderr)
            report["cases"].append({"name": case, "verified": verified,
                                     "semantics": json.loads(semantics_path.read_text()),
                                     "output_sha256": digest(sandbox / "data.win")})
        report["passed"] = True
        return report
    except Exception as error:
        report["error"] = str(error)
        raise
    finally:
        (report_dir / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if not keep:
            # Only the newly created, verified temporary directory is removed.
            shutil.rmtree(sandbox)
        print(f"GMLoader check reports: {report_dir}", file=sys.stderr)
        if keep:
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

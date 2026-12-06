"""Shared crash artifacts for isolated GameMaker research probes."""
import json
import shutil
from pathlib import Path

CRASH_FILES = ("bf-probe-crash.json", "bf-probe-crash.txt")


def capture_script() -> str:
    return Path(__file__).with_name("capture_probe_errors.csx").read_text(encoding="utf-8")


def clear_crash(player: Path) -> None:
    for name in CRASH_FILES:
        (player / name).unlink(missing_ok=True)


def check_exit(player: Path, returncode: int) -> None:
    crash = player / CRASH_FILES[0]
    if crash.exists():
        details = json.loads(crash.read_text(encoding="utf-8-sig"))
        message = details.get("message", details) if isinstance(details, dict) else details
        raise RuntimeError("Runner error captured in bf-probe-crash.json/.txt: " + str(message))
    if returncode != 0:
        raise RuntimeError(f"Isolated runner exited {returncode}; see runner-console.log")


def copy_crash(player: Path, output: Path) -> None:
    for name in CRASH_FILES:
        source = player / name
        if source.is_file():
            shutil.copy2(source, output / name)

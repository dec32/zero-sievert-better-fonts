"""Run GMLoader without launching the game, and require actual patch success."""
from pathlib import Path
import re
import subprocess


def validate_log(log: str, returncode: int) -> None:
    before, prompt, tail = log.partition("Press any key to close")
    if re.search(r"\[ERR\]|\bexception\b|\[WRN\]", before, re.IGNORECASE):
        raise RuntimeError("GMLoader reported a patch error/warning before the exit prompt")
    for marker in ("Attempting to execute 'better_fonts.csx'",
                   "Finished executing 'better_fonts.csx'",
                   "[better-fonts] patched 6 SDF outline roots",
                   "Game Data has been recompiled"):
        if before.count(marker) != 1:
            raise RuntimeError(f"Missing/duplicate GMLoader success stage: {marker}")
    # A redirected final ReadKey may fail after successful data serialization.
    readkey = (bool(prompt) and "Cannot read keys when either" in tail
               and "System.ConsolePal.ReadKey" in tail)
    errors = re.findall(r"\[ERR\]\s*([^\r\n]*)", tail)
    if any("Cannot read keys when either" not in error for error in errors) or "[WRN]" in tail:
        raise RuntimeError("Unexpected error/warning after GMLoader's exit prompt")
    if (returncode != 0 or "[ERR]" in tail) and not readkey:
        raise RuntimeError(f"Unexpected GMLoader exit: {returncode}")


def without_autostart(config: bytes) -> bytes:
    key = rb"(?im)^((?:\xef\xbb\xbf)?[ \t]*AutoGameStart[ \t]*=[ \t]*)"
    if len(re.findall(key, config)) != 1:
        raise ValueError("GMLoader.ini must contain exactly one AutoGameStart setting")
    result, count = re.subn(key + rb"(true|false)(?=[ \t]*(?:;[^\r\n]*)?\r?$)",
                            lambda match: match[1] + b"false", config)
    if count != 1:
        raise ValueError("GMLoader.ini AutoGameStart must be true or false")
    return result


def preflight_gmloader(game: Path) -> None:
    if not (game / "GMLoader.exe").is_file():
        raise ValueError(f"ZERO Sievert GMLoader is missing: {game / 'GMLoader.exe'}")
    without_autostart((game / "GMLoader.ini").read_bytes())


def run_gmloader(game: Path) -> str:
    game = game.resolve()
    preflight_gmloader(game)
    ini = game / "GMLoader.ini"
    original = ini.read_bytes()
    temporary = without_autostart(original)
    try:
        if temporary != original:
            ini.write_bytes(temporary)
        result = subprocess.run([str(game / "GMLoader.exe")], cwd=game,
                                stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=60)
    finally:
        if temporary != original:
            ini.write_bytes(original)
    log = result.stdout + "\n" + result.stderr
    try:
        validate_log(log, result.returncode)
    except RuntimeError as error:
        raise RuntimeError(f"{error}; see {game / 'GMLoader.log'}\n{log[-4000:]}") from error
    return log

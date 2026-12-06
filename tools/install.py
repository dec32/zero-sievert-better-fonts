#!/usr/bin/env python3
"""Deploy the release with a manifest, then recompile it with GMLoader."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.game.gmloader import preflight_gmloader, run_gmloader
from tools.game.paths import game_directory
from tools.uninstall import (
    ENTRY,
    PRIVATE,
    checked_path,
    previous_files,
    uninstall,
    validate_files,
    write_manifest,
)

PACKAGE = ROOT / "dist/better-fonts"


def install(game: Path, package: Path = PACKAGE) -> int:
    game = game_directory(str(game), require_data=True)
    package = package.resolve()
    if not package.is_dir():
        raise ValueError("Release package is missing; run just build first")
    sources = {}
    for source in sorted(package.rglob("*")):
        relative = source.relative_to(package).as_posix()
        if source.is_symlink() or source.is_junction() or not source.resolve().is_relative_to(package):
            raise ValueError(f"Release package contains a linked path: {relative}")
        if relative == "INSTALL.md":
            continue  # Package instructions are not deployed into the game.
        if source.is_file():
            sources[relative] = source
    files = validate_files(game, list(sources))
    required = {ENTRY, PRIVATE + "/runtime.gml", PRIVATE + "/font-config.json",
                PRIVATE + "/outline.bin"}
    if not required.issubset(sources):
        raise ValueError("Release package is incomplete; rebuild before installing")
    config = json.loads(sources[PRIVATE + "/font-config.json"].read_text(encoding="utf-8"))
    languages, default = config.get("languages"), config.get("default")
    if not isinstance(languages, dict) or not languages or not isinstance(default, dict) or not default:
        raise ValueError("Release package needs languages and a default font configuration")
    for profile in (*languages.values(), default):
        if profile["font"] not in sources:
            raise ValueError("Release package is missing a configured font: " + profile["font"])
    old_files = {path.casefold() for path in previous_files(game)}
    for relative, source in sources.items():
        target = checked_path(game, relative)
        if target.exists() and relative.casefold() not in old_files:
            raise ValueError(f"Refusing to overwrite an untracked file: {target}")
        with source.open("rb") as stream:
            stream.read(1)

    uninstall(game)
    # Write ownership before copying so an interrupted install is uninstallable.
    write_manifest(game, files, "installing")
    try:
        for relative, source in sources.items():
            target = checked_path(game, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        write_manifest(game, files, "complete")
    except BaseException as error:
        try:
            uninstall(game)
        except (OSError, ValueError) as cleanup_error:
            error.add_note(f"Cleanup incomplete; retry uninstall: {cleanup_error}")
        raise
    return len(files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", default=os.environ.get("ZS_GAME_DIR"))
    args = parser.parse_args()
    try:
        game = game_directory(args.game_dir, require_data=True)
        preflight_gmloader(game)
        print(f"Installed {install(game)} files into {game}")
        print("Running GMLoader to recompile data.win...")
        run_gmloader(game)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"Install failed: {error}\n")
    print("GMLoader completed successfully. The game has not been started.")


if __name__ == "__main__":
    main()

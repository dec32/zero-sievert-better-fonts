#!/usr/bin/env python3
"""Deploy the release with a manifest, then recompile it with GMLoader."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.game.gmloader import (
    installation_game_directory, locate_loader, mod_installation_paths,
    preflight_gmloader, run_gmloader,
)
from tools.game.paths import game_directory
from tools.deployment import (
    InstallationPaths, legacy_runtime,
    ENTRY,
    MANIFEST,
    OLD_PRIVATE,
    PRIVATE,
    checked_path,
    previous_files,
    uninstall,
    validate_files,
    write_manifest,
)

PACKAGE = ROOT / "dist/better-fonts"


def validate_installation(game: Path | InstallationPaths, package: Path | None = None, *,
                          require_data: bool = True) -> dict[str, Path]:
    if isinstance(game, Path):
        game = game_directory(str(game), require_data=require_data)
    package = (PACKAGE if package is None else package).resolve()
    if not package.is_dir():
        raise ValueError("Release package is missing; run just build first")
    sources = {}
    for source in sorted(package.rglob("*")):
        relative = source.relative_to(package).as_posix()
        if source.is_symlink() or source.is_junction() or not source.resolve().is_relative_to(package):
            raise ValueError(f"Release package contains a linked path: {relative}")
        if source.is_file():
            sources[relative] = source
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
    validate_files(game, list(sources))
    old_files = {path.casefold() for path in previous_files(game)}
    for relative, source in sources.items():
        target = checked_path(game, relative)
        if target.exists() and relative.casefold() not in old_files:
            raise ValueError(f"Refusing to overwrite an untracked file: {target}")
        with source.open("rb") as stream:
            stream.read(1)
    return sources


def install(game: Path | InstallationPaths, package: Path | None = None, *, require_data: bool = True,
            compile_game: Callable[[], None] | None = None) -> int:
    if isinstance(game, Path):
        game = game_directory(str(game), require_data=require_data)
    sources = validate_installation(game, package, require_data=require_data)
    files = list(sources)
    # Preserve the old package and its ownership record until the loader succeeds.
    old = {}
    for relative in [*previous_files(game), MANIFEST, OLD_PRIVATE + "/install-manifest.json"]:
        path = checked_path(game, relative, legacy=True)
        if path.is_file():
            old[relative] = path.read_bytes()
    uninstall(game)
    try:
        write_manifest(game, files, "installing")
        for relative, source in sources.items():
            target = checked_path(game, relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        if compile_game is not None:
            compile_game()
        write_manifest(game, files, "complete")
    except BaseException as error:
        try:
            uninstall(game)
            for relative, content in old.items():
                target = checked_path(game, relative, legacy=True)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
        except (OSError, ValueError) as cleanup_error:
            error.add_note(f"Cleanup incomplete; retry uninstall: {cleanup_error}")
        raise
    return len(files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", help="Override GAME_DIR or Steam discovery")
    parser.add_argument("--loader-dir", help="Select a standalone loader or one of multiple installations")
    args = parser.parse_args()
    try:
        selected_game, loader = locate_loader(args.game_dir, args.loader_dir)
        game = installation_game_directory(selected_game, loader)
        preflight_gmloader(game, loader)
        inputs = mod_installation_paths(game, loader)
        legacy = legacy_runtime(inputs, game)
        print(f"GMLoader: {loader / 'GMLoader.exe'}", flush=True)
        print(f"Target data: {game / 'data.win'}", flush=True)
        print(f"ModsDirectory: {inputs.mods}", flush=True)
        print(f"ImportPostCSX: {inputs.post}", flush=True)

        def compile_game() -> None:
            print("Running GMLoader to recompile data.win...", flush=True)
            run_gmloader(game, loader)

        count = install(inputs, compile_game=compile_game)
        print(f"Installed {count} Better Fonts files.", flush=True)
        if legacy is not None:
            removed = uninstall(legacy)
            print(f"Removed {removed} legacy Better Fonts files from {legacy.mods}", flush=True)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"Install failed: {error}\n")
    print("GMLoader completed successfully. The game has not been started.")


if __name__ == "__main__":
    main()

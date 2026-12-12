#!/usr/bin/env python3
"""Remove Better Fonts resources using loader settings or retained ownership manifests."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.deployment import (
    InstallationPaths, installation_paths, previous_files, uninstall,
)
from tools.game.paths import game_directory
from tools.game.gmloader import (
    LoaderNotFoundError, installation_game_directory, locate_loader, mod_installation_paths,
)


def installation_directories(game: Path) -> list[InstallationPaths]:
    """Recover local ownership even after GMLoader's configuration is removed."""
    root = game.parent if game.name.casefold() == "vm" else game
    found = {}
    for directory, children, files in os.walk(root, followlinks=False):
        parent = Path(directory)
        children[:] = [name for name in children
                       if not (parent / name).is_symlink() and not (parent / name).is_junction()]
        if parent.name.casefold() in ("betterfonts", "better-fonts"):
            mods, post = parent.parent, parent.parent / "csx/post"
            if "install-manifest.json" in files:
                record = json.loads((parent / "install-manifest.json").read_text(encoding="utf-8"))
                if isinstance(record, dict) and record.get("schema_version") == 2:
                    relative = record.get("post_directory")
                    if not isinstance(relative, str):
                        raise ValueError("Installation manifest has no post_directory")
                    post = Path(os.path.abspath(mods / relative))
                    if not post.is_relative_to(root):
                        raise ValueError("External ImportPostCSX requires --loader-dir with its original INI")
            elif ("install-manifest.json.tmp" not in files
                  and not {"runtime.gml", "font-config.json"}.issubset(files)):
                continue
            paths = InstallationPaths(mods, post)
            previous_files(paths)
            found[mods] = paths
        if "better_fonts.csx" in files and tuple(part.casefold() for part in parent.parts[-2:]) == ("csx", "post"):
            mods = parent.parent.parent
            paths = InstallationPaths(mods, parent)
            previous_files(paths)
            found.setdefault(mods, paths)
    return list(found.values())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", help="Override GAME_DIR or Steam discovery")
    parser.add_argument("--loader-dir", help="Select the loader whose INI describes this installation")
    args = parser.parse_args()
    try:
        try:
            selected_game, loader = locate_loader(args.game_dir, args.loader_dir, require_executable=False)
        except LoaderNotFoundError:
            locations = installation_directories(game_directory(args.game_dir))
        else:
            game = installation_game_directory(selected_game, loader, require_data=False)
            inputs = mod_installation_paths(game, loader)
            locations = [inputs]
            runtime = installation_paths(game)
            if inputs.mods != runtime.mods:
                locations.append(runtime)
        # Validate all manifests and destinations before deleting any files.
        for base in locations:
            previous_files(base)
        count = 0
        for base in locations:
            removed = uninstall(base)
            count += removed
            print(f"Removed {removed} Better Fonts files from {base.mods}")
        print(f"Removed {count} Better Fonts files.")
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Uninstall failed: {error}\n")
    print("Run GMLoader manually to rebuild data.win without the mod.")


if __name__ == "__main__":
    main()

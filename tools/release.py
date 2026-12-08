#!/usr/bin/env python3
"""Build Better Fonts and publish the rolling nightly release to GitHub."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import build
from tools.game.paths import game_directory

NIGHTLY = "nightly"


def release(game_dir: Path, target: str = "github") -> Path:
    if target != "github":
        raise ValueError(f"Unknown release target: {target}")
    subprocess.run(["gh", "auth", "status"], cwd=ROOT, check=True)
    result = build.build(game_dir)
    archive = result.with_name(result.name + ".zip")
    if not archive.is_file():
        raise ValueError(f"Release archive is missing: {archive}")

    # As in Better Trans, missing nightly objects are allowed on first release.
    for command in (
        ["gh", "release", "delete", NIGHTLY, "--yes"],
        ["git", "tag", "-d", NIGHTLY],
        ["git", "push", "--delete", "origin", NIGHTLY],
    ):
        subprocess.run(command, cwd=ROOT, check=False)
    subprocess.run(
        ["gh", "release", "create", NIGHTLY, str(archive),
         "--title", "Nightly Build",
         "--notes", "Nightly build from the current repository state."],
        cwd=ROOT, check=True,
    )
    return archive


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", choices=["github"], default="github")
    parser.add_argument("--game-dir", default=os.environ.get("ZS_GAME_DIR"))
    args = parser.parse_args()
    try:
        archive = release(game_directory(args.game_dir, require_data=True), args.target)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Release failed: {error}\n")
    print(f"GitHub release: {NIGHTLY}")
    print(f"Uploaded {archive}")


if __name__ == "__main__":
    main()

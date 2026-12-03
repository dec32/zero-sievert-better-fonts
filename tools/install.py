#!/usr/bin/env python3
"""Install the generated GMLoader package into the developer's local game copy."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "dist/gmloader"


def main() -> None:
    raw_game_dir = os.environ.get("ZS_GAME_DIR", "").strip()
    if not raw_game_dir:
        raise SystemExit("Set ZS_GAME_DIR in .env or the environment before running just install")
    game_dir = Path(raw_game_dir).expanduser().resolve()
    if not game_dir.is_dir():
        raise SystemExit(f"Game directory does not exist: {game_dir}")
    if not (game_dir / "data.win").is_file():
        raise SystemExit(f"Game directory does not contain data.win: {game_dir}")
    if not PACKAGE.is_dir():
        raise SystemExit("Release package is missing; run just build first")

    installed = 0
    for source in sorted(PACKAGE.rglob("*")):
        if not source.is_file():
            continue
        relative = source.relative_to(PACKAGE)
        target = game_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        installed += 1
    print(f"Installed {installed} files into {game_dir}")
    print("Run the ZERO Sievert GMLoader manually to recompile data.win.")


if __name__ == "__main__":
    main()

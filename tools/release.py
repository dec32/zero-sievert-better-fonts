#!/usr/bin/env python3
"""Build and publish a dated development release with an automatic GitHub tag."""
from __future__ import annotations

import argparse
from datetime import date
import os
import subprocess
import sys
from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import build
from tools.game.paths import game_directory
from tools.game.version import installed_version
from tools.package_version import release_version


def release(game_dir: Path, target: str = "github", *, dry_run: bool = False) -> Path:
    if target != "github":
        raise ValueError(f"Unknown release target: {target}")
    with (ROOT / 'release.toml').open('rb') as stream:
        config = tomllib.load(stream)
    version = release_version(config['version'], config['game_version'], date.today())
    tag = 'v' + version
    detected = installed_version(game_dir)
    if detected is not None and detected != config['game_version']:
        raise ValueError(f"Installed game {detected} differs from release.toml game_version {config['game_version']}")
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, check=True,
                            capture_output=True, text=True).stdout.strip()
    print(f'Release: {version}\nTag: {tag}\nCommit: {commit}')
    print(f'Installed documentation version: {detected or "unavailable; using configured target"}')
    if dry_run:
        return build.OUTPUT.with_name(build.OUTPUT.name + '.zip')
    dirty = subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, check=True,
                           capture_output=True, text=True).stdout
    if dirty.strip():
        raise ValueError('Commit the intended changes before release so the tag identifies the built source')
    subprocess.run(["gh", "auth", "status"], cwd=ROOT, check=True)
    existing = subprocess.run(['git', 'ls-remote', '--tags', 'origin', 'refs/tags/' + tag],
                              cwd=ROOT, check=True, capture_output=True, text=True).stdout
    if existing.strip():
        raise ValueError(f'Release tag already exists: {tag}; existing releases are never replaced')
    result = build.build(game_dir, version=version)
    archive = result.with_name(result.name + ".zip")
    if not archive.is_file():
        raise ValueError(f"Release archive is missing: {archive}")

    # GitHub creates the missing tag at this exact pushed commit, not the default branch.
    subprocess.run(
        ['gh', 'release', 'create', tag, str(archive), '--target', commit,
         '--title', version, '--latest',
         '--notes', f'Development build for ZERO Sievert {config["game_version"]}.\nSource commit: {commit}'],
        cwd=ROOT, check=True,
    )
    return archive


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", choices=["github"], default="github")
    parser.add_argument("--game-dir", default=os.environ.get("GAME_DIR"))
    parser.add_argument('--dry-run', action='store_true', help='Show version, tag and commit; do not build or publish')
    args = parser.parse_args()
    try:
        archive = release(game_directory(args.game_dir, require_data=True), args.target, dry_run=args.dry_run)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Release failed: {error}\n")
    if not args.dry_run:
        print(f"Uploaded {archive}")


if __name__ == "__main__":
    main()

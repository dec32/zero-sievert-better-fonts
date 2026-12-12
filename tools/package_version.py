"""Shared version identity for local packages and GitHub releases."""
from datetime import date
from pathlib import Path
import re
import tomllib

from tools.game.version import CORE_VERSION


def release_version(version: str, game_version: str, day: date | None = None) -> str:
    for name, value in (("version", version), ("game_version", game_version)):
        if not isinstance(value, str) or not re.fullmatch(CORE_VERSION, value):
            raise ValueError(f"release.toml {name} must be a MAJOR.MINOR.PATCH string")
    return f"{version}-dev.{(day or date.today()):%Y%m%d}+zs{game_version}"


def configured_version(path: Path) -> str:
    with path.open("rb") as stream:
        config = tomllib.load(stream)
    return release_version(config["version"], config["game_version"])

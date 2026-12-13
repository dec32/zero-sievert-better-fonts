"""Manifest ownership and path mapping for the configured GMLoader installation."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class InstallationPaths:
    mods: Path
    post: Path

    def __post_init__(self):
        for name in ("mods", "post"):
            object.__setattr__(self, name, Path(os.path.abspath(getattr(self, name))))


def installation_paths(base: Path | InstallationPaths) -> InstallationPaths:
    if isinstance(base, InstallationPaths):
        return base
    return InstallationPaths(base.absolute() / "mods", base.absolute() / "mods/csx/post")


ENTRY = "mods/csx/post/better_fonts.csx"
PRIVATE = "mods/BetterFonts"
OLD_PRIVATE = "mods/better-fonts"
MANIFEST = PRIVATE + "/install-manifest.json"
PENDING = MANIFEST + ".tmp"
LEGACY_FONT = "mods/fonts/NotoSansSC-Regular.ttf"
LEGACY_LICENSE = "mods/fonts/OFL.txt"


def checked_path(game: Path | InstallationPaths, relative: str, *, legacy: bool = False) -> Path:
    """Validate ownership and every path component before filesystem mutation."""
    if not isinstance(relative, str):
        raise ValueError("Installation paths must be strings")
    parts = relative.split("/")
    reserved = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                *(f"LPT{i}" for i in range(1, 10))}
    if any(not part or part in (".", "..") or part.endswith((".", " "))
           or any(ord(c) < 32 or c in '<>:"\\|?*' for c in part)
           or part.split(".")[0].upper() in reserved for part in parts):
        raise ValueError(f"Unsafe installation path: {relative!r}")
    if not (relative == ENTRY or relative.startswith(PRIVATE + "/")
            or legacy and (relative.startswith(OLD_PRIVATE + "/")
                           or relative in (LEGACY_FONT, LEGACY_LICENSE))):
        raise ValueError(f"Path is not owned by better-fonts: {relative}")
    paths = installation_paths(game)
    target = paths.post / "better_fonts.csx" if relative == ENTRY else paths.mods.joinpath(*parts[1:])
    current = Path(target.anchor)
    for part in target.parts[1:]:
        current = current / part
        if current.is_symlink() or current.is_junction():
            raise ValueError(f"Installation path traverses a link: {current}")
        if current != target and current.exists() and not current.is_dir():
            raise ValueError(f"Installation parent is not a directory: {current}")
    if target.exists() and not target.is_file():
        raise ValueError(f"Expected an installed file, found a directory: {target}")
    return target


def validate_files(game: Path | InstallationPaths, files: list, *, legacy: bool = False) -> list[str]:
    if not isinstance(files, list):
        raise ValueError("Installation manifest files must be an array")
    seen = set()
    for relative in files:
        checked_path(game, relative, legacy=legacy)
        if relative.casefold() in {name.casefold() for directory in (PRIVATE, OLD_PRIVATE)
                                   for name in (directory + "/install-manifest.json",
                                                directory + "/install-manifest.json.tmp")}:
            raise ValueError("The installation manifest cannot list itself")
        if relative.casefold() in seen:
            raise ValueError(f"Duplicate installation path: {relative}")
        seen.add(relative.casefold())
    return files


def previous_files(game: Path | InstallationPaths) -> list[str]:
    checked_path(game, OLD_PRIVATE + "/install-manifest.json", legacy=True)
    checked_path(game, OLD_PRIVATE + "/install-manifest.json.tmp", legacy=True)
    files = _previous_files(game, PRIVATE)
    if (installation_paths(game).mods / "better-fonts").exists():
        files += _previous_files(game, OLD_PRIVATE)
    return list(dict.fromkeys(files))


def _previous_files(game: Path | InstallationPaths, private: str) -> list[str]:
    manifest = checked_path(game, private + "/install-manifest.json", legacy=True)
    checked_path(game, private + "/install-manifest.json.tmp", legacy=True)
    if manifest.is_file():
        record = json.loads(manifest.read_text(encoding="utf-8"))
        if (not isinstance(record, dict) or type(record.get("schema_version")) is not int
                or record["schema_version"] not in (1, 2)
                or record.get("state") not in ("installing", "complete")):
            raise ValueError("Unsupported or damaged better-fonts installation manifest")
        paths = installation_paths(game)
        if record["schema_version"] == 2:
            post = record.get("post_directory")
            if not isinstance(post, str) or Path(os.path.abspath(paths.mods / post)) != paths.post:
                raise ValueError("Installation manifest does not match ImportPostCSX")
        elif paths.post != paths.mods / "csx/post":
            raise ValueError("Legacy manifest requires its original csx/post directory")
        return validate_files(game, record.get("files"), legacy=True)
    return legacy_files(game, private)


def legacy_files(game: Path | InstallationPaths, private: str = PRIVATE) -> list[str]:
    """Migrate former layouts only when the project entry is recognizable."""
    entry = checked_path(game, ENTRY)
    source = ""
    files = []
    if entry.is_file():
        source = entry.read_text(encoding="utf-8-sig")
        if "[better-fonts]" not in source or "gml_GlobalScript_better_fonts" not in source:
            raise ValueError("Existing better_fonts.csx is not a recognized better-fonts installation")
        files.append(ENTRY)
    else:
        # A partially removed former installation may have lost its entry.
        runtime = checked_path(game, private + "/runtime.gml", legacy=True)
        config = checked_path(game, private + "/font-config.json", legacy=True)
        if not runtime.is_file() or not config.is_file():
            return []
        text = runtime.read_text(encoding="utf-8-sig")
        if "function bf_settings(" not in text or "function bf_apply_font_config(" not in text:
            return []
    for relative in (private + "/runtime.gml", private + "/font-config.json",
                     private + "/outline.bin", private + "/bitmap.bin"):
        if checked_path(game, relative, legacy=True).is_file():
            files.append(relative)
    config_path = checked_path(game, private + "/font-config.json", legacy=True)
    if config_path.is_file():
        config = json.loads(config_path.read_text(encoding="utf-8"))
        profiles = config.get("profiles", config.get("languages")) if isinstance(config, dict) else None
        if not isinstance(profiles, dict):
            raise ValueError("Cannot migrate damaged legacy font-config.json")
        configured = list(profiles.values())
        if "default" in config:
            if not isinstance(config["default"], dict):
                raise ValueError("Cannot migrate damaged default font configuration")
            configured.append(config["default"])
        for profile in configured:
            relative = profile["font"]
            checked_path(game, relative, legacy=True)
            files.append(relative)
            for name in ("OFL.txt", "LICENSE.txt", "LICENSE"):
                license_path = str(Path(relative).parent / name).replace("\\", "/")
                if checked_path(game, license_path, legacy=True).is_file():
                    files.append(license_path)
    # The original embedded helper used this shared font location. Never scan
    # or recursively delete mods/fonts; migrate only its two exact known files.
    if "mods/fonts/NotoSansSC-Regular.ttf" in source:
        for relative in (LEGACY_FONT, LEGACY_LICENSE):
            if checked_path(game, relative, legacy=True).is_file():
                files.append(relative)
    return validate_files(game, list(dict.fromkeys(files)), legacy=True)


def legacy_runtime(inputs: InstallationPaths, game: Path) -> InstallationPaths | None:
    """Recognize only the matching second half of a former split installation."""
    manifest = checked_path(inputs, MANIFEST)
    if not manifest.is_file():
        return None
    record = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(record, dict) or record.get("schema_version") != 2:
        return None
    relative = record.get("runtime_directory")
    if not isinstance(relative, str) or Path(os.path.abspath(inputs.mods / relative)) != game:
        return None
    # Never take a deletion destination from a manifest. The INI selects GameData.
    runtime = installation_paths(game)
    if runtime.mods == inputs.mods or not checked_path(runtime, MANIFEST).is_file():
        return None
    loader_files = set(previous_files(inputs))
    runtime_files = set(previous_files(runtime))
    fonts = {name for name in runtime_files if name.startswith(PRIVATE + "/fonts/")}
    if (not fonts or ENTRY in runtime_files or runtime_files - fonts != loader_files - {ENTRY}
            or ENTRY not in loader_files or (runtime.mods / "better-fonts").exists()):
        raise ValueError("Legacy runtime manifest does not match the loader installation")
    return runtime


def write_manifest(game: Path | InstallationPaths, files: list[str], state: str) -> None:
    validate_files(game, files, legacy=True)
    target = checked_path(game, MANIFEST)
    target.parent.mkdir(parents=True, exist_ok=True)
    paths = installation_paths(game)
    record = {"schema_version": 2, "state": state, "files": files,
              "post_directory": os.path.relpath(paths.post, paths.mods)}
    temporary = checked_path(game, PENDING)
    try:
        with temporary.open("w", encoding="utf-8") as stream:
            json.dump(record, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def uninstall(game: Path | InstallationPaths) -> int:
    paths = installation_paths(game)
    files = previous_files(paths)
    manifest = checked_path(game, MANIFEST)
    # Migration also records ownership before deleting the identifying entry,
    # so a failed deletion can be retried without guessing remaining paths.
    if files and not manifest.exists():
        write_manifest(game, files, "complete")
    removed = 0
    parents = set()
    for relative in files:
        target = checked_path(game, relative, legacy=True)
        if target.is_file():
            target.unlink(missing_ok=True)
            removed += 1
        parent = target.parent
        while any(parent.is_relative_to(paths.mods / directory.removeprefix("mods/")) for directory in (PRIVATE, OLD_PRIVATE)):
            parents.add(parent)
            parent = parent.parent
    # Keep ownership until nested directory cleanup has succeeded as well.
    for directory in (PRIVATE, OLD_PRIVATE):
        parents.discard(paths.mods / directory.removeprefix("mods/"))
    for directory in sorted(parents, key=lambda p: len(p.parts), reverse=True):
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()
    for directory in (OLD_PRIVATE, PRIVATE):
        checked_path(game, directory + "/install-manifest.json.tmp", legacy=True).unlink(missing_ok=True)
        checked_path(game, directory + "/install-manifest.json", legacy=True).unlink(missing_ok=True)
        private = paths.mods / directory.removeprefix("mods/")
        if private.is_dir() and not any(private.iterdir()):
            private.rmdir()
    return removed

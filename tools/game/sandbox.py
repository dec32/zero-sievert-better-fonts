"""Shared construction of isolated GMLoader inputs for tests and research."""
from pathlib import Path, PureWindowsPath
import re
import shutil

from tools.deployment import InstallationPaths, installation_paths
from tools.game.gmloader import loader_settings


def isolated_config(source: str) -> str:
    overrides = {
        "AutoGameStart": "false", "AutoDeleteBackup": "false", "CheckHash": "true",
        "ConvertMode": "false", "ProcessIsolatedMods": "false",
        "GameExecutable": "__game_launch_disabled__.exe",
        "GameData": "data.win", "BackupData": "backup.win", "ModsDirectory": "mods",
        "ImportPreCSX": "mods/csx/pre", "ImportBuiltinCSX": "mods/csx/builtin",
        "ImportPostCSX": "mods/csx/post", "ImportAfterCSX": "mods/csx/after",
    }
    for key, value in overrides.items():
        source, count = re.subn(r"(?m)^\s*" + key + r"\s*=.*$", key + "=" + value, source)
        if count != 1:
            raise ValueError(f"Expected exactly one GMLoader setting: {key}")
    source = re.sub(r"(?m)^\s*IsolatedModsDirectory\s*=.*$", "IsolatedModsDirectory=mods_isolated", source)
    for key, value in re.findall(r"(?m)^\s*([A-Za-z_][A-Za-z_0-9]*)\s*=([^\r\n]*)", source):
        if key.lower().endswith(("path", "directory", "csx", "data", "executable")):
            value = value.split(";", 1)[0].strip()
            path = PureWindowsPath(value)
            if path.drive or path.root or ".." in path.parts or any(c in value for c in "%$"):
                raise ValueError(f"External/config-expanded path forbidden in sandbox: {key}")
    return source


def prepare(game: Path | InstallationPaths, package: Path, sandbox: Path, original: Path, *, loader: Path | None = None,
            copy_file=shutil.copy2, copy_tree=shutil.copytree, seed_data: bool = True) -> None:
    loader = loader or game
    inputs = installation_paths(game)
    for file in loader.iterdir():
        if file.is_file() and (file.suffix.lower() == ".dll" or file.name in {
            "GMLoader.exe", "GMLoader.deps.json", "GMLoader.runtimeconfig.json", "GMLoader.ini"
        }):
            copy_file(file, sandbox / file.name)
    # Definitions affect the decompiler's source text (e.g. #RRGGBB colours and
    # named constants). Omitting them tests a different pipeline from installation.
    copy_tree(loader / "GameSpecificData", sandbox / "GameSpecificData")
    if (loader / "mods/lib").is_dir():
        copy_tree(loader / "mods/lib", sandbox / "mods/lib")
    copy_tree(inputs.mods / "csx/builtin", sandbox / "mods/csx/builtin")
    # These are ZERO Sievert loader support files, not third-party installed mods.
    for relative in ("mods/csx/after/SanityCheck.csx", "mods/code/gml_GlobalScript_trace_error.gml",
                     "mods/code/gml_GlobalScript___SplatError.gml",
                     "mods/config/code_patch/1_Skip mods check.yaml"):
        if (inputs.mods / relative.removeprefix("mods/")).is_file():
            target = sandbox / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            copy_file(inputs.mods / relative.removeprefix("mods/"), target)
    for phase in ("pre", "post"):
        (sandbox / "mods/csx" / phase).mkdir(parents=True, exist_ok=True)
    ini = sandbox / "GMLoader.ini"
    source = ini.read_text(encoding="utf-8-sig")
    if loader != game:
        settings = loader_settings(loader)
        mods = (loader / settings.get("modsdirectory", "mods")).resolve()
        def mod_path(match):
            key, value = match.group(1), match.group(2).strip()
            if not key.lower().endswith(("path", "directory", "csx")):
                return match.group(0)
            path = (loader / value).resolve()
            return key + "=mods/" + path.relative_to(mods).as_posix() if path.is_relative_to(mods) else match.group(0)
        source = re.sub(r"(?m)^\s*([A-Za-z_][A-Za-z_0-9]*)\s*=([^\r\n]*)", mod_path, source)
    ini.write_text(isolated_config(source), encoding="utf-8")
    # Test the release payload without copying any game executable or save data.
    if not (package / "mods/csx/post/better_fonts.csx").is_file():
        raise ValueError("Build the release package before running the integration check")
    copy_tree(package / "mods", sandbox / "mods", dirs_exist_ok=True)
    if seed_data:
        copy_file(original, sandbox / "data.win")

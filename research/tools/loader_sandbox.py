"""Prepare research loader inputs using GMLoader's existing original backup.

The sandbox owns GameData and all writable resources. BackupData points to the
existing original; AutoDeleteBackup is disabled. No backup copy is created.
"""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.game.gmloader import loader_directory, mod_installation_paths
from tools.game.gmloader import installation_game_directory, loader_settings
from tools.game.paths import game_directory
from tools.game.sandbox import prepare as prepare_inputs
from workspace import copy_file, copy_tree, check_space, size, experiment, sandbox as new_sandbox, protect_input


def use_backup(sandbox: Path, original: Path):
    original = original.resolve(strict=True)
    if not original.is_file() or original.is_relative_to(sandbox.resolve()):
        raise ValueError("Require an existing original outside the sandbox")
    protect_input(original)
    ini = sandbox / "GMLoader.ini"
    source = ini.read_text(encoding="utf-8-sig")
    for key, value in {"BackupData": original.as_posix(), "AutoDeleteBackup": "false",
                       "AutoGameStart": "false", "CheckHash": "true"}.items():
        source, count = re.subn(r"(?m)^\s*" + key + r"\s*=.*$", lambda m: key + "=" + value, source)
        if count != 1:
            raise ValueError(f"Expected one {key} setting")
    ini.write_text(source, encoding="utf-8")


def prepare(game: Path, package: Path, sandbox: Path, original: Path, *, loader: Path | None = None,
            seed_data: bool = False):
    loader = loader or loader_directory(game)
    inputs = mod_installation_paths(game)
    # Reserve headroom for serialization without copying another original.
    check_space(sandbox, 2 * size(original))
    prepare_inputs(inputs, package, sandbox, original, loader=loader,
                   copy_file=copy_file, copy_tree=copy_tree, seed_data=seed_data)
    use_backup(sandbox, original)


def copy_runtime(source: Path, sandbox: Path):
    """Copy runtime assets without overwriting isolated loader configuration/code."""
    source, sandbox = source.resolve(), sandbox.resolve()
    existing = {path.name.casefold() for path in sandbox.iterdir()}
    def ignore(directory, names):
        root = Path(directory).resolve() == source
        return [name for name in names if name.casefold() in {"mods", "vm", "gamespecificdata", ".cache", ".venv", ".git"}
                or name.casefold().endswith(".win") or name.casefold().startswith("gmloader")
                or (root and name.casefold() in existing)
                or ((Path(directory) / name).is_dir() and (Path(directory) / name / "GMLoader.ini").is_file())]
    copy_tree(source, sandbox, dirs_exist_ok=True, ignore=ignore)


@experiment
def main():
    parser = argparse.ArgumentParser(description="Prepare a managed loader/runtime fixture without launching a game")
    parser.add_argument("--game-dir")
    parser.add_argument("--package", type=Path, default=ROOT / "dist/better-fonts")
    parser.add_argument("--runtime", action="store_true", help="Include runtime resources for a later authorized probe")
    args = parser.parse_args()
    game = installation_game_directory(game_directory(args.game_dir, require_data=True))
    loader = loader_directory(game)
    settings = loader_settings(loader)
    original = (loader / settings.get("backupdata", "backup.win")).resolve(strict=True)
    workspace = new_sandbox("loader-fixture")
    prepare(game, args.package.resolve(), workspace.path, original, loader=loader)
    if args.runtime:
        runtime = (loader / settings.get("gamedata", "data.win")).resolve().parent
        copy_runtime(runtime, workspace.path)
    workspace.retain("Consume with a research driver using --isolated-dir, or clean explicitly when abandoned")
    print(json.dumps({"sandbox": str(workspace.path), "backup": str(original), "game_launched": False}))


if __name__ == "__main__":
    main()

"""Remove repository build/research caches, preserving environments and releases."""
import argparse
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
CACHES = (Path('.cache'), Path('research/.cache'))


def plan(root: Path) -> list[tuple[Path, int]]:
    root = root.resolve(strict=True)
    targets = []
    for relative in CACHES:
        target = root / relative
        if target.is_symlink() or target.is_junction() or target.resolve() != target:
            raise ValueError(f'Cache path traverses a link: {target}')
        if not target.exists():
            continue
        if not target.is_dir():
            raise ValueError(f'Cache path is not a directory: {target}')
        size = 0
        pending = [target]
        while pending:
            directory = pending.pop()
            for path in directory.iterdir():
                if path.is_symlink() or path.is_junction():
                    raise ValueError(f'Cache contains a link: {path}')
                if path.is_dir():
                    pending.append(path)
                    continue
                if path.name in {'.lock', 'copy.lock', 'player-state.lock'}:
                    raise ValueError(f'Cache is locked; stop its owner or resolve recovery first: {path}')
                if path.name == '.research-workspace.json':
                    data = json.loads(path.read_text(encoding='utf-8'))
                    if (data.get('owner') != 'better-fonts-research-v1'
                            or data.get('state') not in {'finished', 'retained'}):
                        raise ValueError(f'Active, incomplete or unresolved recovery workspace: {path.parent}')
                size += path.stat().st_size
        targets.append((target, size))
    return targets


def clean(root: Path = ROOT, *, dry_run: bool = False) -> None:
    # Inspect both complete trees before deleting anything. Targets are fixed
    # repository-relative cache roots; neither Temp nor installed game paths enter here.
    targets = plan(root)
    for path, size in targets:
        print(f'{"Would remove" if dry_run else "Removing"}: {path} ({size / 1024**2:.2f} MiB)', flush=True)
    if not dry_run:
        for path, _ in targets:
            # Recheck boundaries and recovery markers immediately before deletion.
            current = dict(plan(root))
            if path not in current:
                continue
            shutil.rmtree(path)
    print(f'{"Reclaimable" if dry_run else "Removed"}: {sum(size for _, size in targets) / 1024**2:.2f} MiB')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='List targets and sizes without deleting anything')
    args = parser.parse_args()
    try:
        clean(dry_run=args.dry_run)
    except (OSError, ValueError) as error:
        parser.exit(1, f'Cache cleanup stopped: {error}\n')


if __name__ == '__main__':
    main()

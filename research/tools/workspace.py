"""Owned research workspaces, bounded copies, and verified player recovery.

Inspect retained runs: python research/tools/workspace.py list
Remove a finished run: python research/tools/workspace.py clean <run-directory>
Budgets: RESEARCH_MAX_RUN_BYTES (default 4 GiB), RESEARCH_MAX_TOTAL_BYTES
(default 8 GiB), RESEARCH_MIN_FREE_BYTES (default 2 GiB).
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager, ExitStack
from contextvars import ContextVar
from functools import wraps
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

from research_paths import CACHE

RUNS = CACHE / "runs"
MARKER = ".research-workspace.json"
STACK = ContextVar("research_workspace_stack", default=None)


def hashes(directory: Path) -> dict[str, str]:
    result = {}
    for path in directory.rglob("*"):
        if path.is_symlink() or path.is_junction():
            raise ValueError(f"Linked research/player input is unsupported: {path}")
        if path.is_file():
            with path.open("rb") as stream:
                result[path.relative_to(directory).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result


def output_path(path: Path) -> Path:
    path = path.resolve()
    if not path.is_relative_to(CACHE.resolve()) or path.is_relative_to(RUNS.resolve()):
        raise ValueError("Keep retained research outputs under research/.cache/, outside disposable runs/")
    return path


def protect_input(path: Path):
    """Detect changes to a shared original without creating another backup."""
    stack = STACK.get()
    if stack is None:
        raise RuntimeError("Shared inputs require an @experiment scope")
    def digest():
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()
    before = digest()
    def verify():
        if digest() != before:
            raise RuntimeError(f"Shared original changed during research: {path}")
    stack.callback(verify)


def size(path: Path) -> int:
    if path.is_symlink() or path.is_junction():
        raise ValueError(f"Linked path is unsupported: {path}")
    if path.is_file():
        return path.stat().st_size
    return sum(size(p) for p in path.iterdir()) if path.exists() else 0


def budget(name: str, default: int) -> int:
    value = int(os.environ.get(name, default))
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


def check_space(destination: Path, additional: int) -> None:
    destination = destination.resolve()
    parent = destination
    while not parent.exists():
        parent = parent.parent
    reserve = budget("RESEARCH_MIN_FREE_BYTES", 2 * 1024**3)
    if shutil.disk_usage(parent).free < additional + reserve:
        raise OSError(f"Insufficient disk space for {additional:,} bytes at {destination}; reserve {reserve:,}")
    root = RUNS.resolve()
    if destination.is_relative_to(root):
        run = root / destination.relative_to(root).parts[0] if destination != root else root
        if size(run) + additional > budget("RESEARCH_MAX_RUN_BYTES", 4 * 1024**3):
            raise OSError(f"Research workspace budget exceeded: {run}")
        if size(root) + additional > budget("RESEARCH_MAX_TOTAL_BYTES", 8 * 1024**3):
            raise OSError("Research workspace total budget exceeded; inspect workspace.py list")


def copy_file(source, destination, **kwargs):
    with copy_slot():
        check_space(Path(destination), size(Path(source)))
        return shutil.copy2(source, destination, **kwargs)


def copy_tree(source, destination, **kwargs):
    with copy_slot():
        # Conservatively include ignored/replaced files in the estimate.
        check_space(Path(destination), size(Path(source)))
        return shutil.copytree(source, destination, **kwargs)


def owned(path: Path) -> tuple[Path, dict]:
    raw = Path(path).absolute()
    root = RUNS.resolve()
    if raw.is_symlink() or raw.is_junction() or raw.resolve().parent != root:
        raise ValueError(f"Not an owned research run: {path}")
    path = raw.resolve()
    marker = path / MARKER
    if marker.is_symlink():
        raise ValueError("Linked ownership marker")
    data = json.loads(marker.read_text(encoding="utf-8"))
    if data.get("owner") != "better-fonts-research-v1" or data.get("name") != path.name:
        raise ValueError(f"Invalid workspace ownership: {path}")
    return path, data


@contextmanager
def lock(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise RuntimeError(f"Workspace is locked; inspect the owning PID before recovery: {path}") from None
    try:
        with os.fdopen(descriptor, "w") as stream:
            stream.write(str(os.getpid()))
        yield
    finally:
        path.unlink()


class Workspace:
    def __init__(self, kind: str | None = None, *, path: Path | None = None):
        self.closed = False
        if path is None:
            if not kind or not re.fullmatch(r"[a-z0-9-]+", kind):
                raise ValueError("Expected a lowercase workspace kind")
            RUNS.mkdir(parents=True, exist_ok=True)
            self.path = RUNS / (kind + "-" + uuid.uuid4().hex[:12])
            self.path.mkdir()
            self.data = {"owner": "better-fonts-research-v1", "name": self.path.name,
                         "state": "active", "reason": None, "pid": os.getpid()}
            self.write()
        else:
            self.path, self.data = owned(path)
            if self.data["state"] != "retained":
                raise ValueError("Only a retained workspace can be consumed")
        self.retained = False

    def write(self):
        marker = self.path / MARKER
        temporary = marker.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.data, indent=2) + "\n", encoding="utf-8")
        temporary.replace(marker)

    def retain(self, reason: str):
        if not reason.strip():
            raise ValueError("Retained workspaces require a cleanup condition")
        self.retained = True
        self.data.update(state="retained", reason=reason)
        self.write()

    def __enter__(self):
        self.lease = lock(self.path / ".lock")
        self.lease.__enter__()
        self.data.update(state="active", pid=os.getpid())
        self.write()
        return self

    def __exit__(self, exc_type, exc, traceback):
        if self.closed:
            return
        self.closed = True
        try:
            if self.data["state"] == "recovery":
                return
            if self.retained and exc_type is None:
                self.data["state"] = "retained"
                self.write()
            else:
                self.data["state"] = "finished"
                self.write()
        finally:
            self.lease.__exit__(exc_type, exc, traceback)
            if self.data["state"] == "finished":
                clean(self.path)
            elif self.path.exists():
                print(f"Research workspace retained: {self.path} ({size(self.path):,} bytes); {self.data['reason']}", file=sys.stderr)

    def close(self):
        self.__exit__(None, None, None)


def clean(path: Path):
    path, data = owned(path)
    if (path / ".lock").exists() or data["state"] in {"active", "recovery"}:
        raise ValueError("Active or unresolved recovery workspaces cannot be cleaned")
    # Reject links anywhere, including Windows junctions, before recursive deletion.
    size(path)
    shutil.rmtree(path)


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        raise ValueError("Invalid lock PID")
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        handle = kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return ctypes.get_last_error() != 87  # Missing PID; access denied stays protected.
        try:
            code = wintypes.DWORD()
            return not kernel.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value == 259
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def release_stale_lock(path: Path):
    if path.exists():
        if pid_alive(int(path.read_text().strip())):
            raise RuntimeError(f"Lock owner is still alive: {path}")
        path.unlink()


@contextmanager
def copy_slot():
    # Fail safely if another copy is in progress instead of racing its budget.
    path = CACHE / "copy.lock"
    release_stale_lock(path)
    with lock(path):
        yield


def require_closed_game():
    if os.name == "nt":
        result = subprocess.run(["powershell", "-NoProfile", "-Command",
                                 "@(Get-Process 'ZERO Sievert' -ErrorAction SilentlyContinue).Count"],
                                capture_output=True, text=True, check=True)
        if result.stdout.strip() != "0":
            raise RuntimeError("Close all game runners before player-state research")


def recover(path: Path):
    """Explicit recovery after an interrupted process; never discard player backups."""
    path, data = owned(path)
    if pid_alive(data.get("pid", 0)):
        raise RuntimeError("The experiment process is still alive")
    require_closed_game()
    release_stale_lock(path / ".lock")
    if data["state"] == "recovery":
        expected = (Path(os.environ["LOCALAPPDATA"]) / "ZERO_Sievert").resolve()
        if Path(data["player"]).resolve() != expected:
            raise ValueError("Recovery target does not match the local game player directory")
        release_stale_lock(CACHE / "player-state.lock")
        with lock(CACHE / "player-state.lock"), lock(path / ".lock"):
            state = PlayerState(expected)
            state.before = data["hashes"]
            state.backup = path / "player"
            # Only the already-owned metadata is needed by restore().
            state.workspace = object.__new__(Workspace)
            state.workspace.path, state.workspace.data = path, data
            state.restore()
    data["state"] = "finished"
    (path / MARKER).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    clean(path)


def experiment(function):
    """Scope every resource to one driver invocation, including early failures."""
    @wraps(function)
    def run(*args, **kwargs):
        token = None
        try:
            with ExitStack() as stack:
                token = STACK.set(stack)
                return function(*args, **kwargs)
        finally:
            if token is not None:
                STACK.reset(token)
    return run


def sandbox(kind: str):
    stack = STACK.get()
    if stack is None:
        raise RuntimeError("Sandbox creation requires an @experiment scope")
    return stack.enter_context(Workspace(kind))


def consume(path: Path):
    stack = STACK.get()
    if stack is None:
        raise RuntimeError("Sandbox consumption requires an @experiment scope")
    return stack.enter_context(Workspace(path=path))


class PlayerState:
    """A save backup is required because GMLoader backup.win contains no saves."""
    def __init__(self, player: Path):
        self.player = player.resolve()
        self.restored = False
        self.closed = False

    def __enter__(self):
        require_closed_game()
        self.lease = lock(CACHE / "player-state.lock")
        self.lease.__enter__()
        try:
            for path in RUNS.glob("player-recovery-*"):
                if owned(path)[1]["state"] == "recovery":
                    raise RuntimeError(f"Resolve the existing player recovery before another experiment: {path}")
            self.workspace = Workspace("player-recovery")
            self.workspace.__enter__()
            self.before = hashes(self.player)
            self.backup = self.workspace.path / "player"
            copy_tree(self.player, self.backup)
            if hashes(self.backup) != self.before:
                raise RuntimeError("Player backup changed during capture; game was not launched")
            self.workspace.data.update(state="recovery", reason=f"Restore and verify {self.player}",
                                       player=str(self.player), hashes=self.before)
            self.workspace.write()
            return self
        except BaseException:
            try:
                if hasattr(self, "workspace") and hasattr(self.workspace, "lease"):
                    self.workspace.__exit__(*sys.exc_info())
            finally:
                self.lease.__exit__(*sys.exc_info())
            raise

    def restore(self):
        if self.restored:
            return
        if hashes(self.backup) != self.before:
            raise RuntimeError(f"Recovery backup mismatch; preserved at {self.backup}")
        for path in self.player.rglob("*"):
            if path.is_symlink() or path.is_junction():
                raise ValueError("Linked player path; recovery backup retained")
        for path in self.player.rglob("*"):
            if path.is_file() and path.relative_to(self.player).as_posix() not in self.before:
                path.unlink()
        copy_tree(self.backup, self.player, dirs_exist_ok=True)
        if hashes(self.player) != self.before:
            raise RuntimeError(f"Player restore failed; recovery backup retained at {self.backup}")
        self.restored = True
        self.workspace.data.update(state="active", reason=None)
        self.workspace.write()

    def __exit__(self, exc_type, exc, traceback):
        if self.closed:
            return
        self.closed = True
        try:
            self.restore()
        finally:
            try:
                self.workspace.__exit__(exc_type, exc, traceback)
            finally:
                self.lease.__exit__(exc_type, exc, traceback)

    def close(self):
        self.__exit__(None, None, None)


def snapshot_player(player: Path) -> PlayerState:
    stack = STACK.get()
    if stack is None:
        raise RuntimeError("Player backup requires an @experiment scope")
    return stack.enter_context(PlayerState(player))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    remove = sub.add_parser("clean")
    remove.add_argument("path", type=Path)
    recovery = sub.add_parser("recover")
    recovery.add_argument("path", type=Path)
    args = parser.parse_args()
    if args.command == "clean":
        clean(args.path)
    elif args.command == "recover":
        recover(args.path)
    else:
        for path in sorted(RUNS.glob("*")):
            path, data = owned(path)
            print(json.dumps({"path": str(path), "bytes": size(path), **data}))


if __name__ == "__main__":
    main()

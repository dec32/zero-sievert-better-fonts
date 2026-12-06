"""Shared locations for retained research data and disposable generated outputs."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "research/.cache"
EVIDENCE = ROOT / "research/evidence"
SPECIMENS = CACHE / "specimens"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def specimen_path(filename: str) -> Path:
    """Images are disposable outputs, never retained inside evidence/."""
    if Path(filename).name != filename:
        raise ValueError("Expected a specimen filename without directories")
    SPECIMENS.mkdir(parents=True, exist_ok=True)
    return SPECIMENS / filename


def artifact_reference(path: Path) -> str:
    path = path.resolve()
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)

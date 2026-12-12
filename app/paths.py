"""User-writable application locations. Never write beside the executable:
Program Files is read-only for standard users and one-file builds run from a temp
folder that is deleted on exit."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path


def _candidate_bases() -> list[Path]:
    override = os.environ.get("PHD_DATA_DIR")
    if override:
        return [Path(override)]
    out: list[Path] = []
    if os.name == "nt":
        for var in ("LOCALAPPDATA", "APPDATA"):
            if os.environ.get(var):
                out.append(Path(os.environ[var]) / "PatronHubDevs" / "ExcelImageOptimizer")
    else:
        out.append(Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "PatronHubDevs" / "ExcelImageOptimizer")
    out.append(Path.home() / ".patronhubdevs" / "ExcelImageOptimizer")
    out.append(Path(tempfile.gettempdir()) / "PatronHubDevs" / "ExcelImageOptimizer")
    return out


def _writable_dir(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / f".write_test_{os.getpid()}"
        probe.write_bytes(b"x")
        probe.unlink()
        return True
    except OSError:
        return False


def user_data_dir() -> Path:
    """First writable candidate; falls back to the temp directory instead of crashing."""
    bases = _candidate_bases()
    for base in bases:
        if _writable_dir(base):
            return base
    return bases[-1]  # last resort; callers must still handle OSError


def log_dir() -> Path:
    return user_data_dir() / "logs"


def cache_dir() -> Path:
    d = user_data_dir() / "cache"
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        d = Path(tempfile.gettempdir())
    return d


def resource_path(name: str) -> Path:
    """Locate a bundled data file (CHANGELOG.md, LICENSE) for source, standalone and one-file runs."""
    import sys
    candidates = [Path(__file__).resolve().parents[1] / name, Path(sys.argv[0]).resolve().parent / name]
    for c in candidates:
        if c.is_file():
            return c
    return candidates[0]

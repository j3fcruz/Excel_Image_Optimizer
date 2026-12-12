"""Pre-processing checks that turn obscure OS failures into actionable messages."""
from __future__ import annotations

import os
import shutil
import uuid
from pathlib import Path
from typing import Iterable

from app.exceptions import InsufficientDiskSpaceError, OutputNotWritableError, PathTooLongError

WINDOWS_MAX_PATH = 259


def ensure_output_dir_writable(out_dir: Path) -> None:
    """Create the folder if needed and prove we can create and delete a file in it."""
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        probe = out_dir / f".phd_write_test_{uuid.uuid4().hex}"
        probe.write_bytes(b"x")
        probe.unlink()
    except PermissionError as exc:
        raise OutputNotWritableError(f"Permission denied writing to '{out_dir}'.") from exc
    except OSError as exc:
        raise OutputNotWritableError(f"Cannot write to '{out_dir}': {exc.strerror or exc}") from exc


def required_bytes(source_size: int, split_mode: str, n_outputs: int, is_xls: bool) -> int:
    """Conservative estimate of peak staging + output usage (an estimate, not a guarantee)."""
    factor = {"none": 1.5, "independent": 2.5, "hidden": 1.0 + max(n_outputs, 1)}.get(split_mode, 2.0)
    if is_xls:
        factor += 1.0
    return int(source_size * factor) + 5 * 1024 * 1024


def ensure_disk_space(out_dir: Path, needed: int) -> None:
    target = out_dir
    while not target.exists() and target != target.parent:
        target = target.parent
    try:
        free = shutil.disk_usage(target).free
    except OSError:
        return  # cannot determine (e.g. unusual network share); do not block
    if free < needed:
        raise InsufficientDiskSpaceError(
            f"Not enough free disk space on the output drive: about {needed / 1048576:,.0f} MB needed, "
            f"{free / 1048576:,.0f} MB available.")


def ensure_path_lengths(paths: Iterable[Path], limit: int | None = None) -> None:
    """Windows limits classic paths to 260 characters unless long paths are enabled.
    With no explicit limit the check applies on Windows only."""
    if limit is None:
        if os.name != "nt":
            return
        limit = WINDOWS_MAX_PATH
    for p in paths:
        if len(str(p)) > limit:
            raise PathTooLongError(f"The output path is {len(str(p))} characters long (limit {limit}): {p.name}")

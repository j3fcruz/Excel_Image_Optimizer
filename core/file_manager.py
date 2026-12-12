"""Staging area and atomic publication of outputs."""
from __future__ import annotations

import os
import shutil
import tempfile
import time
from pathlib import Path

from app.exceptions import OutputExistsError

STAGING_PREFIX = ".phd_staging_"


class StagingArea:
    """Temp directory on the SAME volume as the destination, so os.replace is atomic."""

    def __init__(self, destination_dir: Path):
        destination_dir.mkdir(parents=True, exist_ok=True)
        self.cleanup_stale(destination_dir)
        self.path = Path(tempfile.mkdtemp(prefix=STAGING_PREFIX, dir=destination_dir))

    def __enter__(self) -> "StagingArea":
        return self

    def __exit__(self, *exc) -> None:
        self.cleanup()

    def cleanup(self) -> None:
        shutil.rmtree(self.path, ignore_errors=True)

    @staticmethod
    def cleanup_stale(destination_dir: Path, max_age_seconds: int = 3600) -> int:
        """Remove staging folders left behind by a crashed/killed run (older than max_age)."""
        removed = 0
        try:
            for child in destination_dir.iterdir():
                if child.is_dir() and child.name.startswith(STAGING_PREFIX):
                    if time.time() - child.stat().st_mtime > max_age_seconds:
                        shutil.rmtree(child, ignore_errors=True)
                        removed += 1
        except OSError:
            pass
        return removed


def _same_file(a: Path, b: Path) -> bool:
    try:
        if a.exists() and b.exists():
            return os.path.samefile(a, b)
    except OSError:
        pass
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def check_outputs(final_paths: list[Path], source: Path, allow_overwrite: bool) -> None:
    for p in final_paths:
        if _same_file(p, source):
            raise OutputExistsError([p])
    existing = [p for p in final_paths if p.exists()]
    if existing and not allow_overwrite:
        raise OutputExistsError(existing)


def publish(staged_to_final: list[tuple[Path, Path]]) -> None:
    """Move validated outputs into place; roll back everything if any step fails.

    Existing files that are being replaced are first moved aside (inside the staging
    folder, same volume) and restored on failure, so a failed run never destroys a
    previously valid output and never leaves a partial set behind.
    """
    backups: list[tuple[Path, Path]] = []
    published: list[Path] = []
    try:
        for i, (staged, final) in enumerate(staged_to_final):
            final.parent.mkdir(parents=True, exist_ok=True)
            if final.exists():
                bak = staged.parent / f"previous_{i}_{final.name}"
                os.replace(final, bak)
                backups.append((bak, final))
            os.replace(staged, final)
            published.append(final)
    except BaseException:
        for f in published:
            try:
                f.unlink()
            except OSError:
                pass
        for bak, final in backups:
            try:
                os.replace(bak, final)
            except OSError:
                pass
        raise

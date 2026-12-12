"""Pure-Python handling of dropped items (no Qt). The UI converts QMimeData URLs to
local path strings and calls classify_drop(); this keeps the logic fully testable.

Never assume a dropped URL is an ordinary path: file URLs can carry hosts (UNC shares),
percent-escapes and non-file schemes (http, mailto, virtual shell folders).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional
from urllib.parse import unquote, urlparse

from app.constants import MAX_DROPPED_FILES, SUPPORTED_INPUTS


def file_url_to_path(url: str) -> Optional[str]:
    """Convert a file:// URL to a local path string; None for other schemes.

    file:///C:/a%20b/x.xlsx  -> C:/a b/x.xlsx
    file://server/share/x.xlsx -> //server/share/x.xlsx  (UNC)
    """
    parsed = urlparse(url)
    if parsed.scheme.lower() != "file":
        return None
    path = unquote(parsed.path)
    if parsed.netloc and parsed.netloc.lower() != "localhost":
        return f"//{parsed.netloc}{path}"
    if len(path) >= 3 and path[0] == "/" and path[2] == ":":   # /C:/dir -> C:/dir
        path = path[1:]
    return path or None


@dataclass
class DropResult:
    accepted: list[Path] = field(default_factory=list)
    rejected: list[tuple[str, str]] = field(default_factory=list)   # (display name, reason)
    duplicates: list[str] = field(default_factory=list)
    skipped_subfolders: int = 0

    @property
    def summary(self) -> str:
        parts = [f"{len(self.accepted)} workbook(s) accepted"]
        if self.duplicates:
            parts.append(f"{len(self.duplicates)} duplicate(s) ignored")
        if self.rejected:
            parts.append(f"{len(self.rejected)} rejected")
        return ", ".join(parts)


def _key(path: Path) -> str:
    try:
        return os.path.normcase(os.path.realpath(path))
    except OSError:
        return os.path.normcase(str(path))


def classify_drop(paths: Iterable[str], existing: Iterable[Path] = (), *, max_files: int = MAX_DROPPED_FILES) -> DropResult:
    """Validate dropped local paths. Folders contribute their top-level workbooks only."""
    result = DropResult()
    seen = {_key(Path(p)) for p in existing}
    candidates: list[tuple[Path, bool]] = []   # (path, came_from_folder)
    for raw in paths:
        if not raw:
            continue
        p = Path(raw)
        try:
            if p.is_dir():
                children = sorted(c for c in p.iterdir() if c.is_file())
                result.skipped_subfolders += sum(1 for c in p.iterdir() if c.is_dir())
                candidates.extend((c, True) for c in children)
                continue
        except OSError as exc:
            result.rejected.append((p.name or raw, f"folder cannot be read ({exc.strerror or exc})"))
            continue
        candidates.append((p, False))
    for p, from_folder in candidates:
        name = p.name
        if name.startswith("~$"):
            if from_folder:
                continue
            result.rejected.append((name, "Excel lock file, not a workbook"))
            continue
        if p.suffix.lower() not in SUPPORTED_INPUTS:
            if from_folder:
                continue   # unrelated files inside a dropped folder are ignored silently
            result.rejected.append((name, f"unsupported file type '{p.suffix or '(none)'}'"))
            continue
        try:
            if not p.is_file():
                result.rejected.append((name, "file not found (moved, deleted or drive disconnected)"))
                continue
            with open(p, "rb"):
                pass
        except PermissionError:
            result.rejected.append((name, "permission denied"))
            continue
        except OSError as exc:
            result.rejected.append((name, f"cannot be opened ({exc.strerror or exc})"))
            continue
        k = _key(p)
        if k in seen:
            result.duplicates.append(name)
            continue
        if len(result.accepted) >= max_files:
            result.rejected.append((name, f"more than {max_files} files dropped; remaining files ignored"))
            continue
        seen.add(k)
        result.accepted.append(p)
    return result

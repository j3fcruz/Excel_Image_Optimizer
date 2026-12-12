"""Filesystem and ZIP helpers (no Excel knowledge here)."""
from __future__ import annotations

import hashlib
import re
import zipfile
from pathlib import Path
from typing import Callable, Iterable, Mapping, Optional


def sha256_file(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def sanitize_filename(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    if not name:
        name = "Worksheet"
    if name.split(".")[0].upper() in _RESERVED:
        name = "_" + name
    return name[:100]


def unique_filenames(stem: str, labels: Iterable[str], ext: str = ".xlsx") -> list[str]:
    used: set[str] = set()
    result = []
    for label in labels:
        safe = sanitize_filename(label)
        candidate, n = safe, 2
        while candidate.casefold() in used:
            candidate = f"{safe}_{n}"
            n += 1
        used.add(candidate.casefold())
        result.append(f"{sanitize_filename(stem)}_{candidate}{ext}")
    return result


def rewrite_zip(
    src,
    dst,
    replacements: Optional[Mapping[str, bytes]] = None,
    drop: Iterable[str] = (),
    progress: Optional[Callable[[int, int], None]] = None,
) -> None:
    """Copy a ZIP package entry-by-entry, optionally replacing/dropping entries.

    Untouched entries keep their original bytes, order, timestamps and compression
    method. Directory entries are not copied (OPC packages do not need them).
    """
    replacements = replacements or {}
    drop = set(drop)
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", allowZip64=True) as zout:
        infos = [i for i in zin.infolist() if not i.is_dir()]
        for n, info in enumerate(infos, 1):
            if info.filename in drop:
                continue
            data = replacements[info.filename] if info.filename in replacements else zin.read(info)
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = info.compress_type if info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) else zipfile.ZIP_DEFLATED
            zi.external_attr = info.external_attr
            zout.writestr(zi, data)
            if progress:
                progress(n, len(infos))

"""Runtime environment checks and diagnostics (no Qt imports; testable anywhere)."""
from __future__ import annotations

import os
import platform
import sys
from importlib import metadata
from typing import Optional

from app.constants import APP_VERSION, BUILD_ID, MIN_PYTHON, MIN_WINDOWS_BUILD


def windows_build() -> Optional[int]:
    if os.name != "nt":
        return None
    try:
        return int(sys.getwindowsversion().build)  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        return None


def is_elevated() -> bool:
    """True when running as Administrator (Windows blocks drag-and-drop from a normal Explorer)."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        return False


def runtime_problems(*, python_version=None, is_64bit=None, win_build="auto") -> list[str]:
    """Blocking problems that make the application unsupported on this computer."""
    problems = []
    pv = python_version or sys.version_info[:2]
    if tuple(pv) < MIN_PYTHON:
        problems.append(f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer is required (found {pv[0]}.{pv[1]}).")
    bits64 = (sys.maxsize > 2**32) if is_64bit is None else is_64bit
    if not bits64:
        problems.append("A 64-bit Windows/Python environment is required (Qt 6 / PySide6 has no 32-bit build).")
    build = windows_build() if win_build == "auto" else win_build
    if build is not None and build < MIN_WINDOWS_BUILD:
        problems.append(f"Windows 10 version 1809 (build {MIN_WINDOWS_BUILD}) or newer is required (found build {build}).")
    return problems


def dependency_versions() -> dict[str, str]:
    out = {}
    for dist in ("PySide6", "Pillow", "lxml", "openpyxl"):
        try:
            out[dist] = metadata.version(dist)
        except metadata.PackageNotFoundError:
            out[dist] = "not installed (or bundled without metadata)"
    return out


def diagnostics() -> dict[str, object]:
    """Environment summary for logs/reports. Contains no user data, paths or file names."""
    from core.conversion_service import conversion_backends
    return {
        "app_version": APP_VERSION,
        "build": BUILD_ID,
        "python": platform.python_version(),
        "frozen": bool(getattr(sys, "frozen", False) or "__compiled__" in globals()),
        "os": platform.platform(),
        "machine": platform.machine(),
        "windows_build": windows_build(),
        "elevated": is_elevated(),
        "dependencies": dependency_versions(),
        "xls_conversion_backends": conversion_backends(),
    }

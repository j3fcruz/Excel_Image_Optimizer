"""Last-resort error reporting for failures that happen before/outside the GUI.

A windowed (no-console) executable that fails to start would otherwise disappear silently.
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import traceback


def write_startup_error(text: str) -> str:
    try:
        from app.paths import user_data_dir
        path = user_data_dir() / "startup_error.txt"
        path.write_text(f"{dt.datetime.now().isoformat()}\n{text}\n", encoding="utf-8")
        return str(path)
    except OSError:
        return ""


def show_fatal(title: str, text: str) -> None:
    saved = write_startup_error(text)
    message = text + (f"\n\nDetails were saved to:\n{saved}" if saved else "")
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)  # MB_ICONERROR
            return
        except Exception:  # noqa: BLE001
            pass
    print(f"{title}\n{message}", file=sys.stderr)


def format_exception(exc_type, exc, tb) -> str:
    return "".join(traceback.format_exception(exc_type, exc, tb))

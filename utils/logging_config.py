"""Centralised logging. Logs never contain workbook cell content or passwords.

Logging must never prevent the application from starting: if the log file cannot be
opened the handler falls back to the temp directory and finally to a null handler.
"""
import logging
import tempfile
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

_CONFIGURED = False
_ACTIVE_LOG_FILE: Optional[Path] = None


def configure_logging(log_file: Path, level: int = logging.INFO) -> Optional[Path]:
    """Return the log file actually in use (None if logging is disabled)."""
    global _CONFIGURED, _ACTIVE_LOG_FILE
    if _CONFIGURED:
        return _ACTIVE_LOG_FILE
    root = logging.getLogger("phd")
    root.setLevel(level)
    candidates = [Path(log_file), Path(tempfile.gettempdir()) / "PatronHubDevs" / Path(log_file).name]
    for cand in candidates:
        try:
            cand.parent.mkdir(parents=True, exist_ok=True)
            handler = RotatingFileHandler(cand, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        except OSError:
            continue
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        root.addHandler(handler)
        _ACTIVE_LOG_FILE = cand
        break
    else:
        root.addHandler(logging.NullHandler())
    _CONFIGURED = True
    return _ACTIVE_LOG_FILE


def active_log_file() -> Optional[Path]:
    return _ACTIVE_LOG_FILE


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger("phd." + name)

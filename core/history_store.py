"""Persistent processing history (real records only; nothing is simulated)."""
from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

from app.paths import user_data_dir

MAX_RECORDS = 500


@dataclass
class HistoryRecord:
    when: str
    source_name: str
    source_path: str
    operation: str
    status: str
    output_names: list[str] = field(default_factory=list)
    output_dir: str = ""
    original_size: int = 0
    result_size: int = 0
    savings: Optional[int] = None      # single-output optimisation only
    validated: bool = False
    images_optimized: int = 0
    images_kept: int = 0
    report_path: str = ""
    report_text: str = ""


class HistoryStore:
    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else user_data_dir() / "history.json"

    def _read(self) -> list[dict]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except FileNotFoundError:
            return []
        except (OSError, ValueError):
            try:  # keep the unreadable file instead of destroying it
                shutil.copyfile(self.path, self.path.with_suffix(".corrupt"))
            except OSError:
                pass
            return []

    def _write(self, rows: list[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def add(self, record: HistoryRecord) -> None:
        try:
            rows = self._read()
            rows.append(asdict(record))
            self._write(rows[-MAX_RECORDS:])
        except OSError:
            pass

    def all(self) -> list[HistoryRecord]:
        known = HistoryRecord.__dataclass_fields__
        out = []
        for row in reversed(self._read()):
            try:
                out.append(HistoryRecord(**{k: v for k, v in row.items() if k in known}))
            except TypeError:
                continue
        return out

    def clear(self) -> None:
        self._write([])

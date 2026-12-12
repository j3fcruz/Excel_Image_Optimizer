"""Persistent user settings (JSON). Every field is consumed by the UI or the pipeline."""
from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Optional

from app.paths import user_data_dir

THEMES = ("light", "dark", "system")


@dataclass
class Settings:
    theme: str = "light"
    default_output_dir: str = ""        # empty = "<source folder>/optimized"
    optimize_images: bool = True
    jpeg_quality: int = 75
    max_dimension: int = 1920
    optimize_png: bool = True
    output_suffix: str = "_optimized"
    native_check: bool = False          # LibreOffice load test of every output
    write_report: bool = True           # JSON report next to the outputs
    sidebar_collapsed: bool = False


DEFAULTS = Settings()


def normalise(s: Settings) -> Settings:
    if s.theme not in THEMES:
        s.theme = DEFAULTS.theme
    s.jpeg_quality = max(30, min(95, int(s.jpeg_quality)))
    s.max_dimension = max(320, min(8000, int(s.max_dimension)))
    s.output_suffix = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", str(s.output_suffix)).strip()[:40]
    s.default_output_dir = str(s.default_output_dir or "")
    for name in ("optimize_images", "optimize_png", "native_check", "write_report", "sidebar_collapsed"):
        setattr(s, name, bool(getattr(s, name)))
    return s


class SettingsStore:
    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else user_data_dir() / "settings.json"
        self.settings = self.load()

    def load(self) -> Settings:
        s = Settings()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            known = {f.name for f in fields(Settings)}
            for k, v in data.items():
                if k in known and isinstance(v, type(getattr(s, k))):
                    setattr(s, k, v)
        except (OSError, ValueError):
            pass
        return normalise(s)

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(asdict(self.settings), indent=2), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass  # settings still apply for this session; never crash the UI

    def update(self, **changes) -> Settings:
        for k, v in changes.items():
            if not hasattr(self.settings, k):
                raise KeyError(k)
            setattr(self.settings, k, v)
        normalise(self.settings)
        self.save()
        return self.settings

    def reset(self) -> Settings:
        self.settings = Settings()
        self.save()
        return self.settings

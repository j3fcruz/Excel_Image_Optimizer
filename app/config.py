"""Runtime configuration (paths, defaults). No path here depends on the install location."""
from dataclasses import dataclass
from pathlib import Path

from app.paths import log_dir


@dataclass(frozen=True)
class AppConfig:
    default_quality: int = 75
    default_max_dimension: int = 1920

    @property
    def log_dir(self) -> Path:
        return log_dir()

    @property
    def log_file(self) -> Path:
        return self.log_dir / "excel_image_optimizer.log"


CONFIG = AppConfig()

"""Single source of truth for output file names (pipeline AND UI preview)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from core.models import SplitMode
from utils.file_utils import unique_filenames


@dataclass(frozen=True)
class PlannedOutput:
    sheet: str
    path: Path


def plan_outputs(source: Path, output_dir: Path, mode: SplitMode, sheet_names: Iterable[str],
                 suffix: str = "_optimized", output_file: Optional[Path] = None, ext: str = ".xlsx") -> list[PlannedOutput]:
    source, output_dir = Path(source), Path(output_dir)
    if mode == SplitMode.NONE:
        path = Path(output_file) if output_file else output_dir / f"{source.stem}{suffix}{ext}"
        return [PlannedOutput("", path)]
    names = list(sheet_names)
    return [PlannedOutput(s, output_dir / f) for s, f in zip(names, unique_filenames(source.stem, names, ext))]

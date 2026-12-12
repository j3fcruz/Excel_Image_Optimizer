"""Sequential batch processing of several workbooks with one shared cancel token."""
from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Callable, Optional

from core.models import ProcessingOptions, ProcessingReport, Status
from core.processing_pipeline import ProcessingPipeline
from utils.cancel import CancelToken


class BatchRunner:
    def __init__(self, template: ProcessingOptions, sources: list[Path], *, output_dir: Optional[Path] = None,
                 progress: Optional[Callable[[int, str], None]] = None, cancel: Optional[CancelToken] = None):
        self.template = template
        self.sources = [Path(s) for s in sources]
        self.output_dir = output_dir          # None = "<source folder>/optimized" per workbook
        self.progress = progress or (lambda p, m: None)
        self.cancel = cancel or CancelToken()

    def run(self) -> list[ProcessingReport]:
        n = len(self.sources)
        reports: list[ProcessingReport] = []
        published: set[str] = set()
        for i, src in enumerate(self.sources):
            if self.cancel.cancelled:
                rep = ProcessingReport(source=str(src), status=Status.CANCELLED,
                                       error="Not started: the batch was cancelled.", failed_stage="cancelled")
                reports.append(rep)
                continue
            out_dir = self.output_dir or (src.parent / "optimized")
            opts = dataclasses.replace(self.template, source=src, output_dir=out_dir, output_file=None)

            def prog(pct: int, msg: str, i=i, name=src.name) -> None:
                self.progress(int((i + pct / 100) / n * 100), f"[{i + 1}/{n}] {name}: {msg}" if n > 1 else msg)

            rep = ProcessingPipeline(opts, prog, self.cancel).run()
            # Two workbooks of this batch must never silently overwrite each other's output.
            clash = [p for p in rep.existing_outputs if str(Path(p).resolve()) in published]
            if clash:
                rep.existing_outputs = []
                rep.error = ("Output name collision: another workbook in this batch already produced "
                             + ", ".join(Path(p).name for p in clash))
                rep.error_hint = "Process these workbooks separately or choose different output folders."
            published.update(str(Path(o.path).resolve()) for o in rep.outputs if rep.status in (Status.COMPLETED, Status.COMPLETED_WITH_WARNINGS))
            reports.append(rep)
        return reports


def overall_status(reports: list[ProcessingReport]) -> Status:
    """Worst status wins; an empty batch is a failure."""
    order = [Status.VALIDATION_FAILED, Status.FAILED, Status.CANCELLED, Status.COMPLETED_WITH_WARNINGS, Status.COMPLETED]
    for st in order:
        if any(r.status == st for r in reports):
            return st
    return Status.FAILED

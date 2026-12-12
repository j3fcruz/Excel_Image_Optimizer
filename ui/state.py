"""UI state controller: queue of workbooks, background jobs, shared status.

Pages are views; all state changes and all threads live here, so two pages can never start
conflicting operations and a job can never be started twice.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import QObject, QThread, Signal, Slot

from app.exceptions import OptimizerError
from app.services import ProcessingService, SourceInspection
from core.batch import overall_status
from core.models import ProcessingOptions, ProcessingReport, Status
from utils.cancel import CancelToken
from utils.drop_handling import DropResult, classify_drop
from utils.validation_utils import detect_format
from ui.worker import TaskWorker


class AppState(QObject):
    sources_changed = Signal()
    inspection_changed = Signal()
    busy_changed = Signal(bool)
    progress = Signal(int, str)
    job_finished = Signal(object, str)          # (reports, owner page)
    overwrite_needed = Signal(object, object)   # (existing output paths, sources to retry)
    history_changed = Signal()
    settings_changed = Signal()
    context_changed = Signal()
    notify = Signal(str, str)                   # (kind, message)

    def __init__(self, service: ProcessingService, parent=None):
        super().__init__(parent)
        self.service = service
        self.sources: list[Path] = []
        self.inspection: Optional[SourceInspection] = None
        self.output_dir_override: Optional[Path] = None
        self.busy = False
        self.inspecting = False
        self.job_owner = ""
        self.state_text = "Ready"
        self.validation_text = "-"
        self.last_reports: list[ProcessingReport] = []
        self._cancel: Optional[CancelToken] = None
        self._carry: list[ProcessingReport] = []
        self._pending_job: Optional[tuple] = None
        self._tasks: dict[int, tuple] = {}
        self._next_job = 0

    # ---- queue ---------------------------------------------------------------------
    def set_sources(self, paths, *, append: bool = False) -> DropResult:
        """Validate dropped/browsed items and rebuild the queue. Never raises."""
        if self.busy:
            self.notify.emit("warning", "Processing is running; wait until it finishes before changing the selection.")
            return DropResult()
        result = classify_drop(paths, existing=self.sources if append else ())
        usable: list[Path] = []
        for p in result.accepted:
            try:
                detect_format(p)
                usable.append(p)
            except OptimizerError as exc:
                result.rejected.append((p.name, f"{exc} {exc.hint}".strip()))
            except Exception as exc:  # noqa: BLE001
                result.rejected.append((p.name, str(exc)))
        result.accepted = usable
        queue = (list(self.sources) if append else []) + usable
        if not queue:
            self.notify.emit("warning", self._rejection_text(result) or "No supported workbook (.xls, .xlsx, .xlsm) was found.")
            return result
        self.sources = queue
        self.last_reports = []
        self.state_text, self.validation_text = "Ready", "-"
        self.inspection = None
        self.sources_changed.emit()
        self.context_changed.emit()
        if len(queue) == 1:
            self._inspect(queue[0])
        self.notify.emit("warning" if (result.rejected or result.duplicates) else "info",
                         f"{result.summary}." + (" " + self._rejection_text(result) if result.rejected else ""))
        return result

    @staticmethod
    def _rejection_text(result: DropResult) -> str:
        return "; ".join(f"{n}: {why}" for n, why in result.rejected[:3]) + (f" (+{len(result.rejected) - 3} more)" if len(result.rejected) > 3 else "")

    def clear_sources(self) -> None:
        if self.busy:
            return
        self.sources, self.inspection, self.last_reports = [], None, []
        self.state_text, self.validation_text = "Ready", "-"
        self.sources_changed.emit()
        self.inspection_changed.emit()
        self.context_changed.emit()

    def _inspect(self, path: Path) -> None:
        self.inspecting = True
        self.busy_changed.emit(self.busy)

        def done(result, error):
            self.inspecting = False
            if error is not None or result is None:
                self.inspection = SourceInspection(path=path, message=f"Inspection failed: {error}", hint="Check that the file is accessible.")
            elif path in self.sources:
                self.inspection = result
            self.inspection_changed.emit()
            self.busy_changed.emit(self.busy)

        self._run_task(lambda _cb: self.service.inspect(path), None, done)

    # ---- jobs ----------------------------------------------------------------------
    @property
    def effective_output_dir(self) -> Optional[Path]:
        if not self.sources:
            return None
        return self.service.output_dir_for(self.sources[0], self.output_dir_override)

    def can_start(self) -> bool:
        return bool(self.sources) and not self.busy and not self.inspecting

    def start_job(self, template: ProcessingOptions, owner: str, *, only: Optional[list[Path]] = None, carry: Optional[list] = None) -> bool:
        if not self.can_start() and not (only and not self.busy):
            return False
        sources = only or self.sources
        self._pending_job = (template, owner)
        self._carry = carry or []
        self._cancel = CancelToken()
        self.busy, self.job_owner = True, owner
        self.state_text = Status.PROCESSING.value
        self.validation_text = "running"
        self.busy_changed.emit(True)
        self.context_changed.emit()
        out = self.output_dir_override
        cancel = self._cancel

        def work(cb: Callable[[int, str], None]):
            return self.service.run_batch(template, sources, out, cb, cancel)

        self._run_task(work, self.progress.emit, self._job_done)
        return True

    def cancel(self) -> None:
        if self._cancel is not None:
            self._cancel.cancel()
            self.notify.emit("info", "Cancelling... the current step finishes first and nothing will be published.")

    def _job_done(self, reports, error) -> None:
        owner = self.job_owner
        self.busy, self._cancel = False, None
        if error is not None or reports is None:
            reports = [ProcessingReport(source=str(self.sources[0]) if self.sources else "", status=Status.FAILED, failed_stage="worker",
                                        error=f"{type(error).__name__}: {error}" if error else "No result",
                                        error_hint="This is a bug. Use Help > Copy diagnostics and contact support.")]
        retry = [Path(r.source) for r in reports if r.status == Status.FAILED and r.existing_outputs]
        if retry and self._pending_job:
            existing = [p for r in reports for p in r.existing_outputs]
            done = [r for r in reports if Path(r.source) not in retry]
            self.busy_changed.emit(False)
            self.overwrite_needed.emit(existing, (retry, self._carry + done, reports))
            return
        all_reports = self._carry + reports
        self._carry = []
        self._finish(all_reports, owner)

    def resolve_overwrite(self, approved: bool, payload) -> None:
        retry, carry, original = payload
        if approved and self._pending_job:
            template, owner = self._pending_job
            import dataclasses
            if self.start_job(dataclasses.replace(template, allow_overwrite=True), owner, only=retry, carry=carry):
                return
        self._finish(original, self.job_owner)

    def _finish(self, reports: list, owner: str) -> None:
        self.last_reports = reports
        status = overall_status(reports)
        self.state_text = status.value
        outputs = [o for r in reports for o in r.outputs]
        ok = status in (Status.COMPLETED, Status.COMPLETED_WITH_WARNINGS)
        self.validation_text = "passed" if ok and outputs and all(o.validated for o in outputs) else ("not passed" if outputs or not ok else "-")
        self.job_owner = ""
        self.busy_changed.emit(False)
        self.context_changed.emit()
        self.history_changed.emit()
        self.job_finished.emit(reports, owner)

    # ---- settings ------------------------------------------------------------------
    def update_settings(self, **changes) -> None:
        self.service.settings_store.update(**changes)
        self.settings_changed.emit()

    def reset_settings(self) -> None:
        self.service.settings_store.reset()
        self.settings_changed.emit()

    # ---- threads -------------------------------------------------------------------
    def _run_task(self, fn, on_progress, on_done) -> None:
        """Run fn off the GUI thread. Results come back through QObject slots of THIS object, so Qt
        delivers them on the GUI thread (a plain closure would run on the worker thread)."""
        self._next_job += 1
        job_id = self._next_job
        thread = QThread(self)
        worker = TaskWorker(fn, job_id)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(self._on_task_progress)
        worker.finished.connect(self._on_task_finished)
        self._tasks[job_id] = (thread, worker, on_progress, on_done)
        thread.start()

    @Slot(int, str)
    def _on_task_progress(self, pct: int, msg: str) -> None:
        self.progress.emit(pct, msg)

    @Slot(int, object, object)
    def _on_task_finished(self, job_id: int, result, error) -> None:
        thread, worker, _on_progress, on_done = self._tasks.pop(job_id)
        thread.quit()
        thread.wait()
        worker.deleteLater()
        thread.deleteLater()
        on_done(result, error)

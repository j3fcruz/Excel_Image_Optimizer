"""Background worker: everything slow (inspection, processing) runs off the GUI thread."""
from typing import Callable

from PySide6.QtCore import QObject, Signal, Slot

from utils.logging_config import get_logger

log = get_logger("worker")


class TaskWorker(QObject):
    progress = Signal(int, str)
    finished = Signal(int, object, object)   # (job id, result, exception-or-None)

    def __init__(self, fn: Callable[[Callable[[int, str], None]], object], job_id: int):
        super().__init__()
        self._fn = fn
        self._job_id = job_id

    @Slot()
    def run(self) -> None:
        try:
            result = self._fn(lambda p, m: self.progress.emit(p, m))
            self.finished.emit(self._job_id, result, None)
        except Exception as exc:  # noqa: BLE001 - the thread must always report back
            log.exception("Background task crashed")
            self.finished.emit(self._job_id, None, exc)

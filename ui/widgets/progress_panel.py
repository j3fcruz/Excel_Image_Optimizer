import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QProgressBar

from ui.widgets.card import Card, make_label
from ui.widgets.status_badge import StatusBadge


class ProgressPanel(Card):
    """Shows only what the backend really reports: the stage message and its percentage.
    Image/validation badges are derived from the pipeline's fixed percentage bands."""

    def __init__(self, parent=None):
        super().__init__("Processing", parent=parent)
        self.operation = make_label("", wrap=True)
        self.filename = make_label("", "muted", wrap=True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.elapsed = make_label("Elapsed: 0 s", "caption")
        badges = QHBoxLayout()
        self.images = StatusBadge("Images: waiting", "neutral")
        self.validation = StatusBadge("Validation: waiting", "neutral")
        badges.addWidget(self.images)
        badges.addWidget(self.validation)
        badges.addStretch()
        for w in (self.operation, self.filename, self.bar):
            self.add(w)
        self.add(badges)
        self.add(self.elapsed)
        self._t0 = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

    def start(self, filename: str, optimizing: bool) -> None:
        self._optimizing = optimizing
        self._t0 = time.monotonic()
        self.filename.setText(filename)
        self.bar.setValue(0)
        self.operation.setText("Starting...")
        self.images.set_status("Images: waiting" if optimizing else "Images: not requested", "neutral")
        self.validation.set_status("Validation: waiting", "neutral")
        self._timer.start()
        self._tick()

    def update_progress(self, pct: int, msg: str) -> None:
        self.bar.setValue(max(0, min(100, pct)))
        self.operation.setText(msg)
        if self._optimizing:
            if pct < 35:
                self.images.set_status("Images: waiting", "neutral")
            elif pct < 65:
                self.images.set_status("Images: optimising", "processing")
            else:
                self.images.set_status("Images: done", "success")
        if pct >= 92:
            self.validation.set_status("Validation: running", "processing")

    def finish(self, validated: bool | None) -> None:
        self._timer.stop()
        if validated is True:
            self.validation.set_status("Validation: passed", "success")
        elif validated is False:
            self.validation.set_status("Validation: not passed", "error")

    def _tick(self) -> None:
        self.elapsed.setText(f"Elapsed: {int(time.monotonic() - self._t0)} s")

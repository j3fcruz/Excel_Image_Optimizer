from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel

from app.constants import APP_VERSION, PUBLISHER
from ui.widgets.elided_label import ElidedLabel
from ui.widgets.status_badge import StatusBadge


class StatusStrip(QFrame):
    """Compact bottom strip: state, input, output, validation, version/publisher."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("StatusBar")
        self.setFixedHeight(34)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 2, 12, 2)
        lay.setSpacing(14)
        self.badge = StatusBadge("Ready")
        self.input = ElidedLabel("Input: none")
        self.output = ElidedLabel("Output: -")
        self.validation = ElidedLabel("Validation: -")
        self.brand = QLabel(f"{PUBLISHER}  |  v{APP_VERSION}")
        self.brand.setProperty("role", "caption")
        lay.addWidget(self.badge)
        lay.addWidget(self.input, 3)
        lay.addWidget(self.output, 3)
        lay.addWidget(self.validation, 1)
        lay.addWidget(self.brand)

    def update_from(self, state) -> None:
        self.badge.set_status(state.state_text)
        n = len(state.sources)
        self.input.setText("Input: none" if n == 0 else f"Input: {state.sources[0]}" if n == 1 else f"Input: {n} workbooks queued")
        out = state.effective_output_dir
        self.output.setText(f"Output: {out}" if out else "Output: -")
        self.output.setToolTip(str(out) if out else "")
        self.input.setToolTip("\n".join(str(p) for p in state.sources[:10]))
        self.validation.setText(f"Validation: {state.validation_text}")

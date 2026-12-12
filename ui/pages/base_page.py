from pathlib import Path

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from ui.design_tokens import SIZES, SPACING
from ui.widgets.card import make_label


def open_path(path) -> None:
    p = Path(path)
    if p.exists():
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))


class BasePage(QScrollArea):
    """Scrollable page with a centred content column (max width) so nothing is ever clipped."""
    navigate = Signal(str)
    key = ""
    drop_zones: list = []

    def __init__(self, title: str, subtitle: str, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        outer = QWidget()
        outer.setObjectName("PageBody")
        self.setWidget(outer)
        row = QHBoxLayout(outer)
        row.setContentsMargins(SPACING["xl"], SPACING["xl"], SPACING["xl"], SPACING["xl"])
        column = QWidget()
        column.setMaximumWidth(SIZES["content_max_w"])
        row.addWidget(column, 1)
        self.body = QVBoxLayout(column)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(SPACING["lg"])
        self.body.addWidget(make_label(title, "title"))
        sub = make_label(subtitle, "muted", wrap=True)
        self.body.addWidget(sub)
        self.drop_zones = []

    def finish_layout(self) -> None:
        self.body.addStretch(1)

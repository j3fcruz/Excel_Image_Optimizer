from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel

from ui import icons
from ui.theme_manager import theme

_ICON = {"success": "circle-check", "warning": "triangle-alert", "error": "circle-x", "info": "info"}


class Toast(QFrame):
    """Non-blocking notification anchored to the bottom-right of its parent window."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("Toast")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 14, 8)
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(18, 18)
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setMaximumWidth(380)
        lay.addWidget(self.icon_label)
        lay.addWidget(self.text)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def show_message(self, kind: str, message: str, msec: int = 4500) -> None:
        self.text.setText(message)
        self.icon_label.setPixmap(icons.render_pixmap(_ICON.get(kind, "info"), 18, theme.palette.toast_text))
        self.adjustSize()
        self.reposition()
        self.show()
        self.raise_()
        self._timer.start(msec)

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is not None:
            self.move(max(8, parent.width() - self.width() - 20), max(8, parent.height() - self.height() - 48))

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel

from ui import icons
from ui.styles import STATE_KINDS
from ui.theme_manager import theme
from ui.widgets.action_button import repolish

_ICON = {"neutral": "info", "processing": "loader", "info": "info", "success": "circle-check", "warning": "triangle-alert", "error": "circle-x"}


class StatusBadge(QFrame):
    def __init__(self, text: str = "Ready", kind: str = "neutral", parent=None):
        super().__init__(parent)
        self._kind = kind
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 3, 10, 3)
        lay.setSpacing(6)
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(16, 16)
        self.text_label = QLabel(text)
        lay.addWidget(self.icon_label)
        lay.addWidget(self.text_label)
        theme.changed.connect(self._refresh)
        self.set_status(text, kind)

    def set_status(self, text: str, kind: str | None = None) -> None:
        self._kind = kind or STATE_KINDS.get(text, "neutral")
        self.text_label.setText(text)
        self.setProperty("badge", self._kind)
        self.text_label.setProperty("badgeText", self._kind)
        repolish(self)
        repolish(self.text_label)
        self._refresh()

    def _refresh(self) -> None:
        p = theme.palette
        color = {"neutral": p.text, "processing": p.accent_text, "info": p.accent_text, "success": p.success, "warning": p.warning, "error": p.danger}[self._kind]
        self.icon_label.setPixmap(icons.render_pixmap(_ICON[self._kind], 16, color))

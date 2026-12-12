from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ui import icons
from ui.design_tokens import SPACING
from ui.theme_manager import theme


def make_label(text: str = "", role: str = "", wrap: bool = False) -> QLabel:
    label = QLabel(text)
    if role:
        label.setProperty("role", role)
    label.setWordWrap(wrap)
    return label


class Card(QFrame):
    """Surface with a subtle border; optional heading."""

    def __init__(self, title: str = "", subtitle: str = "", parent=None):
        super().__init__(parent)
        self.setProperty("card", True)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(SPACING["lg"], SPACING["lg"], SPACING["lg"], SPACING["lg"])
        self.body.setSpacing(SPACING["md"])
        if title:
            self.body.addWidget(make_label(title, "subtitle"))
        if subtitle:
            self.body.addWidget(make_label(subtitle, "muted", wrap=True))

    def add(self, widget_or_layout) -> None:
        if isinstance(widget_or_layout, QWidget):
            self.body.addWidget(widget_or_layout)
        else:
            self.body.addLayout(widget_or_layout)


class Banner(QFrame):
    """Inline information/warning strip (not a modal)."""

    def __init__(self, text: str, kind: str = "info", icon_name: str = "info", parent=None):
        super().__init__(parent)
        self.setProperty("banner", kind)
        self._icon_name, self._kind = icon_name, kind
        lay = QHBoxLayout(self)
        lay.setContentsMargins(SPACING["md"], SPACING["sm"], SPACING["md"], SPACING["sm"])
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(20, 20)
        self.text_label = make_label(text, wrap=True)
        lay.addWidget(self.icon_label)
        lay.addWidget(self.text_label, 1)
        theme.changed.connect(self._refresh)
        self._refresh()

    def set_text(self, text: str) -> None:
        self.text_label.setText(text)

    def _refresh(self) -> None:
        p = theme.palette
        color = p.warning if self._kind == "warning" else p.accent_text
        self.icon_label.setPixmap(icons.render_pixmap(self._icon_name, 20, color))


def clear_layout(layout) -> None:
    """Remove and schedule deletion of every widget in a layout."""
    for i in reversed(range(layout.count())):
        item = layout.takeAt(i)
        widget = item.widget() if item is not None else None
        if widget is not None:
            widget.deleteLater()

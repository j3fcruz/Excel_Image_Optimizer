from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout

from ui import icons
from ui.theme_manager import theme
from ui.widgets.card import Card, make_label


class StatisticsCard(Card):
    def __init__(self, title: str, icon_name: str, parent=None):
        super().__init__(parent=parent)
        self._icon_name = icon_name
        head = QHBoxLayout()
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(20, 20)
        head.addWidget(self.icon_label)
        head.addWidget(make_label(title, "muted"), 1)
        self.add(head)
        self.value = make_label("-", "value")
        self.caption = make_label("", "caption", wrap=True)
        self.add(self.value)
        self.add(self.caption)
        theme.changed.connect(self._refresh)
        self._refresh()

    def set_values(self, value: str, caption: str = "") -> None:
        self.value.setText(value)
        self.caption.setText(caption)

    def _refresh(self) -> None:
        self.icon_label.setPixmap(icons.render_pixmap(self._icon_name, 20, theme.palette.accent_text))

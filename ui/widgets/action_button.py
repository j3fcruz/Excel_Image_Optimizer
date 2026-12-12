from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QPushButton, QToolButton

from ui import icons
from ui.design_tokens import SIZES
from ui.theme_manager import theme


def repolish(widget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)


class ActionButton(QPushButton):
    """variant: primary | secondary | ghost | danger. Same size/box model for all variants."""

    def __init__(self, text: str = "", icon_name: str | None = None, variant: str = "secondary", parent=None):
        super().__init__(text, parent)
        self._icon_name = icon_name
        self._variant = variant
        self.setProperty("variant", variant)
        self.setMinimumHeight(SIZES["button_h"])
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setIconSize(QSize(SIZES["icon_sm"], SIZES["icon_sm"]))
        theme.changed.connect(self._refresh_icon)
        self._refresh_icon()

    def _refresh_icon(self) -> None:
        if not self._icon_name:
            return
        p = theme.palette
        color = {"primary": p.on_accent, "danger": p.danger}.get(self._variant, p.accent_text)
        self.setIcon(icons.icon(self._icon_name, color, SIZES["icon_sm"]))


class IconButton(QToolButton):
    def __init__(self, icon_name: str, tooltip: str, parent=None):
        super().__init__(parent)
        self._icon_name = icon_name
        self.setProperty("variant", "icon")
        self.setToolTip(tooltip)
        self.setAccessibleName(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setIconSize(QSize(SIZES["icon_md"], SIZES["icon_md"]))
        theme.changed.connect(self._refresh)
        self._refresh()

    def _refresh(self) -> None:
        self.setIcon(icons.icon(self._icon_name, theme.palette.accent_text, SIZES["icon_md"]))

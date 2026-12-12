"""Theme manager: applies a palette to the whole application and notifies widgets."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication

from app.paths import cache_dir
from ui import icons
from ui.design_tokens import DARK, LIGHT, PALETTES, Palette
from ui.styles import build_stylesheet


class ThemeManager(QObject):
    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._mode = "light"
        self._palette: Palette = LIGHT
        self._app: QApplication | None = None

    @property
    def palette(self) -> Palette:
        return self._palette

    @property
    def mode(self) -> str:
        return self._mode

    def attach(self, app: QApplication) -> None:
        self._app = app
        app.setStyle("Fusion")          # same rendering base on every Windows version
        hints = app.styleHints()
        if hasattr(hints, "colorSchemeChanged"):
            hints.colorSchemeChanged.connect(lambda *_: self._mode == "system" and self.apply())

    def _system_is_dark(self) -> bool:
        hints = QGuiApplication.styleHints()
        scheme = getattr(hints, "colorScheme", None)
        if scheme is None:
            return False
        try:
            from PySide6.QtCore import Qt
            return scheme() == Qt.ColorScheme.Dark
        except Exception:  # noqa: BLE001
            return False

    def set_mode(self, mode: str) -> None:
        self._mode = mode if mode in ("light", "dark", "system") else "light"
        self.apply()

    def apply(self) -> None:
        name = ("dark" if self._system_is_dark() else "light") if self._mode == "system" else self._mode
        self._palette = PALETTES[name]
        p = self._palette
        assets = {}
        try:
            folder = cache_dir()
            check, chev = folder / f"check_{name}.png", folder / f"chevron_{name}.png"
            if icons.write_asset("check", p.on_accent, str(check)):
                assets["check"] = check.as_posix()
            if icons.write_asset("chevron-down", p.text, str(chev)):
                assets["chevron"] = chev.as_posix()
        except OSError:
            pass
        if self._app is not None:
            qp = QPalette()
            qp.setColor(QPalette.ColorRole.Window, QColor(p.bg))
            qp.setColor(QPalette.ColorRole.WindowText, QColor(p.text))
            qp.setColor(QPalette.ColorRole.Base, QColor(p.input_bg))
            qp.setColor(QPalette.ColorRole.AlternateBase, QColor(p.table_alt))
            qp.setColor(QPalette.ColorRole.Text, QColor(p.text))
            qp.setColor(QPalette.ColorRole.Button, QColor(p.surface))
            qp.setColor(QPalette.ColorRole.ButtonText, QColor(p.text))
            qp.setColor(QPalette.ColorRole.Highlight, QColor(p.accent))
            qp.setColor(QPalette.ColorRole.HighlightedText, QColor(p.on_accent))
            qp.setColor(QPalette.ColorRole.ToolTipBase, QColor(p.toast_bg))
            qp.setColor(QPalette.ColorRole.ToolTipText, QColor(p.toast_text))
            self._app.setPalette(qp)
            self._app.setStyleSheet(build_stylesheet(p, assets))
        self.changed.emit()


theme = ThemeManager()

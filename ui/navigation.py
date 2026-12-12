"""Left sidebar: brand, navigation, collapse toggle."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from app.constants import APP_SHORT_NAME, APP_VERSION, PUBLISHER
from ui import icons
from ui.design_tokens import SIZES
from ui.theme_manager import theme

NAV_ITEMS = [
    ("dashboard", "Dashboard", "dashboard", "Ctrl+1"),
    ("optimize", "Optimize Workbook", "image", "Ctrl+2"),
    ("split", "Split Workbook", "files", "Ctrl+3"),
    ("history", "Processing History", "history", "Ctrl+4"),
    ("settings", "Settings", "settings", "Ctrl+5"),
    ("about", "About", "info", "Ctrl+6"),
]


class Sidebar(QFrame):
    page_requested = Signal(str)
    collapsed_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self._collapsed = False
        self._buttons: dict[str, QPushButton] = {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 16, 12, 12)
        lay.setSpacing(4)
        brand = QHBoxLayout()
        self.logo = QLabel()
        self.logo.setPixmap(icons.brand_pixmap(36))
        self.logo.setFixedSize(36, 36)
        self.brand_text = QLabel(f"{PUBLISHER.replace(' IT Services', '')}\n{APP_SHORT_NAME}")
        self.brand_text.setProperty("role", "caption")
        brand.addWidget(self.logo)
        brand.addWidget(self.brand_text, 1)
        lay.addLayout(brand)
        lay.addSpacing(16)
        group = QButtonGroup(self)
        group.setExclusive(True)
        for key, text, icon_name, shortcut in NAV_ITEMS:
            b = QPushButton(text)
            b.setProperty("nav", True)
            b.setCheckable(True)
            b.setToolTip(f"{text} ({shortcut})")
            b.setAccessibleName(text)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setIconSize(QSize(SIZES["icon_md"], SIZES["icon_md"]))
            b.clicked.connect(lambda _=False, k=key: self.page_requested.emit(k))
            group.addButton(b)
            lay.addWidget(b)
            self._buttons[key] = b
        lay.addStretch()
        self.version = QLabel(f"v{APP_VERSION}")
        self.version.setProperty("role", "caption")
        lay.addWidget(self.version)
        self.toggle = QPushButton("Collapse")
        self.toggle.setProperty("nav", True)
        self.toggle.setToolTip("Collapse or expand the sidebar")
        self.toggle.setAccessibleName("Collapse sidebar")
        self.toggle.setIconSize(QSize(SIZES["icon_md"], SIZES["icon_md"]))
        self.toggle.clicked.connect(lambda: self.set_collapsed(not self._collapsed, user=True))
        lay.addWidget(self.toggle)
        theme.changed.connect(self._refresh_icons)
        self._refresh_icons()
        self.set_collapsed(False)

    @property
    def collapsed(self) -> bool:
        return self._collapsed

    def set_active(self, key: str) -> None:
        if key in self._buttons:
            self._buttons[key].setChecked(True)

    def set_collapsed(self, collapsed: bool, user: bool = False) -> None:
        self._collapsed = collapsed
        self.setFixedWidth(SIZES["sidebar_collapsed_w"] if collapsed else SIZES["sidebar_w"])
        for key, text, _i, _s in NAV_ITEMS:
            self._buttons[key].setText("" if collapsed else text)
        self.toggle.setText("" if collapsed else "Collapse")
        self.brand_text.setVisible(not collapsed)
        self.version.setVisible(not collapsed)
        self.collapsed_changed.emit(collapsed) if user else None

    def _refresh_icons(self) -> None:
        color = theme.palette.sidebar_text_active
        for key, _t, icon_name, _s in NAV_ITEMS:
            self._buttons[key].setIcon(icons.icon(icon_name, color, SIZES["icon_md"]))
        self.toggle.setIcon(icons.icon("panel-left", color, SIZES["icon_md"]))

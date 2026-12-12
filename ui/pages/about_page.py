from pathlib import Path

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QPlainTextEdit

from app.constants import APP_SHORT_NAME, APP_VERSION, PUBLISHER, TAGLINE
from app.paths import resource_path
from ui import icons
from ui.pages.base_page import BasePage
from ui.state import AppState
from ui.widgets.card import clear_layout, Card, make_label


def read_text_resource(name: str, limit: int = 60000) -> str:
    try:
        return resource_path(name).read_text(encoding="utf-8")[:limit]
    except OSError:
        return f"{name} is not bundled with this installation."


def license_summary() -> str:
    text = read_text_resource("LICENSE", 2000)
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    return first if "not bundled" not in text else "License file not bundled with this installation."


class AboutPage(BasePage):
    key = "about"

    def __init__(self, state: AppState, parent=None):
        super().__init__("About", "", parent)
        self.state = state
        head = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(icons.brand_pixmap(64))
        logo.setFixedSize(64, 64)
        names = [make_label("PatronHubDevs", "display"), make_label(APP_SHORT_NAME, "title"), make_label(TAGLINE, "muted")]
        col = []
        head.addWidget(logo)
        from PySide6.QtWidgets import QVBoxLayout
        v = QVBoxLayout()
        for n in names:
            v.addWidget(n)
        head.addLayout(v, 1)
        self.body.addLayout(head)

        self.info = Card("Application information")
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(16)
        self.info.add(self.grid)
        self.body.addWidget(self.info)

        lic = Card("License and copyright")
        lic.add(make_label(license_summary(), wrap=True))
        lic.add(make_label(f"Copyright (c) {PUBLISHER}. See the LICENSE file shipped with the application for the full terms.", "muted", wrap=True))
        self.body.addWidget(lic)

        cl = Card("Changelog")
        self.changelog = QPlainTextEdit(read_text_resource("CHANGELOG.md"))
        self.changelog.setReadOnly(True)
        self.changelog.setMinimumHeight(220)
        cl.add(self.changelog)
        self.body.addWidget(cl)
        self.finish_layout()
        self.load()

    def load(self) -> None:
        clear_layout(self.grid)
        for i, (k, v) in enumerate(self.state.service.dependency_info().items()):
            self.grid.addWidget(make_label(k, "muted"), i, 0)
            self.grid.addWidget(make_label(str(v), wrap=True), i, 1)

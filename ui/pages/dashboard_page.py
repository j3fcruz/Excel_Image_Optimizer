from pathlib import Path

from PySide6.QtWidgets import QGridLayout, QHBoxLayout

from app.constants import APP_VERSION
from ui.pages.base_page import BasePage
from ui.state import AppState
from ui.widgets.action_button import ActionButton
from ui.widgets.card import clear_layout, Banner, Card, make_label
from ui.widgets.data_table import DataTable
from ui.widgets.file_card import human_size
from ui.widgets.statistics_card import StatisticsCard
from ui.widgets.status_badge import StatusBadge

_READINESS_KEYS = ("LibreOffice (.xls conversion)", "Microsoft Excel (.xls fallback, unverified)", "Pillow", "lxml", "openpyxl")


def format_when(iso: str) -> str:
    return iso.replace("T", " ")[:16] if iso else ""


class DashboardPage(BasePage):
    key = "dashboard"

    def __init__(self, state: AppState, parent=None):
        super().__init__("Dashboard", "Optimize images and split workbooks while every output is validated before it is published.", parent)
        self.state = state
        actions = QHBoxLayout()
        self.btn_optimize = ActionButton("Optimize Workbook", "image", "primary")
        self.btn_split = ActionButton("Split Workbook", "files", "secondary")
        self.btn_optimize.clicked.connect(self.go_optimize)
        self.btn_split.clicked.connect(self.go_split)
        actions.addWidget(self.btn_optimize)
        actions.addWidget(self.btn_split)
        actions.addStretch()
        self.body.addLayout(actions)

        stats = QGridLayout()
        stats.setSpacing(12)
        self.card_runs = StatisticsCard("Workbooks processed", "file-spreadsheet")
        self.card_saved = StatisticsCard("Space saved", "image")
        self.card_images = StatisticsCard("Images optimized", "circle-check")
        self.card_last = StatisticsCard("Last run", "history")
        for i, c in enumerate((self.card_runs, self.card_saved, self.card_images, self.card_last)):
            stats.addWidget(c, i // 2, i % 2)
        self.body.addLayout(stats)

        self.recent = Card("Recent activity")
        self.table = DataTable(["Date and time", "Source", "Operation", "Status"])
        self.table.setMinimumHeight(190)
        self.empty = make_label("No processing has been recorded yet. Optimize or split a workbook and it will appear here.", "muted", wrap=True)
        self.recent.add(self.table)
        self.recent.add(self.empty)
        row = QHBoxLayout()
        self.btn_history = ActionButton("Open full history", "history", "ghost")
        self.btn_history.clicked.connect(self.go_history)
        row.addWidget(self.btn_history)
        row.addStretch()
        self.recent.add(row)
        self.body.addWidget(self.recent)

        self.ready = Card("System readiness", "Components the application relies on, detected on this computer.")
        self.ready_grid = QGridLayout()
        self.ready_grid.setHorizontalSpacing(16)
        self.ready.add(self.ready_grid)
        self.xls_banner = Banner("", "warning", "triangle-alert")
        self.ready.add(self.xls_banner)
        self.body.addWidget(self.ready)
        self.finish_layout()
        state.history_changed.connect(self.refresh)
        self.refresh()

    def go_optimize(self) -> None:
        self.navigate.emit("optimize")

    def go_split(self) -> None:
        self.navigate.emit("split")

    def go_history(self) -> None:
        self.navigate.emit("history")

    def refresh(self) -> None:
        stats = self.state.service.statistics()
        self.card_runs.set_values(str(stats["completed"]), f"{stats['runs']} run(s) recorded, {stats['runs'] - stats['completed']} not completed")
        self.card_saved.set_values(human_size(stats["saved_bytes"]) if stats["saved_bytes"] else "0 B", "Single-output optimizations only")
        self.card_images.set_values(str(stats["images_optimized"]), "Re-encoded smaller; others kept unchanged")
        last = stats["last"]
        self.card_last.set_values(last.status if last else "None", f"{last.source_name} - {format_when(last.when)}" if last else "No runs yet")
        records = self.state.service.history.all()[:6]
        self.table.set_rows([[(format_when(r.when), r.when), (r.source_name, r.source_name.lower()), (r.operation, r.operation), (r.status, r.status)] for r in records])
        self.table.setVisible(bool(records))
        self.empty.setVisible(not records)
        info = self.state.service.dependency_info()
        clear_layout(self.ready_grid)
        for i, key in enumerate(_READINESS_KEYS):
            value = info.get(key, "unknown")
            self.ready_grid.addWidget(make_label(key), i, 0)
            self.ready_grid.addWidget(StatusBadge(value, "success" if value not in ("not found", "not installed (or bundled without metadata)", "unknown") else "warning"), i, 1)
        self.ready_grid.setColumnStretch(2, 1)
        backends = info.get("LibreOffice (.xls conversion)") == "found" or info.get("Microsoft Excel (.xls fallback, unverified)") == "found"
        self.xls_banner.set_text("Legacy .xls files cannot be converted until LibreOffice or Microsoft Excel is installed. .xlsx and .xlsm files are not affected.")
        self.xls_banner.setVisible(not backends)

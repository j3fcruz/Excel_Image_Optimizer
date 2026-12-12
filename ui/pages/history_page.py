from pathlib import Path

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLineEdit

from core.history_store import HistoryRecord
from ui.dialogs.confirmation_dialog import confirm
from ui.dialogs.report_dialog import ReportDialog
from ui.pages.base_page import BasePage, open_path
from ui.pages.dashboard_page import format_when
from ui.state import AppState
from ui.widgets.action_button import ActionButton
from ui.widgets.card import make_label
from ui.widgets.data_table import DataTable
from ui.widgets.file_card import human_size

STATUS_FILTERS = ["All statuses", "Completed", "Completed with warnings", "Failed", "Validation failed", "Cancelled"]
HEADERS = ["Date and time", "Source", "Operation", "Output", "Original", "Result", "Savings", "Status", "Validated"]


def filter_records(records: list[HistoryRecord], text: str, status: str) -> list[HistoryRecord]:
    """Pure filtering used by the page (testable without Qt)."""
    needle = text.strip().lower()
    out = []
    for r in records:
        if status and status != STATUS_FILTERS[0] and r.status != status:
            continue
        hay = " ".join([r.source_name, r.operation, r.status, " ".join(r.output_names), r.when]).lower()
        if needle and needle not in hay:
            continue
        out.append(r)
    return out


def record_row(r: HistoryRecord) -> list[tuple[str, object]]:
    outs = ", ".join(r.output_names[:2]) + (f" (+{len(r.output_names) - 2})" if len(r.output_names) > 2 else "")
    return [
        (format_when(r.when), r.when), (r.source_name, r.source_name.lower()), (r.operation, r.operation),
        (outs or "-", outs.lower()), (human_size(r.original_size) if r.original_size else "-", r.original_size),
        (human_size(r.result_size) if r.result_size else "-", r.result_size),
        (human_size(r.savings) if (r.savings or 0) > 0 else ("none" if r.savings is not None else "n/a"), r.savings or 0),
        (r.status, r.status), ("Yes" if r.validated else "No", int(r.validated))]


class HistoryPage(BasePage):
    key = "history"

    def __init__(self, state: AppState, parent=None):
        super().__init__("Processing History", "Every run recorded on this computer. Records are stored locally and never contain workbook content.", parent)
        self.state = state
        self._records: list[HistoryRecord] = []
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search file, operation, status...")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Search history")
        self.status = QComboBox()
        self.status.addItems(STATUS_FILTERS)
        self.status.setAccessibleName("Filter by status")
        self.search.textChanged.connect(self.rebuild)
        self.status.currentTextChanged.connect(self.rebuild)
        bar.addWidget(self.search, 1)
        bar.addWidget(self.status)
        self.body.addLayout(bar)
        self.table = DataTable(HEADERS)
        self.table.setMinimumHeight(300)
        self.table.doubleClicked.connect(lambda _i: self.view_report())
        self.empty = make_label("", "muted", wrap=True)
        self.body.addWidget(self.table)
        self.body.addWidget(self.empty)
        row = QHBoxLayout()
        self.btn_report = ActionButton("View report", "file-text", "secondary")
        self.btn_folder = ActionButton("Open output location", "folder-open", "secondary")
        self.btn_clear = ActionButton("Clear history...", "trash", "danger")
        self.btn_report.clicked.connect(self.view_report)
        self.btn_folder.clicked.connect(self.open_location)
        self.btn_clear.clicked.connect(self.clear_history)
        for b in (self.btn_report, self.btn_folder):
            row.addWidget(b)
        row.addStretch()
        row.addWidget(self.btn_clear)
        self.body.addLayout(row)
        self.count = make_label("", "caption")
        self.body.addWidget(self.count)
        self.finish_layout()
        state.history_changed.connect(self.reload)
        self.reload()

    def reload(self) -> None:
        self._records = self.state.service.history.all()
        self.rebuild()

    def rebuild(self, *_args) -> None:
        shown = filter_records(self._records, self.search.text(), self.status.currentText())
        self.table.set_rows([record_row(r) for r in shown], shown)
        self.table.setVisible(bool(shown))
        if not self._records:
            self.empty.setText("No history yet. Records appear here after you optimize or split a workbook.")
        elif not shown:
            self.empty.setText("No records match the search or filter.")
        self.empty.setVisible(not shown)
        self.count.setText(f"{len(shown)} of {len(self._records)} record(s) shown.")
        self.btn_clear.setEnabled(bool(self._records))
        self.btn_report.setEnabled(bool(shown))
        self.btn_folder.setEnabled(bool(shown))

    def _selected(self) -> HistoryRecord | None:
        rec = self.table.selected_payload()
        return rec if isinstance(rec, HistoryRecord) else None

    def view_report(self) -> None:
        rec = self._selected()
        if rec is None:
            self.state.notify.emit("info", "Select a record first.")
            return
        ReportDialog(self, f"Report - {rec.source_name}", rec.report_text or "No report text was stored for this record.", rec.report_path).exec()

    def open_location(self) -> None:
        rec = self._selected()
        if rec is None:
            self.state.notify.emit("info", "Select a record first.")
            return
        folder = Path(rec.output_dir)
        if folder.is_dir():
            open_path(folder)
        else:
            self.state.notify.emit("warning", f"The output folder no longer exists: {folder}")

    def clear_history(self) -> None:
        if confirm(self, "Clear history", "Delete all history records? Your workbooks, output files and reports are NOT deleted.",
                   "Clear history", destructive=True):
            self.state.service.history.clear()
            self.state.history_changed.emit()
            self.state.notify.emit("success", "History cleared.")

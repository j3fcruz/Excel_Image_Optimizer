from PySide6.QtCore import QSortFilterProxyModel, Qt
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableView


class DataTable(QTableView):
    """Sortable, filterable, read-only table. Rows are lists of (display_text, sort_value)."""

    def __init__(self, headers: list[str], parent=None):
        super().__init__(parent)
        self.model_ = QStandardItemModel(0, len(headers), self)
        self.model_.setHorizontalHeaderLabels(headers)
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.model_)
        self.proxy.setSortRole(Qt.ItemDataRole.UserRole)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.proxy.setFilterKeyColumn(-1)
        self.setModel(self.proxy)
        self.setAlternatingRowColors(True)
        self.setSortingEnabled(True)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.horizontalHeader().setStretchLastSection(True)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setWordWrap(False)

    def set_rows(self, rows: list[list[tuple[str, object]]], payloads: list[object] | None = None) -> None:
        self.setSortingEnabled(False)           # filling a sorted model reorders rows mid-insert
        self.model_.removeRows(0, self.model_.rowCount())
        for i, row in enumerate(rows):
            items = []
            for text, sort_value in row:
                item = QStandardItem(text)
                item.setData(sort_value, Qt.ItemDataRole.UserRole)
                item.setToolTip(text)
                if payloads is not None:
                    item.setData(payloads[i], Qt.ItemDataRole.UserRole + 1)
                items.append(item)
            self.model_.appendRow(items)
        self.setSortingEnabled(True)
        self.resizeColumnsToContents()
        for col in range(self.model_.columnCount() - 1):
            self.setColumnWidth(col, min(max(self.columnWidth(col), 80), 260))

    def set_filter(self, text: str) -> None:
        self.proxy.setFilterFixedString(text)

    def selected_payload(self):
        idx = self.currentIndex()
        if not idx.isValid():
            return None
        return self.proxy.data(self.proxy.index(idx.row(), 0), Qt.ItemDataRole.UserRole + 1)

    def visible_rows(self) -> int:
        return self.proxy.rowCount()

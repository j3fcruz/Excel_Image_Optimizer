from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import QDialog, QHBoxLayout, QPlainTextEdit, QVBoxLayout

from ui.widgets.action_button import ActionButton


class ReportDialog(QDialog):
    def __init__(self, parent, title: str, text: str, report_path: str = ""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(720, 520)
        self.setSizeGripEnabled(True)
        lay = QVBoxLayout(self)
        self.view = QPlainTextEdit(text)
        self.view.setReadOnly(True)
        lay.addWidget(self.view, 1)
        row = QHBoxLayout()
        copy = ActionButton("Copy", "copy", "secondary")
        copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(text))
        row.addWidget(copy)
        if report_path and Path(report_path).is_file():
            open_json = ActionButton("Open JSON report", "file-text", "secondary")
            open_json.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(report_path)))
            row.addWidget(open_json)
        row.addStretch()
        close = ActionButton("Close", None, "primary")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        lay.addLayout(row)

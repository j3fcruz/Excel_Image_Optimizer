from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QVBoxLayout

from ui.widgets.action_button import ActionButton


def show_error(parent, title: str, message: str, hint: str = "", details: str = "") -> None:
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.setMinimumWidth(460)
    dlg.setMaximumWidth(680)
    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(20, 20, 20, 16)
    lay.setSpacing(12)
    msg = QLabel(message)
    msg.setWordWrap(True)
    msg.setProperty("role", "subtitle")
    lay.addWidget(msg)
    if hint:
        h = QLabel("What to do: " + hint)
        h.setWordWrap(True)
        lay.addWidget(h)
    if details:
        box = QPlainTextEdit(details)
        box.setReadOnly(True)
        box.setMaximumHeight(160)
        lay.addWidget(box)
    row = QHBoxLayout()
    row.addStretch()
    close = ActionButton("Close", None, "primary")
    close.clicked.connect(dlg.accept)
    row.addWidget(close)
    lay.addLayout(row)
    close.setDefault(True)
    dlg.exec()

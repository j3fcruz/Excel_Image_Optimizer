from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QVBoxLayout

from ui.widgets.action_button import ActionButton


def confirm(parent, title: str, message: str, confirm_text: str = "Continue", destructive: bool = False, cancel_text: str = "Cancel") -> bool:
    """Modal yes/no. For destructive actions the safe button is the default."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.setMinimumWidth(420)
    dlg.setMaximumWidth(620)
    lay = QVBoxLayout(dlg)
    lay.setContentsMargins(20, 20, 20, 16)
    lay.setSpacing(16)
    text = QLabel(message)
    text.setWordWrap(True)
    lay.addWidget(text)
    row = QHBoxLayout()
    row.addStretch()
    cancel = ActionButton(cancel_text, None, "secondary")
    ok = ActionButton(confirm_text, None, "danger" if destructive else "primary")
    cancel.clicked.connect(dlg.reject)
    ok.clicked.connect(dlg.accept)
    row.addWidget(cancel)
    row.addWidget(ok)
    lay.addLayout(row)
    (cancel if destructive else ok).setDefault(True)
    (cancel if destructive else ok).setFocus()
    return bool(dlg.exec())

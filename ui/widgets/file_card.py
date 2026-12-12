from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout

from app.services import SourceInspection
from ui import icons
from ui.design_tokens import SPACING
from ui.theme_manager import theme
from ui.widgets.action_button import ActionButton
from ui.widgets.card import Card, make_label
from ui.widgets.status_badge import StatusBadge


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:,.0f} {unit}" if unit == "B" else f"{size:,.2f} {unit}"
        size /= 1024
    return f"{n} B"


class FileCard(Card):
    """Selected input: name, size, full path, validation status, replace/remove."""
    replace_requested = Signal()
    remove_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        top = QHBoxLayout()
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(28, 28)
        text = QVBoxLayout()
        self.name = make_label("", "subtitle")
        self.meta = make_label("", "muted", wrap=True)
        self.path = make_label("", "caption", wrap=True)
        self.path.setToolTip("Full input path")
        text.addWidget(self.name)
        text.addWidget(self.meta)
        text.addWidget(self.path)
        top.addWidget(self.icon_label)
        top.addLayout(text, 1)
        self.badge = StatusBadge("Checking...", "processing")
        top.addWidget(self.badge)
        self.add(top)
        self.detail = make_label("", "muted", wrap=True)
        self.add(self.detail)
        row = QHBoxLayout()
        self.btn_replace = ActionButton("Replace file...", "folder-open", "secondary")
        self.btn_remove = ActionButton("Remove", "x", "ghost")
        self.btn_replace.clicked.connect(self.replace_requested.emit)
        self.btn_remove.clicked.connect(self.remove_requested.emit)
        row.addWidget(self.btn_replace)
        row.addWidget(self.btn_remove)
        row.addStretch()
        self.add(row)
        theme.changed.connect(lambda: self.icon_label.setPixmap(icons.render_pixmap("file-spreadsheet", 28, theme.palette.accent_text)))
        self.icon_label.setPixmap(icons.render_pixmap("file-spreadsheet", 28, theme.palette.accent_text))

    def show_queue(self, sources: list[Path]) -> None:
        self.name.setText(f"{len(sources)} workbooks queued")
        self.meta.setText("Batch mode: each workbook is processed in turn.")
        self.path.setText("\n".join(str(p) for p in sources[:6]) + (f"\n... and {len(sources) - 6} more" if len(sources) > 6 else ""))
        self.detail.setText("")
        self.badge.set_status("Queued", "info")

    def show_checking(self, path: Path) -> None:
        self.name.setText(path.name)
        self.meta.setText("")
        self.path.setText(str(path))
        self.detail.setText("")
        self.badge.set_status("Checking...", "processing")

    def show_inspection(self, info: SourceInspection) -> None:
        self.name.setText(info.path.name)
        self.path.setText(str(info.path))
        macro = "  |  macro-enabled (VBA preserved)" if info.macro else ""
        self.meta.setText(f"{human_size(info.size)}  |  {info.fmt.upper() or 'unknown'}{macro}")
        if info.ok:
            self.badge.set_status("Valid", "success")
            if info.sheets:
                counts = {s: sum(1 for x in info.sheets if x.state == s) for s in ("visible", "hidden", "veryHidden")}
                self.detail.setText(f"{len(info.sheets)} sheets (visible {counts['visible']}, hidden {counts['hidden']}, very hidden {counts['veryHidden']})  |  {info.images} embedded media file(s)")
            else:
                self.detail.setText(info.message)
        else:
            self.badge.set_status("Not usable", "error")
            self.detail.setText((info.message + ("  " + info.hint if info.hint else "")).strip())

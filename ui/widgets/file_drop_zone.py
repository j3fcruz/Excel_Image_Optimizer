from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from ui import icons
from ui.theme_manager import theme
from ui.widgets.action_button import ActionButton, repolish
from ui.widgets.card import make_label


class FileDropZone(QFrame):
    """Visual drop target + Browse button. Drops themselves are handled by the main window
    (anywhere in the window), so this widget only shows feedback."""
    browse_requested = Signal()

    def __init__(self, title: str = "Drag and drop workbooks here", compact: bool = False, parent=None):
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setAcceptDrops(False)
        self.setMinimumHeight(96 if compact else 132)
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setSpacing(6)
        self.icon_label = QLabel()
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title = make_label(title, "subtitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sub = make_label("XLS, XLSX and XLSM  |  one or many files, or a folder  |  drop anywhere in this window", "muted", wrap=True)
        self.sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.browse = ActionButton("Browse files...", "folder-open", "secondary")
        self.browse.setToolTip("Choose Excel workbooks from disk (Ctrl+O)")
        self.browse.clicked.connect(self.browse_requested.emit)
        for w in (self.icon_label, self.title, self.sub):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(self.icon_label)
        lay.addWidget(self.title)
        lay.addWidget(self.sub)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self.browse)
        row.addStretch()
        lay.addLayout(row)
        theme.changed.connect(self._refresh)
        self._refresh()

    def set_drag_active(self, on: bool) -> None:
        self.setProperty("dragActive", on)
        repolish(self)

    def _refresh(self) -> None:
        self.icon_label.setPixmap(icons.render_pixmap("upload", 28, theme.palette.accent_text))

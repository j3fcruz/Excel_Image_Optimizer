"""Main window: sidebar + stacked pages + status strip. No processing logic lives here."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QMainWindow, QMessageBox, QStackedWidget, QVBoxLayout, QWidget

from app.constants import APP_NAME, APP_VERSION
from app.paths import log_dir
from app.services import ProcessingService
from core.history_store import HistoryStore
from core.settings_store import SettingsStore
from ui.dialogs.confirmation_dialog import confirm
from ui.icons import create_app_icon
from ui.navigation import NAV_ITEMS, Sidebar
from ui.pages.about_page import AboutPage
from ui.pages.dashboard_page import DashboardPage
from ui.pages.history_page import HistoryPage
from ui.pages.optimize_page import OptimizePage
from ui.pages.settings_page import SettingsPage
from ui.pages.split_page import SplitPage
from ui.state import AppState
from ui.theme_manager import theme
from ui.widgets.status_strip import StatusStrip
from ui.widgets.toast import Toast
from utils.drop_handling import file_url_to_path
from utils.env_check import diagnostics, is_elevated
from utils.logging_config import active_log_file

AUTO_COLLAPSE_BELOW = 1040          # px; the sidebar collapses on narrow windows


def build_default_state() -> AppState:
    return AppState(ProcessingService(SettingsStore(), HistoryStore()))


class MainWindow(QMainWindow):
    def __init__(self, state: AppState | None = None):
        super().__init__()
        self.state = state or build_default_state()
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.setWindowIcon(create_app_icon())
        self.setMinimumSize(960, 600)
        self.setAcceptDrops(True)                 # the WINDOW accepts drops, wherever they land
        self._user_collapsed = self.state.service.settings.sidebar_collapsed
        self._build()
        self._connect()
        self._apply_initial_size()
        self.show_page("dashboard")
        # Every child defers drops to the window, otherwise line edits / text boxes / list viewports refuse them.
        for w in self.findChildren(QWidget):
            w.setAcceptDrops(False)
        if is_elevated():
            self.toast.show_message("warning", "Running as Administrator: Windows blocks drag-and-drop from a normal Explorer window. "
                                               "Restart without 'Run as administrator'.", 9000)

    # ---- construction ---------------------------------------------------------------
    def _build(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.sidebar = Sidebar()
        outer.addWidget(self.sidebar)
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        self.stack = QStackedWidget()
        self.pages = {
            "dashboard": DashboardPage(self.state), "optimize": OptimizePage(self.state), "split": SplitPage(self.state),
            "history": HistoryPage(self.state), "settings": SettingsPage(self.state), "about": AboutPage(self.state),
        }
        for page in self.pages.values():
            self.stack.addWidget(page)
        right.addWidget(self.stack, 1)
        self.status = StatusStrip()
        right.addWidget(self.status)
        outer.addLayout(right, 1)
        self.toast = Toast(root)
        menu = self.menuBar().addMenu("Help")
        menu.addAction("Copy diagnostics").triggered.connect(self.copy_diagnostics)
        menu.addAction("Open log folder").triggered.connect(lambda: self._open((active_log_file() or log_dir() / "x").parent))
        menu.addAction("About").triggered.connect(lambda: self.show_page("about"))
        for i, (key, _t, _i, shortcut) in enumerate(NAV_ITEMS):
            QShortcut(QKeySequence(shortcut), self, activated=lambda k=key: self.show_page(k))
        QShortcut(QKeySequence("Ctrl+O"), self, activated=self.browse)

    def _connect(self) -> None:
        self.sidebar.page_requested.connect(self.show_page)
        self.sidebar.collapsed_changed.connect(self._remember_collapse)
        for page in self.pages.values():
            page.navigate.connect(self.show_page)
        st = self.state
        st.context_changed.connect(lambda: self.status.update_from(st))
        st.notify.connect(self.toast.show_message)
        st.settings_changed.connect(self._apply_theme)
        st.overwrite_needed.connect(self._ask_overwrite)
        st.job_finished.connect(self._announce_result)
        self._apply_theme()
        self.status.update_from(st)

    def _apply_initial_size(self) -> None:
        screen = QGuiApplication.primaryScreen()
        w, h = 1180, 760
        if screen is not None:
            avail = screen.availableGeometry()
            w, h = min(w, avail.width() - 40), min(h, avail.height() - 60)
        self.resize(max(w, 960), max(h, 600))

    # ---- behaviour ------------------------------------------------------------------
    def _apply_theme(self) -> None:
        theme.set_mode(self.state.service.settings.theme)

    def show_page(self, key: str) -> None:
        if key not in self.pages:
            return
        self.stack.setCurrentWidget(self.pages[key])
        self.sidebar.set_active(key)
        self.current_key = key

    def _remember_collapse(self, collapsed: bool) -> None:
        self._user_collapsed = collapsed
        self.state.update_settings(sidebar_collapsed=collapsed)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if not hasattr(self, "toast"):
            return
        narrow = self.width() < AUTO_COLLAPSE_BELOW
        want = self._user_collapsed or narrow
        if want != self.sidebar.collapsed:
            self.sidebar.set_collapsed(want)
        self.toast.reposition()

    def browse(self) -> None:
        key = getattr(self, "current_key", "dashboard")
        if key not in ("optimize", "split"):
            self.show_page("optimize")
        page = self.pages[getattr(self, "current_key", "optimize")]
        page.browse()

    def _ask_overwrite(self, existing, payload) -> None:
        shown = "\n".join(Path(p).name for p in existing[:10]) + (f"\n... and {len(existing) - 10} more" if len(existing) > 10 else "")
        approved = confirm(self, "Replace existing files?", f"{len(existing)} output file(s) already exist:\n\n{shown}\n\nReplace them?",
                           "Replace files", destructive=True, cancel_text="Keep existing files")
        self.state.resolve_overwrite(approved, payload)

    def _announce_result(self, reports, owner: str) -> None:
        text = self.state.state_text
        kind = {"Completed": "success", "Completed with warnings": "warning", "Cancelled": "info"}.get(text, "error")
        self.toast.show_message(kind, f"{text}.")

    def copy_diagnostics(self) -> None:
        QGuiApplication.clipboard().setText(json.dumps(diagnostics(), indent=2, default=str))
        self.toast.show_message("info", "Diagnostics copied (no file names or workbook content included).")

    @staticmethod
    def _open(path) -> None:
        from PySide6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def closeEvent(self, event) -> None:
        if self.state.busy:
            QMessageBox.information(self, "Processing in progress", "Please wait for processing to finish, or press Cancel first.")
            event.ignore()
            return
        event.accept()

    # ---- drag and drop ----------------------------------------------------------------
    @staticmethod
    def _dropped_paths(mime) -> list[str]:
        paths: list[str] = []
        for url in mime.urls():
            local = url.toLocalFile() if url.isLocalFile() else (file_url_to_path(url.toString()) or "")
            if local:
                paths.append(local)
        return paths

    def _zones(self):
        return [z for page in self.pages.values() for z in page.drop_zones]

    def _drag_feedback(self, on: bool) -> None:
        for z in self._zones():
            z.set_drag_active(on)

    def dragEnterEvent(self, event) -> None:
        if not event.mimeData().hasUrls():
            event.ignore()
            return
        if self.state.busy:
            self.toast.show_message("warning", "Processing is running; files cannot be added until it finishes.")
            event.ignore()
            return
        if self._dropped_paths(event.mimeData()):
            self._drag_feedback(True)
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        if not self.state.busy and event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self._drag_feedback(False)
        event.accept()

    def dropEvent(self, event) -> None:
        self._drag_feedback(False)
        if self.state.busy or not event.mimeData().hasUrls():
            event.ignore()
            return
        paths = self._dropped_paths(event.mimeData())
        append = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        event.acceptProposedAction()
        result = self.state.set_sources(paths, append=append)
        if result.accepted and getattr(self, "current_key", "") not in ("optimize", "split"):
            self.show_page("optimize")

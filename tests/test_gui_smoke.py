"""REAL Qt tests. Skipped unless PySide6 is installed. Run on Windows:
    set QT_QPA_PLATFORM=offscreen   (optional, for headless CI)
    py -m unittest tests.test_gui_smoke -v
Screenshots are written to docs/screenshots/."""
import os
import shutil
import tempfile
import unittest
from pathlib import Path

try:
    from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
    from PySide6.QtGui import QDropEvent
    from PySide6.QtWidgets import QApplication, QWidget
    PYSIDE_AVAILABLE = True
except ImportError:                       # pragma: no cover - depends on environment
    PYSIDE_AVAILABLE = False

from tests.common import TmpCase


@unittest.skipUnless(PYSIDE_AVAILABLE, "PySide6 is not installed in this test environment")
class RealQtTests(TmpCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or QApplication([])
        from ui.theme_manager import theme
        theme.attach(cls.app)

    def setUp(self):
        super().setUp()
        from app.services import ProcessingService
        from core.history_store import HistoryStore
        from core.settings_store import SettingsStore
        from ui.main_window import MainWindow
        from ui.state import AppState
        self.state = AppState(ProcessingService(SettingsStore(self.tmp / "s.json"), HistoryStore(self.tmp / "h.json")))
        self.win = MainWindow(self.state)

    def tearDown(self):
        self.win.close()

    def _drop(self, paths):
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
        ev = QDropEvent(QPointF(self.win.width() / 2, self.win.height() / 2), Qt.DropAction.CopyAction, mime,
                        Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        self.win.dropEvent(ev)

    def _process_until_idle(self, seconds=60):
        import time
        end = time.time() + seconds
        while (self.state.busy or self.state.inspecting) and time.time() < end:
            self.app.processEvents()
            time.sleep(0.02)
        self.app.processEvents()

    def test_every_page_opens_in_both_themes(self):
        from ui.theme_manager import theme
        for mode in ("light", "dark", "system"):
            self.state.update_settings(theme=mode)
            for key in self.win.pages:
                self.win.show_page(key)
                self.app.processEvents()
                self.assertIs(self.win.stack.currentWidget(), self.win.pages[key])

    def test_drop_and_inspection_and_optimize_end_to_end_without_freezing(self):
        src = self.tmp / "売上 (1).xlsx"
        shutil.copy(self.fx["10_large_images.xlsx"], src)
        self.win.show()
        self._drop([src])
        self._process_until_idle()
        self.assertEqual(self.state.sources, [src])
        self.assertTrue(self.state.inspection and self.state.inspection.ok)
        page = self.win.pages["optimize"]
        page.maxdim.setValue(800)
        page.start()
        self.assertTrue(self.state.busy)
        self.app.processEvents()                       # the GUI thread must still be pumping events
        self._process_until_idle(120)
        self.assertIn(self.state.state_text, ("Completed", "Completed with warnings"))
        self.assertTrue(Path(self.state.last_reports[0].outputs[0].path).is_file())

    def test_drop_refused_while_busy(self):
        self.state.busy = True
        self._drop([self.fx["01_simple.xlsx"]])
        self.assertEqual(self.state.sources, [])
        self.state.busy = False

    def test_every_child_widget_defers_drops_to_the_window(self):
        offenders = [w.objectName() or type(w).__name__ for w in self.win.findChildren(QWidget) if w.acceptDrops()]
        self.assertEqual(offenders, [])

    def test_resize_screenshots_and_no_hidden_actions(self):
        shots = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
        shots.mkdir(parents=True, exist_ok=True)
        self.win.show()
        self._drop([self.fx["05_multi_images.xlsx"]])
        self._process_until_idle()
        for w, h in ((1280, 720), (1366, 768), (1920, 1080)):
            self.win.resize(w, h)
            self.app.processEvents()
            for key in self.win.pages:
                self.win.show_page(key)
                self.app.processEvents()
                self.win.grab().save(str(shots / f"{key}_{w}x{h}.png"))
            self.win.show_page("optimize")
            self.assertTrue(self.win.pages["optimize"].btn_start.isVisible())

    def test_keyboard_focus_chain_reaches_navigation_and_actions(self):
        self.win.show()
        self.win.show_page("optimize")
        focusable = [w for w in self.win.findChildren(QWidget) if w.focusPolicy() != Qt.FocusPolicy.NoFocus and w.isVisible()]
        self.assertGreater(len(focusable), 8)
        self.assertTrue(all(b.focusPolicy() != Qt.FocusPolicy.NoFocus for b in self.win.sidebar._buttons.values()))

    def test_icons_render_for_every_name(self):
        from ui import icons
        for name in icons.SVG:
            pm = icons.render_pixmap(name, 16, "#1A5FAF")
            self.assertFalse(pm.isNull(), name)


if __name__ == "__main__":
    unittest.main()

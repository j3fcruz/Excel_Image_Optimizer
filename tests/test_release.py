"""Release-level regression checks for v2.2.0 metadata and UI defaults.

v2.1.0 asserted details of the old single-window layout (two-pane splitter, specific widget
names). Those checks were replaced by equivalent checks for the redesigned pages; nothing
was simply deleted."""
from pathlib import Path
import unittest

from app.constants import APP_VERSION, PUBLISHER

ROOT = Path(__file__).resolve().parents[1]


def source(*parts) -> str:
    return (ROOT.joinpath(*parts)).read_text(encoding="utf-8")


class ReleaseTests(unittest.TestCase):
    def test_release_version_and_publisher(self):
        self.assertEqual(APP_VERSION, "2.2.0")
        self.assertEqual(PUBLISHER, "PatronHubDevs IT Services")

    def test_independent_split_remains_the_default_choice(self):          # was: first item of the split combo
        text = source("ui", "pages", "split_page.py")
        self.assertIn("self.rb_independent.setChecked(True)", text)
        self.assertLess(text.index("rb_independent = QRadioButton"), text.index("rb_hidden = QRadioButton"))

    def test_split_modes_are_described_honestly(self):
        text = source("ui", "pages", "split_page.py")
        self.assertIn("physically removed", text)
        self.assertIn("NOT independent workbooks", text)

    def test_pages_scroll_so_nothing_is_clipped(self):                    # was: two-pane resizable workspace
        text = source("ui", "pages", "base_page.py")
        self.assertIn("setWidgetResizable(True)", text)
        self.assertIn("setMaximumWidth(SIZES[\"content_max_w\"])", text)

    def test_numeric_controls_have_explicit_dimensions(self):
        text = source("ui", "pages", "settings_page.py")
        self.assertIn("sp.setMinimumWidth(118)", text)
        self.assertIn("sp.setMaximumWidth(150)", text)

    def test_checkbox_word_wrap_is_never_called_on_a_checkbox(self):      # the v2.0.3 startup crash
        import re
        for f in (ROOT / "ui").rglob("*.py"):
            for m in re.finditer(r"(\w*chk\w*|\w*check\w*)\.setWordWrap\(", f.read_text(encoding="utf-8")):
                self.fail(f"{f.name}: QCheckBox has no setWordWrap ({m.group(0)})")

    def test_window_level_drag_and_drop_is_kept(self):
        text = source("ui", "main_window.py")
        for needle in ("self.setAcceptDrops(True)", "def dragEnterEvent", "def dragMoveEvent", "def dragLeaveEvent", "def dropEvent",
                       "w.setAcceptDrops(False)", "file_url_to_path"):
            self.assertIn(needle, text)

    def test_cross_thread_results_use_qobject_slots(self):
        text = source("ui", "state.py")
        self.assertIn("@Slot(int, object, object)", text)
        self.assertNotIn("worker.finished.connect(finished)", text)

    def test_nuitka_build_script_supports_both_modes_and_bundles_about_resources(self):
        text = source("nuitka_build.py")
        self.assertIn('choices=("standalone", "onefile")', text)
        self.assertIn("--enable-plugin=pyside6", text)
        self.assertIn("CHANGELOG.md", text)
        self.assertNotIn("--windows-uac-admin", text)                       # elevation would break Explorer drag-and-drop

    def test_nuitka_clean_flag_is_forwarded_to_compiler(self):
        import nuitka_build
        clean = nuitka_build.build_command("standalone", clean=True)
        normal = nuitka_build.build_command("standalone", clean=False)
        self.assertIn("--clean-cache=all", clean)
        self.assertFalse(any(arg.startswith("--clean-cache") for arg in normal))
        self.assertNotIn("--assume-yes-for-downloads", clean)


if __name__ == "__main__":
    unittest.main()

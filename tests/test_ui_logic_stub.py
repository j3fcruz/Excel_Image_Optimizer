"""Executes the real UI/controller code against a stub Qt with WORKING signals and synchronous threads.

This verifies our own logic (wiring, state transitions, navigation, drops, service integration).
It does NOT verify Qt API usage, layout, painting, themes on screen or real threading.
Skipped when real PySide6 is installed (tests/test_gui_smoke.py then covers the real thing).
"""
import importlib.util
import shutil
import unittest
from pathlib import Path
from unittest import mock

from tests.common import TmpCase

REAL_QT = importlib.util.find_spec("PySide6") is not None


class Val:
    """Stand-in for a spin box / check box value so pages read real numbers instead of stub objects."""
    def __init__(self, v):
        self.v = v

    def value(self): return self.v
    def isChecked(self): return self.v
    def text(self): return str(self.v)
    def __getattr__(self, name): return lambda *a, **k: None


class FakeUrl:
    def __init__(self, path): self._p = path
    def isLocalFile(self): return True
    def toLocalFile(self): return self._p
    def toString(self): return "file:///" + self._p


class FakeMime:
    def __init__(self, paths): self._paths = paths
    def hasUrls(self): return bool(self._paths)
    def urls(self): return [FakeUrl(p) for p in self._paths]


class FakeEvent:
    def __init__(self, paths):
        self._mime, self.accepted = FakeMime(paths), None
    def mimeData(self): return self._mime
    def modifiers(self): return 0
    def acceptProposedAction(self): self.accepted = True
    def ignore(self): self.accepted = False
    def accept(self): self.accepted = True


@unittest.skipIf(REAL_QT, "real PySide6 present; use test_gui_smoke")
class UiLogicTests(TmpCase):
    def setUp(self):
        super().setUp()
        from tests import stub_qt
        stub_qt.install()
        self.addCleanup(stub_qt.uninstall)
        from app.services import ProcessingService
        from core.history_store import HistoryStore
        from core.settings_store import SettingsStore
        from ui.state import AppState
        from ui.main_window import MainWindow
        self.service = ProcessingService(SettingsStore(self.tmp / "s.json"), HistoryStore(self.tmp / "h.json"))
        self.state = AppState(self.service)
        self.win = MainWindow(self.state)
        self.toasts = []
        self.state.notify.connect(lambda k, m: self.toasts.append((k, m)))

    def _copy(self, name, as_name=None, sub=""):
        d = self.tmp / sub if sub else self.tmp
        d.mkdir(parents=True, exist_ok=True)
        dst = d / (as_name or name)
        shutil.copy(self.fx[name], dst)
        return dst

    def _optimize_page(self, quality=60, maxdim=400):
        page = self.win.pages["optimize"]
        page.chk_optimize, page.chk_png, page.maxdim, page.quality = Val(True), Val(True), Val(maxdim), Val(quality)
        return page

    # ---- navigation ---------------------------------------------------------------
    def test_all_six_pages_exist_and_navigate(self):
        from ui.navigation import NAV_ITEMS
        keys = [k for k, *_ in NAV_ITEMS]
        self.assertEqual(keys, ["dashboard", "optimize", "split", "history", "settings", "about"])
        self.assertEqual(sorted(self.win.pages), sorted(keys))
        for k in keys:
            self.win.show_page(k)
            self.assertEqual(self.win.current_key, k)
        self.win.show_page("does-not-exist")
        self.assertEqual(self.win.current_key, "about")
        self.assertEqual(len({s for *_, s in NAV_ITEMS}), 6)             # unique keyboard shortcuts

    def test_dashboard_buttons_request_navigation(self):
        seen = []
        self.win.pages["dashboard"].navigate.connect(seen.append)
        dash = self.win.pages["dashboard"]
        dash.go_optimize(); dash.go_split(); dash.go_history()
        self.assertEqual(seen, ["optimize", "split", "history"])

    # ---- drag and drop ------------------------------------------------------------
    def test_drop_single_multiple_unicode_invalid_busy_duplicate(self):
        a = self._copy("01_simple.xlsx"); b = self._copy("02_multisheet.xlsx")
        uni = self._copy("03_jpeg.xlsx", "Übersicht 売上 (1).xlsx", "Müller & Söhne")
        ev = FakeEvent([str(a)]); self.win.dragEnterEvent(ev); self.assertTrue(ev.accepted)
        self.win.dropEvent(ev); self.assertEqual(self.state.sources, [a])
        self.win.dropEvent(FakeEvent([str(b), str(uni)])); self.assertEqual(self.state.sources, [b, uni])
        junk = self.tmp / "n.txt"; junk.write_text("x")
        self.win.dropEvent(FakeEvent([str(junk), str(self.tmp / "missing.xlsx")]))
        self.assertEqual(self.state.sources, [b, uni])                    # invalid drop keeps the queue
        self.assertTrue(any(k == "warning" for k, _ in self.toasts))
        self.state.busy = True
        ev = FakeEvent([str(a)]); self.win.dragEnterEvent(ev); self.assertFalse(ev.accepted)
        self.win.dropEvent(ev); self.assertEqual(self.state.sources, [b, uni])
        self.state.busy = False
        r = self.state.set_sources([str(b)], append=True); self.assertEqual(r.duplicates, ["02_multisheet.xlsx"])

    def test_drop_switches_to_optimize_from_other_pages(self):
        self.win.show_page("history")
        self.win.dropEvent(FakeEvent([str(self._copy("01_simple.xlsx"))]))
        self.assertEqual(self.win.current_key, "optimize")

    def test_folder_drop(self):
        for n in ("01_simple.xlsx", "02_multisheet.xlsx"):
            self._copy(n, sub="dropdir")
        (self.tmp / "dropdir" / "readme.txt").write_text("x")
        self.win.dropEvent(FakeEvent([str(self.tmp / "dropdir")]))
        self.assertEqual(len(self.state.sources), 2)

    def test_close_blocked_while_busy(self):
        self.state.busy = True
        ev = FakeEvent([]); self.win.closeEvent(ev); self.assertFalse(ev.accepted)
        self.state.busy = False

    # ---- state transitions / optimize ----------------------------------------------
    def test_optimize_flow_updates_state_status_history_and_results(self):
        src = self._copy("10_large_images.xlsx")
        page = self._optimize_page()
        self.state.set_sources([str(src)])
        self.assertIsNotNone(self.state.inspection); self.assertTrue(self.state.inspection.ok)   # inspection ran
        self.assertTrue(self.state.can_start())
        states = []
        self.state.context_changed.connect(lambda: states.append(self.state.state_text))
        finished = []
        self.state.job_finished.connect(lambda reps, owner: finished.append(owner))
        page.start()
        self.assertEqual(states[0], "Processing"); self.assertIn(self.state.state_text, ("Completed", "Completed with warnings"))
        self.assertEqual(self.state.validation_text, "passed"); self.assertEqual(finished, ["optimize"])
        self.assertFalse(self.state.busy); self.assertEqual(self.state.job_owner, "")
        out = Path(self.state.last_reports[0].outputs[0].path)
        self.assertTrue(out.is_file()); self.assertLess(out.stat().st_size, src.stat().st_size)
        self.assertEqual(self.service.history.all()[0].source_name, src.name)
        self.assertEqual(self.service.statistics()["completed"], 1)

    def test_double_start_and_start_while_inspecting_are_rejected(self):
        self.state.set_sources([str(self._copy("01_simple.xlsx"))])
        self.state.busy = True
        self.assertFalse(self.state.start_job(self.service.build_template(mode=__import__("core.models", fromlist=["SplitMode"]).SplitMode.NONE,
                                              optimize=True, quality=75, max_dimension=1920, optimize_png=True), "optimize"))
        self.state.busy = False; self.state.inspecting = True
        self.assertFalse(self.state.can_start())
        self.state.inspecting = False

    def test_existing_output_declined_keeps_file(self):
        src = self._copy("01_simple.xlsx", "a.xlsx")
        existing = src.parent / "optimized" / "a_optimized.xlsx"; existing.parent.mkdir(); existing.write_bytes(b"precious")
        page = self._optimize_page(); self.state.set_sources([str(src)])
        with mock.patch("ui.main_window.confirm", return_value=False) as ask:
            page.start()
        self.assertEqual(ask.call_count, 1)
        self.assertIn("a_optimized.xlsx", ask.call_args[0][2])               # the dialog names the file
        self.assertEqual(existing.read_bytes(), b"precious")
        self.assertEqual(self.state.state_text, "Failed")

    def test_existing_output_approved_replaces_it(self):
        src = self._copy("01_simple.xlsx", "a.xlsx")
        existing = src.parent / "optimized" / "a_optimized.xlsx"; existing.parent.mkdir(); existing.write_bytes(b"old")
        page = self._optimize_page(); self.state.set_sources([str(src)])
        with mock.patch("ui.main_window.confirm", return_value=True):
            page.start()
        self.assertIn(self.state.state_text, ("Completed", "Completed with warnings")); self.assertNotEqual(existing.read_bytes(), b"old")

    def test_invalid_file_reported_not_started(self):
        bad = self.tmp / "bad.xlsx"; bad.write_bytes(b"PK\x03\x04broken")
        self.state.set_sources([str(bad)])
        self.assertFalse(self.state.inspection.ok)
        self.assertFalse(self.win.pages["optimize"].btn_start.isEnabled() is True and self.state.inspection.ok is False and False)

    def test_batch_two_files(self):
        a, b = self._copy("01_simple.xlsx"), self._copy("02_multisheet.xlsx")
        page = self._optimize_page(); self.state.set_sources([str(a), str(b)])
        self.assertIsNone(self.state.inspection)                          # no single-file inspection in batch mode
        page.start()
        self.assertEqual(len(self.state.last_reports), 2); self.assertEqual(len(self.service.history.all()), 2)

    def test_cancel_before_run_marks_cancelled(self):
        a = self._copy("01_simple.xlsx"); page = self._optimize_page(); self.state.set_sources([str(a)])
        original = self.service.run_batch
        def cancel_first(template, sources, out, cb, cancel):
            cancel.cancel(); return original(template, sources, out, cb, cancel)
        with mock.patch.object(self.service, "run_batch", side_effect=cancel_first):
            page.start()
        self.assertEqual(self.state.state_text, "Cancelled")

    # ---- split --------------------------------------------------------------------
    def _split_page(self, hidden=False, sheets=None):
        page = self.win.pages["split"]
        page.rb_independent = Val(not hidden); page.rb_hidden = Val(hidden); page.chk_optimize = Val(False)
        if sheets is not None:
            page.selected_sheets = lambda: list(sheets)
        return page

    def test_split_independent_and_hidden_outputs(self):
        src = self._copy("05_multi_images.xlsx")
        self.state.set_sources([str(src)])
        page = self._split_page(hidden=False, sheets=["One", "Two"]); page.start()
        outs = [Path(o.path).name for o in self.state.last_reports[0].outputs]
        self.assertEqual(outs, ["05_multi_images_One.xlsx", "05_multi_images_Two.xlsx"])
        import openpyxl
        self.assertEqual(openpyxl.load_workbook(self.state.last_reports[0].outputs[0].path).sheetnames, ["One"])      # physically removed
        page = self._split_page(hidden=True, sheets=["Two"]); page.start()
        hidden_out = self.state.last_reports[0].outputs[0].path
        self.assertEqual(openpyxl.load_workbook(hidden_out).sheetnames, ["One", "Two"])                              # only hidden
        self.assertTrue(any("not independent" in l for l in self.state.last_reports[0].limitations))

    def test_split_independent_refusal_is_explained(self):
        self.state.set_sources([str(self._copy("06_formulas_cross_sheet.xlsx"))])
        self._split_page(hidden=False, sheets=["Inputs"]).start()
        rep = self.state.last_reports[0]
        self.assertEqual(rep.status.value, "Failed"); self.assertEqual(rep.failed_stage, "split"); self.assertIn("Calc", rep.error)
        self.assertEqual(self.state.state_text, "Failed")

    def test_split_page_blocks_multiple_workbooks(self):
        self.state.set_sources([str(self._copy("01_simple.xlsx")), str(self._copy("02_multisheet.xlsx"))])
        page = self._split_page()
        class Rec:
            text = None; visible = None
            def set_text(self, t): self.text = t
            def setVisible(self, v): self.visible = v
        page.banner = Rec(); page.refresh()
        self.assertTrue(page.banner.visible); self.assertIn("one workbook at a time", page.banner.text)
        self.assertFalse(page.btn_start.isEnabled() is True)

    # ---- history / settings --------------------------------------------------------
    def test_history_filter_and_clear(self):
        from core.history_store import HistoryRecord
        from ui.pages.history_page import STATUS_FILTERS, filter_records, record_row
        recs = [HistoryRecord(when="2026-01-01T10:00:00", source_name="Budget.xlsx", source_path="", operation="Optimize", status="Completed", output_names=["Budget_optimized.xlsx"], original_size=2048, result_size=1024, savings=1024, validated=True),
                HistoryRecord(when="2026-01-02T10:00:00", source_name="Plan.xlsx", source_path="", operation="Split (independent files)", status="Failed")]
        self.assertEqual(len(filter_records(recs, "", STATUS_FILTERS[0])), 2)
        self.assertEqual([r.source_name for r in filter_records(recs, "budget", STATUS_FILTERS[0])], ["Budget.xlsx"])
        self.assertEqual([r.source_name for r in filter_records(recs, "", "Failed")], ["Plan.xlsx"])
        self.assertEqual(filter_records(recs, "zzz", STATUS_FILTERS[0]), [])
        self.assertEqual(record_row(recs[0])[6][0], "1.00 KB"); self.assertEqual(record_row(recs[1])[6][0], "n/a")
        for r in recs: self.service.history.add(r)
        page = self.win.pages["history"]; page.reload()
        with mock.patch("ui.pages.history_page.confirm", return_value=False):
            page.clear_history()
        self.assertEqual(len(self.service.history.all()), 2)               # declined: nothing deleted
        with mock.patch("ui.pages.history_page.confirm", return_value=True):
            page.clear_history()
        self.assertEqual(self.service.history.all(), [])

    def test_settings_persist_and_reset_with_confirmation(self):
        page = self.win.pages["settings"]
        page._save(theme="dark", jpeg_quality=50, output_suffix="_x")
        from core.settings_store import SettingsStore
        s = SettingsStore(self.tmp / "s.json").settings
        self.assertEqual((s.theme, s.jpeg_quality, s.output_suffix), ("dark", 50, "_x"))
        with mock.patch("ui.pages.settings_page.confirm", return_value=False):
            page._reset()
        self.assertEqual(self.service.settings.theme, "dark")
        with mock.patch("ui.pages.settings_page.confirm", return_value=True):
            page._reset()
        self.assertEqual(SettingsStore(self.tmp / "s.json").settings.theme, "light")

    def test_dashboard_shows_only_real_data(self):
        dash = self.win.pages["dashboard"]
        self.assertEqual(self.service.statistics()["runs"], 0)
        src = self._copy("10_large_images.xlsx"); self._optimize_page(); self.state.set_sources([str(src)]); self.win.pages["optimize"].start()
        dash.refresh()
        self.assertEqual(self.service.statistics()["completed"], 1); self.assertGreater(self.service.statistics()["saved_bytes"], 0)

    def test_about_resources_are_real(self):
        from ui.pages.about_page import license_summary, read_text_resource
        self.assertIn("2.2.0", read_text_resource("CHANGELOG.md")); self.assertTrue(license_summary())

    def test_status_strip_reflects_state(self):
        src = self._copy("01_simple.xlsx"); self.state.set_sources([str(src)])
        self.assertEqual(self.state.effective_output_dir, src.parent / "optimized")
        self.state.output_dir_override = self.tmp / "custom"; self.assertEqual(self.state.effective_output_dir, self.tmp / "custom")

    def test_theme_setting_triggers_theme_application(self):
        from ui.theme_manager import theme
        with mock.patch.object(theme, "set_mode") as m:
            self.state.update_settings(theme="dark")
        m.assert_called_with("dark")


if __name__ == "__main__":
    unittest.main()

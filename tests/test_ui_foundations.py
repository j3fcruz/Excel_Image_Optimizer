"""Pure-Python tests: design tokens, stylesheet, settings, history, services, import integrity."""
import ast, json, shutil, unittest
from pathlib import Path
from tests.common import TmpCase, ROOT
from app.services import OP_OPTIMIZE, ProcessingService, SourceInspection
from core.history_store import HistoryRecord, HistoryStore
from core.models import SplitMode, Status
from core.settings_store import SettingsStore
from ui.design_tokens import DARK, LIGHT, contrast_ratio, required_pairs
from ui.styles import STATE_KINDS, build_stylesheet


class TokenTests(unittest.TestCase):
    def test_contrast_meets_wcag_aa_in_both_themes(self):
        for p in (LIGHT, DARK):
            for label, fg, bg, minimum in required_pairs(p):
                with self.subTest(theme=p.name, pair=label):
                    self.assertGreaterEqual(contrast_ratio(fg, bg), minimum)

    def test_palettes_have_identical_fields_and_valid_hex(self):
        import re
        self.assertEqual(LIGHT.__dataclass_fields__.keys(), DARK.__dataclass_fields__.keys())
        for p in (LIGHT, DARK):
            for k in p.__dataclass_fields__:
                if k != "name":
                    self.assertRegex(getattr(p, k), r"^#[0-9A-Fa-f]{6}$", k)

    def test_stylesheet_is_complete_for_both_themes(self):
        for p in (LIGHT, DARK):
            css = build_stylesheet(p, {"check": "C:/x/check.png", "chevron": "C:/x/c.png"})
            self.assertEqual(css.count("{"), css.count("}"))
            self.assertNotIn("{p.", css); self.assertNotIn("{r[", css)
            for hexcode in (p.accent, p.surface, p.focus, p.sidebar_bg, p.danger):
                self.assertIn(hexcode, css)
            self.assertIn("C:/x/check.png", css)
            self.assertIn(":focus", css)                      # visible keyboard focus
        self.assertNotEqual(build_stylesheet(LIGHT), build_stylesheet(DARK))

    def test_every_status_has_a_badge_kind(self):
        for s in Status:
            if s != Status.PROCESSING or True:
                self.assertIn(s.value, STATE_KINDS)


class SettingsHistoryTests(TmpCase):
    def test_settings_defaults_roundtrip_clamp_and_reset(self):
        path = self.tmp / "s.json"
        store = SettingsStore(path)
        self.assertEqual(store.settings.theme, "light"); self.assertEqual(store.settings.jpeg_quality, 75)
        store.update(theme="dark", jpeg_quality=999, max_dimension=1, output_suffix='a/b:"c')
        again = SettingsStore(path).settings
        self.assertEqual((again.theme, again.jpeg_quality, again.max_dimension, again.output_suffix), ("dark", 95, 320, "abc"))
        with self.assertRaises(KeyError):
            store.update(nonsense=1)
        store.reset()
        self.assertEqual(SettingsStore(path).settings.theme, "light")

    def test_settings_survive_corrupt_and_wrong_types(self):
        path = self.tmp / "s.json"; path.write_text("{not json")
        self.assertEqual(SettingsStore(path).settings.theme, "light")
        path.write_text(json.dumps({"theme": "neon", "jpeg_quality": "high", "optimize_png": False}))
        s = SettingsStore(path).settings
        self.assertEqual((s.theme, s.jpeg_quality, s.optimize_png), ("light", 75, False))

    def test_history_persist_order_cap_clear_corrupt(self):
        path = self.tmp / "h.json"; h = HistoryStore(path)
        self.assertEqual(h.all(), [])
        for i in range(3):
            h.add(HistoryRecord(when=f"2026-01-0{i + 1}T10:00:00", source_name=f"f{i}.xlsx", source_path="x", operation="Optimize", status="Completed"))
        self.assertEqual([r.source_name for r in HistoryStore(path).all()], ["f2.xlsx", "f1.xlsx", "f0.xlsx"])
        h.clear(); self.assertEqual(h.all(), [])
        path.write_text("garbage")
        self.assertEqual(HistoryStore(path).all(), [])
        self.assertTrue(path.with_suffix(".corrupt").exists())          # unreadable file is kept, not destroyed


class ServiceTests(TmpCase):
    def setUp(self):
        super().setUp()
        self.service = ProcessingService(SettingsStore(self.tmp / "s.json"), HistoryStore(self.tmp / "h.json"))

    def test_inspect_xlsx_xlsm_invalid_missing(self):
        info = self.service.inspect(Path(self.fx["05_multi_images.xlsx"]))
        self.assertTrue(info.ok); self.assertEqual([s.name for s in info.sheets], ["One", "Two"]); self.assertEqual(info.images, 3)
        self.assertTrue(self.service.inspect(Path(self.fx["17_macro.xlsm"])).macro)
        self.assertEqual(self.service.inspect(Path(self.fx["17_macro.xlsm"])).ext, ".xlsm")
        bad = self.tmp / "x.xlsx"; bad.write_text("not excel")
        info = self.service.inspect(bad); self.assertFalse(info.ok); self.assertTrue(info.message)
        self.assertFalse(self.service.inspect(self.tmp / "missing.xlsx").ok)

    def test_preview_matches_what_the_pipeline_writes(self):
        src = self.tmp / "book.xlsx"; shutil.copy(self.fx["05_multi_images.xlsx"], src)
        plans = self.service.preview_outputs(src, self.tmp / "o", SplitMode.HIDDEN, ["One", "Two"])
        template = self.service.build_template(mode=SplitMode.HIDDEN, optimize=True, quality=75, max_dimension=1920, optimize_png=True)
        reports = self.service.run_batch(template, [src], self.tmp / "o", None, __import__("utils.cancel", fromlist=["CancelToken"]).CancelToken())
        self.assertEqual(sorted(Path(o.path) for o in reports[0].outputs), sorted(p.path for p in plans))

    def test_run_records_history_and_statistics(self):
        from utils.cancel import CancelToken
        src = self.tmp / "big.xlsx"; shutil.copy(self.fx["10_large_images.xlsx"], src)
        t = self.service.build_template(mode=SplitMode.NONE, optimize=True, quality=60, max_dimension=800, optimize_png=True)
        reports = self.service.run_batch(t, [src], None, None, CancelToken())
        self.assertIn(reports[0].status, (Status.COMPLETED, Status.COMPLETED_WITH_WARNINGS))
        rec = self.service.history.all()[0]
        self.assertEqual((rec.operation, rec.source_name, rec.validated), (OP_OPTIMIZE, "big.xlsx", True))
        self.assertGreater(rec.savings, 0)
        self.assertIn("Status:", rec.report_text)
        stats = self.service.statistics()
        self.assertEqual(stats["completed"], 1); self.assertEqual(stats["saved_bytes"], rec.savings)
        self.assertTrue((src.parent / "optimized").is_dir())             # default output location

    def test_failed_run_is_recorded_without_fake_savings(self):
        from utils.cancel import CancelToken
        bad = self.tmp / "bad.xlsx"; bad.write_bytes(b"PK\x03\x04junk")
        self.service.run_batch(self.service.build_template(mode=SplitMode.NONE, optimize=True, quality=75, max_dimension=1920, optimize_png=True),
                               [bad], None, None, CancelToken())
        rec = self.service.history.all()[0]
        self.assertNotEqual(rec.status, "Completed"); self.assertIsNone(rec.savings); self.assertFalse(rec.validated)

    def test_settings_flow_into_pipeline_options(self):
        self.service.settings_store.update(output_suffix="_small", write_report=False, native_check=True, default_output_dir=str(self.tmp / "dflt"))
        t = self.service.build_template(mode=SplitMode.NONE, optimize=True, quality=70, max_dimension=1000, optimize_png=False)
        self.assertEqual((t.output_suffix, t.write_report, t.native_check, t.optimize_png), ("_small", False, True, False))
        self.assertEqual(self.service.output_dir_for(Path("C:/a/b.xlsx")), self.tmp / "dflt")
        self.assertEqual(self.service.output_dir_for(Path("C:/a/b.xlsx"), Path("D:/x")), Path("D:/x"))

    def test_dependency_info_has_no_invented_values(self):
        info = self.service.dependency_info()
        self.assertEqual(info["Publisher"], "PatronHubDevs IT Services")
        self.assertIn("not assigned", info["Build"])
        self.assertTrue(info["Python"][0].isdigit())


class ImportIntegrityTests(unittest.TestCase):
    """Static: every project import in ui/ and app/ resolves to a module and an existing top-level name."""

    def _toplevel_names(self, path: Path) -> set:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = set()
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                names.add(node.name)
            elif isinstance(node, ast.Assign):
                names |= {t.id for t in node.targets if isinstance(t, ast.Name)}
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                names |= {(a.asname or a.name).split(".")[0] for a in node.names}
        return names

    def test_all_project_imports_resolve(self):
        problems = []
        for folder in ("ui", "app"):
            for f in (ROOT / folder).rglob("*.py"):
                for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                    if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in ("ui", "app", "core", "utils"):
                        target = ROOT / (node.module.replace(".", "/") + ".py")
                        if not target.exists():
                            target = ROOT / node.module.replace(".", "/") / "__init__.py"
                        if not target.exists():
                            problems.append(f"{f.name}: module {node.module} missing"); continue
                        have = self._toplevel_names(target)
                        problems += [f"{f.name}: {node.module}.{a.name} missing" for a in node.names if a.name not in have and a.name != "*"
                                     and not (target.name == "__init__.py")]
        self.assertEqual(problems, [])

    def test_no_placeholder_or_leftover_code(self):
        for f in (ROOT / "ui").rglob("*.py"):
            text = f.read_text(encoding="utf-8")
            self.assertNotIn("TODO", text, f.name); self.assertNotIn("NotImplementedError", text, f.name)
            self.assertNotIn("lorem", text.lower(), f.name)
        for old in ("ui/widgets.py", "ui/dialogs.py"):
            self.assertFalse((ROOT / old).exists(), old)

    def test_ui_never_imports_processing_internals_directly_for_work(self):
        banned = ("core.processing_pipeline", "core.workbook_splitter", "core.image_optimizer", "core.conversion_service")
        for f in (ROOT / "ui").rglob("*.py"):
            text = f.read_text(encoding="utf-8")
            for b in banned:
                self.assertNotIn(f"from {b} import", text, f"{f.name} bypasses the service layer")

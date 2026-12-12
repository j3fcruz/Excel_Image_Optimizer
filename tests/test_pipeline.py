import hashlib, shutil, unittest, zipfile
from pathlib import Path
from tests.common import TmpCase
from core.conversion_service import find_soffice
from core.models import ProcessingOptions, SplitMode, Status
from core.processing_pipeline import ProcessingPipeline


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class PipelineTests(TmpCase):
    def _run(self, name, **kw):
        src = self.tmp / name
        shutil.copy(self.fx[name], src)
        out = self.tmp / "out"
        opts = ProcessingOptions(source=src, output_dir=out, **kw)
        return src, out, ProcessingPipeline(opts).run()

    def _no_temp_left(self, out):
        self.assertEqual([p for p in out.iterdir() if p.name.startswith(".phd_")], [])

    def test_optimize_only(self):
        src, out, r = self._run("10_large_images.xlsx", max_dimension=800)
        self.assertIn(r.status, (Status.COMPLETED, Status.COMPLETED_WITH_WARNINGS), r.to_text())
        self.assertTrue(all(o.validated for o in r.outputs))
        self.assertTrue(r.source_unchanged)
        self.assertLess(r.output_size, r.source_size)
        self._no_temp_left(out)

    def test_split_hidden_and_independent(self):
        for mode in (SplitMode.HIDDEN, SplitMode.INDEPENDENT):
            with self.subTest(mode=mode):
                src, out, r = self._run("05_multi_images.xlsx", split_mode=mode)
                self.assertIn(r.status, (Status.COMPLETED, Status.COMPLETED_WITH_WARNINGS), r.to_text())
                self.assertEqual(len(r.outputs), 2)
                self._no_temp_left(out)
                shutil.rmtree(out)


    def test_default_split_includes_visible_hidden_and_veryhidden(self):
        src, out, r = self._run("16_visibility_states.xlsx", optimize_images=False, split_mode=SplitMode.HIDDEN)
        self.assertIn(r.status, (Status.COMPLETED, Status.COMPLETED_WITH_WARNINGS), r.to_text())
        self.assertEqual(len(r.outputs), 3, r.to_text())
        self.assertEqual(r.sheets_detected, 3)
        self.assertEqual(r.sheets_visible, 2)
        self.assertEqual(r.sheets_hidden, 0)
        self.assertEqual(r.sheets_very_hidden, 1)
        self.assertEqual(r.sheets_selected, 3)
        for output in r.outputs:
            info = __import__("core.workbook_inspector", fromlist=["inspect_workbook"]).inspect_workbook(output.path)
            self.assertEqual(len(info.visible_sheets), 1)
        self._no_temp_left(out)

    def test_optimize_and_split_runs_image_optimization_before_split(self):
        src, out, r = self._run("05_multi_images.xlsx", optimize_images=True, split_mode=SplitMode.HIDDEN)
        self.assertIn(r.status, (Status.COMPLETED, Status.COMPLETED_WITH_WARNINGS), r.to_text())
        self.assertEqual(len(r.outputs), 2)
        self.assertIn("optimize", r.stages)
        self.assertIn("validate_optimized", r.stages)
        self.assertIn("split", r.stages)
        self.assertTrue(all(o.validated for o in r.outputs))
        self._no_temp_left(out)

    def test_independent_refused_for_cross_sheet(self):
        src, out, r = self._run("06_formulas_cross_sheet.xlsx", split_mode=SplitMode.INDEPENDENT)
        self.assertEqual(r.status, Status.FAILED)
        self.assertEqual(r.failed_stage, "split")
        self.assertEqual([p for p in out.iterdir() if p.suffix == ".xlsx"], [])
        self._no_temp_left(out)

    def test_existing_output_protected(self):
        src = self.tmp / "a.xlsx"; shutil.copy(self.fx["01_simple.xlsx"], src)
        out = self.tmp / "out"; out.mkdir()
        existing = out / "a_optimized.xlsx"; existing.write_bytes(b"precious")
        r = ProcessingPipeline(ProcessingOptions(source=src, output_dir=out)).run()
        self.assertEqual(r.status, Status.FAILED)
        self.assertEqual(existing.read_bytes(), b"precious")
        self.assertTrue(r.existing_outputs)
        r2 = ProcessingPipeline(ProcessingOptions(source=src, output_dir=out, allow_overwrite=True)).run()
        self.assertIn(r2.status, (Status.COMPLETED, Status.COMPLETED_WITH_WARNINGS))
        self.assertNotEqual(existing.read_bytes(), b"precious")

    def test_corrupt_input_fails_without_output(self):
        src = self.tmp / "c.xlsx"
        from utils.file_utils import rewrite_zip
        rewrite_zip(self.fx["03_jpeg.xlsx"], src, drop=[next(n for n in zipfile.ZipFile(self.fx["03_jpeg.xlsx"]).namelist() if "/media/" in n)])
        out = self.tmp / "out"
        r = ProcessingPipeline(ProcessingOptions(source=src, output_dir=out)).run()
        self.assertEqual(r.status, Status.VALIDATION_FAILED)
        self.assertEqual([p for p in out.iterdir() if p.suffix == ".xlsx"], [])
        self._no_temp_left(out)

    @unittest.skipUnless(find_soffice(), "LibreOffice not installed")
    def test_xls_paths(self):
        for mode in (SplitMode.NONE, SplitMode.HIDDEN, SplitMode.INDEPENDENT):
            with self.subTest(mode=mode):
                src, out, r = self._run("14_legacy.xls", split_mode=mode)
                self.assertIn(r.status, (Status.COMPLETED, Status.COMPLETED_WITH_WARNINGS), r.to_text())
                self.assertTrue(r.source_unchanged)
                self._no_temp_left(out)
                shutil.rmtree(out)

import shutil, unittest, zipfile
from io import BytesIO
from pathlib import Path
from PIL import Image
from tests.common import TmpCase
from core.models import ProcessingOptions, SplitMode, Status
from core.processing_pipeline import ProcessingPipeline
from core.structure_compare import compare_preservation
from core.workbook_inspector import inspect_workbook
from core.xlsx_validator import validate_xlsx
from utils.file_utils import rewrite_zip

OK = (Status.COMPLETED, Status.COMPLETED_WITH_WARNINGS)
ALL = ["01_simple.xlsx", "02_multisheet.xlsx", "03_jpeg.xlsx", "04_png_alpha.xlsx", "05_multi_images.xlsx", "07_merged.xlsx",
       "08_hidden_sheets.xlsx", "09_chart.xlsx", "10_large_images.xlsx", "11_unsupported_media.xlsx", "12_active_last.xlsx",
       "13_mc_ignorable.xlsx", "15_print_areas.xlsx", "16_shapes_hidden_rows_comments.xlsx", "17_macro.xlsm", "18_external_link.xlsx",
       "19_exif_rotated.xlsx", "20_untouchable_modes.xlsx", "21_palette_png.xlsx", "22_complex_relationships.xlsx", "06_formulas_cross_sheet.xlsx"]


class IntegrityV21(TmpCase):
    def _run(self, name, **kw):
        src = self.tmp / name
        shutil.copy(self.fx[name], src)
        out = self.tmp / "out"
        r = ProcessingPipeline(ProcessingOptions(source=src, output_dir=out, **kw)).run()
        return src, out, r

    def test_every_fixture_optimize_and_hidden_split(self):
        for name in ALL:
            for mode in (SplitMode.NONE, SplitMode.HIDDEN):
                with self.subTest(name=name, mode=mode.value):
                    src, out, r = self._run(name, split_mode=mode, max_dimension=400)
                    self.assertIn(r.status, OK, r.to_text())
                    self.assertTrue(r.source_unchanged)
                    for o in r.outputs:
                        self.assertTrue(o.validated)
                        self.assertTrue(validate_xlsx(o.path, expected_ext=Path(o.path).suffix).ok)
                    shutil.rmtree(out)

    def test_independent_split_safe_or_refused_never_damaged(self):
        for name in ALL:
            with self.subTest(name=name):
                src, out, r = self._run(name, split_mode=SplitMode.INDEPENDENT)
                if r.status in OK:
                    for o in r.outputs:
                        self.assertTrue(validate_xlsx(o.path, expected_ext=Path(o.path).suffix).ok)
                else:
                    self.assertEqual(r.status, Status.FAILED); self.assertEqual(r.failed_stage, "split")
                    self.assertEqual(list(out.glob("*.xls*")), [])
                shutil.rmtree(out, ignore_errors=True)

    def test_xlsm_keeps_extension_and_vba_bytes(self):
        src, out, r = self._run("17_macro.xlsm", max_dimension=200)
        self.assertIn(r.status, OK, r.to_text())
        res = Path(r.outputs[0].path)
        self.assertEqual(res.suffix, ".xlsm")
        with zipfile.ZipFile(src) as a, zipfile.ZipFile(res) as b:
            self.assertEqual(a.read("xl/vbaProject.bin"), b.read("xl/vbaProject.bin"))
        self.assertTrue(inspect_workbook(res).macro_enabled)

    def test_xlsm_independent_split_refused(self):
        src, out, r = self._run("17_macro.xlsm", split_mode=SplitMode.INDEPENDENT)
        self.assertEqual(r.status, Status.FAILED)
        self.assertIn("VBA", r.error)

    def test_external_link_preserved_and_independent_refused(self):
        src, out, r = self._run("18_external_link.xlsx")
        self.assertIn(r.status, OK, r.to_text())
        with zipfile.ZipFile(r.outputs[0].path) as z:
            self.assertIn("xl/externalLinks/externalLink1.xml", z.namelist())
        src2, out2, r2 = self._run("18_external_link.xlsx", split_mode=SplitMode.INDEPENDENT)
        self.assertEqual(r2.status, Status.FAILED)
        self.assertIn("external", r2.error)

    def test_hidden_rows_cols_and_shapes_preserved_byte_identical(self):
        src, out, r = self._run("16_shapes_hidden_rows_comments.xlsx")
        with zipfile.ZipFile(src) as a, zipfile.ZipFile(r.outputs[0].path) as b:
            for n in a.namelist():
                if "/media/" not in n:
                    self.assertEqual(a.read(n), b.read(n), n)
            self.assertIn(b'hidden="1"', b.read("xl/worksheets/sheet1.xml"))
            self.assertTrue(any("drawing" in n for n in b.namelist()))

    def test_untouchable_modes_left_unchanged(self):
        src, out, r = self._run("20_untouchable_modes.xlsx", max_dimension=100)
        self.assertEqual(r.images_optimized, 0)
        self.assertTrue(any("colour mode" in k for k in r.image_reasons), r.image_reasons)

    def test_preservation_check_detects_tampering(self):
        bad = self.tmp / "bad.xlsx"
        rewrite_zip(self.fx["16_shapes_hidden_rows_comments.xlsx"], bad, {"xl/styles.xml": b"<styleSheet/>"})
        rep = compare_preservation(self.fx["16_shapes_hidden_rows_comments.xlsx"], bad, "optimize")
        self.assertIn("PRESERVE_PART_MODIFIED", {i.code for i in rep.errors})
        gone = self.tmp / "gone.xlsx"
        rewrite_zip(self.fx["16_shapes_hidden_rows_comments.xlsx"], gone, drop=["xl/comments1.xml"])
        rep = compare_preservation(self.fx["16_shapes_hidden_rows_comments.xlsx"], gone, "optimize")
        self.assertIn("PRESERVE_PART_MISSING", {i.code for i in rep.errors})

    def test_validator_macro_and_extension_rules(self):
        self.assertIn("EXT_MACRO_MISMATCH", {i.code for i in validate_xlsx(self.fx["17_macro.xlsm"], expected_ext=".xlsx").errors})
        self.assertIn("EXT_MACRO_MISMATCH", {i.code for i in validate_xlsx(self.fx["01_simple.xlsx"], expected_ext=".xlsm").errors})
        self.assertTrue(validate_xlsx(self.fx["17_macro.xlsm"], expected_ext=".xlsm").ok)

    def test_validator_detects_unresolved_drawing_relationship(self):
        with zipfile.ZipFile(self.fx["03_jpeg.xlsx"]) as z:
            rels = next(n for n in z.namelist() if n.startswith("xl/drawings/_rels/"))
            data = z.read(rels)
        import re
        bad = self.tmp / "bad.xlsx"
        rewrite_zip(self.fx["03_jpeg.xlsx"], bad, {rels: re.sub(rb'Id="[^"]+"', b'Id="rIdX"', data)})
        self.assertIn("REL_ID_UNRESOLVED", {i.code for i in validate_xlsx(bad).errors})

    def test_exif_orientation_preserved_and_aspect_kept(self):
        src, out, r = self._run("19_exif_rotated.xlsx", max_dimension=300, quality=60)
        self.assertEqual(r.images_optimized, 1, r.image_reasons)
        with zipfile.ZipFile(r.outputs[0].path) as z:
            name = next(n for n in z.namelist() if "/media/" in n)
            with Image.open(BytesIO(z.read(name))) as im:
                self.assertEqual(im.getexif().get(0x0112), 6)
                self.assertEqual(max(im.size), 300)
                self.assertAlmostEqual(im.size[0] / im.size[1], 900 / 500, delta=0.03)

    def test_palette_png_keeps_palette_and_transparency(self):
        from core.image_optimizer import optimize_image_bytes
        with zipfile.ZipFile(self.fx["21_palette_png.xlsx"]) as z:
            data = z.read(next(n for n in z.namelist() if "/media/" in n))
        new, changed, reason, problem = optimize_image_bytes(data, 70, 4000)
        self.assertFalse(problem, reason)
        with Image.open(BytesIO(new)) as im:
            self.assertEqual(im.mode, "P"); self.assertIn("transparency", im.info)

    def test_tiff_and_gif_never_converted(self):
        from core.image_optimizer import optimize_image_bytes
        buf = BytesIO(); Image.new("RGB", (800, 600), (10, 200, 30)).save(buf, "TIFF")
        new, changed, reason, problem = optimize_image_bytes(buf.getvalue(), 70, 100)
        self.assertEqual(new, buf.getvalue()); self.assertFalse(changed); self.assertIn("not converted", reason)

    def test_unicode_paths_end_to_end(self):
        d = self.tmp / "Müller & Söhne 日本語"; d.mkdir()
        src = d / "Übersicht 2026 (Kopie).xlsx"; shutil.copy(self.fx["05_multi_images.xlsx"], src)
        r = ProcessingPipeline(ProcessingOptions(source=src, output_dir=d / "Ausgabe 出力", split_mode=SplitMode.HIDDEN)).run()
        self.assertIn(r.status, OK, r.to_text())
        self.assertEqual(len(r.outputs), 2)

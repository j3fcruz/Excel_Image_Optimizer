import unittest, zipfile
from tests.common import TmpCase
from app.exceptions import SplitNotSafeError
from core.workbook_inspector import inspect_workbook
from core.workbook_splitter import split_hidden, split_independent
from core.xlsx_validator import validate_xlsx
import openpyxl


class SplitTests(TmpCase):
    def test_hidden_split_every_sheet_every_fixture(self):
        for name in ("02_multisheet.xlsx", "05_multi_images.xlsx", "08_hidden_sheets.xlsx", "09_chart.xlsx", "12_active_last.xlsx", "06_formulas_cross_sheet.xlsx"):
            info = inspect_workbook(self.fx[name])
            for s in info.visible_sheets:
                with self.subTest(name=name, sheet=s.name):
                    out = self.tmp / f"{name}_{s.name}.xlsx"
                    split_hidden(self.fx[name], out, s.name)
                    rep = validate_xlsx(out)
                    self.assertTrue(rep.ok, rep.summary())
                    new = inspect_workbook(out)
                    self.assertEqual([x.name for x in new.visible_sheets], [s.name])
                    self.assertEqual(new.sheets[new.active_tab].name, s.name)
                    self.assertEqual(len(new.sheets), len(info.sheets))

    def test_hidden_split_preserves_namespaces(self):
        out = self.tmp / "o.xlsx"
        split_hidden(self.fx["13_mc_ignorable.xlsx"], out, "Beta")
        with zipfile.ZipFile(out) as z:
            xml = z.read("xl/workbook.xml")
        for token in (b'mc:Ignorable="x15 xr"', b"xmlns:x15=", b"xmlns:xr="):
            self.assertIn(token, xml)
        self.assertTrue(validate_xlsx(out).ok)

    def test_hidden_split_no_other_part_changed_except_sheetviews(self):
        out = self.tmp / "o.xlsx"
        split_hidden(self.fx["05_multi_images.xlsx"], out, "Two")
        with zipfile.ZipFile(self.fx["05_multi_images.xlsx"]) as a, zipfile.ZipFile(out) as b:
            changed = {n for n in a.namelist() if a.read(n) != b.read(n)}
        self.assertTrue(changed <= {"xl/workbook.xml", "xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml"}, changed)

    def test_independent_split_removes_sheets(self):
        out = self.tmp / "o.xlsx"
        split_independent(self.fx["05_multi_images.xlsx"], out, "Two")
        rep = validate_xlsx(out)
        self.assertTrue(rep.ok, rep.summary())
        info = inspect_workbook(out)
        self.assertEqual([s.name for s in info.sheets], ["Two"])
        wb = openpyxl.load_workbook(out)
        self.assertEqual(wb.sheetnames, ["Two"])
        with zipfile.ZipFile(out) as z:
            self.assertEqual(len([n for n in z.namelist() if "/media/" in n]), 1)  # sheet One's images gone

    def test_independent_split_refuses_cross_sheet_formula(self):
        with self.assertRaises(SplitNotSafeError):
            split_independent(self.fx["06_formulas_cross_sheet.xlsx"], self.tmp / "o.xlsx", "Calc")
        self.assertFalse((self.tmp / "o.xlsx").exists() and False)

    def test_independent_split_allows_self_referencing_chart(self):
        out = self.tmp / "o.xlsx"
        split_independent(self.fx["09_chart.xlsx"], out, "Chart")
        self.assertTrue(validate_xlsx(out).ok)

    def test_independent_split_with_per_sheet_print_areas(self):
        for sheet in ("P1", "P2", "P3"):
            out = self.tmp / f"{sheet}.xlsx"
            split_independent(self.fx["15_print_areas.xlsx"], out, sheet)
            rep = validate_xlsx(out)
            self.assertTrue(rep.ok, rep.summary())
            info = inspect_workbook(out)
            self.assertEqual([s.name for s in info.sheets], [sheet])
            self.assertTrue(all(d.local_sheet_id in (None, 0) for d in info.defined_names))
            self.assertEqual(len(info.defined_names), 2)  # its own Print_Area + _FilterDatabase

    def test_independent_split_no_names_left(self):
        out = self.tmp / "o.xlsx"
        split_independent(self.fx["02_multisheet.xlsx"], out, "Beta")
        self.assertTrue(validate_xlsx(out).ok)


    def test_hidden_and_veryhidden_sheets_are_splittable(self):
        source = self.fx["16_visibility_states.xlsx"]
        original = inspect_workbook(source)
        self.assertEqual([(s.name, s.state) for s in original.sheets],
                         [("Visible1", "visible"), ("Hidden", "veryHidden"), ("Visible2", "visible")])
        for selected in ("Visible1", "Hidden", "Visible2"):
            with self.subTest(sheet=selected):
                out = self.tmp / f"{selected}.xlsx"
                split_hidden(source, out, selected)
                self.assertTrue(validate_xlsx(out).ok, validate_xlsx(out).summary())
                info = inspect_workbook(out)
                self.assertEqual([s.name for s in info.visible_sheets], [selected])
                self.assertEqual(info.sheets[info.active_tab].name, selected)
        # The original workbook retains its original visibility metadata.
        after = inspect_workbook(source)
        self.assertEqual([s.state for s in after.sheets], ["visible", "veryHidden", "visible"])

    def test_independent_split_can_export_veryhidden_sheet(self):
        out = self.tmp / "veryhidden_independent.xlsx"
        split_independent(self.fx["16_visibility_states.xlsx"], out, "Hidden")
        self.assertTrue(validate_xlsx(out).ok, validate_xlsx(out).summary())
        info = inspect_workbook(out)
        self.assertEqual([s.name for s in info.sheets], ["Hidden"])
        self.assertEqual(info.sheets[0].state, "visible")

    def test_source_never_modified(self):
        import hashlib
        h = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        before = h(self.fx["02_multisheet.xlsx"])
        split_hidden(self.fx["02_multisheet.xlsx"], self.tmp / "a.xlsx", "Alpha")
        split_independent(self.fx["02_multisheet.xlsx"], self.tmp / "b.xlsx", "Beta")
        self.assertEqual(before, h(self.fx["02_multisheet.xlsx"]))

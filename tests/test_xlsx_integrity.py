import unittest, zipfile
from tests.common import TmpCase
from core.xlsx_validator import validate_xlsx
from utils.file_utils import rewrite_zip


class IntegrityTests(TmpCase):
    def media(self, name):
        with zipfile.ZipFile(self.fx[name]) as z:
            return next(n for n in z.namelist() if "/media/" in n)

    def test_all_generated_xlsx_valid(self):
        for name, path in self.fx.items():
            if name.endswith(".xlsx"):
                with self.subTest(name):
                    rep = validate_xlsx(path)
                    self.assertTrue(rep.ok, rep.summary())

    def test_missing_part_detected(self):
        bad = self.tmp / "bad.xlsx"
        rewrite_zip(self.fx["03_jpeg.xlsx"], bad, drop=[self.media("03_jpeg.xlsx")])
        rep = validate_xlsx(bad)
        self.assertIn("REL_TARGET_MISSING", {i.code for i in rep.errors})

    def test_broken_xml_detected(self):
        bad = self.tmp / "bad.xlsx"
        rewrite_zip(self.fx["01_simple.xlsx"], bad, {"xl/styles.xml": b"<styleSheet"})
        self.assertIn("XML_INVALID", {i.code for i in validate_xlsx(bad).errors})

    def test_missing_content_type_detected(self):
        bad = self.tmp / "bad.xlsx"
        with zipfile.ZipFile(self.fx["01_simple.xlsx"]) as z:
            ct = z.read("[Content_Types].xml").decode()
        import re
        ct = re.sub(r'<Override PartName="/xl/styles.xml"[^>]*/>', "", ct)
        rewrite_zip(self.fx["01_simple.xlsx"], bad, {"[Content_Types].xml": ct.encode()})
        self.assertIn("CT_GENERIC_FOR_TYPED_PART", {i.code for i in validate_xlsx(bad).errors})

    def test_duplicate_zip_entry_detected(self):
        bad = self.tmp / "dup.xlsx"
        import shutil, warnings
        shutil.copy(self.fx["01_simple.xlsx"], bad)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(bad, "a") as z:
                z.writestr("xl/styles.xml", b"<x/>")
        self.assertIn("ZIP_DUPLICATE_ENTRY", {i.code for i in validate_xlsx(bad).errors})

    def test_path_traversal_detected(self):
        bad = self.tmp / "trav.xlsx"
        rewrite_zip(self.fx["01_simple.xlsx"], bad)
        with zipfile.ZipFile(bad, "a") as z:
            z.writestr("../evil.txt", b"x")
        self.assertIn("ZIP_UNSAFE_PATH", {i.code for i in validate_xlsx(bad).errors})

    def test_undecodable_image_detected(self):
        bad = self.tmp / "img.xlsx"
        rewrite_zip(self.fx["03_jpeg.xlsx"], bad, {self.media("03_jpeg.xlsx"): b"not an image"})
        self.assertIn("MEDIA_UNDECODABLE", {i.code for i in validate_xlsx(bad).errors})


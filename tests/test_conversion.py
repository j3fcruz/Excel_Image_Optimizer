import unittest
from tests.common import TmpCase
from core.conversion_service import find_soffice, convert_xls_to_xlsx
from core.xlsx_validator import validate_xlsx
from utils.validation_utils import detect_format
from app.exceptions import InputValidationError


@unittest.skipUnless(find_soffice(), "LibreOffice not installed")
class ConversionTests(TmpCase):
    def test_xls_converts_to_valid_xlsx_with_images(self):
        res = convert_xls_to_xlsx(self.fx["14_legacy.xls"], self.tmp)
        rep = validate_xlsx(res.output)
        self.assertTrue(rep.ok, rep.summary())
        import openpyxl
        self.assertEqual(openpyxl.load_workbook(res.output).sheetnames, ["One", "Two"])


class SignatureTests(TmpCase):
    def test_wrong_content_rejected(self):
        p = self.tmp / "fake.xlsx"; p.write_text("hello")
        with self.assertRaises(InputValidationError):
            detect_format(p)

    def test_detects_formats(self):
        self.assertEqual(detect_format(self.fx["01_simple.xlsx"]), "xlsx")
        if "14_legacy.xls" in self.fx:
            self.assertEqual(detect_format(self.fx["14_legacy.xls"]), "xls")

import os, shutil, unittest
from pathlib import Path
from unittest import mock
from tests.common import TmpCase
from app.exceptions import (EncryptedWorkbookError, InputValidationError, InsufficientDiskSpaceError,
                            OutputNotWritableError, PathTooLongError, UnsupportedWorkbookError)
from core.models import ProcessingOptions, Status
from core.preflight import ensure_disk_space, ensure_output_dir_writable, ensure_path_lengths
from core.processing_pipeline import ProcessingPipeline
from utils.validation_utils import detect_format


class InputTests(TmpCase):
    def test_encrypted_ooxml_detected(self):
        # SYNTHETIC: an OLE2 header plus the stream names real encrypted workbooks contain.
        p = self.tmp / "enc.xlsx"
        p.write_bytes(bytes.fromhex("D0CF11E0A1B11AE1") + b"\0" * 600 + "EncryptedPackage".encode("utf-16-le") + b"\0" * 100)
        with self.assertRaises(EncryptedWorkbookError) as cm:
            detect_format(p)
        self.assertIn("password", cm.exception.hint.lower())

    def test_unsupported_types_have_specific_messages(self):
        for ext, word in ((".xlsb", "Binary"), (".ods", "OpenDocument"), (".xltx", "templates")):
            p = self.tmp / f"x{ext}"; p.write_bytes(b"PK\x03\x04")
            with self.assertRaises(UnsupportedWorkbookError) as cm:
                detect_format(p)
            self.assertIn(word, str(cm.exception))

    def test_lock_file_and_empty_and_fake(self):
        for name, data, exc in (("~$a.xlsx", b"x", InputValidationError), ("e.xlsx", b"", InputValidationError), ("f.xlsx", b"hello world", UnsupportedWorkbookError)):
            p = self.tmp / name; p.write_bytes(data)
            with self.assertRaises(exc):
                detect_format(p)

    def test_xlsm_accepted(self):
        self.assertEqual(detect_format(self.fx["17_macro.xlsm"]), "xlsx")


class PreflightTests(TmpCase):
    def test_disk_space(self):
        with mock.patch("core.preflight.shutil.disk_usage", return_value=mock.Mock(free=1000)):
            with self.assertRaises(InsufficientDiskSpaceError):
                ensure_disk_space(self.tmp, 10_000_000)

    def test_path_length(self):
        with self.assertRaises(PathTooLongError):
            ensure_path_lengths([Path("C:/" + "a" * 300 + ".xlsx")], limit=259)
        ensure_path_lengths([Path("short.xlsx")], limit=259)

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "needs POSIX non-root")
    def test_unwritable_output_dir(self):
        d = self.tmp / "ro"; d.mkdir(); d.chmod(0o500)
        self.addCleanup(d.chmod, 0o700)
        with self.assertRaises(OutputNotWritableError):
            ensure_output_dir_writable(d / "sub")

    def test_pipeline_reports_actionable_error_for_encrypted(self):
        p = self.tmp / "enc.xlsx"
        p.write_bytes(bytes.fromhex("D0CF11E0A1B11AE1") + "EncryptionInfo".encode("utf-16-le") + b"\0" * 64)
        r = ProcessingPipeline(ProcessingOptions(source=p, output_dir=self.tmp / "o")).run()
        self.assertEqual(r.status, Status.FAILED)
        self.assertEqual(r.failed_stage, "validate_input")
        self.assertTrue(r.error_hint)

    def test_pipeline_reports_insufficient_space_without_output(self):
        src = self.tmp / "a.xlsx"; shutil.copy(self.fx["01_simple.xlsx"], src)
        with mock.patch("core.preflight.shutil.disk_usage", return_value=mock.Mock(free=10)):
            r = ProcessingPipeline(ProcessingOptions(source=src, output_dir=self.tmp / "o")).run()
        self.assertEqual(r.status, Status.FAILED)
        self.assertEqual(r.failed_stage, "preflight")
        self.assertEqual([p for p in (self.tmp / "o").glob("*.xlsx")], [])

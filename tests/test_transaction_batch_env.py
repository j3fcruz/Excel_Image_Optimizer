import logging, os, shutil, time, unittest
from pathlib import Path
from unittest import mock
from tests.common import TmpCase
from app.exceptions import ConversionError
from core import conversion_service as cs
from core.batch import BatchRunner, overall_status
from core.file_manager import StagingArea, publish
from core.models import ProcessingOptions, SplitMode, Status
from core.processing_pipeline import ProcessingPipeline
from utils.cancel import CancelToken
from utils.env_check import runtime_problems


class TransactionTests(TmpCase):
    def _src(self, name="05_multi_images.xlsx", as_name="a.xlsx"):
        p = self.tmp / as_name; shutil.copy(self.fx[name], p); return p

    def test_cancel_leaves_no_output_and_no_staging(self):
        src = self._src(); out = self.tmp / "out"; tok = CancelToken()
        def prog(pct, msg):
            if pct >= 35: tok.cancel()
        r = ProcessingPipeline(ProcessingOptions(source=src, output_dir=out), prog, tok).run()
        self.assertEqual(r.status, Status.CANCELLED)
        self.assertEqual(list(out.glob("*.xlsx")) + list(out.glob("*.json")), [])
        self.assertEqual([p for p in out.iterdir() if p.name.startswith(".phd_")], [])

    def test_publish_rolls_back_on_failure_and_keeps_previous_output(self):
        a, b = self.tmp / "s1", self.tmp / "s2"; a.write_bytes(b"new1"); b.write_bytes(b"new2")
        f1, f2 = self.tmp / "f1", self.tmp / "f2"; f1.write_bytes(b"OLD1")
        real = os.replace; calls = {"n": 0}
        def flaky(x, y):
            calls["n"] += 1
            if str(y) == str(f2): raise OSError("disk error")
            return real(x, y)
        with mock.patch("core.file_manager.os.replace", side_effect=flaky):
            with self.assertRaises(OSError):
                publish([(a, f1), (b, f2)])
        self.assertEqual(f1.read_bytes(), b"OLD1"); self.assertFalse(f2.exists())

    def test_stale_staging_folders_are_cleaned(self):
        out = self.tmp / "out"; stale = out / ".phd_staging_old"; stale.mkdir(parents=True)
        old = time.time() - 7200; os.utime(stale, (old, old))
        fresh = out / ".phd_staging_new"; fresh.mkdir()
        StagingArea(out).cleanup()
        self.assertFalse(stale.exists()); self.assertTrue(fresh.exists())

    def test_failed_validation_does_not_replace_existing_valid_output(self):
        src = self._src(); out = self.tmp / "out"
        r1 = ProcessingPipeline(ProcessingOptions(source=src, output_dir=out)).run()
        final = Path(r1.outputs[0].path); before = final.read_bytes()
        with mock.patch("core.processing_pipeline.optimize_package_images", side_effect=RuntimeError("boom")):
            r2 = ProcessingPipeline(ProcessingOptions(source=src, output_dir=out, allow_overwrite=True)).run()
        self.assertEqual(r2.status, Status.FAILED)
        self.assertEqual(final.read_bytes(), before)

    def test_batch_runs_all_and_cancel_marks_remaining(self):
        srcs = [self._src("01_simple.xlsx", "one.xlsx"), self._src("02_multisheet.xlsx", "two.xlsx")]
        reps = BatchRunner(ProcessingOptions(source=srcs[0], output_dir=Path(".")), srcs, output_dir=self.tmp / "o").run()
        self.assertEqual([r.status in (Status.COMPLETED, Status.COMPLETED_WITH_WARNINGS) for r in reps], [True, True])
        tok = CancelToken(); tok.cancel()
        reps = BatchRunner(ProcessingOptions(source=srcs[0], output_dir=Path(".")), srcs, output_dir=self.tmp / "o2", cancel=tok).run()
        self.assertEqual(overall_status(reps), Status.CANCELLED)

    def test_batch_name_collision_never_overwrites(self):
        (self.tmp / "d1").mkdir(); (self.tmp / "d2").mkdir()
        s1 = self.tmp / "d1" / "same.xlsx"; s2 = self.tmp / "d2" / "same.xlsx"
        shutil.copy(self.fx["01_simple.xlsx"], s1); shutil.copy(self.fx["02_multisheet.xlsx"], s2)
        out = self.tmp / "shared"
        reps = BatchRunner(ProcessingOptions(source=s1, output_dir=Path(".")), [s1, s2], output_dir=out).run()
        self.assertEqual(reps[1].status, Status.FAILED)
        self.assertEqual(reps[1].existing_outputs, [])          # UI will not offer to overwrite it
        self.assertIn("collision", reps[1].error)


class EnvTests(TmpCase):
    def test_runtime_problems(self):
        self.assertEqual(runtime_problems(python_version=(3, 12), is_64bit=True, win_build=None), [])
        self.assertTrue(runtime_problems(python_version=(3, 8), is_64bit=True, win_build=None))
        self.assertTrue(runtime_problems(python_version=(3, 12), is_64bit=False, win_build=None))
        self.assertTrue(runtime_problems(python_version=(3, 12), is_64bit=True, win_build=10240))

    def test_logging_never_fatal_when_dir_unwritable(self):
        import utils.logging_config as lc
        lc._CONFIGURED = False
        root = logging.getLogger("phd"); before = list(root.handlers)
        with mock.patch("utils.logging_config.RotatingFileHandler", side_effect=PermissionError("denied")):
            self.assertIsNone(lc.configure_logging(self.tmp / "nope" / "x.log"))
        for h in list(root.handlers):
            if h not in before: root.removeHandler(h)
        lc._CONFIGURED = False

    def test_data_dir_falls_back_when_primary_unwritable(self):
        from app import paths
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PHD_DATA_DIR", None)
            real = paths._writable_dir
            with mock.patch("app.paths._writable_dir", side_effect=lambda p: False if p == paths._candidate_bases()[0] else real(p)):
                self.assertNotEqual(paths.user_data_dir(), paths._candidate_bases()[0])

    def test_data_dir_never_under_install_location(self):
        from app.paths import user_data_dir
        self.assertNotIn(str(Path(__file__).resolve().parents[1]), str(user_data_dir()))


class ConversionBackendTests(TmpCase):
    def test_no_backend_gives_actionable_error(self):
        src = self.tmp / "a.xls"; src.write_bytes(bytes.fromhex("D0CF11E0A1B11AE1") + b"\0" * 64)
        with mock.patch.object(cs, "conversion_backends", return_value={"libreoffice": False, "excel_com": False}):
            with self.assertRaises(ConversionError) as cm:
                cs.convert_xls_to_xlsx(src, self.tmp / "w")
        self.assertIn("LibreOffice", str(cm.exception)); self.assertIn(".xlsx", cm.exception.hint)

    def test_excel_command_passes_paths_by_environment_not_script_text(self):
        import base64
        cmd = cs.excel_command()
        script = base64.b64decode(cmd[-1]).decode("utf-16-le")
        self.assertIn("$env:PHD_SRC", script); self.assertIn("AutomationSecurity = 3", script)
        self.assertNotIn(str(self.tmp), script)

    def test_windows_child_processes_hidden(self):
        with mock.patch("core.conversion_service.os.name", "nt"), mock.patch.object(cs.subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True):
            self.assertEqual(cs._no_window_flags(), 0x08000000)


if __name__ == "__main__":
    unittest.main()

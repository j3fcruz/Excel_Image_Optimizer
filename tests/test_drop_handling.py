import shutil, unittest
from pathlib import Path
from tests.common import TmpCase
from utils.drop_handling import classify_drop, file_url_to_path


class DropTests(TmpCase):
    def _copy(self, name, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(self.fx[name], dest)
        return str(dest)

    def test_single_and_multiple(self):
        a, b = str(self.fx["01_simple.xlsx"]), str(self.fx["02_multisheet.xlsx"])
        self.assertEqual(len(classify_drop([a]).accepted), 1)
        self.assertEqual(len(classify_drop([a, b]).accepted), 2)

    def test_unicode_and_spaces(self):
        p = self._copy("01_simple.xlsx", self.tmp / "Ünï cödé 日本" / "My File (1) 売上.xlsx")
        self.assertEqual(classify_drop([p]).accepted, [Path(p)])

    def test_invalid_missing_duplicates_lockfile(self):
        txt = self.tmp / "a.txt"; txt.write_text("x")
        good = str(self.fx["01_simple.xlsx"])
        lock = self.tmp / "~$book.xlsx"; lock.write_bytes(b"x")
        r = classify_drop([str(txt), str(self.tmp / "missing.xlsx"), good, good, str(lock)])
        self.assertEqual(len(r.accepted), 1)
        self.assertEqual(len(r.duplicates), 1)
        reasons = " ".join(why for _, why in r.rejected)
        self.assertIn("unsupported", reasons); self.assertIn("not found", reasons); self.assertIn("lock file", reasons)

    def test_duplicate_against_existing_queue(self):
        good = Path(self.fx["01_simple.xlsx"])
        self.assertEqual(classify_drop([str(good)], existing=[good]).accepted, [])

    def test_folder_expands_top_level_only(self):
        d = self.tmp / "dropme"; self._copy("01_simple.xlsx", d / "a.xlsx"); self._copy("02_multisheet.xlsx", d / "sub" / "b.xlsx")
        (d / "readme.txt").write_text("x"); (d / "~$a.xlsx").write_bytes(b"x")
        r = classify_drop([str(d)])
        self.assertEqual([p.name for p in r.accepted], ["a.xlsx"])
        self.assertEqual(r.skipped_subfolders, 1)
        self.assertEqual(r.rejected, [])

    def test_file_url_parsing(self):
        self.assertEqual(file_url_to_path("file:///C:/a%20b/%E6%97%A5.xlsx"), "C:/a b/日.xlsx")
        self.assertEqual(file_url_to_path("file://server/share/x%20y.xlsx"), "//server/share/x y.xlsx")
        self.assertIsNone(file_url_to_path("https://example.com/x.xlsx"))
        self.assertIsNone(file_url_to_path("mailto:a@b.c"))

    def test_max_files_limit(self):
        paths = [self._copy("01_simple.xlsx", self.tmp / f"f{i}.xlsx") for i in range(5)]
        r = classify_drop(paths, max_files=3)
        self.assertEqual(len(r.accepted), 3); self.assertEqual(len(r.rejected), 2)

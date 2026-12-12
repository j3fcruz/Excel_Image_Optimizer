import unittest, zipfile
from io import BytesIO
from PIL import Image
from tests.common import TmpCase
from core.image_optimizer import optimize_image_bytes, optimize_package_images
from core.xlsx_validator import validate_xlsx


class ImageTests(TmpCase):
    def _media(self, name, part=None):
        with zipfile.ZipFile(self.fx[name]) as z:
            return z.read(next(n for n in z.namelist() if "/media/" in n))

    def test_jpeg_shrinks_and_decodes(self):
        data = self._media("10_large_images.xlsx", "xl/media/image1.jpg")
        new, changed, reason, problem = optimize_image_bytes(data, 70, 1000)
        self.assertTrue(changed, reason)
        with Image.open(BytesIO(new)) as im:
            im.load(); self.assertEqual(im.format, "JPEG"); self.assertLessEqual(max(im.size), 1000)

    def test_png_transparency_preserved(self):
        data = self._media("04_png_alpha.xlsx", "xl/media/image1.png")
        new, changed, reason, problem = optimize_image_bytes(data, 70, 200)
        with Image.open(BytesIO(new)) as im:
            self.assertIn("A", im.getbands())
        self.assertFalse(problem)

    def test_garbage_bytes_kept(self):
        new, changed, reason, problem = optimize_image_bytes(b"garbage", 70, 100)
        self.assertEqual(new, b"garbage"); self.assertFalse(changed); self.assertTrue(problem)

    def test_animated_gif_and_bmp_kept(self):
        out = self.tmp / "o.xlsx"
        s = optimize_package_images(self.fx["11_unsupported_media.xlsx"], out, 70, 100)
        self.assertEqual(s.optimized, 0)
        self.assertTrue(validate_xlsx(out).ok)
        with zipfile.ZipFile(self.fx["11_unsupported_media.xlsx"]) as a, zipfile.ZipFile(out) as b:
            for n in a.namelist():
                self.assertEqual(a.read(n), b.read(n), n)

    def test_non_media_parts_byte_identical(self):
        out = self.tmp / "o.xlsx"
        optimize_package_images(self.fx["05_multi_images.xlsx"], out, 60, 300)
        with zipfile.ZipFile(self.fx["05_multi_images.xlsx"]) as a, zipfile.ZipFile(out) as b:
            self.assertEqual(a.namelist(), b.namelist())
            for n in a.namelist():
                if "/media/" not in n:
                    self.assertEqual(a.read(n), b.read(n), n)
        self.assertTrue(validate_xlsx(out).ok)

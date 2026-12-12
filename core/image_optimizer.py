"""Image optimisation. Fail-safe: original bytes are kept on ANY problem."""
from __future__ import annotations

import zipfile
from io import BytesIO
from typing import Callable, Optional

from PIL import Image

from app.constants import OPTIMIZABLE_FORMATS
from core.models import ImageResult, OptimizationSummary
from utils.file_utils import rewrite_zip


def _encode(image: Image.Image, fmt: str, quality: int, icc: Optional[bytes], exif: Optional[bytes], dpi) -> bytes:
    out = BytesIO()
    opts: dict = {"format": fmt, "optimize": True}
    if fmt == "JPEG":
        opts["quality"] = quality
        if exif:
            opts["exif"] = exif          # keeps the Orientation tag, so every viewer shows it as before
    else:
        opts["compress_level"] = 9
    if icc:
        opts["icc_profile"] = icc        # colour profile is carried over, never converted
    if dpi:
        opts["dpi"] = dpi
    image.save(out, **opts)
    return out.getvalue()


def optimize_image_bytes(data: bytes, quality: int, max_dimension: int, optimize_png: bool = True) -> tuple[bytes, bool, str, bool]:
    """Return (bytes, changed, reason, is_problem). Never raises; original bytes win on any doubt.

    Safety rules: format is never changed (no renaming), EXIF orientation is NOT baked in
    (it is preserved), ICC profile and DPI are preserved, colour modes that would need a
    lossy conversion (CMYK, 16-bit, ...) are left untouched, and the re-encoded image is
    decoded and checked before it is accepted.
    """
    try:
        with Image.open(BytesIO(data)) as im:
            fmt = im.format
            if fmt not in OPTIMIZABLE_FORMATS:
                return data, False, f"kept: format {fmt} is not converted (renaming parts would break relationships)", False
            if fmt == "PNG" and not optimize_png:
                return data, False, "kept: PNG optimisation disabled", False
            if getattr(im, "is_animated", False) or getattr(im, "n_frames", 1) > 1:
                return data, False, "kept: animated image", False
            allowed = ("RGB", "L") if fmt == "JPEG" else ("RGB", "RGBA", "L", "LA", "P")
            if im.mode not in allowed:
                return data, False, f"kept: colour mode {im.mode} is not converted (would alter colours)", False
            orig_size = im.size
            icc, exif, dpi = im.info.get("icc_profile"), im.info.get("exif"), im.info.get("dpi")
            work = im.copy()
        needs_resize = max(work.size) > max_dimension
        if needs_resize:
            if work.mode == "P":
                work = work.convert("RGBA" if "transparency" in work.info else "RGB")
            work.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
        new = _encode(work, fmt, quality, icc, exif, dpi)
        with Image.open(BytesIO(new)) as chk:
            chk.load()
            if chk.format != fmt:
                return data, False, "kept: verification failed (format)", True
            ow, oh = orig_size
            nw, nh = chk.size
            if nw < 1 or nh < 1 or nw > ow or nh > oh:
                return data, False, "kept: verification failed (dimensions)", True
            if min(ow, oh) >= 50 and abs(nw / nh - ow / oh) > 0.02 * (ow / oh):
                return data, False, "kept: verification failed (aspect ratio)", True
            if fmt == "PNG" and "A" in Image.open(BytesIO(data)).getbands() and "A" not in chk.getbands():
                return data, False, "kept: verification failed (transparency lost)", True
        if len(new) >= len(data):
            return data, False, "kept: no size gain", False
        return new, True, "optimised", False
    except Exception as exc:  # noqa: BLE001 - any failure keeps the original bytes
        return data, False, f"kept: could not process ({type(exc).__name__})", True


def optimize_package_images(
    src, dst, quality: int, max_dimension: int,
    progress: Optional[Callable[[int, int], None]] = None,
    optimize_png: bool = True,
) -> OptimizationSummary:
    """Write dst = src with media images optimised; all other parts byte-identical."""
    summary = OptimizationSummary()
    replacements: dict[str, bytes] = {}
    with zipfile.ZipFile(src) as zf:
        media = [i for i in zf.infolist() if not i.is_dir() and "/media/" in i.filename]
        for n, info in enumerate(media, 1):
            data = zf.read(info)
            new, changed, reason, problem = optimize_image_bytes(data, quality, max_dimension, optimize_png)
            summary.images.append(ImageResult(info.filename, len(data), len(new), changed, reason, problem))
            if changed:
                replacements[info.filename] = new
            if progress:
                progress(n, len(media))
    rewrite_zip(src, dst, replacements)
    return summary

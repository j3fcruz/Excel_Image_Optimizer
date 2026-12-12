"""Legacy .xls -> .xlsx conversion.

Backends, tried in this order (``backend="auto"``):
  1. LibreOffice (headless).  Cross-platform; exercised by the automated tests.
  2. Microsoft Excel through COM, driven by Windows PowerShell (no extra Python
     dependency).  Used only when LibreOffice is not installed.
     STATUS: implemented but NOT VERIFIED (needs a Windows PC with Excel).
The user's original file is never handed to a converter; a private copy is converted.
"""
from __future__ import annotations

import base64
import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from app.exceptions import ConversionError
from utils.logging_config import get_logger

log = get_logger("conversion")

CONVERSION_LIMITATIONS = [
    "Legacy .xls files are converted to .xlsx by another application; macros (VBA) are not carried over.",
    "Charts, conditional formats, pivot tables and unusual cell styles may be re-expressed differently from the original. Compare the result visually.",
    "Password-protected .xls files cannot be converted.",
]

NO_BACKEND_MESSAGE = (
    "Converting legacy .xls files needs LibreOffice (free, https://www.libreoffice.org) or Microsoft Excel installed "
    "on this computer. Neither was found.")
NO_BACKEND_HINT = ("Install LibreOffice, or open the .xls file in Excel, use Save As > Excel Workbook (.xlsx), "
                   "and process the .xlsx copy. .xlsx and .xlsm files need neither program.")


@dataclass
class ConversionResult:
    output: Path
    backend: str
    warnings: list[str] = field(default_factory=list)


def _no_window_flags() -> int:
    """Windows GUI apps would otherwise flash a console window for every child process."""
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def find_soffice() -> Optional[str]:
    for name in ("soffice", "libreoffice", "soffice.exe"):
        found = shutil.which(name)
        if found:
            return found
    for var in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        base = os.environ.get(var)
        if base:
            cand = Path(base) / "LibreOffice" / "program" / "soffice.exe"
            if cand.is_file():
                return str(cand)
    return None


def find_powershell() -> Optional[str]:
    return shutil.which("powershell") or shutil.which("pwsh")


def excel_available() -> bool:
    """True when Microsoft Excel is registered as a COM server (Windows only)."""
    if os.name != "nt":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"Excel.Application\CLSID"):
            pass
    except OSError:
        return False
    return find_powershell() is not None


def conversion_backends() -> dict[str, object]:
    return {"libreoffice": find_soffice() is not None, "excel_com": excel_available()}


def _run(cmd: list[str], timeout: int, env: Optional[dict] = None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False,
                              env=env, creationflags=_no_window_flags())
    except subprocess.TimeoutExpired as exc:
        raise ConversionError(f"The converter timed out after {timeout} seconds.",
                              hint="Close other Office/LibreOffice windows and try again; very large files may need longer.") from exc
    except OSError as exc:
        raise ConversionError(f"The converter could not be started: {exc.strerror or exc}") from exc


def _wait_for_file(path: Path, seconds: float = 30.0) -> bool:
    """soffice.exe may return before the output is fully flushed; wait until the size is stable."""
    deadline = time.time() + seconds
    last = -1
    while time.time() < deadline:
        if path.is_file():
            size = path.stat().st_size
            if size > 0 and size == last:
                return True
            last = size
        time.sleep(0.5)
    return path.is_file() and path.stat().st_size > 0


def _convert_with_libreoffice(staged: Path, out: Path, timeout: int) -> Path:
    soffice = find_soffice()
    if not soffice:
        raise ConversionError(NO_BACKEND_MESSAGE, hint=NO_BACKEND_HINT)
    with tempfile.TemporaryDirectory(prefix="phd_lo_profile_") as profile:
        cmd = [soffice, f"-env:UserInstallation={Path(profile).as_uri()}", "--headless", "--norestore", "--nolockcheck",
               "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", str(out), str(staged)]
        proc = _run(cmd, timeout)
    result = out / "input.xlsx"
    log.info("soffice exit code %s", proc.returncode)
    if proc.returncode != 0 or not _wait_for_file(result):
        raise ConversionError(
            f"LibreOffice could not convert the file (exit code {proc.returncode}).",
            hint="The file may be corrupted or password-protected. Try opening it in Excel and saving it as .xlsx.")
    return result


_EXCEL_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$xl = $null
try {
  $xl = New-Object -ComObject Excel.Application
  $xl.Visible = $false
  $xl.DisplayAlerts = $false
  $xl.AutomationSecurity = 3
  $wb = $xl.Workbooks.Open($env:PHD_SRC, 0, $true)
  $wb.SaveAs($env:PHD_DST, 51)
  $wb.Close($false)
} catch {
  [Console]::Error.WriteLine($_.Exception.Message)
  exit 3
} finally {
  if ($xl) { $xl.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
}
"""


def excel_command() -> list[str]:
    """PowerShell command line. Paths travel in environment variables, never in the script text."""
    encoded = base64.b64encode(_EXCEL_SCRIPT.encode("utf-16-le")).decode("ascii")
    return [find_powershell() or "powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]


def _convert_with_excel(staged: Path, out: Path, timeout: int) -> Path:
    result = out / "input.xlsx"
    env = dict(os.environ, PHD_SRC=str(staged), PHD_DST=str(result))
    proc = _run(excel_command(), timeout, env)
    log.info("excel/powershell exit code %s", proc.returncode)
    if proc.returncode != 0 or not _wait_for_file(result, 10):
        raise ConversionError(
            f"Microsoft Excel could not convert the file (exit code {proc.returncode}).",
            hint="The workbook may be password-protected or damaged. Open it in Excel, save a copy as .xlsx, and process that copy.")
    return result


def convert_xls_to_xlsx(source: Path, workdir: Path, timeout: int = 300, backend: str = "auto") -> ConversionResult:
    source, workdir = Path(source), Path(workdir)
    inp, out = workdir / "convert_in", workdir / "convert_out"
    inp.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    staged = inp / "input.xls"
    shutil.copyfile(source, staged)
    available = conversion_backends()
    order = []
    if backend in ("auto", "libreoffice") and available["libreoffice"]:
        order.append(("LibreOffice", _convert_with_libreoffice))
    if backend in ("auto", "excel") and available["excel_com"]:
        order.append(("Microsoft Excel", _convert_with_excel))
    if not order:
        raise ConversionError(NO_BACKEND_MESSAGE, hint=NO_BACKEND_HINT)
    errors = []
    for name, fn in order:
        try:
            return ConversionResult(fn(staged, out, timeout), name, [])
        except ConversionError as exc:
            errors.append(f"{name}: {exc}")
            if (out / "input.xlsx").exists():
                (out / "input.xlsx").unlink(missing_ok=True)
    raise ConversionError(" | ".join(errors), hint="Open the file in Excel and save it as .xlsx, then process the .xlsx copy.")


def native_load_check(path: Path, timeout: int = 180) -> tuple[Optional[bool], str]:
    """Load the workbook in LibreOffice (CSV export of the first sheet).

    Returns (True|False|None, message); None = could not run. LibreOffice is more
    tolerant than Excel: passing is NOT proof that Excel will open the file.
    """
    soffice = find_soffice()
    if soffice is None:
        return None, "LibreOffice not installed"
    with tempfile.TemporaryDirectory(prefix="phd_lo_check_") as tmp, tempfile.TemporaryDirectory(prefix="phd_lo_profile_") as profile:
        src = Path(tmp) / "check.xlsx"
        shutil.copyfile(path, src)
        cmd = [soffice, f"-env:UserInstallation={Path(profile).as_uri()}", "--headless", "--norestore", "--nolockcheck",
               "--convert-to", "csv", "--outdir", tmp, str(src)]
        try:
            proc = _run(cmd, timeout)
        except ConversionError as exc:
            return None, str(exc)
        ok = proc.returncode == 0 and _wait_for_file(Path(tmp) / "check.csv", 15)
        return ok, "loaded" if ok else f"LibreOffice could not load the file (exit {proc.returncode})"

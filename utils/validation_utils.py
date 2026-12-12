"""Input-file signature checks (extension alone is never trusted)."""
from __future__ import annotations

from pathlib import Path

from app.constants import (
    MAX_INPUT_FILE_SIZE, SUPPORTED_INPUTS, UNSUPPORTED_EXTENSION_HINTS, XLS_SIGNATURE, ZIP_SIGNATURES,
)
from app.exceptions import EncryptedWorkbookError, InputValidationError, UnsupportedWorkbookError

_ENCRYPTED_MARKERS = ("EncryptedPackage".encode("utf-16-le"), "EncryptionInfo".encode("utf-16-le"))


def is_encrypted_ole(path: Path, chunk: int = 4 * 1024 * 1024) -> bool:
    """Password-protected OOXML workbooks are OLE2 containers holding an EncryptedPackage stream."""
    keep = max(len(m) for m in _ENCRYPTED_MARKERS)
    tail = b""
    with open(path, "rb") as fh:
        while True:
            data = fh.read(chunk)
            if not data:
                return False
            window = tail + data
            if any(m in window for m in _ENCRYPTED_MARKERS):
                return True
            tail = window[-keep:]


def detect_format(path: Path) -> str:
    """Return 'xlsx' (OOXML ZIP, includes .xlsm) or 'xls' (OLE2) by signature; raise otherwise."""
    path = Path(path)
    if not path.is_file():
        raise InputValidationError(f"File does not exist or is not a file: {path.name}",
                                   hint="Check that the file was not moved or deleted and that the drive/network share is connected.")
    try:
        size = path.stat().st_size
        with open(path, "rb") as fh:
            head = fh.read(8)
    except PermissionError as exc:
        raise InputValidationError(f"Permission denied reading '{path.name}'.",
                                   hint="Close the workbook in Excel, check the file permissions, or copy it to a local folder.") from exc
    except OSError as exc:
        raise InputValidationError(f"Cannot read '{path.name}': {exc.strerror or exc}",
                                   hint="Check that the drive or network share is available.") from exc
    ext = path.suffix.lower()
    if path.name.startswith("~$"):
        raise InputValidationError("This is an Excel lock file (~$...), not a workbook.",
                                   hint="Select the real workbook (without the ~$ prefix).")
    if ext in UNSUPPORTED_EXTENSION_HINTS:
        raise UnsupportedWorkbookError(UNSUPPORTED_EXTENSION_HINTS[ext])
    if ext not in SUPPORTED_INPUTS:
        raise UnsupportedWorkbookError(f"Unsupported file type '{ext or '(none)'}'. Select an .xls, .xlsx or .xlsm workbook.")
    if size == 0:
        raise InputValidationError("File is empty.", hint="The copy may have failed; obtain the file again.")
    if size > MAX_INPUT_FILE_SIZE:
        raise InputValidationError("File exceeds the maximum supported size (2 GiB).")
    if head.startswith(ZIP_SIGNATURES):
        return "xlsx"
    if head == XLS_SIGNATURE:
        if is_encrypted_ole(path):
            raise EncryptedWorkbookError("The workbook is password-protected (encrypted).")
        return "xls"
    raise UnsupportedWorkbookError(
        "File content is not a recognised Excel container (neither ZIP/OOXML nor OLE2/XLS). "
        "Some '.xls' files are really HTML or XML exports and are not supported.")

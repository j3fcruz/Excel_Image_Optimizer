"""Application-wide constants."""
APP_NAME = "PatronHubDevs Excel Image Optimizer"
APP_SHORT_NAME = "Excel Image Optimizer"
APP_VERSION = "2.2.0"
PUBLISHER = "PatronHubDevs IT Services"
BUILD_ID = "source"                 # replaced by the build script for packaged releases
TAGLINE = "Optimize Images. Preserve Workbooks."

SUPPORTED_INPUTS = {".xls", ".xlsx", ".xlsm"}
MIN_PYTHON = (3, 10)
MIN_WINDOWS_BUILD = 17763          # Windows 10 1809: minimum for Qt 6 / PySide6
MAX_DROPPED_FILES = 200

UNSUPPORTED_EXTENSION_HINTS = {
    ".xlsb": "Excel Binary Workbook (.xlsb) is not supported. In Excel use File > Save As > Excel Workbook (.xlsx).",
    ".xltx": "Excel templates are not supported. Save a copy as a normal workbook (.xlsx) first.",
    ".xltm": "Excel macro templates are not supported. Save a copy as a macro-enabled workbook (.xlsm) first.",
    ".xlam": "Excel add-ins are not supported.",
    ".ods": "OpenDocument spreadsheets are not supported. Save as .xlsx first.",
    ".csv": "CSV files contain no images and are not supported.",
    ".xml": "XML spreadsheets are not supported. Save as .xlsx first.",
}
OPTIMIZABLE_FORMATS = {"JPEG", "PNG"}
DECODABLE_MEDIA_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp"}

# Defensive ZIP limits (zip-bomb / hostile archive protection).
MAX_ZIP_ENTRIES = 20_000
MAX_ENTRY_UNCOMPRESSED = 1024 * 1024 * 1024        # 1 GiB per part
MAX_TOTAL_UNCOMPRESSED = 4 * 1024 * 1024 * 1024    # 4 GiB per package
MAX_COMPRESSION_RATIO = 1500                       # per entry, applied above 1 MiB
MAX_INPUT_FILE_SIZE = 2 * 1024 * 1024 * 1024

XLS_SIGNATURE = bytes.fromhex("D0CF11E0A1B11AE1")  # OLE2 compound file
ZIP_SIGNATURES = (b"PK\x03\x04", b"PK\x05\x06")

CT_WORKBOOK = {
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.template.main+xml",
}
NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
NS_CT = "http://schemas.openxmlformats.org/package/2006/content-types"

"""Layered XLSX validation.

Layers: (1) package integrity, (2) workbook semantics, (3) media decoding,
(4) independent reopen via openpyxl, (5) optional LibreOffice load test.

NONE of these is Microsoft Excel. Native Excel opening is always reported as
NOT VERIFIED unless a human confirms it.
"""
from __future__ import annotations

import re
import warnings as pywarnings
import zipfile
from io import BytesIO
from pathlib import Path

from PIL import Image

from app.constants import DECODABLE_MEDIA_EXTENSIONS
from core.models import Severity, ValidationReport
from core.package_integrity import check_package
from core.workbook_inspector import inspect_workbook
from app.exceptions import PackageIntegrityError

_ILLEGAL_SHEET_CHARS = set('[]:*?/\\')
_TAB_SELECTED = re.compile(rb'<(?:\w+:)?sheetView\b(?:[^>"\']|"[^"]*"|\'[^\']*\')*?\stabSelected\s*=\s*["\'](?:1|true)["\']')


def validate_xlsx(path, *, decode_images: bool = True, reopen: bool = True, native: bool = False,
                  expected_ext: str | None = None) -> ValidationReport:
    path = Path(path)
    report = check_package(path)
    if not report.ok:
        return report
    try:
        info = inspect_workbook(path)
    except PackageIntegrityError as exc:
        report.add(Severity.ERROR, "WORKBOOK_UNREADABLE", str(exc))
        return report
    _check_workbook_semantics(path, info, report)
    _check_macro_consistency(info, expected_ext, report)
    _check_relationship_ids_and_media(path, info, report)
    if decode_images:
        _check_media(path, info, report)
    if reopen:
        _check_reopen(path, report)
    report.not_verified.append("Native Microsoft Excel open test")
    if native:
        from core.conversion_service import native_load_check
        ok, msg = native_load_check(path)
        if ok is None:
            report.not_verified.append("LibreOffice load test (" + msg + ")")
        elif ok:
            report.checks_run.append("libreoffice_load")
        else:
            report.add(Severity.ERROR, "LIBREOFFICE_LOAD_FAILED", msg)
    else:
        report.not_verified.append("LibreOffice load test (not requested)")
    return report


def _check_workbook_semantics(path: Path, info, report: ValidationReport) -> None:
    report.checks_run.append("workbook_semantics")
    sheets = info.sheets
    if not sheets:
        report.add(Severity.ERROR, "NO_SHEETS", "Workbook has no sheets")
        return
    seen_names, seen_ids = set(), set()
    for s in sheets:
        key = s.name.casefold()
        if key in seen_names:
            report.add(Severity.ERROR, "SHEET_NAME_DUPLICATE", "Duplicate sheet name", s.name)
        seen_names.add(key)
        if not s.name or len(s.name) > 31 or any(c in _ILLEGAL_SHEET_CHARS for c in s.name):
            report.add(Severity.ERROR, "SHEET_NAME_INVALID", "Sheet name violates Excel rules", s.name)
        if s.sheet_id in seen_ids:
            report.add(Severity.ERROR, "SHEET_ID_DUPLICATE", f"Duplicate sheetId {s.sheet_id}", s.name)
        seen_ids.add(s.sheet_id)
        if s.part is None or s.part not in info.parts:
            report.add(Severity.ERROR, "SHEET_PART_MISSING", "Sheet relationship does not resolve to a part", s.name)
        if s.state not in ("visible", "hidden", "veryHidden"):
            report.add(Severity.ERROR, "SHEET_STATE_INVALID", f"Invalid state '{s.state}'", s.name)
    if not info.visible_sheets:
        report.add(Severity.ERROR, "NO_VISIBLE_SHEET", "Workbook has no visible sheet")
    if info.active_tab >= len(sheets):
        report.add(Severity.ERROR, "ACTIVE_TAB_RANGE", f"activeTab={info.active_tab} is outside 0..{len(sheets) - 1}")
    elif sheets[info.active_tab].state != "visible":
        report.add(Severity.ERROR, "ACTIVE_TAB_HIDDEN",
                   f"activeTab points at a {sheets[info.active_tab].state} sheet", sheets[info.active_tab].name)
    for d in info.defined_names:
        if d.local_sheet_id is not None and d.local_sheet_id >= len(sheets):
            report.add(Severity.ERROR, "DEFINED_NAME_SCOPE", "definedName localSheetId out of range", d.name)
    # tabSelected on hidden sheets / multiple selected sheets
    try:
        with zipfile.ZipFile(path) as zf:
            selected = []
            for s in sheets:
                if s.part and s.part in info.parts:
                    head = zf.read(s.part)[:262144]
                    if _TAB_SELECTED.search(head):
                        selected.append(s)
            for s in selected:
                if s.state != "visible":
                    report.add(Severity.WARNING, "TAB_SELECTED_HIDDEN", "tabSelected set on a hidden sheet", s.name)
            if len([s for s in selected if s.state == "visible"]) > 1:
                report.add(Severity.WARNING, "MULTI_SELECTED", "Several visible sheets are selected (Excel opens them grouped)")
    except zipfile.BadZipFile:
        pass


def _check_media(path: Path, info, report: ValidationReport) -> None:
    report.checks_run.append("media_decode")
    with zipfile.ZipFile(path) as zf:
        for name in info.parts:
            if "/media/" not in name:
                continue
            ext = Path(name).suffix.lower()
            if ext not in DECODABLE_MEDIA_EXTENSIONS:
                report.add(Severity.INFO, "MEDIA_NOT_DECODED", f"Media type {ext} not decoded by validator", name)
                continue
            try:
                with Image.open(BytesIO(zf.read(name))) as im:
                    im.load()
            except Exception as exc:  # noqa: BLE001 - any decode failure is a finding
                report.add(Severity.ERROR, "MEDIA_UNDECODABLE", f"Image cannot be decoded: {type(exc).__name__}", name)


def _check_reopen(path: Path, report: ValidationReport) -> None:
    report.checks_run.append("openpyxl_reopen")
    try:
        import openpyxl
    except ImportError:
        report.not_verified.append("openpyxl reopen (openpyxl not installed)")
        return
    try:
        with pywarnings.catch_warnings():
            pywarnings.simplefilter("ignore")
            wb = openpyxl.load_workbook(path, read_only=False, data_only=False)
            for ws in wb.worksheets:
                _ = ws.max_row
            wb.close()
    except Exception as exc:  # noqa: BLE001
        report.add(Severity.ERROR, "OPENPYXL_REOPEN_FAILED", f"openpyxl cannot reopen workbook: {type(exc).__name__}: {exc}")


def _check_macro_consistency(info, expected_ext, report: ValidationReport) -> None:
    report.checks_run.append("macro_consistency")
    has_vba = bool(info.features.get("vba"))
    if has_vba and not info.macro_enabled:
        report.add(Severity.ERROR, "VBA_CONTENT_TYPE", "A VBA project is present but the workbook content type is not macro-enabled")
    if expected_ext:
        ext = expected_ext.lower()
        if info.macro_enabled and ext == ".xlsx":
            report.add(Severity.ERROR, "EXT_MACRO_MISMATCH", "Macro-enabled workbook would be saved with the .xlsx extension (Excel refuses to open it)")
        if not info.macro_enabled and ext == ".xlsm":
            report.add(Severity.ERROR, "EXT_MACRO_MISMATCH", "Workbook without macro content type would be saved as .xlsm (Excel refuses to open it)")


_REL_ATTR = re.compile(rb'\s([A-Za-z_][\w.\-]*):(id|embed|link|pict|href)\s*=\s*"([^"]*)"')
_REL_NS = re.compile(rb'xmlns:([A-Za-z_][\w.\-]*)\s*=\s*"http://schemas.openxmlformats.org/officeDocument/2006/relationships"')


def _check_relationship_ids_and_media(path: Path, info, report: ValidationReport) -> None:
    """Every r:id/r:embed used inside sheets and drawings must exist in the part's .rels; media must be referenced."""
    report.checks_run.append("relationship_ids")
    from core.package_integrity import read_relationships, rels_name_for
    referenced: set[str] = set()
    try:
        with zipfile.ZipFile(path) as zf:
            names = set(info.parts)
            for n in info.parts:
                rn = rels_name_for(n)
                if rn in names:
                    for r in read_relationships(zf, rn):
                        if not r["external"]:
                            referenced.add(r["resolved"])
            for n in info.parts:
                if not (n.startswith(("xl/worksheets/", "xl/drawings/", "xl/chartsheets/", "xl/charts/")) and n.endswith(".xml")):
                    continue
                data = zf.read(n)
                prefixes = {m.group(1) for m in _REL_NS.finditer(data[:16384])}
                if not prefixes:
                    continue
                ids = {m.group(3).decode("utf-8", "replace") for m in _REL_ATTR.finditer(data) if m.group(1) in prefixes}
                if not ids:
                    continue
                rn = rels_name_for(n)
                have = {r["id"] for r in read_relationships(zf, rn)} if rn in names else set()
                for missing in sorted(ids - have):
                    report.add(Severity.ERROR, "REL_ID_UNRESOLVED", f"Relationship id {missing} used in the part is not defined in its .rels", n)
    except (zipfile.BadZipFile, KeyError):
        return
    for n in info.parts:
        if "/media/" in n and n not in referenced:
            report.add(Severity.WARNING, "MEDIA_ORPHAN", "Media part is not referenced by any relationship", n)

"""Original-vs-output structural comparison ("were unrelated parts preserved?").

Compares ZIP entries by CRC32 + size (CRC was already verified by testzip), so large
packages are compared without re-reading their content.
"""
from __future__ import annotations

import zipfile
from pathlib import Path

from core.models import Severity, ValidationReport
from core.workbook_inspector import inspect_workbook

MODES = ("repackage", "optimize", "hidden", "independent")


def compare_preservation(original, output, mode: str) -> ValidationReport:
    """mode: repackage (nothing may change), optimize (only media bytes), hidden (workbook + sheet XML),
    independent (parts of removed sheets may disappear; workbook/rels/content types/selected sheet may change)."""
    assert mode in MODES
    report = ValidationReport(str(output))
    report.checks_run.append(f"preservation:{mode}")
    with zipfile.ZipFile(original) as a, zipfile.ZipFile(output) as b:
        ai = {i.filename: i for i in a.infolist() if not i.is_dir()}
        bi = {i.filename: i for i in b.infolist() if not i.is_dir()}
    oi, ni = inspect_workbook(original), inspect_workbook(output)
    sheet_parts = {s.part for s in oi.sheets if s.part}
    allowed_changed: set[str] = set()
    if mode == "optimize":
        allowed_changed = {n for n in ai if "/media/" in n}
    elif mode == "hidden":
        allowed_changed = {oi.workbook_part} | sheet_parts
    elif mode == "independent":
        allowed_changed = {oi.workbook_part, "[Content_Types].xml"} | sheet_parts
        allowed_changed |= {n for n in ai if n.endswith(".rels")}

    extra = set(bi) - set(ai)
    for n in sorted(extra):
        report.add(Severity.ERROR, "PRESERVE_EXTRA_PART", "Output contains a part that was not in the original", n)
    if mode != "independent":
        for n in sorted(set(ai) - set(bi)):
            report.add(Severity.ERROR, "PRESERVE_PART_MISSING", "Part from the original is missing in the output", n)
    for n in sorted(set(ai) & set(bi)):
        same = ai[n].CRC == bi[n].CRC and ai[n].file_size == bi[n].file_size
        if not same and n not in allowed_changed:
            report.add(Severity.ERROR, "PRESERVE_PART_MODIFIED", "Part changed although this operation must not modify it", n)

    # Workbook-level structure.
    if mode == "independent":
        keep = [s for s in oi.sheets if s.name in {x.name for x in ni.sheets}]
        if len(ni.sheets) != 1 or len(keep) != 1:
            report.add(Severity.ERROR, "PRESERVE_SHEET_COUNT", "Independent output must contain exactly one original sheet")
        elif keep[0].part and keep[0].part not in bi:
            report.add(Severity.ERROR, "PRESERVE_SHEET_PART", "Kept sheet's part is missing", keep[0].name)
    else:
        if [s.name for s in oi.sheets] != [s.name for s in ni.sheets]:
            report.add(Severity.ERROR, "PRESERVE_SHEET_NAMES", "Worksheet names/order differ from the original")
        if [s.part for s in oi.sheets] != [s.part for s in ni.sheets]:
            report.add(Severity.ERROR, "PRESERVE_SHEET_PARTS", "Worksheet part mapping differs from the original")
        if mode != "hidden" and [s.state for s in oi.sheets] != [s.state for s in ni.sheets]:
            report.add(Severity.ERROR, "PRESERVE_SHEET_STATE", "Worksheet visibility changed")
        if len(oi.defined_names) != len(ni.defined_names):
            report.add(Severity.ERROR, "PRESERVE_DEFINED_NAMES", "Defined names were added or removed")
    if oi.macro_enabled != ni.macro_enabled:
        report.add(Severity.ERROR, "PRESERVE_MACRO_TYPE", "Macro-enabled content type changed")
    if oi.features.get("vba") and not ni.features.get("vba"):
        report.add(Severity.ERROR, "PRESERVE_VBA", "VBA project was lost")
    return report

"""Open Packaging Convention (OPC) integrity checks.

These checks inspect the ZIP container, XML well-formedness, content types and
relationship graph. They deliberately do NOT claim to prove Excel compatibility.
"""
from __future__ import annotations

import posixpath
import zipfile
from pathlib import Path
from typing import Optional

from lxml import etree

from app.constants import (
    CT_WORKBOOK, MAX_COMPRESSION_RATIO, MAX_ENTRY_UNCOMPRESSED, MAX_TOTAL_UNCOMPRESSED,
    MAX_ZIP_ENTRIES, NS_CT, NS_PKG_REL,
)
from app.exceptions import PackageIntegrityError
from core.models import Severity, ValidationReport

_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)

REQUIRED_PARTS = ("[Content_Types].xml", "_rels/.rels")


def parse_xml(data: bytes) -> etree._Element:
    if b"<!DOCTYPE" in data[:4096] or b"<!ENTITY" in data[:4096]:
        raise etree.XMLSyntaxError("DOCTYPE/ENTITY declarations are not allowed in OPC parts", 0, 0, 0)
    return etree.fromstring(data, _PARSER)


def resolve_target(source_part: str, target: str) -> str:
    """Resolve a relationship Target against its source part (OPC rules)."""
    target = target.split("#")[0]
    if target.startswith("/"):
        return posixpath.normpath(target.lstrip("/"))
    return posixpath.normpath(posixpath.join(posixpath.dirname(source_part), target))


def source_part_of_rels(rels_name: str) -> str:
    d, f = posixpath.split(rels_name)
    stem = f[:-5]  # strip ".rels"
    return posixpath.join(posixpath.dirname(d), stem) if stem else ""


def read_relationships(zf: zipfile.ZipFile, rels_name: str) -> list[dict]:
    root = parse_xml(zf.read(rels_name))
    source = source_part_of_rels(rels_name)
    out = []
    for rel in root.findall(f"{{{NS_PKG_REL}}}Relationship"):
        external = rel.get("TargetMode", "Internal").lower() == "external"
        target = rel.get("Target", "")
        out.append({
            "id": rel.get("Id"), "type": rel.get("Type", ""), "target": target,
            "external": external, "source": source,
            "resolved": None if external else resolve_target(source, target),
        })
    return out


def rels_name_for(part: str) -> str:
    d, f = posixpath.split(part)
    return posixpath.join(d, "_rels", f + ".rels")


def check_zip_safety(zf: zipfile.ZipFile, report: ValidationReport) -> bool:
    ok = True
    infos = zf.infolist()
    if len(infos) > MAX_ZIP_ENTRIES:
        report.add(Severity.ERROR, "ZIP_TOO_MANY_ENTRIES", f"{len(infos)} entries exceeds limit {MAX_ZIP_ENTRIES}")
        return False
    seen: dict[str, str] = {}
    total = 0
    for info in infos:
        name = info.filename
        if name in seen.values() or name.casefold() in seen:
            report.add(Severity.ERROR, "ZIP_DUPLICATE_ENTRY", "Duplicate ZIP entry name", name)
            ok = False
        seen[name.casefold()] = name
        if name.startswith("/") or "\\" in name or ".." in name.split("/") or ":" in name.split("/")[0]:
            report.add(Severity.ERROR, "ZIP_UNSAFE_PATH", "Unsafe path in ZIP entry", name)
            ok = False
        if info.flag_bits & 0x1:
            report.add(Severity.ERROR, "ZIP_ENCRYPTED", "Encrypted ZIP entry", name)
            ok = False
        total += info.file_size
        if info.file_size > MAX_ENTRY_UNCOMPRESSED:
            report.add(Severity.ERROR, "ZIP_ENTRY_TOO_LARGE", "Entry exceeds size limit", name)
            ok = False
        if info.file_size > 1024 * 1024 and info.compress_size and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO:
            report.add(Severity.ERROR, "ZIP_SUSPICIOUS_RATIO", "Suspicious compression ratio", name)
            ok = False
    if total > MAX_TOTAL_UNCOMPRESSED:
        report.add(Severity.ERROR, "ZIP_TOTAL_TOO_LARGE", "Total uncompressed size exceeds limit")
        ok = False
    return ok


def check_package(path, report: Optional[ValidationReport] = None) -> ValidationReport:
    """Run ZIP, XML, content-type and relationship checks. Never raises on bad files."""
    path = Path(path)
    report = report or ValidationReport(str(path))
    if not path.is_file() or path.stat().st_size == 0:
        report.add(Severity.ERROR, "FILE_MISSING_OR_EMPTY", "Workbook is missing or empty")
        return report
    if not zipfile.is_zipfile(path):
        report.add(Severity.ERROR, "NOT_ZIP", "Not a ZIP/OPC package")
        return report
    try:
        zf = zipfile.ZipFile(path)
    except zipfile.BadZipFile as exc:
        report.add(Severity.ERROR, "BAD_ZIP", str(exc))
        return report
    with zf:
        report.checks_run.append("zip_safety")
        if not check_zip_safety(zf, report):
            return report
        bad = zf.testzip()
        report.checks_run.append("zip_crc")
        if bad:
            report.add(Severity.ERROR, "ZIP_CRC", "CRC failure", bad)
            return report
        names = [i.filename for i in zf.infolist() if not i.is_dir()]
        nameset = set(names)
        for req in REQUIRED_PARTS:
            if req not in nameset:
                report.add(Severity.ERROR, "MISSING_REQUIRED_PART", "Required part missing", req)
        if report.errors:
            return report

        # XML well-formedness. Legacy VML is routinely not well-formed XML; skip it.
        report.checks_run.append("xml_wellformed")
        xml_cache: dict[str, etree._Element] = {}
        for name in names:
            low = name.lower()
            if low.endswith((".xml", ".rels")):
                try:
                    xml_cache[name] = parse_xml(zf.read(name))
                except etree.XMLSyntaxError as exc:
                    report.add(Severity.ERROR, "XML_INVALID", f"XML not well-formed: {exc}", name)
        if "[Content_Types].xml" not in xml_cache:
            return report

        targets: set[str] = set()
        for name in names:
            if name.endswith(".rels") and name in xml_cache:
                try:
                    targets.update(r["resolved"] for r in read_relationships(zf, name) if not r["external"])
                except etree.XMLSyntaxError:
                    pass
        _check_content_types(names, nameset, xml_cache["[Content_Types].xml"], report, targets)
        _check_relationships(zf, names, nameset, report)
    return report


def _check_content_types(names, nameset, root, report: ValidationReport, targets=frozenset()) -> None:
    report.checks_run.append("content_types")
    defaults, overrides = {}, {}
    for el in root:
        tag = etree.QName(el).localname
        if tag == "Default":
            defaults[el.get("Extension", "").lower()] = el.get("ContentType")
        elif tag == "Override":
            overrides[el.get("PartName", "")] = el.get("ContentType")
    for part_name in overrides:
        if part_name.lstrip("/") not in nameset:
            report.add(Severity.ERROR, "CT_OVERRIDE_MISSING_PART", "Content-type override points to a missing part", part_name)
    for name in names:
        if name == "[Content_Types].xml":
            continue
        ext = name.rsplit(".", 1)[-1].lower() if "." in posixpath.basename(name) else ""
        effective = overrides.get("/" + name) or defaults.get(ext)
        if effective is None:
            report.add(Severity.ERROR, "CT_MISSING", "Part has no content type (no Default/Override)", name)
        elif effective in ("application/xml", "text/xml") and name in targets and not name.startswith("customXml/"):
            report.add(Severity.ERROR, "CT_GENERIC_FOR_TYPED_PART",
                       "Relationship target falls back to generic XML content type (missing Override)", name)
    if not any(ct in CT_WORKBOOK or (ct and ct.endswith("sheet.macroEnabled.main+xml")) for ct in overrides.values()):
        report.add(Severity.ERROR, "CT_NO_WORKBOOK", "No workbook main part content type")
    media_defaults = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "bmp": "image/bmp"}
    for ext, expected in media_defaults.items():
        if ext in defaults and defaults[ext] not in (expected, "image/x-bmp", "image/jpg"):
            report.add(Severity.WARNING, "CT_MEDIA_MISMATCH", f"Default content type for .{ext} is {defaults[ext]}")


def _check_relationships(zf, names, nameset, report: ValidationReport) -> None:
    report.checks_run.append("relationships")
    for name in names:
        if not name.endswith(".rels"):
            continue
        try:
            rels = read_relationships(zf, name)
        except etree.XMLSyntaxError:
            continue  # already reported
        src = source_part_of_rels(name)
        if src and src not in nameset:
            report.add(Severity.WARNING, "RELS_ORPHAN", "Relationships file for a missing source part", name)
        ids = set()
        for r in rels:
            if not r["id"]:
                report.add(Severity.ERROR, "REL_NO_ID", "Relationship without Id", name)
            elif r["id"] in ids:
                report.add(Severity.ERROR, "REL_DUPLICATE_ID", f"Duplicate relationship Id {r['id']}", name)
            ids.add(r["id"])
            if not r["external"] and r["resolved"] not in nameset:
                report.add(Severity.ERROR, "REL_TARGET_MISSING", f"Relationship {r['id']} targets missing part {r['resolved']}", name)

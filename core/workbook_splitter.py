"""Create one workbook per sheet.

Two explicit, different operations:

HIDDEN (split_hidden): every package part is kept; non-selected sheets are set to
  state="hidden"; the selected sheet becomes the active/selected tab. Formulas, charts
  and names keep working. The result is NOT an independent workbook: other sheets
  are still inside the file (and their data is recoverable via Unhide).

INDEPENDENT (split_independent): non-selected sheets and everything only reachable
  from them are physically removed. Only done when strict safety checks prove nothing
  references the removed sheets; otherwise SplitNotSafeError is raised.

All edits to workbook.xml and sheet XML are byte-level patches of start tags, never
parse-and-reserialise, so xmlns / mc:Ignorable / extension markup is preserved.
"""
from __future__ import annotations

import posixpath
import re
import zipfile
from pathlib import Path
from typing import Optional

from lxml import etree

from app.constants import NS_CT, NS_PKG_REL
from app.exceptions import SplitError, SplitNotSafeError
from core.package_integrity import parse_xml, read_relationships, rels_name_for
from core.workbook_inspector import WorkbookInfo, inspect_workbook
from utils.file_utils import rewrite_zip

_TAG = r'(?:[A-Za-z_][\w.\-]*:)?'
_ATTRS = r'(?:[^>"\']|"[^"]*"|\'[^\']*\')*'
_ATTR = re.compile(rb'(\s+)([A-Za-z_][\w.\-]*(?::[A-Za-z_][\w.\-]*)?)\s*=\s*("[^"]*"|\'[^\']*\')')


def _tag_re(name: str) -> re.Pattern:
    return re.compile(rb'<' + _TAG.encode() + name.encode() + rb'\b' + _ATTRS.encode() + rb'>')


def set_attr(tag: bytes, name: str, value: Optional[str]) -> bytes:
    """Set/remove one attribute on a raw XML start tag, leaving everything else untouched."""
    end = len(tag) - (2 if tag.endswith(b"/>") else 1)
    head, tail = tag[:end], tag[end:]
    key = name.encode()
    for m in _ATTR.finditer(head):
        if m.group(2) == key:
            head = head[:m.start()] + head[m.end():]
            break
    if value is not None:
        head += b" " + key + b'="' + value.encode("ascii") + b'"'
    return head + tail


def _sub_tags(xml: bytes, pattern: re.Pattern, fn) -> bytes:
    out, pos = [], 0
    for i, m in enumerate(pattern.finditer(xml)):
        out.append(xml[pos:m.start()])
        out.append(fn(i, m.group(0)))
        pos = m.end()
    out.append(xml[pos:])
    return b"".join(out)


# ---------------------------------------------------------------- shared patching

def _patch_book_view(xml: bytes, active: int, first: int) -> bytes:
    view = _tag_re("workbookView")
    if view.search(xml):
        def fix(_i, tag):
            return set_attr(set_attr(tag, "activeTab", str(active)), "firstSheet", str(first))
        return _sub_tags(xml, view, fix)
    m = re.search(rb'<(' + _TAG.encode() + rb')sheets\b', xml)
    if not m:
        raise SplitError("workbook.xml has no <sheets> element")
    prefix = m.group(1)
    block = (b"<" + prefix + b"bookViews><" + prefix + b'workbookView activeTab="' + str(active).encode()
             + b'" firstSheet="' + str(first).encode() + b'"/></' + prefix + b"bookViews>")
    return xml[:m.start()] + block + xml[m.start():]


def _patch_tab_selected(xml: bytes, selected: bool) -> bytes:
    head, rest = xml[:262144], xml[262144:]
    view = _tag_re("sheetView")
    def fix(i, tag):
        return set_attr(tag, "tabSelected", "1" if (selected and i == 0) else None)
    new_head = _sub_tags(head, view, fix)
    return new_head + rest


def _ensure_parseable(data: bytes, name: str) -> None:
    try:
        parse_xml(data)
    except etree.XMLSyntaxError as exc:
        raise SplitError(f"Patched {name} is not well-formed: {exc}") from exc


# ---------------------------------------------------------------- hidden split

def split_hidden(src, dst, sheet_name: str) -> None:
    info = inspect_workbook(src)
    sel = _find(info, sheet_name)
    with zipfile.ZipFile(src) as zf:
        wb_xml = zf.read(info.workbook_part)
        sheet_tags = _tag_re("sheet")
        matches = list(sheet_tags.finditer(wb_xml))
        if len(matches) != len(info.sheets):
            raise SplitError("Could not safely identify every <sheet> tag; workbook left untouched.")

        def fix(i, tag):
            if i == sel.index:
                return set_attr(tag, "state", None)
            return tag if info.sheets[i].state == "veryHidden" else set_attr(tag, "state", "hidden")
        new_wb = _sub_tags(wb_xml, sheet_tags, fix)
        new_wb = _patch_book_view(new_wb, sel.index, sel.index)
        _ensure_parseable(new_wb, info.workbook_part)

        replacements = {info.workbook_part: new_wb}
        for s in info.sheets:
            if s.part and s.part in info.parts:
                data = zf.read(s.part)
                new = _patch_tab_selected(data, s.index == sel.index)
                if new != data:
                    _ensure_parseable(new, s.part)
                    replacements[s.part] = new
    rewrite_zip(src, dst, replacements)


# ---------------------------------------------------------------- independent split

_QUALIFIER = re.compile(r"(?<![#\w.])('(?:[^']|'')+'|[\w.]+)!")
_FORMULA_TAGS = {"f", "formula", "formula1", "formula2", "calculatedColumnFormula", "totalsRowFormula"}


def _foreign_refs(text: str, selected: str) -> set[str]:
    found = set()
    for m in _QUALIFIER.finditer(text):
        q = m.group(1)
        if q.startswith("'"):
            q = q[1:-1].replace("''", "'")
        for part in q.split(":"):
            if part.casefold() != selected.casefold():
                found.add(part)
    return found


def _scan_xml_for_foreign_refs(root, selected: str, label: str, reasons: list[str]) -> None:
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        local = etree.QName(el).localname
        if local in _FORMULA_TAGS and el.text:
            for ref in _foreign_refs(el.text, selected):
                reasons.append(f"{label}: formula references sheet '{ref}'")
        if local == "hyperlink":
            loc = el.get("location")
            if loc:
                for ref in _foreign_refs(loc if "!" in loc else "", selected):
                    reasons.append(f"{label}: hyperlink points to sheet '{ref}'")


def _closure(zf: zipfile.ZipFile, names: set[str], skip_workbook_rids: set[str], skip_types: tuple, workbook_part: str) -> set[str]:
    keep: set[str] = {"[Content_Types].xml", "_rels/.rels"}
    stack = [""]
    seen_sources = set()
    while stack:
        src = stack.pop()
        if src in seen_sources:
            continue
        seen_sources.add(src)
        rname = "_rels/.rels" if src == "" else rels_name_for(src)
        if rname not in names:
            continue
        keep.add(rname)
        for r in read_relationships(zf, rname):
            if r["external"]:
                continue
            if src == workbook_part and (r["id"] in skip_workbook_rids or r["type"].endswith(skip_types)):
                continue
            tgt = r["resolved"]
            if tgt in names:
                keep.add(tgt)
                stack.append(tgt)
    return keep


def split_independent(src, dst, sheet_name: str) -> list[str]:
    """Physically remove all other sheets. Returns informational notes."""
    info = inspect_workbook(src)
    sel = _find(info, sheet_name)
    reasons: list[str] = []
    if sel.kind != "worksheet":
        reasons.append("selected sheet is not a normal worksheet")
    if info.features.get("vba"):
        reasons.append("workbook contains VBA")
    if info.has_pivot_caches or info.features.get("pivot_tables"):
        reasons.append("workbook contains pivot tables/caches")
    if info.has_external_references or info.features.get("external_links"):
        reasons.append("workbook has external links")
    if info.features.get("slicers"):
        reasons.append("workbook contains slicers")
    if info.features.get("embeddings"):
        reasons.append("workbook contains embedded objects")
    others = [s for s in info.sheets if s.index != sel.index]
    for d in info.defined_names:
        if d.local_sheet_id is not None and d.local_sheet_id != sel.index:
            continue  # scoped to a sheet that is being removed (e.g. its Print_Area): dropped with it
        for ref in _foreign_refs(d.text, sheet_name):
            reasons.append(f"defined name '{d.name}' references sheet '{ref}'")
    with zipfile.ZipFile(src) as zf:
        names = set(info.parts)
        # Everything reachable from the selected sheet must not reference other sheets.
        if sel.part:
            sheet_root = parse_xml(zf.read(sel.part))
            _scan_xml_for_foreign_refs(sheet_root, sheet_name, "sheet", reasons)
            reach = _closure_from(zf, names, sel.part)
            for p in reach:
                if p.endswith(".xml") and ("/charts/" in p or "/tables/" in p or "/drawings/" in p):
                    _scan_xml_for_foreign_refs(parse_xml(zf.read(p)), sheet_name, p, reasons)
                if "/pivot" in p:
                    reasons.append("sheet uses pivot tables")
        if reasons:
            raise SplitNotSafeError(sorted(set(reasons)))

        skip_rids = {s.rid for s in others}
        keep = _closure(zf, names, skip_rids, ("/calcChain",), info.workbook_part)
        drop = [n for n in names if n not in keep]

        wb_xml = zf.read(info.workbook_part)
        sheet_tags = _tag_re("sheet")
        if len(list(sheet_tags.finditer(wb_xml))) != len(info.sheets):
            raise SplitError("Could not safely identify every <sheet> tag.")
        out, pos = [], 0
        for i, m in enumerate(sheet_tags.finditer(wb_xml)):
            out.append(wb_xml[pos:m.start()])
            if i == sel.index:
                out.append(set_attr(m.group(0), "state", None))
            elif not m.group(0).endswith(b"/>"):
                raise SplitError("Non-self-closing <sheet> element; refusing to guess.")
            pos = m.end()
        out.append(wb_xml[pos:])
        new_wb = b"".join(out)
        new_wb = _rewrite_defined_names(new_wb, sel.index)
        new_wb = _patch_book_view(new_wb, 0, 0)
        _ensure_parseable(new_wb, info.workbook_part)

        wb_rels_name = rels_name_for(info.workbook_part)
        rels_root = parse_xml(zf.read(wb_rels_name))
        for el in list(rels_root):
            if el.get("Id") in skip_rids or (el.get("Type") or "").endswith("/calcChain"):
                rels_root.remove(el)
        new_rels = etree.tostring(rels_root, xml_declaration=True, encoding="UTF-8", standalone=True)

        ct_root = parse_xml(zf.read("[Content_Types].xml"))
        keep_ct = set(keep)
        for el in list(ct_root):
            if etree.QName(el).localname == "Override" and el.get("PartName", "").lstrip("/") not in keep_ct:
                ct_root.remove(el)
        new_ct = etree.tostring(ct_root, xml_declaration=True, encoding="UTF-8", standalone=True)

        replacements = {info.workbook_part: new_wb, wb_rels_name: new_rels, "[Content_Types].xml": new_ct}
        data = zf.read(sel.part)
        patched = _patch_tab_selected(data, True)
        if patched != data:
            _ensure_parseable(patched, sel.part)
            replacements[sel.part] = patched
    rewrite_zip(src, dst, replacements, drop=drop)
    return ["docProps/app.xml sheet titles may still list the removed sheets (cosmetic; Excel rewrites it on save).",
            "calcChain was dropped; Excel rebuilds it on open."]


def _rewrite_defined_names(xml: bytes, sel_index: int) -> bytes:
    """Drop names scoped to removed sheets, re-index names scoped to the kept sheet."""
    close_re = re.compile(rb'</(?:[A-Za-z_][\w.\-]*:)?definedName\s*>')
    out, pos, kept = [], 0, 0
    for m in _tag_re("definedName").finditer(xml):
        if m.start() < pos:
            continue
        tag = m.group(0)
        if tag.endswith(b"/>"):
            end = m.end()
        else:
            c = close_re.search(xml, m.end())
            if not c:
                raise SplitError("Unterminated <definedName> element.")
            end = c.end()
        lsid = next((a.group(3).strip(b"\"'") for a in _ATTR.finditer(tag[:-1]) if a.group(2) == b"localSheetId"), None)
        out.append(xml[pos:m.start()])
        if lsid is not None and int(lsid) != sel_index:
            pos = end
            continue
        out.append(set_attr(tag, "localSheetId", "0") if lsid is not None else tag)
        pos = m.end()
        kept += 1
    out.append(xml[pos:])
    result = b"".join(out)
    if kept == 0:  # <definedNames> must contain at least one <definedName>
        result = re.sub(rb'<(?:[A-Za-z_][\w.\-]*:)?definedNames\b[^>]*?(?:/>|>\s*</(?:[A-Za-z_][\w.\-]*:)?definedNames\s*>)', b"", result)
    return result


def _closure_from(zf, names, start_part: str) -> set[str]:
    seen, stack = set(), [start_part]
    while stack:
        p = stack.pop()
        if p in seen:
            continue
        seen.add(p)
        rn = rels_name_for(p)
        if rn in names:
            for r in read_relationships(zf, rn):
                if not r["external"] and r["resolved"] in names:
                    stack.append(r["resolved"])
    return seen


def _find(info: WorkbookInfo, name: str):
    try:
        return info.sheet_by_name(name)
    except KeyError as exc:
        raise SplitError(f"Sheet not found: {name}") from exc

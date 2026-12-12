"""Read-only workbook structure inspection (sheets, active tab, features)."""
from __future__ import annotations

import posixpath
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from lxml import etree

from app.constants import NS_MAIN, NS_REL
from app.exceptions import PackageIntegrityError
from core.package_integrity import parse_xml, read_relationships, rels_name_for

_KIND = {"worksheet": "worksheet", "chartsheet": "chartsheet", "dialogsheet": "dialogsheet", "xlMacrosheet": "macrosheet"}


@dataclass
class SheetInfo:
    index: int
    name: str
    sheet_id: str
    rid: str
    state: str          # visible | hidden | veryHidden
    part: Optional[str]
    kind: str


@dataclass
class DefinedNameInfo:
    name: str
    local_sheet_id: Optional[int]
    text: str


@dataclass
class WorkbookInfo:
    workbook_part: str
    sheets: list[SheetInfo]
    active_tab: int
    first_sheet: int
    has_book_views: bool
    defined_names: list[DefinedNameInfo]
    has_pivot_caches: bool
    has_external_references: bool
    workbook_rels: list[dict]
    parts: list[str]
    features: dict[str, int] = field(default_factory=dict)
    macro_enabled: bool = False       # workbook main part has a macro-enabled content type

    @property
    def visible_sheets(self) -> list[SheetInfo]:
        return [s for s in self.sheets if s.state == "visible"]

    def sheet_by_name(self, name: str) -> SheetInfo:
        for s in self.sheets:
            if s.name == name:
                return s
        raise KeyError(name)


_FEATURE_PATTERNS = {
    "charts": ("xl/charts/chart", ".xml"),
    "drawings": ("xl/drawings/drawing", ".xml"),
    "media": ("xl/media/", ""),
    "pivot_tables": ("xl/pivotTables/", ".xml"),
    "pivot_caches": ("xl/pivotCache/", ".xml"),
    "comments": ("xl/comments", ".xml"),
    "threaded_comments": ("xl/threadedComments/", ".xml"),
    "tables": ("xl/tables/", ".xml"),
    "embeddings": ("xl/embeddings/", ""),
    "external_links": ("xl/externalLinks/", ".xml"),
    "vba": ("xl/vbaProject", ".bin"),
    "calc_chain": ("xl/calcChain", ".xml"),
    "slicers": ("xl/slicer", ".xml"),
    "form_controls": ("xl/ctrlProps/", ".xml"),
}


def _local(tag: str) -> str:
    return etree.QName(tag).localname


def inspect_workbook(path) -> WorkbookInfo:
    path = Path(path)
    try:
        with zipfile.ZipFile(path) as zf:
            names = [i.filename for i in zf.infolist() if not i.is_dir()]
            root_rels = read_relationships(zf, "_rels/.rels")
            wb_rel = next((r for r in root_rels if r["type"].endswith("/officeDocument")), None)
            if wb_rel is None:
                raise PackageIntegrityError("No officeDocument relationship in _rels/.rels")
            wb_part = wb_rel["resolved"]
            if wb_part not in names:
                raise PackageIntegrityError(f"Workbook part missing: {wb_part}")
            wb = parse_xml(zf.read(wb_part))
            rels = read_relationships(zf, rels_name_for(wb_part)) if rels_name_for(wb_part) in names else []
            by_id = {r["id"]: r for r in rels}

            sheets: list[SheetInfo] = []
            sheets_el = wb.find(f"{{{NS_MAIN}}}sheets")
            if sheets_el is None:
                raise PackageIntegrityError("workbook.xml has no <sheets> element")
            for i, el in enumerate(sheets_el):
                if _local(el.tag) != "sheet":
                    continue
                rid = el.get(f"{{{NS_REL}}}id", "")
                rel = by_id.get(rid)
                kind = "other"
                if rel:
                    kind = _KIND.get(rel["type"].rsplit("/", 1)[-1], "other")
                sheets.append(SheetInfo(
                    index=len(sheets), name=el.get("name", ""), sheet_id=el.get("sheetId", ""),
                    rid=rid, state=el.get("state", "visible"),
                    part=rel["resolved"] if rel else None, kind=kind))

            view = wb.find(f"{{{NS_MAIN}}}bookViews/{{{NS_MAIN}}}workbookView")
            active = int(view.get("activeTab", "0")) if view is not None else 0
            first = int(view.get("firstSheet", "0")) if view is not None else 0

            dn = []
            names_el = wb.find(f"{{{NS_MAIN}}}definedNames")
            if names_el is not None:
                for el in names_el:
                    lsid = el.get("localSheetId")
                    dn.append(DefinedNameInfo(el.get("name", ""), int(lsid) if lsid is not None else None, el.text or ""))

            features = {}
            for key, (prefix, suffix) in _FEATURE_PATTERNS.items():
                features[key] = sum(1 for n in names if n.startswith(prefix) and n.endswith(suffix))
            ct_root = parse_xml(zf.read("[Content_Types].xml"))
            wb_ct = next((el.get("ContentType", "") for el in ct_root
                          if _local(el.tag) == "Override" and el.get("PartName", "").lstrip("/") == wb_part), "")
            return WorkbookInfo(
                workbook_part=wb_part, sheets=sheets, active_tab=active, first_sheet=first,
                macro_enabled=wb_ct.endswith("macroEnabled.main+xml"), has_book_views=view is not None, defined_names=dn,
                has_pivot_caches=wb.find(f"{{{NS_MAIN}}}pivotCaches") is not None,
                has_external_references=wb.find(f"{{{NS_MAIN}}}externalReferences") is not None,
                workbook_rels=rels, parts=names, features=features)
    except (zipfile.BadZipFile, etree.XMLSyntaxError, KeyError, ValueError) as exc:
        raise PackageIntegrityError(f"Cannot inspect workbook: {exc}") from exc

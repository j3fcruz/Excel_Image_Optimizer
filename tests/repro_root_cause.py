"""Reproduces the defects found in the v1.3.2 splitter.

OLD logic is re-implemented here from the v1.3.2 source: it only rewrote the `state`
attribute of every <sheet> tag in workbook.xml (byte-level), nothing else.
"""
import re, sys, tempfile, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.xlsx_validator import validate_xlsx
from utils.file_utils import rewrite_zip

SHEET = re.compile(rb"<(?:[A-Za-z_][A-Za-z0-9_.-]*:)?sheet\b[^>]*>")
STATE = re.compile(rb"(?<![A-Za-z0-9_.:-])state\s*=\s*(['\"])(.*?)\1")

def old_split(src, dst, selected_index):
    with zipfile.ZipFile(src) as z:
        xml = z.read("xl/workbook.xml")
    out, pos = [], 0
    for i, m in enumerate(SHEET.finditer(xml)):
        tag = STATE.sub(b"", m.group(0))
        if i != selected_index:
            tag = tag[:-2] + b' state="hidden"/>' if tag.endswith(b"/>") else tag[:-1] + b' state="hidden">'
        out += [xml[pos:m.start()], tag]; pos = m.end()
    out.append(xml[pos:])
    rewrite_zip(src, dst, {"xl/workbook.xml": b"".join(out)})

fx = Path(sys.argv[1])
tmp = Path(tempfile.mkdtemp())
print("== A. OLD split of 12_active_last.xlsx -> sheet S1 (workbook activeTab=2)")
old_split(fx / "12_active_last.xlsx", tmp / "old_S1.xlsx", 0)
r = validate_xlsx(tmp / "old_S1.xlsx")
print("   ZIP/XML/openpyxl ok? ->", not any(i.code.startswith(("ZIP", "XML", "OPENPYXL")) for i in r.errors))
for i in r.issues:
    print("  ", i.severity.value, i.code, i.message, i.part)

print("== B. ElementTree round-trip of a workbook.xml with mc:Ignorable (v1.2-style serialisation)")
with zipfile.ZipFile(fx / "13_mc_ignorable.xlsx") as z:
    data = z.read("xl/workbook.xml")
ET.register_namespace("", "http://schemas.openxmlformats.org/spreadsheetml/2006/main")
ET.register_namespace("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships")
rt = ET.tostring(ET.fromstring(data), encoding="utf-8")
print("   original declares xmlns:x15:", b"xmlns:x15" in data, "| round-trip keeps it:", b"xmlns:x15" in rt)
print("   round-trip still has mc:Ignorable:", b"Ignorable" in rt)

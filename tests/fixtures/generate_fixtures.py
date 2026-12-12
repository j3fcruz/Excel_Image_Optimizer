"""Reproducible fixture generation (xlsxwriter + Pillow; LibreOffice for .xls)."""
from __future__ import annotations

import random
import shutil
import subprocess
import sys
import zipfile
from io import BytesIO
from pathlib import Path

import xlsxwriter
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def _jpeg(size=(800, 600), seed=1, quality=98) -> bytes:
    rnd = random.Random(seed)
    im = Image.effect_noise(size, 40).convert("RGB")
    out = BytesIO(); im.save(out, "JPEG", quality=quality); return out.getvalue()


def _png_alpha(size=(400, 300)) -> bytes:
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    for x in range(size[0]):
        for y in range(size[1]):
            im.putpixel((x, y), (x % 256, y % 256, 128, (x * 255) // size[0]))
    out = BytesIO(); im.save(out, "PNG"); return out.getvalue()


def _gif_animated() -> bytes:
    frames = [Image.new("P", (40, 40), c) for c in (1, 50, 100)]
    out = BytesIO(); frames[0].save(out, "GIF", save_all=True, append_images=frames[1:], duration=100, loop=0); return out.getvalue()


def _bmp() -> bytes:
    out = BytesIO(); Image.new("RGB", (50, 50), (200, 10, 10)).save(out, "BMP"); return out.getvalue()


def _insert(ws, cell, data, name):
    ws.insert_image(cell, name, {"image_data": BytesIO(data)})


def build(out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    made: dict[str, Path] = {}

    def wb(name):
        p = out_dir / name
        made[name] = p
        return xlsxwriter.Workbook(str(p))

    w = wb("01_simple.xlsx"); ws = w.add_worksheet("Data"); ws.write_row(0, 0, ["a", "b", 3]); w.close()

    w = wb("02_multisheet.xlsx")
    for n in ("Alpha", "Beta", "Gamma"):
        w.add_worksheet(n).write(0, 0, n)
    w.close()

    w = wb("03_jpeg.xlsx"); ws = w.add_worksheet("Photos"); _insert(ws, "B2", _jpeg(), "p.jpg"); w.close()
    w = wb("04_png_alpha.xlsx"); ws = w.add_worksheet("Logo"); _insert(ws, "B2", _png_alpha(), "l.png"); w.close()

    w = wb("05_multi_images.xlsx")
    s1, s2 = w.add_worksheet("One"), w.add_worksheet("Two")
    _insert(s1, "A1", _jpeg(seed=2), "a.jpg"); _insert(s1, "A30", _png_alpha(), "b.png"); _insert(s2, "A1", _jpeg(seed=3), "c.jpg")
    w.close()

    w = wb("06_formulas_cross_sheet.xlsx")
    s1, s2 = w.add_worksheet("Inputs"), w.add_worksheet("Calc")
    s1.write_column(0, 0, [1, 2, 3]); s2.write_formula("A1", "=SUM(Inputs!A1:A3)"); s2.write_formula("A2", "=A1*2")
    w.define_name("TotalCell", "=Calc!$A$1"); w.close()

    w = wb("07_merged.xlsx"); ws = w.add_worksheet("Merged"); ws.merge_range("A1:C2", "merged", w.add_format({"bold": True})); w.close()

    w = wb("08_hidden_sheets.xlsx")
    a = w.add_worksheet("Visible1"); b = w.add_worksheet("Hidden"); c = w.add_worksheet("Visible2")
    a.write(0, 0, "a"); b.write(0, 0, "b"); c.write(0, 0, "c"); b.hide(); c.activate(); w.close()

    # Mixed visibility fixture: one visible, one hidden, one veryHidden.
    import lxml.etree as ET
    base = made["08_hidden_sheets.xlsx"]
    mixed = out_dir / "16_visibility_states.xlsx"
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(base) as zin, zipfile.ZipFile(mixed, "w", zipfile.ZIP_DEFLATED) as zout:
        for entry in zin.infolist():
            data = zin.read(entry.filename)
            if entry.filename == "xl/workbook.xml":
                root = ET.fromstring(data)
                sheets = root.find("m:sheets", ns)
                # The second sheet is Hidden; change it to veryHidden for this fixture.
                sheets[1].set("state", "veryHidden")
                data = ET.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            zout.writestr(entry, data)
    made["16_visibility_states.xlsx"] = mixed

    w = wb("09_chart.xlsx")
    s1, s2 = w.add_worksheet("Chart"), w.add_worksheet("Other")
    s1.write_column("A1", [1, 4, 9]); s2.write("A1", "x")
    ch = w.add_chart({"type": "line"}); ch.add_series({"values": "=Chart!$A$1:$A$3"}); s1.insert_chart("C2", ch); w.close()

    w = wb("10_large_images.xlsx"); ws = w.add_worksheet("Big")
    _insert(ws, "A1", _jpeg((4200, 3000), seed=9), "big.jpg"); w.close()

    w = wb("11_unsupported_media.xlsx"); ws = w.add_worksheet("Media")
    _insert(ws, "A1", _gif_animated(), "anim.gif"); _insert(ws, "A10", _bmp(), "x.bmp"); w.close()

    w = wb("15_print_areas.xlsx")
    for n in ("P1", "P2", "P3"):
        ws = w.add_worksheet(n); ws.write_row(0, 0, [1, 2, 3]); ws.print_area("A1:C5"); ws.autofilter("A1:C1")
    w.close()

    # active tab is the LAST sheet: the case a naive hide-the-others splitter breaks.
    w = wb("12_active_last.xlsx")
    for n in ("S1", "S2", "S3"):
        w.add_worksheet(n).write(0, 0, n)
    w.get_worksheet_by_name("S3").activate(); w.close()

    # Excel-style root namespace declarations (mc:Ignorable) injected for byte-preservation tests.
    p = made["02_multisheet.xlsx"]
    q = out_dir / "13_mc_ignorable.xlsx"
    with zipfile.ZipFile(p) as zin, zipfile.ZipFile(q, "w", zipfile.ZIP_DEFLATED) as zout:
        for i in zin.infolist():
            data = zin.read(i)
            if i.filename == "xl/workbook.xml":
                s = data.decode()
                s = s.replace("<workbook ", '<workbook xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
                              'xmlns:x15="http://schemas.microsoft.com/office/spreadsheetml/2010/11/main" '
                              'xmlns:xr="http://schemas.microsoft.com/office/spreadsheetml/2014/revision" '
                              'mc:Ignorable="x15 xr" ', 1)
                data = s.encode()
            zout.writestr(i.filename, data)
    made["13_mc_ignorable.xlsx"] = q


    # ---- v2.1 regression fixtures (one per discovered risk) -------------------------------
    # 16: shapes/text boxes (drawing parts without images), hidden rows/columns, comments, tables, hyperlinks, validation.
    w = wb("16_shapes_hidden_rows_comments.xlsx")
    ws = w.add_worksheet("Main"); ws2 = w.add_worksheet("Notes")
    ws.write_row(0, 0, ["h1", "h2", "h3"]); ws.write_column(1, 0, [1, 2, 3, 4]); ws.set_row(2, None, None, {"hidden": True})
    ws.set_column("C:C", None, None, {"hidden": True}); ws.write_comment("A1", "comment text")
    ws.add_table("A1:C5", {"columns": [{"header": "h1"}, {"header": "h2"}, {"header": "h3"}]})
    ws.insert_textbox("E2", "a shape", {"width": 120, "height": 40}); ws.write_url("E8", "internal:Notes!A1", string="go")
    ws.data_validation("B2:B4", {"validate": "list", "source": ["a", "b"]}); _insert(ws, "G2", _jpeg((300, 200), 4), "x.jpg")
    ws2.write("A1", "notes"); w.close()

    # 17: macro-enabled workbook. The vbaProject.bin is a SYNTHETIC placeholder (not real VBA); it exercises
    # the package/content-type/extension handling only, never macro behaviour.
    (out_dir / "vbaProject.bin").write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"SYNTHETIC-VBA-PLACEHOLDER" * 40)
    p17 = out_dir / "17_macro.xlsm"; made["17_macro.xlsm"] = p17
    w = xlsxwriter.Workbook(str(p17)); w.add_vba_project(str(out_dir / "vbaProject.bin"))
    ws = w.add_worksheet("Sheet1"); ws.write("A1", "m"); _insert(ws, "C3", _jpeg((600, 400), 5), "m.jpg"); w.close()

    # 18: external link part injected by hand (SYNTHETIC but structurally complete).
    src = made["02_multisheet.xlsx"]; q = out_dir / "18_external_link.xlsx"; made["18_external_link.xlsx"] = q
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(q, "w", zipfile.ZIP_DEFLATED) as zout:
        for i in zin.infolist():
            data = zin.read(i)
            n = i.filename
            if n == "[Content_Types].xml":
                data = data.replace(b"</Types>", b'<Override PartName="/xl/externalLinks/externalLink1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.externalLink+xml"/></Types>')
            elif n == "xl/_rels/workbook.xml.rels":
                data = data.replace(b"</Relationships>", b'<Relationship Id="rId99" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/externalLink" Target="externalLinks/externalLink1.xml"/></Relationships>')
            elif n == "xl/workbook.xml":
                data = data.replace(b"<sheets>", b"<sheets>", 1)
                data = data.replace(b"</sheets>", b'</sheets><externalReferences><externalReference r:id="rId99"/></externalReferences>', 1)
            zout.writestr(n, data)
        zout.writestr("xl/externalLinks/externalLink1.xml", b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><externalLink xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><externalBook xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="rId1"><sheetNames><sheetName val="Other"/></sheetNames></externalBook></externalLink>')
        zout.writestr("xl/externalLinks/_rels/externalLink1.xml.rels", b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/externalLinkPath" Target="file:///C:/other.xlsx" TargetMode="External"/></Relationships>')

    # 19: EXIF-rotated JPEG (Orientation=6) inside a workbook.
    im = Image.effect_noise((900, 500), 60).convert("RGB"); ex = Image.Exif(); ex[0x0112] = 6
    buf = BytesIO(); im.save(buf, "JPEG", quality=97, exif=ex.tobytes())
    w = wb("19_exif_rotated.xlsx"); ws = w.add_worksheet("Rot"); _insert(ws, "B2", buf.getvalue(), "r.jpg"); w.close()

    # 20: CMYK JPEG and 16-bit PNG (modes that must be left untouched).
    buf = BytesIO(); Image.effect_noise((500, 400), 50).convert("CMYK").save(buf, "JPEG", quality=97); cmyk = buf.getvalue()
    buf = BytesIO(); Image.new("I;16", (400, 300), 40000).save(buf, "PNG"); png16 = buf.getvalue()
    w = wb("20_untouchable_modes.xlsx"); ws = w.add_worksheet("Modes"); _insert(ws, "A1", cmyk, "c.jpg"); _insert(ws, "A30", png16, "d.png"); w.close()

    # 21: palette PNG with transparency.
    pal = Image.new("P", (600, 400)); pal.putpalette([i % 256 for i in range(768)]); pal.info["transparency"] = 0
    buf = BytesIO(); pal.save(buf, "PNG", transparency=0)
    w = wb("21_palette_png.xlsx"); ws = w.add_worksheet("Pal"); _insert(ws, "A1", buf.getvalue(), "p.png"); w.close()

    # 22: many sheets with per-sheet print areas, defined names and cross-sheet chart.
    w = wb("22_complex_relationships.xlsx")
    a, b, c = w.add_worksheet("A"), w.add_worksheet("B"), w.add_worksheet("C")
    for ws_ in (a, b, c):
        ws_.write_row(0, 0, [1, 2, 3]); ws_.print_area("A1:C3")
    b.write_formula("A5", "=A!A1+1"); w.define_name("Global", "=A!$A$1")
    ch = w.add_chart({"type": "column"}); ch.add_series({"values": "=A!$A$1:$C$1"}); c.insert_chart("E2", ch); w.close()

    # Legacy XLS via LibreOffice, if present.
    from core.conversion_service import find_soffice
    soffice = find_soffice()
    if soffice:
        tmp = out_dir / "_xls_tmp"; tmp.mkdir(exist_ok=True)
        src = made["05_multi_images.xlsx"]
        subprocess.run([soffice, f"-env:UserInstallation={(tmp / 'prof').as_uri()}", "--headless", "--convert-to", "xls:MS Excel 97",
                        "--outdir", str(tmp), str(src)], capture_output=True, timeout=180)
        produced = tmp / "05_multi_images.xls"
        if produced.is_file():
            shutil.copy(produced, out_dir / "14_legacy.xls"); made["14_legacy.xls"] = out_dir / "14_legacy.xls"
        shutil.rmtree(tmp, ignore_errors=True)
    return made


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "generated"
    for k in build(target):
        print(k)

# Forensic audit - v1.3.2

Scope: the single-file source supplied (no damaged sample outputs, no Git repo, no Excel available).

## Confirmed defects (reproduced in sandbox: `py tests\repro_root_cause.py <fixtures>`)
1. **Split output leaves a hidden sheet as active tab.** v1.3.2 rewrote only `state` on `<sheet>` tags. `workbookView/@activeTab` and `sheetView/@tabSelected` were untouched. Fixture `12_active_last.xlsx` (activeTab=2) split to sheet S1 produced a file whose active tab is hidden sheet S3 and S3 still `tabSelected`. ZIP test, XML parse, openpyxl all pass on it; only the new workbook-semantics check flags it.
2. **Validation could not catch most corruption** (only ZIP CRC + 4 XML parts parsed; no content types, relationship targets, media decode).
3. **XLS conversion API unverifiable.** `from xls2xlsx import convert` with `preserve_styles/preserve_vba/preserve_source` and `result.output_path`; the install hint names a different distribution (`msxls2xlsx`). I could not install or inspect either package (no network). Replaced.
4. UI: processing on the GUI thread with `processEvents()`; split overwrote approved files one by one with `os.replace` (partial publication possible).

## Ruled out / mitigated already in v1.3.2
- ElementTree re-serialisation of workbook.xml drops unused namespace declarations while `mc:Ignorable` still names them (reproduced, repro section B). v1.3.2 already avoids this by byte patching; v2.0.0 keeps that and tests it (`13_mc_ignorable.xlsx`).

## NOT established
- That defect 1 is what Excel reports as "damaged" for your files. Excel was unavailable. It is the strongest structural candidate found, not a proven cause.
- Whether damaged `.xlsx` come mainly from the XLS converter (defect 3). If a *non-split* converted file is also reported damaged, the converter is the prime suspect; send that file and its `_processing_report` JSON.

# Release report 2.1.0 (evidence-based)

## Environment of verification
Linux sandbox, Python 3.12.3, Pillow 13.0.0, lxml 6.1.3, openpyxl 3.1.5, LibreOffice present. **No Windows, no PySide6, no Microsoft Excel, no Nuitka build.**

## Root causes found by reading the 2.0.3 source
| Symptom | Evidence in code | Status of fix |
|---|---|---|
| Drag-and-drop unreliable | `MainWindow` never called `setAcceptDrops`; only the 82 px `DropZone` handled drops; children such as QLineEdit/read-only text accept drops themselves and refuse them; first file only | IMPLEMENTED; logic exercised with a stub Qt (6 tests); real Qt tests written, NOT RUN |
| Fails on other PCs | logs under `<install dir>\logs` (read-only in Program Files, deleted for one-file builds) created at startup without error handling; windowed build hides every startup error; `.xls` needs LibreOffice (present on the developer PC); child processes flash console windows | IMPLEMENTED; path/logging fallbacks VERIFIED by unit tests on Linux; Windows behaviour NOT VERIFIED |
| Damaged Excel output | No additional corruption mechanism could be proven (no damaged samples, no Excel). Defects fixed that could change Excel's view of a file: EXIF orientation baked in, lossy CMYK/16-bit/palette handling, `.xlsm` handling, extension/content-type mismatch not validated, no original-vs-output comparison | IMPLEMENTED; structural checks VERIFIED on 21 generated/synthetic fixtures; Excel opening NOT VERIFIED |

## Test results (executed)
93 tests: 88 passed, 0 failed, 5 skipped (4 need PySide6; 1 needs a non-root POSIX user).
Fixtures are generated (xlsxwriter/Pillow/hand-built); items marked SYNTHETIC (VBA placeholder, external link, encrypted header) test structure handling only. No real customer workbook was tested.

## Not verified / blocked
- Nuitka one-folder and one-file builds: BLOCKED (needs Windows). Clean-machine run: NOT VERIFIED (`docs/CLEAN_MACHINE_CHECKLIST.md`).
- Real PySide6 UI, drag from Explorer, screenshots, 1280x720/1366x768/1920x1080 layout: NOT VERIFIED (tests exist; run them).
- Excel COM conversion backend: NOT VERIFIED. Windows long-path support (>259 chars): not implemented, such paths are refused with advice. Network-share and external-drive behaviour: NOT VERIFIED.
- Password-protected legacy .xls (BIFF encryption): not detected up-front; conversion fails with guidance.
- GIF/BMP/TIFF/EMF are left unchanged by design.

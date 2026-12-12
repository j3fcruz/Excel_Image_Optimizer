# PatronHubDevs Excel Image Optimizer v2.2.0-rc1
*Optimize Images. Preserve Workbooks.*

Publisher: **PatronHubDevs IT Services**

Converts legacy `.xls` to `.xlsx` (via LibreOffice), optimizes supported embedded JPEG/PNG images, and exports one workbook per selected worksheet. **Visible, hidden, and veryHidden worksheets are detected and selected by default.** Source files are never modified; existing outputs are never overwritten without approval.

## v2.0.3 highlights
- Resizable two-pane desktop workspace: workbook and processing settings on the left; inspection, worksheet selection, execution, and results on the right.
- Numeric controls have explicit widths, readable alignment, and visible spin buttons.
- **Independent Split is the initial split-method selection.** Hidden-Sheet Split remains available.
- Optimize Only, Split Only, and Optimize & Split remain supported.
- About dialog and release metadata identify v2.0.3.

## Install (PowerShell, Windows)
```powershell
cd PatronHubDevs_Excel_Image_Optimizer
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
```
Legacy `.xls` input additionally needs **LibreOffice** (https://www.libreoffice.org) *or* Microsoft Excel (Excel route: implemented, NOT VERIFIED). `.xlsx` and `.xlsm` input need neither.

## Run tests
```powershell
py -m unittest discover -s tests -t . -v
```

## Launch
```powershell
py main.py
```

## Build Windows executable with Nuitka
Install build dependencies:
```powershell
py -m pip install nuitka ordered-set zstandard
```

Standalone:
```powershell
py nuitka_build.py --mode standalone
```

Onefile:
```powershell
py nuitka_build.py --mode onefile
```

Clean build:
```powershell
py nuitka_build.py --mode standalone --clean
```

## Processing workflows
- **Optimize Only:** optimize supported embedded images and produce one workbook.
- **Split Only:** split selected worksheets without image optimization.
- **Optimize & Split:** optimize the master workbook once, validate it, then split the optimized master.

## Worksheet visibility
Visible, hidden, and veryHidden worksheets are listed. All eligible worksheets are selected by default. Use Select All, Visible, Hidden, VeryHidden, or Deselect All. A selected hidden or veryHidden worksheet is made visible and active in its output copy; the source workbook is not changed.

## Split modes
| Mode | What it does | Independent? |
|---|---|---|
| Independent Split (default) | Physically removes other worksheets and package parts used only by them, when strict safety checks pass. | Yes, only when safe |
| Hidden-Sheet Split | Keeps all worksheets and hides non-selected sheets in the output. | **No** - other sheets remain in the file |

Independent Split refuses a workbook when the implementation cannot prove that removing other sheets is safe. Workbooks with unsupported dependencies such as VBA, pivot caches, external links, slicers, or embedded objects are blocked rather than silently damaged. Cross-sheet formula/name references are also checked. A refusal is preferable to silently dropping formulas or workbook dependencies. The safety analysis is conservative and is not a formal proof of compatibility with every Excel extension.

## Validation honesty
Passing validation means ZIP/CRC, XML well-formedness, content types, relationship graph, workbook semantics, media decoding, and openpyxl reopen checks passed. It does **not** prove Microsoft Excel opens the file. Open representative outputs in Excel and check for repair prompts. Native Excel compatibility is not claimed unless Excel was actually tested.

## Reports
Each run writes a processing report JSON next to the outputs. Reports include worksheet visibility counts, selected sheets, image counts, validation results, and limitations. Logs: `logs/excel_image_optimizer.log`.


## Supported inputs (v2.1.0)
`.xlsx`, `.xlsm` (VBA project preserved byte-for-byte, extension kept, never executed; independent split refused), `.xls` (converted). Not supported, with a specific message: `.xlsb`, templates, add-ins, `.ods`, `.csv`, password-protected workbooks. Images other than JPEG/PNG (GIF, BMP, TIFF, EMF, ...) are left untouched by design because converting them would require renaming parts and rewriting relationships.

## Drag and drop
Drop one or many workbooks, or a folder, **anywhere in the window** (top-level files of a folder only; `~$` Excel lock files are skipped). A drop replaces the queue; hold **Ctrl** or use *Add more workbooks* to append. Duplicates are ignored. Drops are refused while processing runs.
**Do not run the app as Administrator:** Windows blocks drag-and-drop from a normal Explorer into an elevated program (the app warns about this).

## Where files are written
Settings of the app itself go to `%LOCALAPPDATA%\PatronHubDevs\ExcelImageOptimizer\` (logs in `logs\`, startup failures in `startup_error.txt`) - never next to the .exe. Outputs go to the chosen folder (default: `optimized` next to each workbook). Nothing is published until every output has passed validation; existing outputs are restored if publishing fails midway.

## Troubleshooting
| Symptom | Cause / fix |
|---|---|
| App closes immediately on another PC | Read `%LOCALAPPDATA%\PatronHubDevs\ExcelImageOptimizer\startup_error.txt`. Install *Microsoft Visual C++ 2015-2022 Redistributable (x64)*. Windows 10 1809+/11, 64-bit only. |
| Cannot drop files | Not running as Administrator? Processing running? Unsupported type (message appears in the details box). |
| ".xls needs LibreOffice or Excel" | Install LibreOffice, or save the file as .xlsx in Excel first. |
| "Permission denied / output folder" | Pick a folder you can write to (e.g. Documents), not Program Files. |
| "Path too long" | Use a shorter output folder (e.g. `C:\Exports`). |
| "Password-protected" | Remove the password in Excel and process a copy. |
| 0 images optimized | The report lists why per image (already small/compressed, other formats, CMYK/16-bit kept untouched). |
| Report bug | Help > Copy diagnostics (no file names/content) + `logs\excel_image_optimizer.log`. |

## Verification status
See `docs/RELEASE_REPORT_2.1.0.md`. Clean-machine and Excel-opening checks are in `docs/CLEAN_MACHINE_CHECKLIST.md` and have NOT been performed yet.


## User interface (v2.2.0)
Sidebar navigation: **Dashboard** (real statistics from your history, readiness of converters/dependencies), **Optimize Workbook**, **Split Workbook** (independent vs hidden-sheet method explained, worksheet selection, output-name preview, per-output validation), **Processing History** (search, status filter, sorting, report viewer, safe clearing), **Settings** (theme light/dark/system, default output folder, optimization defaults, file-name suffix, LibreOffice load test, JSON reports, reset), **About** (versions, license, changelog). Shortcuts: Ctrl+1..6 pages, Ctrl+O browse.
Settings and history are stored per user in `%LOCALAPPDATA%\PatronHubDevs\ExcelImageOptimizer\` (`settings.json`, `history.json`, logs in `logs\`).
**Status:** the interface was built without being launched; follow `docs/GUI_VERIFICATION_2.2.0.md` before relying on it.

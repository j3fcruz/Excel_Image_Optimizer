# Windows GUI verification procedure (v2.2.0) - NOT YET PERFORMED

The redesigned interface was written without being launched (PySide6 was unavailable where it was built).
Everything below must be done once on a real Windows 10 (1809+) / 11, 64-bit PC. Record pass/fail per item.

## A. Automated real-Qt tests (5 minutes)
```powershell
py -m venv .venv ; .\.venv\Scripts\Activate.ps1
py -m pip install -r requirements-dev.txt
$env:QT_QPA_PLATFORM = "offscreen"      # optional; omit to see real windows
py -m unittest discover -s tests -t . -v
```
Expected: all tests run; the 7 real-Qt tests in `tests.test_gui_smoke` are no longer skipped and pass;
`docs\screenshots\` fills with 3 sizes x 6 pages. Any failure: send the traceback.

## B. Look at the screenshots (or run `py main.py`)
At 1280x720, 1366x768, 1920x1080 and in Light, Dark and "Follow Windows" (Settings > Appearance), check every page for:
clipped text, overlapping labels, missing icons (every sidebar/button icon visible), unreadable text, inconsistent spacing,
checkbox ticks visible when checked, combo-box arrow visible, focus ring visible when tabbing.

## C. Interaction checklist (`py main.py`, normal non-admin user)
1. Navigation: click each sidebar item; Ctrl+1..Ctrl+6; collapse/expand the sidebar; shrink the window below 1040 px (sidebar collapses by itself).
2. Drag one .xlsx from Explorer onto: the drop zone, an empty area, the Dashboard page (must switch to Optimize), the settings area. Then 3 files at once, a folder, a Unicode/space file name, a file on USB/network share, a .txt (message), the same file twice (ignored). While a run is active a drop must be refused with a message.
3. Optimize a real workbook: progress moves, window stays responsive (move/resize it during the run), Cancel works, results card shows sizes/savings/validation, "Open output folder", "Open result", "View processing report" all work. Open the output in Excel: no repair prompt.
4. Existing output: run again -> "Replace existing files?" dialog (default button is the safe one). Decline keeps the file.
5. Split: pick a workbook with several sheets, try both methods, check the name preview matches the files created, check each output opens in Excel. A workbook whose sheets reference each other must be refused for "independent" with a readable reason.
6. History: records appear; search, status filter, column sorting, View report, Open output location, Clear history (confirm dialog; files untouched).
7. Settings: change theme (applies at once), default folder, quality, suffix; close and reopen the app: values persist. Reset (confirm) returns defaults.
8. About: version 2.2.0, publisher, dependency versions, license line, changelog text.
9. Keyboard only: Tab through each page; every control reachable, Space/Enter activates, Esc closes dialogs.
10. Close the window during a run: refused with a message.

## D. Packaged build
`py -m pip install -r requirements-build.txt` then `py nuitka_build.py --mode standalone` (and `--mode onefile`).
Run `tools\verify_clean_machine.ps1 -Exe <exe>` on a clean PC, then repeat section C there.

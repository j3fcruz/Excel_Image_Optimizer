# Changelog

## 2.2.0 - Professional UI redesign
### Added
- New sidebar-based interface: Dashboard, Optimize Workbook, Split Workbook, Processing History, Settings, About; status strip; toasts; light, dark and system themes with WCAG-AA-checked palettes.
- Persistent settings (theme, default output folder, optimization defaults, file-name suffix, LibreOffice load test, report writing) and persistent processing history with search, filter, report viewer and safe clearing.
- Service layer (`app/services.py`), UI state controller (`ui/state.py`), design tokens, stylesheet builder, bundled Lucide-style icons, reusable widgets and dialogs.
- Split page: mode explanation (independent vs hidden), worksheet selection, output-name preview, per-output validation table.
### Changed
- The v2.1.0 window logic moved into `AppState`; processing, validation, drag-and-drop (whole-window), batch, cancel and overwrite protection are unchanged and still run through the same engine.
- `ui/widgets.py` and `ui/dialogs.py` became packages. Release tests that asserted the old two-pane window were replaced by equivalent checks for the new pages.
### Not verified
- The GUI has not been launched (PySide6 unavailable in the build sandbox). See `docs/GUI_VERIFICATION_2.2.0.md`.

## 2.1.0 - Cross-PC reliability, drag-and-drop, output integrity
### Fixed (each verified by reading the 2.0.3 source)
- Drag-and-drop only worked on the 82 px drop zone; the window accepted nothing, and child widgets (line edits, read-only text, list viewports) refused drops. Window-level handling added; all children defer to it.
- Only one file could be dropped; now multiple files and folders (top level), duplicates ignored, `~$` lock files skipped, drops refused with feedback while processing.
- Logs were written next to the program (`<install>\logs`): crashes at startup when installed in Program Files and lost with one-file builds. Now `%LOCALAPPDATA%\PatronHubDevs\...` with temp fallback; logging can never stop the app.
- Windowed build hid every startup failure: added startup checks (Python/64-bit/Windows build), friendly Qt-runtime failure message, global exception hook, `startup_error.txt`.
- Console windows flashed for child processes on Windows (CREATE_NO_WINDOW), and soffice output was not awaited.
- Summary text showed a literal backslash-n.
- EXIF orientation was baked in and the tag dropped; CMYK/16-bit images were converted lossily; palette PNGs were expanded. Now orientation, ICC and DPI are preserved and risky modes are left untouched.
- `.xlsm` was rejected; VBA workbooks now keep VBA bytes and extension (validator rejects extension/content-type mismatch).
- Password-protected workbooks produced an obscure converter error; now detected with instructions.
### Added
- Excel (COM via PowerShell) fallback for .xls when LibreOffice is absent (NOT VERIFIED).
- Preflight: writable output folder, free disk space estimate, path length, same-file detection.
- Original-vs-output preservation check (unchanged parts must be byte-identical), relationship-id and orphan-media validation.
- Cancellation, batch processing, transactional publish with rollback, stale staging cleanup.
- Diagnostics (Help > Copy diagnostics), tests for all of the above (93 tests), regression fixtures 16-22.
### Changed
- Requirements split into runtime / dev / build files.

## 2.0.3 — Runtime GUI startup correction
### Fixed
- Fixed startup crash caused by calling the unsupported `QCheckBox.setWordWrap()` method.
- Moved the LibreOffice test-load description into a separate wrapping `QLabel` associated with the checkbox.
- Preserved the LibreOffice option, checkbox state handling, and processing configuration.
- Added regression coverage for the invalid API call and an offscreen `MainWindow` smoke test (runs when PySide6 is installed).

### Added
- Resizable horizontal two-pane workspace with independent scrolling.
- Workbook inspection summary, worksheet visibility counts, execution progress, validation status, and results grouped in the right pane.
- About dialog and updated publisher/application metadata.
- `nuitka_build.py` with standalone and onefile build modes, resource detection, and clean-build support.

### Changed
- Independent Split is now the initial split-method selection.
- Numeric controls now have explicit minimum/maximum widths, aligned values, and visible spin buttons.
- Updated README and release identity to v2.0.3.

### Preserved
- Optimize Only, Split Only, and Optimize & Split processing paths.
- Visible, hidden, and veryHidden worksheet discovery and selection.
- Existing strict independent-split refusal behavior, hidden-sheet split alternative, validation, staging, and source-file protection.

## 2.0.2
### Added
- Worksheet discovery and selection now include visible, hidden, and veryHidden worksheets; all eligible worksheets are selected by default.
- Added Select All, Visible, Hidden, VeryHidden, and Deselect All worksheet controls.
- Added explicit Optimize Only, Split Only, and Optimize & Split workflows.
- Optimize & Split optimizes the master workbook once, validates it, then creates split outputs from that optimized master.
- Processing reports include worksheet visibility and selection counts.
- Added mixed-visibility regression fixtures and tests, including veryHidden worksheet export.

## 2.0.1
- Independent split no longer refuses workbooks whose Print_Area/_FilterDatabase names are scoped to the sheets being removed; names for the kept sheet are re-indexed.
- Report now lists why each image was kept (reason counts + largest kept images).

## 2.0.0 - Forensic repair and modular rebuild
- Layered package validation, independent split safety checks, background UI worker, atomic output publication, processing report, and modular project structure.

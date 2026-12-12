# Release report 2.2.0-rc1 (evidence-based)

**Status: IMPLEMENTED (release candidate). GUI NOT VERIFIED. Packaged build BLOCKED.**
Built in a Linux sandbox: Python 3.12, Pillow 13.0.0, lxml 6.1.3, openpyxl 3.1.5, LibreOffice. No Windows, no PySide6, no Excel, no Nuitka.

## What exists
Sidebar app with Dashboard, Optimize, Split, History, Settings, About; status strip; toasts; light/dark/system themes; design tokens + stylesheet; bundled icons; reusable widgets and dialogs; `AppState` controller; `ProcessingService`; persistent settings and history. Processing engine, validation, drag-and-drop (whole window), batch, cancel, overwrite protection: unchanged v2.1.0 code.

## Tests actually executed (131 tests: 123 passed, 0 failed, 8 skipped)
| Group | Evidence | Kind |
|---|---|---|
| v2.1.0 engine regression (93 -> unchanged behaviour) | pass | real |
| Design tokens: 22 WCAG-AA contrast pairs x 2 themes | pass | real (computed ratios) |
| Stylesheet: balanced braces, both themes, focus rules present | pass | real (string checks, not rendering) |
| Settings persistence (defaults, clamp, corrupt file, reset) | pass | real |
| History persistence (order, clear, corrupt file kept as .corrupt) | pass | real |
| Service integration (inspect, name preview == files written, history/statistics, settings -> pipeline options) | pass | real |
| Static import integrity of ui/ and app/, no placeholders, UI never calls engine internals | pass | real |
| UI logic against a stub Qt with working signals and synchronous threads: navigation, drops (single/multi/unicode/folder/invalid/busy/duplicate), optimize + batch + cancel + overwrite flows, split modes, history filter/clear, settings save/reset, dashboard data, startup path `application.run()` | pass | **stub, not Qt** |
Skips (reasons unchanged from the five documented before): 7 real-Qt tests need PySide6 (were 4 before; the real-Qt suite grew), 1 POSIX non-root test.

## Not verified / blocked
- Launching the window, layout, clipping, theme appearance, icon rendering, focus rings, resizing at 1280x720/1366x768/1920x1080, real drag from Explorer, real threading: NOT VERIFIED (`docs/GUI_VERIFICATION_2.2.0.md`).
- Nuitka standalone/onefile builds, clean-machine run, Excel opening outputs, Excel COM `.xls` path: BLOCKED / NOT VERIFIED.
- Defect found by review, fixed before delivery: worker results were delivered through a closure, which Qt would run on the worker thread; now delivered via QObject slots on the GUI thread (covered by a source test; real behaviour still needs the Windows run).
- Remaining Qt-API risks that only a real run can expose: stylesheet details, QtSvg icon rendering in the Nuitka build, QShortcut keyword construction, QStandardItem payload objects.

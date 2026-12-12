# PatronHubDevs Excel Image Optimizer v2.0.3 — Runtime GUI Fix Report

## Root cause

`ui/main_window.py` called `self.chk_native.setWordWrap(True)`. `self.chk_native` is a `QCheckBox`; `setWordWrap()` is not a `QCheckBox`/`QAbstractButton` API. The call raised `AttributeError` during `MainWindow._build()`, preventing startup.

## Fix implemented

- Kept `self.chk_native` as the real interactive `QCheckBox` with no change to its processing option (`native_check=self.chk_native.isChecked()`).
- Removed the unsupported method call.
- Added a separate wrapping `QLabel` beside the checkbox and associated it with `QLabel.setBuddy(self.chk_native)`.
- Kept the LibreOffice test-load option and its explanatory tooltip.
- Added source regression coverage and an offscreen Qt MainWindow smoke test that runs when PySide6 is installed.
- Kept application version and branding at 2.0.3.

## Files modified / added

- `ui/main_window.py` — corrected checkbox/label construction.
- `tests/test_release.py` — regression test for the invalid checkbox API call and retained wrapping label.
- `tests/test_gui_smoke.py` — offscreen GUI construction smoke test (conditionally skipped when PySide6 is unavailable).
- `CHANGELOG.md` — documented the startup correction.
- `docs/RUNTIME_GUI_FIX_REPORT_2.0.3.md` — this report.

## API audit

Reviewed GUI modules: `ui/main_window.py`, `ui/widgets.py`, `ui/dialogs.py`, `ui/worker.py`, `ui/icons.py`, and `ui/styles.py`.

The identified invalid call was the `QCheckBox.setWordWrap()` invocation. The remaining `setWordWrap()` calls are on `QLabel` instances. Reviewed Qt 6 enum usage, signal declarations/connections, layout calls, size policies, widget construction, and parent ownership by source inspection. Runtime introspection against the installed PySide6 version could not be performed because PySide6 is absent in this environment.

## Verification evidence

- `python -m unittest discover -s tests -t . -v`: **41 tests discovered; 40 passed; 1 skipped**. The skipped test is the new PySide6 offscreen GUI smoke test because PySide6 is not installed. Existing test output ended `OK (skipped=1)`.
- `python -m compileall -q .`: **passed** (exit code 0).
- `python main.py`: **blocked**. Startup reached `app/application.py` and failed at importing `PySide6.QtWidgets` with `ModuleNotFoundError: No module named 'PySide6'`. This is an environment dependency limitation; it does not verify successful GUI startup.
- Attempted `python -m pip install 'PySide6>=6.6'`: blocked because package index DNS/network access was unavailable.
- Static search confirms all remaining `.setWordWrap()` calls are on QLabel variables/instances; no `self.chk_native.setWordWrap()` remains.

## GUI interaction verification

Not verified. No live Qt window could be constructed or displayed in this environment. Workbook browsing, worksheet inspection, selection controls, processing controls, progress reporting, result/report buttons, and resize behavior therefore remain unverified at runtime in this session.

## Outstanding items

1. Install project dependencies on the target Windows machine (`py -m pip install -r requirements.txt`).
2. Run the prescribed unit tests and `py -m compileall -q .` there.
3. Launch with `py main.py` and interactively verify the listed workflows at the required display sizes.

## Final status

**IMPLEMENTED** — source-level runtime fix and regression coverage are packaged. Full GUI launch and interaction verification are **NOT VERIFIED / BLOCKED** until tested in an environment with PySide6 and a display.

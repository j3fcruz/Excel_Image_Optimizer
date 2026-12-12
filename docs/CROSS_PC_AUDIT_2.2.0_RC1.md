# Cross-PC deployment audit — Excel Image Optimizer 2.2.0-rc1

## Scope and evidence

Audited the supplied source archive, including `nuitka_build.py`, application bootstrap, runtime diagnostics, path handling, workbook package validation, optimization, splitting, tests, and release documentation.

The source archive does **not** contain a Windows Nuitka executable, a failed workbook sample, or the affected PC's Windows crash event. Therefore neither reported production failure can be conclusively attributed to a specific DLL or OOXML defect from source alone.

## Findings

### 1. Nuitka clean-build option — VERIFIED defect, FIXED

The previous `nuitka_build.py --clean` implementation deleted `ROOT/build`, but that directory was not passed as Nuitka's build/output directory. It did not explicitly pass Nuitka's own `--clean` option.

The build wrapper now translates its user-facing `--clean` switch to Nuitka 4.4.x `--clean-cache=all`. Passing bare `--clean` to Nuitka 4.4.1 is invalid: its option parser treats it as an abbreviation for `--clean-cache` and reports that a value is required. The wrapper also does not use `--assume-yes-for-downloads`, avoiding automatic approval of Nuitka compiler-toolchain downloads.

### 2. Workbook generation and validation — no confirmed source defect

The reviewed pipeline:
- writes optimized/split files to a staging directory;
- checks ZIP/OPC structure and CRC;
- parses XML and checks content types and relationship targets;
- checks workbook semantics and image decoding;
- attempts an `openpyxl` reopen;
- checks preservation invariants;
- publishes only after output validation;
- retains a report note that native Microsoft Excel opening was not tested.

This is useful structural validation, but it is not equivalent to opening every output in Microsoft Excel. No damaged customer output was supplied, so the reported Excel rejection remains NOT VERIFIED at source level.

### 3. Application startup/runtime — deployment hypothesis, NOT VERIFIED

The application catches Python-level `ImportError` while importing PySide6 and displays a Visual C++ Redistributable hint. A missing native DLL can prevent the Python process from reaching that handler, so `startup_error.txt` is not guaranteed to exist for every loader failure.

Added `tools/diagnose_windows_runtime.ps1` to collect Windows architecture/build, Visual C++ v14 runtime registry state, prior startup diagnostics, a process-start observation, and recent Application error events. It does not install or change anything.

### 4. Release documentation — VERIFIED inconsistency, FIXED

The README title described v2.0.3 while the supplied project and release report identify v2.2.0-rc1. Updated the README title and aligned its Nuitka command examples with the build wrapper.

## Verification performed in this audit environment

- Ran `python -m unittest discover -s tests -t . -v` against the extracted source.
- Result: **131 tests, 0 failures, 7 skipped** in this environment.
- PySide6 and Nuitka are not installed in this audit environment; therefore real Qt tests and a Windows Nuitka build were not performed here.
- The user's separate Windows run reported 131 tests with 25 skipped. Skip counts differ by environment and installed dependencies.

## Required external verification before release

1. Build standalone and onefile on the intended Windows build machine.
2. Test the standalone distribution by copying the entire `.dist` folder, not just its EXE.
3. Test on a clean Windows x64 PC as a standard user.
4. Capture Event Viewer Application Error / SideBySide events if the application fails.
5. Transfer the exact failed optimized/split workbook back to the build machine and compare SHA-256 hashes.
6. Run the package validator on the exact failed file and open it in Microsoft Excel.
7. Record the exact Excel version and whether the failure occurs for Optimize Only, Hidden Split, Independent Split, or all three.

## Status

- Nuitka `--clean-cache=all` forwarding for Nuitka 4.4.x: **IMPLEMENTED; regression-tested**
- Automatic compiler-download approval removed: **IMPLEMENTED**
- Windows runtime diagnostic script: **IMPLEMENTED; NOT YET RUN ON AFFECTED PC**
- Workbook package code audit: **REVIEWED; no confirmed root cause**
- Cross-PC executable launch: **NOT VERIFIED**
- Native Excel compatibility: **NOT VERIFIED**
- Release readiness: **BLOCKED pending Windows clean-machine and native Excel tests**

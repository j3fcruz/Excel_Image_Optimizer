# Release Notes — 2.0.3

**Product:** PatronHubDevs Excel Image Optimizer  
**Publisher:** PatronHubDevs IT Services  
**Tagline:** Optimize Images. Preserve Workbooks.

## Highlights
- Rebuilt the main workspace into independently scrollable, resizable left and right panes.
- Moved workbook/source and optimization configuration to the left pane.
- Moved workbook inspection, worksheet selection, execution, progress, validation and results to the right pane.
- Increased numeric control sizing and retained visible spin buttons.
- Set Independent Split as the first and initial split mode.
- Retained Hidden-Sheet Split and all three processing operations.
- Added an About dialog and Nuitka build entry point.

## Verification
The automated regression suite passed 39 tests. Python source compilation passed. The Nuitka standalone command was checked in dry-run mode.

The Qt desktop interface could not be launched in the verification environment because PySide6 is not installed. Consequently, interactive visual checks at 1280×720, 1366×768 and 1920×1080, light/dark theme checks, and Windows executable builds remain unverified. Microsoft Excel native opening was not tested.

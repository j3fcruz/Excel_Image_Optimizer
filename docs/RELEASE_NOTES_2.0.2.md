# Release Notes — v2.0.2

## Implemented
- All normal worksheets are included in discovery regardless of `visible`, `hidden`, or `veryHidden` state.
- All eligible worksheets are selected by default in the UI and by the pipeline when no explicit sheet list is supplied.
- Worksheet selection controls: Select All, Visible, Hidden, VeryHidden, Deselect All.
- Explicit workflows: Optimize Only, Split Only, Optimize & Split.
- Optimize & Split runs image optimization once on a staged master, validates that master, then splits the optimized master and validates each output.
- Selected hidden/veryHidden sheets are made visible and active in their exported copy; the source file remains unchanged.
- Processing reports include worksheet visibility and selection counts.

## Validation performed in this build environment
- `python -m compileall -q .`: passed.
- `python -m unittest discover -s tests -t . -v`: 34 tests passed.
- Added regression coverage for veryHidden split, independent veryHidden split, default all-sheet selection, and optimize-then-split.

## Not verified
- PySide6 is not installed in the build environment, so the GUI was not launched or visually inspected here.
- Microsoft Excel was not available for native open/repair-prompt testing. The validator explicitly reports native Excel compatibility as not verified.
- Chartsheets are not included in the selectable worksheet list; the feature scope is normal worksheets, including hidden and veryHidden states.

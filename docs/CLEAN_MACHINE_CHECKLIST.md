# Clean-machine verification checklist (NOT yet performed - needs an independent Windows PC)

Prepare a Windows 10 1809+/11 **64-bit** PC or VM with no Python, no dev tools, a **standard (non-admin)** user, and ideally a user name with a space or non-ASCII character.

1. Copy only the packaged folder/exe. Run `tools\verify_clean_machine.ps1 -Exe <path>`; expect "OK: the application is running".
2. If it fails to start: read `%LOCALAPPDATA%\PatronHubDevs\ExcelImageOptimizer\startup_error.txt`. A Qt/DLL error means install the *Microsoft Visual C++ 2015-2022 Redistributable (x64)*.
3. Drag-and-drop from Explorer: one .xlsx, three files at once, a folder, a file with spaces/Unicode in its name, a file on a USB drive, a file on a network share, a `.txt` (must be rejected with a message), the same file twice (duplicate ignored).
4. Drag while processing is running: must show "cannot be added" and not change the queue.
5. Process real (not generated) customer-style workbooks: optimize, hidden split, independent split. Open **every output in Microsoft Excel**; there must be no repair prompt. Also open one in Excel on an older version if available.
6. Cancel a large run: no output file and no `.phd_staging_*` folder may remain in the output folder.
7. Try an output folder you cannot write to: the message must name the problem and the fix.
8. `.xls` input: with LibreOffice installed, with only Excel installed (Excel path is NOT VERIFIED), and with neither (must show install instructions).
9. Help > Copy diagnostics: paste into a text file and confirm it contains no file names.
Record: Windows build, Excel version, pass/fail per item, and attach `logs\excel_image_optimizer.log`.

10. (v2.2.0 UI) Repeat sections B and C of `docs/GUI_VERIFICATION_2.2.0.md` on the clean machine, including Light/Dark themes and the three window sizes.

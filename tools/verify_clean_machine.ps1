<#
 Clean-machine verification for the packaged application.
 Run on a Windows PC that has NO Python / dev tools, as a NORMAL (non-admin) user:
   powershell -ExecutionPolicy Bypass -File verify_clean_machine.ps1 -Exe "C:\path\PatronHubDevs_Excel_Image_Optimizer.exe"
 It proves only: the program starts and keeps running, and where its log lives.
 Then complete the manual checklist in docs/CLEAN_MACHINE_CHECKLIST.md (drag-and-drop, real workbooks, Excel opening).
#>
param([Parameter(Mandatory=$true)][string]$Exe)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path $Exe)) { throw "Executable not found: $Exe" }
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if ($admin) { Write-Warning "Running as Administrator: drag-and-drop from Explorer will not work in an elevated app. Re-run as a normal user." }
$os = Get-CimInstance Win32_OperatingSystem
"Windows: $($os.Caption) build $($os.BuildNumber) $($os.OSArchitecture)"
$p = Start-Process -FilePath $Exe -PassThru
Start-Sleep -Seconds 10
if ($p.HasExited) {
  Write-Host "FAIL: the application exited with code $($p.ExitCode) within 10 seconds." -ForegroundColor Red
  $err = Join-Path $env:LOCALAPPDATA 'PatronHubDevs\ExcelImageOptimizer\startup_error.txt'
  if (Test-Path $err) { Get-Content $err }
  exit 1
}
Write-Host "OK: the application is running (PID $($p.Id))." -ForegroundColor Green
$log = Join-Path $env:LOCALAPPDATA 'PatronHubDevs\ExcelImageOptimizer\logs\excel_image_optimizer.log'
if (Test-Path $log) { "Log file: $log"; Get-Content $log -Tail 5 } else { Write-Warning "No log file at $log (check %TEMP%\PatronHubDevs)" }
Write-Host "Now close the application window normally, then do the manual checklist."

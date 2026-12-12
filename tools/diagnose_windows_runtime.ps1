<#
Collects non-invasive Windows deployment diagnostics for Excel Image Optimizer.
Run as a standard user:
  powershell -ExecutionPolicy Bypass -File .\tools\diagnose_windows_runtime.ps1 -Exe ".\PatronHubDevs_Excel_Image_Optimizer.exe"
This does not install software or modify the application.
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$Exe
)
$ErrorActionPreference = "Continue"

if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) {
    Write-Error "Executable not found: $Exe"
    exit 2
}
$resolvedExe = (Resolve-Path -LiteralPath $Exe).Path
$item = Get-Item -LiteralPath $resolvedExe
$os = Get-CimInstance Win32_OperatingSystem

Write-Output "=== OPERATING SYSTEM ==="
[pscustomobject]@{
    Windows = $os.Caption
    Version = $os.Version
    Build = $os.BuildNumber
    OSArchitecture = $os.OSArchitecture
    ProcessArchitecture = $env:PROCESSOR_ARCHITECTURE
} | Format-List

Write-Output "=== EXECUTABLE ==="
[pscustomobject]@{
    Path = $resolvedExe
    SizeBytes = $item.Length
    FileVersion = $item.VersionInfo.FileVersion
    ProductVersion = $item.VersionInfo.ProductVersion
    LastWriteTime = $item.LastWriteTime
} | Format-List

Write-Output "=== VISUAL C++ V14 RUNTIMES ==="
$runtimePaths = @(
    "HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64",
    "HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x86",
    "HKLM:\SOFTWARE\WOW6432Node\Microsoft\VisualStudio\14.0\VC\Runtimes\x64",
    "HKLM:\SOFTWARE\WOW6432Node\Microsoft\VisualStudio\14.0\VC\Runtimes\x86"
)
$found = foreach ($path in $runtimePaths) {
    if (Test-Path $path) {
        $v = Get-ItemProperty -Path $path
        [pscustomobject]@{
            RegistryPath = $path
            Installed = $v.Installed
            Version = $v.Version
            Major = $v.Major
            Minor = $v.Minor
            Bld = $v.Bld
        }
    }
}
if ($found) { $found | Format-Table -AutoSize } else { Write-Warning "No Visual C++ v14 runtime registry entries found." }

Write-Output "=== PREVIOUS STARTUP DIAGNOSTIC ==="
$startupError = Join-Path $env:LOCALAPPDATA "PatronHubDevs\ExcelImageOptimizer\startup_error.txt"
if (Test-Path $startupError) {
    Get-Content -LiteralPath $startupError -Tail 80
} else {
    Write-Output "No startup_error.txt found."
}

Write-Output "=== APPLICATION START TEST ==="
try {
    $process = Start-Process -FilePath $resolvedExe -PassThru
    Start-Sleep -Seconds 8
    $process.Refresh()
    if ($process.HasExited) {
        Write-Warning "Process exited during the 8-second observation window. ExitCode=$($process.ExitCode)"
    } else {
        Write-Output "Process remains running. PID=$($process.Id)"
        Write-Output "Close the application normally after completing the test."
    }
} catch {
    Write-Warning "Windows could not start the executable: $($_.Exception.Message)"
}

Write-Output "=== RECENT APPLICATION ERRORS ==="
try {
    Get-WinEvent -FilterHashtable @{
        LogName = "Application"
        Level = 2
        StartTime = (Get-Date).AddHours(-2)
    } -MaxEvents 20 -ErrorAction Stop |
    Where-Object {
        $_.ProviderName -match "Application Error|Windows Error Reporting|SideBySide" -or
        $_.Message -match "Excel_Image_Optimizer|Excel Image Optimizer|PatronHubDevs"
    } |
    Select-Object TimeCreated, ProviderName, Id, Message |
    Format-List
} catch {
    Write-Output "Could not read recent Application error events: $($_.Exception.Message)"
}

Write-Output "=== END ==="

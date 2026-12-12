# Removes Desktop Dash for the current user: the app folder and both shortcuts.
#   powershell -ExecutionPolicy Bypass -File scripts\uninstall_windows.ps1
#   -Purge   also delete logs, the app's browser profile and %APPDATA%\desktop-dash\config.json

param([switch]$Purge)

$ErrorActionPreference = "Stop"
Get-Process DesktopDash -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500

$paths = @(
    (Join-Path ([Environment]::GetFolderPath("Startup")) "Desktop Dash.lnk"),
    (Join-Path ([Environment]::GetFolderPath("Programs")) "Desktop Dash.lnk"),
    (Join-Path $env:LOCALAPPDATA "Programs\DesktopDash")
)
if ($Purge) {
    $paths += (Join-Path $env:LOCALAPPDATA "desktop-dash")
    $paths += (Join-Path $env:APPDATA "desktop-dash")
}
foreach ($p in $paths) {
    if (Test-Path $p) {
        Remove-Item $p -Recurse -Force
        Write-Host "Removed $p"
    }
}
Write-Host "Desktop Dash is uninstalled."

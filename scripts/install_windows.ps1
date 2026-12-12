# Installs the built app for the current Windows user and starts it.
#   - copies dist\DesktopDash to %LOCALAPPDATA%\Programs\DesktopDash
#   - adds "Desktop Dash" to the Start menu
#   - adds "Desktop Dash" to the Startup folder so it opens at sign-in
# No administrator rights are needed; nothing outside your user profile is changed.
#
#   powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1
#   options: -Delay 20    seconds to wait after sign-in before opening (default 15)
#            -NoStartup   install without opening at sign-in
#            -Source PATH use a DesktopDash folder you downloaded instead of dist\DesktopDash

param(
    [int]$Delay = 15,
    [switch]$NoStartup,
    [string]$Source = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
if (-not $Source) { $Source = Join-Path $root "dist\DesktopDash" }
if (-not (Test-Path (Join-Path $Source "DesktopDash.exe"))) {
    throw "DesktopDash.exe not found in $Source. Run scripts\build_windows.ps1 first."
}

$dest = Join-Path $env:LOCALAPPDATA "Programs\DesktopDash"

# Stop a running copy so its files can be replaced.
Get-Process DesktopDash -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500

# Keep a config.json you already put next to the installed exe.
$keepConfig = $null
$installedConfig = Join-Path $dest "config.json"
if (Test-Path $installedConfig) { $keepConfig = Get-Content $installedConfig -Raw -Encoding UTF8 }

if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
New-Item -ItemType Directory -Path $dest -Force | Out-Null
Copy-Item -Path (Join-Path $Source "*") -Destination $dest -Recurse -Force
if ($keepConfig) { Set-Content -Path $installedConfig -Value $keepConfig -Encoding UTF8 }

$exe = Join-Path $dest "DesktopDash.exe"
$shell = New-Object -ComObject WScript.Shell

function New-Shortcut([string]$path, [string]$arguments) {
    $lnk = $shell.CreateShortcut($path)
    $lnk.TargetPath = $exe
    $lnk.Arguments = $arguments
    $lnk.WorkingDirectory = $dest
    $lnk.IconLocation = "$exe,0"
    $lnk.Description = "Desktop Dash"
    $lnk.Save()
}

$startMenu = Join-Path ([Environment]::GetFolderPath("Programs")) "Desktop Dash.lnk"
New-Shortcut $startMenu ""
Write-Host "Start menu shortcut: $startMenu"

$startupLnk = Join-Path ([Environment]::GetFolderPath("Startup")) "Desktop Dash.lnk"
if ($NoStartup) {
    if (Test-Path $startupLnk) { Remove-Item $startupLnk -Force }
    Write-Host "Not added to startup."
} else {
    New-Shortcut $startupLnk "--delay $Delay"
    Write-Host "Opens at sign-in (after $Delay s): $startupLnk"
}

Write-Host "Installed to $dest"
Start-Process -FilePath $exe -WorkingDirectory $dest
Write-Host "Desktop Dash is starting on your secondary monitor."

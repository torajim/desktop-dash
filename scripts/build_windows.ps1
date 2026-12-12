# Builds dist\DesktopDash\DesktopDash.exe with PyInstaller.
# Run from anywhere:  powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
# Needs Python 3.10 or newer on PATH (the "py" launcher or "python").

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (Get-Command py -ErrorAction SilentlyContinue) { $python = "py" }
elseif (Get-Command python -ErrorAction SilentlyContinue) { $python = "python" }
else { throw "Python was not found. Install Python 3.10+ (for example: winget install Python.Python.3.12) and run this again." }

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating build environment in .venv ..."
    & $python -m venv .venv
}
$venvPy = Join-Path $root ".venv\Scripts\python.exe"

Write-Host "Installing PyInstaller into .venv (only used for building) ..."
& $venvPy -m pip install --disable-pip-version-check --quiet --upgrade "pyinstaller>=6.10,<7"

Write-Host "Running tests ..."
& $venvPy -m unittest discover -s tests -t .
if ($LASTEXITCODE -ne 0) { throw "Tests failed; not building." }

Write-Host "Building DesktopDash.exe ..."
& $venvPy -m PyInstaller --noconfirm --clean --windowed `
    --name DesktopDash `
    --icon "assets\desktop-dash.ico" `
    --add-data "desktop_dash\web;desktop_dash\web" `
    run_dash.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

Write-Host ""
Write-Host "Built: $root\dist\DesktopDash\DesktopDash.exe"
Write-Host "Next:  powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1"

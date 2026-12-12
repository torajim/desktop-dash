@echo off
rem Double-click to build Desktop Dash, install it and add it to startup.
rem Needs Python 3.10+ (winget install Python.Python.3.12).
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\build_windows.ps1"
if errorlevel 1 goto :fail
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install_windows.ps1"
if errorlevel 1 goto :fail
echo.
echo Done. Desktop Dash will open on your secondary monitor at every sign-in.
pause
exit /b 0
:fail
echo.
echo Setup stopped. See the message above.
pause
exit /b 1

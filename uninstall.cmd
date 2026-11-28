@echo off
rem Double-click to remove Credits Tray from Startup (your tool list and keys stay).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0uninstall.ps1"
echo.
pause

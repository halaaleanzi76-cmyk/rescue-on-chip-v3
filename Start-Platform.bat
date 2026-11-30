@echo off
rem Rescue-on-Chip - the platform alone (double-click to start; opens http://localhost:5173)
title Rescue-on-Chip - Platform
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1"
echo.
echo The platform is running in the background. Use Stop-All.bat to stop it.
echo Press any key to close this window.
pause >nul

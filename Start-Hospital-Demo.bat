@echo off
rem Rescue-on-Chip - live hospital demo: platform + Orthanc PACS + hospital server page (double-click to start)
title Rescue-on-Chip - Hospital demo (close this window or press Ctrl+C to stop)
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First run: installing the platform...
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" -NoBrowser
)
".venv\Scripts\python.exe" demo\hospital_sim\run_demo.py
echo.
echo The demo stopped. Press any key to close this window.
pause >nul

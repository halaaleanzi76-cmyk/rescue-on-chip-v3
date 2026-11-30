@echo off
rem Rescue-on-Chip - stop the platform and the hospital demo (Orthanc of the demo and the hospital server page)
title Rescue-on-Chip - Stop
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "foreach ($p in 8043,8100,4243) { Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | ForEach-Object { $c = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $_.OwningProcess); if ($c.Name -eq 'Orthanc.exe' -or $c.CommandLine -match 'hospital_sim') { Stop-Process -Id $c.ProcessId -Force -ErrorAction SilentlyContinue } } }"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop.ps1"
echo.
echo Everything is stopped. Press any key to close this window.
pause >nul

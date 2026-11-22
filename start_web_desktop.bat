@echo off
setlocal
chcp 65001 >nul
title Web Desktop
cd /d "%~dp0"

echo.
echo  ========================================
echo   Web Desktop  -  http://localhost:8000
echo  ========================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
  echo  [!] Python is not installed. Install it from https://www.python.org
  pause
  exit /b 1
)

rem launcher.py serves Web Desktop on http://localhost:8000, opens the browser,
rem and starts/stops ECU ALM when you open it from the desktop.
echo  Close this window to stop Web Desktop (ECU ALM started from it stops too).
echo.
python "%~dp0launcher.py" %*
pause

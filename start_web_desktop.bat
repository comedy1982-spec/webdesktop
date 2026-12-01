@echo off
setlocal
title Web Desktop
cd /d "%~dp0"

echo.
echo  ========================================
echo   Web Desktop  -  http://localhost:8000
echo  ========================================
echo.

rem ---------------------------------------------------------------
rem  Find Python 3.9+ : py launcher, python/python3 on PATH, then the
rem  usual install folders. The Microsoft Store "python" stub prints
rem  nothing to stdout, so it is skipped automatically.
rem ---------------------------------------------------------------
call :find_python
if defined PY goto run

echo  [!] Python 3.9 or newer was not found on this PC.
echo.
where winget >nul 2>&1
if errorlevel 1 goto no_python

choice /c YN /m "  Install Python 3.12 now (winget, current user only)"
if errorlevel 2 goto no_python

echo.
echo  Installing Python 3.12 ... (this can take a few minutes)
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
call :find_python
if defined PY goto run
echo.
echo  [!] Python was installed but could not be found yet.
echo      Close this window and run start_web_desktop.bat again.
pause
exit /b 1

:no_python
echo.
echo  Python is needed for the launcher and for ECU ALM.
echo  Install it from https://www.python.org/downloads/
echo  (tick "Add python.exe to PATH" in the installer), then run this file again.
echo.
echo  Opening Web Desktop without the launcher for now:
echo  calculator, memo, spreadsheet and games work; ECU ALM will not start.
start "" "%~dp0index.html"
start "" "https://www.python.org/downloads/"
pause
exit /b 1

:run
echo  Python: %PY%
echo  Close this window to stop Web Desktop (ECU ALM started from it stops too).
echo.
rem launcher.py serves Web Desktop on http://localhost:8000, opens the browser,
rem and starts/stops ECU ALM when you open it from the desktop.
"%PY%" "%~dp0launcher.py" %*
pause
exit /b 0

rem ---------------------------------------------------------------
:find_python
set "PY="
set "PYCHECK=import sys; print(sys.executable) if sys.version_info >= (3, 9) else None"

for /f "delims=" %%i in ('py -3 -c "%PYCHECK%" 2^>nul') do set "PY=%%i"
if defined PY exit /b 0

for /f "delims=" %%i in ('python -c "%PYCHECK%" 2^>nul') do set "PY=%%i"
if defined PY exit /b 0

for /f "delims=" %%i in ('python3 -c "%PYCHECK%" 2^>nul') do set "PY=%%i"
if defined PY exit /b 0

for /d %%d in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*" "%ProgramFiles(x86)%\Python3*" "C:\Python3*") do (
  if exist "%%~d\python.exe" call :try_python "%%~d\python.exe"
)
exit /b 0

:try_python
if defined PY exit /b 0
for /f "delims=" %%i in ('call "%~1" -c "%PYCHECK%" 2^>nul') do set "PY=%%i"
exit /b 0

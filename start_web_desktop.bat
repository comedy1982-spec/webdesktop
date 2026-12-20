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

rem get_suite.bat sets ECUALM_AUTO_INSTALL=1: install without asking
if "%ECUALM_AUTO_INSTALL%"=="1" goto py_install
choice /c YN /m "  Install Python 3.12 now (winget, current user only)"
if errorlevel 2 goto no_python

:py_install
echo.
echo  Installing Python 3.12 ... (this can take a few minutes)
rem "--source winget": without it winget also asks the Microsoft Store source, which fails on networks
rem that inspect HTTPS (0x8a15005e, certificate mismatch) and then stops to ask which source to use.
winget install -e --id Python.Python.3.12 --source winget --scope user --accept-package-agreements --accept-source-agreements
set "WG=%ERRORLEVEL%"
call :find_python
if defined PY goto run
echo.
if not "%WG%"=="0" goto winget_failed
echo  [!] Python was installed but could not be found yet.
echo      Close this window and run start_web_desktop.bat again.
pause
exit /b 1

:winget_failed
echo  [!] winget could not install Python (code %WG%). Nothing was installed.
echo      On a company network the download or its HTTPS inspection is the usual cause.

:no_python
echo.
echo  Python is needed for the launcher and for ECU ALM.
echo  Install it from https://www.python.org/downloads/
echo  (tick "Add python.exe to PATH" in the installer), then run this file again.
echo  Or in a command prompt:  winget install -e --id Python.Python.3.12 --source winget --scope user
echo  If Python is installed somewhere unusual, point to it once and run this file again:
echo      setx ECUALM_PYTHON "C:\path\to\python.exe"
echo.
echo  Opening Web Desktop without the launcher for now:
echo  calculator, memo, spreadsheet and games work; ECU ALM will not start.
start "" "%~dp0index.html"
start "" "https://www.python.org/downloads/"
pause
exit /b 1

:run
rem  --sync : get / update the programs with git (suite_sync.py), then stop. On one line on purpose:
rem  the update may replace this very file, and cmd must not read on in it afterwards.
if /i "%~1"=="--sync" "%PY%" "%~dp0suite_sync.py" "%~dp0.." & exit /b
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

rem A Python chosen by the user:  setx ECUALM_PYTHON "C:\...\python.exe"
if not defined ECUALM_PYTHON goto fp_path
set "EP=%ECUALM_PYTHON:"=%"
call :try_python "%EP%"
if defined PY exit /b 0
echo  ECUALM_PYTHON does not point to Python 3.9 or newer: %EP%

:fp_path
rem A Python that came with the package (..\python, libraries included): nothing to install.
if exist "%~dp0..\python\python.exe" call :try_python "%~dp0..\python\python.exe"
if defined PY exit /b 0

for /f "delims=" %%i in ('py -3 -c "%PYCHECK%" 2^>nul') do set "PY=%%i"
if defined PY exit /b 0

for /f "delims=" %%i in ('python -c "%PYCHECK%" 2^>nul') do set "PY=%%i"
if defined PY exit /b 0

for /f "delims=" %%i in ('python3 -c "%PYCHECK%" 2^>nul') do set "PY=%%i"
if defined PY exit /b 0

rem The usual install folders (python.org, Anaconda / Miniconda), for a Python that is not on PATH.
for /d %%d in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*" "%ProgramFiles(x86)%\Python3*" "%SystemDrive%\Python3*" "%USERPROFILE%\anaconda3" "%USERPROFILE%\miniconda3" "%LOCALAPPDATA%\anaconda3" "%LOCALAPPDATA%\miniconda3" "%ProgramData%\anaconda3" "%ProgramData%\miniconda3") do (
  if exist "%%~d\python.exe" call :try_python "%%~d\python.exe"
)
if defined PY exit /b 0
rem Python from the Microsoft Store (python3.12.exe ...; the bare "python.exe" there is only a shortcut to the Store).
for %%f in ("%LOCALAPPDATA%\Microsoft\WindowsApps\python3.*.exe") do call :try_python "%%~f"
exit /b 0

:try_python
if defined PY exit /b 0
for /f "delims=" %%i in ('call "%~1" -c "%PYCHECK%" 2^>nul') do set "PY=%%i"
exit /b 0

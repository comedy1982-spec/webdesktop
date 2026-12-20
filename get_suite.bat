@echo off
setlocal
title ECU-ALM Suite - get / update
rem ---------------------------------------------------------------
rem  ECU-ALM Suite, the light way: get the four programs with git
rem  (Web Desktop, ECU ALM, AllInOneDesign, AllInOneCode), keep them
rem  up to date, then start.   Run again any time to update.
rem
rem    get_suite.bat             into %USERPROFILE%\ECU-ALM-Suite
rem    get_suite.bat "D:\Work\Suite"
rem
rem  What the programs need is installed on the way (winget, when
rem  missing): Git, Python 3.12 (current user), Node.js LTS (for the
rem  meeting app; a permission window may appear), then the libraries
rem  (ECU ALM's Python libraries, the meeting app's npm packages).
rem  Set ECUALM_AUTO_INSTALL=0 to be asked first instead.
rem  GitHub sign-in: a window opens the first time (private repositories).
rem  A folder unpacked from the setup file is switched to git in
rem  place: projects, accounts and settings stay.
rem ---------------------------------------------------------------
set "BASE=https://github.com/comedy1982-spec"
if defined ECUALM_GIT_BASE set "BASE=%ECUALM_GIT_BASE%"
set "GIT=git"
if defined ECUALM_GIT set "GIT=%ECUALM_GIT%"
if not defined ECUALM_AUTO_INSTALL set "ECUALM_AUTO_INSTALL=1"

if /i "%~1"=="--from-temp" goto from_temp
rem Inside the webdesktop folder this file may be replaced by the update: run a copy.
if exist "%~dp0launcher.py" goto relaunch
set "ROOT=%USERPROFILE%\ECU-ALM-Suite"
if not "%~1"=="" set "ROOT=%~f1"
goto have_root

:relaunch
copy /y "%~f0" "%TEMP%\ecualm_get_suite.bat" >nul
"%TEMP%\ecualm_get_suite.bat" --from-temp "%~dp0.."
exit /b

:from_temp
set "ROOT=%~f2"

:have_root
echo.
echo  ECU-ALM Suite  -  %ROOT%
echo.
call :find_git
if defined GITOK goto git_ready
if not "%ECUALM_AUTO_INSTALL%"=="1" goto no_git
where winget >nul 2>&1
if errorlevel 1 goto no_git
echo  Git was not found. Installing Git ... (winget)
winget install -e --id Git.Git --source winget --scope user --accept-package-agreements --accept-source-agreements --disable-interactivity
call :find_git
if defined GITOK goto git_ready
echo  Trying the all-users installer (a permission window may appear) ...
winget install -e --id Git.Git --source winget --accept-package-agreements --accept-source-agreements --disable-interactivity
call :find_git
if not defined GITOK goto no_git

:git_ready
rem The update program (Python) uses the same git, also one installed just now and not on PATH yet.
set "ECUALM_GIT=%GIT%"
if not exist "%ROOT%" mkdir "%ROOT%"
set "WD=%ROOT%\webdesktop"
if exist "%WD%\suite_sync.py" goto sync
if exist "%WD%\launcher.py" goto old_copy
echo  Getting Web Desktop ...
"%GIT%" clone -q --depth 1 "%BASE%/webdesktop.git" "%WD%"
if errorlevel 1 goto git_failed
goto sync

:old_copy
rem An older unpacked copy without the update program: fetch the three files that do it.
set "TMPWD=%TEMP%\ecualm_wd_%RANDOM%"
"%GIT%" clone -q --depth 1 "%BASE%/webdesktop.git" "%TMPWD%"
if errorlevel 1 goto git_failed
copy /y "%TMPWD%\suite_sync.py" "%WD%\suite_sync.py" >nul
if errorlevel 1 goto git_failed
copy /y "%TMPWD%\start_web_desktop.bat" "%WD%\start_web_desktop.bat" >nul
if errorlevel 1 goto git_failed
copy /y "%TMPWD%\get_suite.bat" "%WD%\get_suite.bat" >nul
if errorlevel 1 goto git_failed
rmdir /s /q "%TMPWD%"

:sync
rem Web Desktop first, by git itself: the update program is in it, and a newer one may fix the older.
if exist "%WD%\.git" "%GIT%" -C "%WD%" pull -q --ff-only origin main >nul 2>nul
call "%WD%\start_web_desktop.bat" --sync
if errorlevel 1 goto sync_failed
echo.
if /i "%ECUALM_NO_START%"=="1" exit /b 0
call "%ROOT%\Start.bat"
exit /b

:find_git
set "GITOK="
"%GIT%" --version >nul 2>nul
if not errorlevel 1 set "GITOK=1"
if defined GITOK exit /b 0
for %%g in ("%ProgramFiles%\Git\cmd\git.exe" "%LOCALAPPDATA%\Programs\Git\cmd\git.exe" "%ProgramFiles(x86)%\Git\cmd\git.exe") do if not defined GITOK if exist "%%~g" set "GIT=%%~g"& set "GITOK=1"
exit /b 0

:no_git
echo  [!] Git was not found and could not be installed.
echo      Install it from https://git-scm.com/download/win and run this file again.
echo      Or in a command prompt:  winget install -e --id Git.Git --source winget
pause
exit /b 1

:git_failed
echo.
echo  [!] Could not get Web Desktop from %BASE%
echo      Check the network. On a company network a proxy or HTTPS inspection is the usual cause.
pause
exit /b 1

:sync_failed
echo.
echo  [!] Not everything could be updated or installed (see the lines marked [!] above).
echo      Fix that and run this file again; what is already done is kept.
echo      What was already there still works:  "%ROOT%\Start.bat"
pause
exit /b 1

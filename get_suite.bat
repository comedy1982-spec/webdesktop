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
rem  Needs Git, signed in to GitHub (private repositories: a sign-in
rem  window opens the first time).  Python is not downloaded: the one
rem  on this PC is used, or the python\ folder a setup file put there.
rem  A folder unpacked from the setup file is switched to git in
rem  place: projects, accounts and settings stay.
rem ---------------------------------------------------------------
set "BASE=https://github.com/comedy1982-spec"
if defined ECUALM_GIT_BASE set "BASE=%ECUALM_GIT_BASE%"
set "GIT=git"
if defined ECUALM_GIT set "GIT=%ECUALM_GIT%"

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
"%GIT%" --version >nul 2>nul
if errorlevel 1 goto no_git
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

:no_git
echo  [!] Git was not found.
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
echo  [!] Not everything could be updated (see the lines marked [!] above).
echo      If Python was not found, install it or use the setup file once, then run this file again.
echo      What was already there still works:  "%ROOT%\Start.bat"
pause
exit /b 1

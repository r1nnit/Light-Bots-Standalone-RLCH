@echo off
setlocal
title Light Bots Standalone - uninstall
echo.
echo   Light Bots Standalone by r1nnit
echo.
echo   This removes Light Bots from RL Career Hub, and from the RLC Hub Addon Manager copy if you have it.
echo   Only Light Bots' own 3 files are removed. You can do this while RL Career Hub is open.
echo.
echo   Press any key to uninstall, or close this window to cancel.
if not "%~2"=="--elevated" pause >nul
set "LB_BAT=%~f0"
set "PY="
if not "%~1"=="" (
  for %%D in ("%~1" "%~1\python" "%~1\resources\python" "%~dp1." "%~dp1resources\python") do if not defined PY if exist "%%~D\python.exe" set "PY=%%~D\python.exe"
)
for %%D in ("%LOCALAPPDATA%\Programs\RL Career Hub\resources\python" "%USERPROFILE%\OneDrive\Documents\RLC Hub Addon Manager\RL Career Hub\resources\python" "%USERPROFILE%\Documents\RLC Hub Addon Manager\RL Career Hub\resources\python") do (
  if not defined PY if exist "%%~D\python.exe" set "PY=%%~D\python.exe"
)
if not defined PY (
  echo.
  echo   Looking for RL Career Hub...
  for /f "usebackq delims=" %%P in (`powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0files\find.ps1"`) do if not defined PY set "PY=%%P"
)
if not defined PY (
  echo.
  echo   RL Career Hub was not found.
  echo   Right-click your RL Career Hub shortcut, choose "Open file location",
  echo   then drag that folder ^(or RL Career Hub.exe^) onto this file.
  echo.
  echo   Press any key to close.
  pause >nul
  exit /b 1
)
for %%F in ("%PY%") do set "PYDIR=%%~dpF"
set "PYDIR=%PYDIR:~0,-1%"
set "TEST=%PYDIR%\Lib\site-packages\light-bots-write-test.tmp"
(type nul > "%TEST%") 2>nul
if exist "%TEST%" goto :writable
if "%~2"=="--elevated" goto :noaccess
echo.
echo   RL Career Hub is in a protected folder:
echo   "%PYDIR%"
echo   Windows will ask for permission. Click Yes to uninstall there.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0files\elevate.ps1"
if errorlevel 1 goto :noaccess
echo.
echo   It continues in the new window. You can close this one.
pause >nul
exit /b 0

:writable
del "%TEST%" >nul 2>&1
cls
"%PY%" "%~dp0files\install.py" --uninstall %*
echo.
echo   Press any key to close.
pause >nul
exit /b 0

:noaccess
echo.
echo   Could not get permission to write to:
echo   "%PYDIR%"
echo   Right-click this file and choose "Run as administrator", then try again.
echo.
echo   Press any key to close.
pause >nul
exit /b 1

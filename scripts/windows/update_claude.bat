@echo off
rem Keeps the Claude tool current: new Claude models only reach the app through it.
rem Called by the launcher (at most once a day) and by Update.bat ("now" = always check).
rem It never stops the caller: offline or failed, the installed version keeps working.
setlocal
where claude >nul 2>nul
if errorlevel 1 exit /b 0
rem Claude's own "do not update" switches are respected.
if defined DISABLE_AUTOUPDATER exit /b 0
if defined DISABLE_UPDATES exit /b 0

set "STAMP=%~dp0..\..\.venv\.claude-checked"
set "LAST="
if exist "%STAMP%" set /p LAST=<"%STAMP%"
if /i not "%~1"=="now" if "%LAST%"=="%DATE%" exit /b 0

echo            Checking for a newer Claude version...
rem "call" matters: an npm install of Claude is a .cmd file, which would otherwise end this script.
call claude update >nul 2>nul
if errorlevel 1 (
  echo            Could not check right now. Carrying on with the version you have.
  exit /b 0
)
if exist "%~dp0..\..\.venv" >"%STAMP%" echo %DATE%
exit /b 0

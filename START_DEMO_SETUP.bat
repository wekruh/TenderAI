@echo off
rem TenderAI demo installer. Double-click, or run from a command prompt with -Assets "<zip path>" if the zip is elsewhere.
setlocal
cd /d "%~dp0"
echo TenderAI demo setup
echo This installs the demo into %LOCALAPPDATA% and needs no administrator rights.
echo A log is written to %LOCALAPPDATA%\TenderAI-setup\setup.log
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\setup_demo.ps1" %*
set "SETUP_RESULT=%ERRORLEVEL%"
echo.
if not "%SETUP_RESULT%"=="0" (
    echo Setup did not finish. Read the message above and docs\TEAMMATE_SETUP.md, then run this file again.
    pause
    exit /b %SETUP_RESULT%
)
set "START_NOW="
set /p START_NOW="Setup finished. Start the demo now? Type Y and press Enter, or just press Enter: "
if /i "%START_NOW%"=="Y" call "%~dp0START_DEMO.bat"
echo.
pause

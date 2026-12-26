@echo off
rem Starts the TenderAI demo with Additional tools visible. Supports -Cpu and -Port.
setlocal
cd /d "%~dp0"
echo Starting the TenderAI demo with Additional tools.
echo When the server is running, open the local URL printed below.
echo Stop the demo with Ctrl+C in this window.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\start_demo.ps1" -AdditionalTools %*
echo.
echo The demo has stopped. Press any key to close this window.
pause >nul

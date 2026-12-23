@echo off
rem Starts the TenderAI demo (GPU). Add -Cpu after the file name for the CPU backup.
setlocal
cd /d "%~dp0"
echo Starting the TenderAI demo.
echo When the message below shows the server is running, open http://127.0.0.1:8501 in your browser.
echo Stop the demo with Ctrl+C in this window.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\start_demo.ps1" %*
echo.
echo The demo has stopped. Press any key to close this window.
pause >nul

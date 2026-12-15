@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\csk-monitor.exe" (
    call setup.cmd
    if errorlevel 1 goto failed
)
if not exist ".work\load.tcl" (
    ".venv\Scripts\python.exe" build.py
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m csk_radar --load --plot %*
if not errorlevel 1 exit /b 0
:failed
pause
exit /b 1

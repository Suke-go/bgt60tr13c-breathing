@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    if errorlevel 1 exit /b 1
)
".venv\Scripts\python.exe" -m pip install -e ".[app]"
if errorlevel 1 exit /b 1
echo Ready. Use demo.cmd or start.cmd.

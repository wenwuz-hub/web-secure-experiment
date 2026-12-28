@echo off
setlocal
cd /d "%~dp0backend"
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Missing backend\.venv\Scripts\python.exe
    pause
    exit /b 1
)
".venv\Scripts\python.exe" run_server.py
pause

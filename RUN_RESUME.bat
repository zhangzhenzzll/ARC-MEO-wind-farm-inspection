@echo off
setlocal
cd /d "%~dp0"
title ARC-MEO TII Python Resume Author Run
if not exist ".venv\Scripts\python.exe" (
    echo Run RUN_QUICK_TEST.bat or RUN_ALL.bat once to create .venv.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" RUN_ALL.py --mode FULL --resume
if errorlevel 1 (
    echo Resume failed. Inspect results\python_author_run\RUN_CONSOLE.log.
) else (
    echo Resume complete.
)
pause

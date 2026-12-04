@echo off
setlocal
cd /d "%~dp0"
title ARC-MEO TII Python Quick Test
if not exist ".venv\Scripts\python.exe" (
    echo [SETUP] Creating a clean Python virtual environment...
    where py >nul 2>nul
    if not errorlevel 1 (
        py -3.12 -m venv .venv 2>nul
        if errorlevel 1 py -3 -m venv .venv
    ) else (
        python -m venv .venv
    )
    if errorlevel 1 goto :failed
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" RUN_ALL.py --mode QUICK --fresh
if errorlevel 1 goto :failed
echo QUICK TEST PASSED. This smoke output is not manuscript evidence.
pause
exit /b 0
:failed
echo QUICK TEST FAILED. Inspect results\quick_smoke_author_run.
pause
exit /b 1

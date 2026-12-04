@echo off
setlocal
cd /d "%~dp0"
title ARC-MEO TII Python Full Author Run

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

echo [SETUP] Installing the pinned reproducibility environment...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :failed

echo [RUN] Starting the complete manuscript experiment chain.
echo Existing results/python_author_run will be moved to results/archive.
".venv\Scripts\python.exe" RUN_ALL.py --mode FULL --fresh
if errorlevel 1 goto :failed

echo.
echo COMPLETE. The local result dashboard should open automatically.
pause
exit /b 0

:failed
echo.
echo FAILED. Read results\python_author_run\RUN_CONSOLE.log and RUN_FAILURE.json.
pause
exit /b 1

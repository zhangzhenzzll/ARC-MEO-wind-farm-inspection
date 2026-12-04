@echo off
chcp 65001 >nul
cd /d "%~dp0"
.venv\Scripts\python.exe -c "import ortools" 2>nul
if errorlevel 1 .venv\Scripts\python.exe -m pip install ortools
.venv\Scripts\python.exe python\ortools_two_stage.py --selftest
.venv\Scripts\python.exe python\revision_runner.py --quick --workers 4
echo Quick test finished (results\revision_quick). Numbers from the quick test are NOT results.
pause

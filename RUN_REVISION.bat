@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo  ARC-MEO revision run (ARC-MEO v5, evaluator v2)
echo ============================================================
if not exist .venv\Scripts\python.exe (
  echo [setup] creating .venv
  python -m venv .venv || goto :err
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto :err
)
.venv\Scripts\python.exe -c "import ortools" 2>nul
if errorlevel 1 (
  echo [setup] installing OR-Tools
  .venv\Scripts\python.exe -m pip install ortools || goto :err
)
echo [check] OR-Tools self-test on the development site
.venv\Scripts\python.exe python\ortools_two_stage.py --selftest || goto :err
set OMP_NUM_THREADS=1
set OPENBLAS_NUM_THREADS=1
set MKL_NUM_THREADS=1
set RESUME=
if exist results\revision_run\S1 set RESUME=--resume
.venv\Scripts\python.exe python\revision_runner.py --workers 8 %RESUME% || goto :err
echo.
echo Finished. Open results\revision_run\RESULTS_SUMMARY.md
pause
exit /b 0
:err
echo.
echo *** Stopped with an error. See results\revision_run\logs and the screen output. ***
pause
exit /b 1

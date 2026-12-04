@echo off
chcp 65001 >nul
cd /d "%~dp0"
set OMP_NUM_THREADS=1
set OPENBLAS_NUM_THREADS=1
set MKL_NUM_THREADS=1
if not exist .venv\Scripts\python.exe (
  echo ERROR: .venv not found. Run this file from the project root used for the revision run.
  pause
  exit /b 2
)
set PY=.venv\Scripts\python.exe
echo ============================================================
echo  Evaluator v3 smoke test (3 %% budgets, a few blocks; numbers are NOT results)
echo ============================================================
%PY% -c "import ortools" 2>nul || %PY% -m pip install ortools || goto :err
%PY% python\revision_runner_v3.py --quick --workers 4 || goto :err

echo.
echo Finished.
pause
exit /b 0
:err
echo.
echo Stopped with an error. See the messages above and results\...\logs\errors.log
pause
exit /b 1

@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo  1) Component ablation of ARC-MEO v5 (S1 90 blocks + S6 27 blocks, equal evaluations)
echo  2) Convergence traces for the paper figures
echo  Results: results\component_ablation  and  results\convergence
echo ============================================================
set OMP_NUM_THREADS=1
set OPENBLAS_NUM_THREADS=1
set MKL_NUM_THREADS=1
.venv\Scripts\python.exe -c "import matplotlib" 2>nul
if errorlevel 1 (
  echo [setup] installing matplotlib
  .venv\Scripts\python.exe -m pip install matplotlib || goto :err
)
.venv\Scripts\python.exe python\run_component_ablation.py --workers 8 || goto :err
.venv\Scripts\python.exe python\run_convergence.py --workers 8 || goto :err
echo.
echo Finished. Results: results\component_ablation and results\convergence
pause
exit /b 0
:err
echo.
echo *** Stopped with an error. See the logs folder. ***
pause
exit /b 1

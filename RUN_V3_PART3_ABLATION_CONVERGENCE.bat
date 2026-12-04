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
echo  Part 3: component ablation under v3 (+ convergence figures from Part-2 traces)
echo ============================================================
%PY% python\run_component_ablation_v3.py --workers 8 || goto :err
%PY% python\plot_convergence_v3.py results\revision_run_v3 results\convergence_v3 || goto :err
powershell -NoProfile -Command "Compress-Archive -Force -Path results\component_ablation_v3,results\convergence_v3 -DestinationPath results\v3_part3.zip" || goto :err
echo Output: results\v3_part3.zip

echo.
echo Finished.
pause
exit /b 0
:err
echo.
echo Stopped with an error. See the messages above and results\...\logs\errors.log
pause
exit /b 1

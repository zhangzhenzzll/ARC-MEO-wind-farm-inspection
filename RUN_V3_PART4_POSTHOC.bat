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
echo  Part 4: communication audit and wind / model-error robustness of the saved plans
echo  Optional first argument: energy-model error sigma, e.g.  RUN_V3_PART4_POSTHOC.bat 0.08
echo ============================================================
%PY% python\post_comm_audit_v3.py --run results\revision_run_v3 --workers 8 || goto :err
if "%~1"=="" (
  %PY% python\post_robustness_v3.py --run results\revision_run_v3 --workers 6 || goto :err
) else (
  %PY% python\post_robustness_v3.py --run results\revision_run_v3 --workers 6 --sigma 0 %~1 0.10 || goto :err
)
powershell -NoProfile -Command "Compress-Archive -Force -Path results\comm_audit_v3,results\robustness_v3 -DestinationPath results\v3_part4.zip" || goto :err
echo Output: results\v3_part4.zip

echo.
echo Finished.
pause
exit /b 0
:err
echo.
echo Stopped with an error. See the messages above and results\...\logs\errors.log
pause
exit /b 1

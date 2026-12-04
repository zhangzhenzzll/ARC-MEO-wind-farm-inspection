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
echo  Part 1: build every evaluator-v3 instance, exclusions, certificate, library timing
echo  (no optimiser; about 15-30 min; do not run other CPU-heavy programs)
echo ============================================================
%PY% python\revision_runner_v3.py --check --workers 8 || goto :err
powershell -NoProfile -Command "Compress-Archive -Force -Path results\revision_run_v3\instances_v3.csv,results\revision_run_v3\RUN_METADATA.json,config\evaluator_v3_manifest.json -DestinationPath results\V3_PART1_CHECK.zip" || goto :err
echo Output: results\V3_PART1_CHECK.zip

echo.
echo Finished.
pause
exit /b 0
:err
echo.
echo Stopped with an error. See the messages above and results\...\logs\errors.log
pause
exit /b 1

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
echo  Part 2: authoritative v3 run S1-S6 + S8 (+ S3 exact, S7 analysis); resume-safe
echo  Several hours with 8 workers. Sleep must be OFF; close MATLAB and other heavy programs.
echo ============================================================
%PY% python\revision_runner_v3.py --workers 8 --resume || goto :err
powershell -NoProfile -Command "Compress-Archive -Force -Path results\revision_run_v3 -DestinationPath results\revision_run_v3.zip" || goto :err
echo Output: results\revision_run_v3.zip

echo.
echo Finished.
pause
exit /b 0
:err
echo.
echo Stopped with an error. See the messages above and results\...\logs\errors.log
pause
exit /b 1

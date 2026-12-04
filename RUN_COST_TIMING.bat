@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo  Cost-library timing from an empty temporary cache (R2-4, R4-10)
echo  The cache folder and all experiment results are NOT touched.
echo ============================================================
set OMP_NUM_THREADS=1
set OPENBLAS_NUM_THREADS=1
set MKL_NUM_THREADS=1
.venv\Scripts\python.exe python\time_cost_libraries.py || goto :err
echo.
echo Finished. Results: results\cost_library_timing\summary.md and timing.csv
pause
exit /b 0
:err
echo *** Stopped with an error. See the screen output. ***
pause
exit /b 1

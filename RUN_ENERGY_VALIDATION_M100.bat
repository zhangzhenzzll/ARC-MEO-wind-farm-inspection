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
echo  Power-model validation with the DJI Matrice 100 flight data set (Rodrigues et al. 2021)
echo  Put the extracted data (flights.csv or the per-flight CSV files) in data\m100\
echo ============================================================
%PY% python\energy_model_validation.py --synthetic --out results\energy_model_validation_selftest || goto :err
%PY% python\energy_model_validation.py --m100 data\m100 || goto :err
powershell -NoProfile -Command "Compress-Archive -Force -Path results\energy_model_validation -DestinationPath results\energy_model_validation.zip" || goto :err
echo Output: results\energy_model_validation.zip

echo.
echo Finished.
pause
exit /b 0
:err
echo.
echo Stopped with an error. See the messages above and results\...\logs\errors.log
pause
exit /b 1

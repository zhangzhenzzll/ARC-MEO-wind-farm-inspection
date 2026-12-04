@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt
if errorlevel 1 (echo Install failed. Is Python 3.10+ installed and on PATH? & pause & exit /b 1)
echo Done.
pause

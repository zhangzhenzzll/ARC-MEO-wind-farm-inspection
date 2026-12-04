@echo off
setlocal
cd /d "%~dp0"

echo ================================================================
echo ARC-MEO: regenerate Fig. 5R and Fig. 14R from author-run data only
echo ================================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: .venv\Scripts\python.exe was not found.
    echo Put this BAT file in the same v1.1 root folder as RUN_ALL.bat.
    echo.
    pause
    exit /b 1
)

if not exist "REGENERATE_FIG05R_FIG14R_FROM_AUTHOR_DATA.py" (
    echo ERROR: REGENERATE_FIG05R_FIG14R_FROM_AUTHOR_DATA.py was not found.
    echo Put the Python script and this BAT file in the same folder.
    echo.
    pause
    exit /b 1
)

if not exist "results\python_author_run\external_validation\external_validation_runs.csv" (
    echo ERROR: the completed author-run results were not found.
    echo Expected: results\python_author_run
    echo.
    pause
    exit /b 1
)

echo Checking source hashes and regenerating the two figures...
echo This normally takes less than one minute.
echo.

".venv\Scripts\python.exe" "REGENERATE_FIG05R_FIG14R_FROM_AUTHOR_DATA.py" --results-dir "results\python_author_run"
set "EXIT_CODE=%ERRORLEVEL%"

echo.
if not "%EXIT_CODE%"=="0" goto :failed

echo ================================================================
echo COMPLETE: PASS_AUTHOR_DATA_ONLY
echo ================================================================
echo Output folder:
echo results\python_author_run\figures_author_regenerated
echo.

if exist "results\python_author_run\figures_author_regenerated" (
    start "" "results\python_author_run\figures_author_regenerated"
)

pause
exit /b 0

:failed
echo ================================================================
echo FAILED: exit code %EXIT_CODE%
echo No original result file or original figure was changed.
echo Please keep this window open to read the error.
echo ================================================================
echo.
pause
exit /b %EXIT_CODE%

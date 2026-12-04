@echo off
cd /d "%~dp0"
echo Optional counterfactual: battery event, monitoring only (no replanning).
set /p COMPORT=COM port of the Pixhawk 6C [COM5]: 
if "%COMPORT%"=="" set COMPORT=COM5
python hil_closed_loop.py --route route_LR156.json --connect serial://%COMPORT%:57600 --scenario B --run 1 --no-replan
pause

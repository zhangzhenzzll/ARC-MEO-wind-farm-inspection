@echo off
cd /d "%~dp0"
echo Amendment A3: repeats W and/or B as run 2 if run 1 did not finish (no events.json). Close QGroundControl first.
set /p COMPORT=COM port of the Pixhawk 6C [COM7]: 
if "%COMPORT%"=="" set COMPORT=COM7
if not exist runs\W_01\events.json if not exist runs\W_02\events.json python hil_closed_loop.py --route route_LR156.json --connect serial://%COMPORT%:57600 --scenario W --run 2
if not exist runs\B_01\events.json if not exist runs\B_02\events.json python hil_closed_loop.py --route route_LR156.json --connect serial://%COMPORT%:57600 --scenario B --run 2
python hil_analyze.py --route route_LR156.json --runs runs
echo All done. Output: runs folder.
pause

@echo off
cd /d "%~dp0"
echo Amendment A5: re-calibrated battery event (usable energy to 85 %%), scenario Bcal, run 1.
echo BEFORE starting: close QGroundControl, unplug the Pixhawk USB, wait 5 s, plug it in again and wait 30 s.
pause
set /p COMPORT=COM port of the Pixhawk 6C [COM7]: 
if "%COMPORT%"=="" set COMPORT=COM7
python hil_closed_loop.py --route route_LR156.json --connect serial://%COMPORT%:57600 --scenario Bcal --run 1
python hil_analyze.py --route route_LR156.json --runs runs
echo All done. Output: runs folder.
pause

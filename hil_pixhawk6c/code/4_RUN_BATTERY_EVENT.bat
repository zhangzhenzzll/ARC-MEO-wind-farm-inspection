@echo off
cd /d "%~dp0"
echo Close QGroundControl first (it locks the USB port).
set /p COMPORT=COM port of the Pixhawk 6C [COM5]: 
if "%COMPORT%"=="" set COMPORT=COM5
set /p RUN=Run number (1,2,3...): 
if "%RUN%"=="" set RUN=1
python hil_closed_loop.py --route route_LR156.json --connect serial://%COMPORT%:57600 --scenario B --run %RUN%
pause

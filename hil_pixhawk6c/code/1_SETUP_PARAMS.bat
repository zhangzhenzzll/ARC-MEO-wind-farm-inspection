@echo off
cd /d "%~dp0"
echo Close QGroundControl first (it locks the USB port).
set /p COMPORT=COM port of the Pixhawk 6C [COM5]: 
if "%COMPORT%"=="" set COMPORT=COM5
python hil_closed_loop.py --route route_LR156.json --connect serial://%COMPORT%:57600 --setup
echo Wait ~20 s for the reboot before starting a run.
pause

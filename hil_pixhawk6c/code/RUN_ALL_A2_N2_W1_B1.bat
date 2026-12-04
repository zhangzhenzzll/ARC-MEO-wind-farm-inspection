@echo off
cd /d "%~dp0"
echo Amendment A2 runs: N2, W1, B1 one after another (about 30 min each). Close QGroundControl first.
echo A run that already has runs\X_0n\events.json is skipped.
set /p COMPORT=COM port of the Pixhawk 6C [COM7]: 
if "%COMPORT%"=="" set COMPORT=COM7
if not exist runs\N_02\events.json python hil_closed_loop.py --route route_LR156.json --connect serial://%COMPORT%:57600 --scenario N --run 2
timeout /t 15 /nobreak
if not exist runs\W_01\events.json python hil_closed_loop.py --route route_LR156.json --connect serial://%COMPORT%:57600 --scenario W --run 1
timeout /t 15 /nobreak
if not exist runs\B_01\events.json python hil_closed_loop.py --route route_LR156.json --connect serial://%COMPORT%:57600 --scenario B --run 1
python hil_analyze.py --route route_LR156.json --runs runs
echo All done. Output: runs folder.
pause

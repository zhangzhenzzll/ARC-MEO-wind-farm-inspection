@echo off
cd /d "%~dp0"
echo Offline software test (no Pixhawk needed, virtual time, about 1-2 min per scenario).
python tests\test_mock_sih.py --route route_LR156.json --scenario N --out runs_mock
python tests\test_mock_sih.py --route route_LR156.json --scenario B --out runs_mock
python hil_analyze.py --route route_LR156.json --runs runs_mock
pause

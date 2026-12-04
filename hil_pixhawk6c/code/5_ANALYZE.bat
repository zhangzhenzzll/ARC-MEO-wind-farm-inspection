@echo off
cd /d "%~dp0"
python hil_analyze.py --route route_LR156.json --runs runs
echo Results: runs\hil_summary.csv, runs\hil_table.tex, runs\Fig_HIL_*.pdf
pause

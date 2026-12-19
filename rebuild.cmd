@echo off
setlocal
cd /d "%~dp0"
if not exist data mkdir data
if not exist reports mkdir reports
python -m pip install -r requirements.txt --target vendor || goto problem
call npm.cmd --prefix web ci --no-fund --no-audit || goto problem
call build.cmd || goto problem
python -X utf8 scripts\fetch.py || goto problem
python -X utf8 -m flow.prepare || goto problem
python -X utf8 -m flow.street || goto problem
python -X utf8 -m flow.model || goto problem
python -X utf8 -m flow.sim || goto problem
python -X utf8 -m flow.study || goto problem
python -X utf8 -m flow.holdout || goto problem
python -X utf8 -m flow.road_study || goto problem
call npm.cmd --prefix web run build || goto problem
python -X utf8 -m flow.showcase || goto problem
call tests\verify.cmd || goto problem
python -X utf8 -m flow.verify_showcase || goto problem
echo CityFlow build and verification complete.
exit /b 0
:problem
echo Failed. Review the error above.
exit /b 1

@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv || exit /b 1
)
.venv\Scripts\python.exe -m pip install -r requirements.txt || exit /b 1
.venv\Scripts\python.exe manage.py migrate || exit /b 1
.venv\Scripts\python.exe manage.py seed_demo --accounts || exit /b 1
.venv\Scripts\python.exe manage.py check || exit /b 1
echo Setup finished. Run start.bat to launch.

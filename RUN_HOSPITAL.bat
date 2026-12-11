@echo off
cd /d "%~dp0"
if not exist "venv\Scripts\python.exe" (
  echo Creating virtual environment...
  py -3 -m venv venv
  if errorlevel 1 python -m venv venv
  if errorlevel 1 (echo Could not create venv. Install Python 3.10+ and try again.& pause & exit /b 1)
)
"venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (echo Dependency installation failed. Check internet connection.& pause & exit /b 1)
start "SmartCare Browser" http://127.0.0.1:5000
"venv\Scripts\python.exe" app.py
pause

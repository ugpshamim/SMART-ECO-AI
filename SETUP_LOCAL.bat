@echo off
setlocal
cd /d "%~dp0"
echo SMART ECO AI - one-time local setup
 echo This installs Python packages. Internet is needed for the first setup.
py -3.11 --version >nul 2>&1
if errorlevel 1 (
  echo Python 3.11 was not found. Install Python 3.11 from python.org and tick "Add Python to PATH".
  pause
  exit /b 1
)
py -3.11 -m venv venv
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Package install failed. Check internet and the error above, then run this file again.
  pause
  exit /b 1
)
echo Setup finished. Next, double-click START_SMART_ECO_AI.bat
pause

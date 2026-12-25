@echo off
setlocal
cd /d "%~dp0"
if not exist "venv\Scripts\python.exe" (
  echo First run SETUP_LOCAL.bat to install packages.
  pause
  exit /b 1
)
start "SMART ECO AI Backend" cmd /k "cd /d %~dp0 && venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000"
start "SMART ECO AI Website" cmd /k "cd /d %~dp0 && venv\Scripts\python.exe -m http.server 5500"
timeout /t 4 >nul
start http://127.0.0.1:5500
 echo Website opening. Keep both command windows open while using the app.
echo On this computer use Upload or camera from localhost. AI runs locally.
pause

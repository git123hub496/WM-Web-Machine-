@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3 launcher was not found. Install Python 3.10+ and try again.
  pause
  exit /b 1
)
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
start "" http://127.0.0.1:8765
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
pause

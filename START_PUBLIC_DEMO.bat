@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".env" (
  echo Copy .env.example to .env and configure APP_PASSWORD and SESSION_SECRET first.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv
  .venv\Scripts\python.exe -m pip install -r requirements.txt
)
echo Starting PDF Mind AI locally...
start "PDF Mind AI" cmd /k "cd /d "%~dp0" && .venv\Scripts\python.exe run.py"
echo After the local app starts, open another CMD window and run:
echo cloudflared tunnel --url http://127.0.0.1:8000
echo Share only the generated HTTPS URL with the professor.
pause

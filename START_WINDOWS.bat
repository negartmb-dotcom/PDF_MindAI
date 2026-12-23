@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Creating Python virtual environment...
  py -3 -m venv .venv
  if errorlevel 1 goto failed
)
if not exist ".venv\.packages_installed" (
  echo Installing Python packages; internet is required for this first step...
  "%PY%" -m pip install --upgrade pip
  if errorlevel 1 goto failed
  "%PY%" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
  type nul > ".venv\.packages_installed"
)
where ollama >nul 2>nul
if errorlevel 1 (
  echo Ollama is not installed.
  echo 1. Install Ollama from https://ollama.com/download
  echo 2. Reopen Windows or VS Code after installation.
  echo 3. Run INSTALL_OLLAMA_MODEL.bat once.
  pause
  exit /b 1
)
ollama list >nul 2>nul
if errorlevel 1 (
  echo Ollama is installed but its local service is not responding.
  echo Start the Ollama application from the Windows Start Menu, then retry.
  pause
  exit /b 1
)
ollama list | findstr /I "qwen2.5:3b" >nul
if errorlevel 1 (
  echo The required model qwen2.5:3b is not installed yet.
  echo Run INSTALL_OLLAMA_MODEL.bat once, then start this file again.
  pause
  exit /b 1
)
if not exist ".env" (
  copy ".env.example" ".env" >nul
)
echo.
echo PDF Mind AI is starting. Open http://127.0.0.1:8000
"%PY%" run.py
pause
exit /b 0
:failed
echo Setup failed. Read GUIDE_FA.md for troubleshooting.
pause
exit /b 1

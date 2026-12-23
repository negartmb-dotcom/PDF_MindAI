@echo off
setlocal
cd /d "%~dp0"
where ollama >nul 2>nul
if errorlevel 1 (
  echo Ollama is not installed or is not in PATH.
  echo Install it from https://ollama.com/download and reopen this window.
  pause
  exit /b 1
)
echo Downloading the local AI model qwen2.5:3b...
echo This is a one-time download and may take several minutes.
ollama pull qwen2.5:3b
if errorlevel 1 (
  echo Model download failed. Check your internet connection and try again.
  pause
  exit /b 1
)
echo.
echo Model installed successfully.
pause

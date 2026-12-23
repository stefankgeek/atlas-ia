@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv_pipeline\Scripts\python.exe" (
  echo Lance INSTALLER_DISTRIBUE.bat en premier.
  pause
  exit /b 1
)
".venv_pipeline\Scripts\python.exe" -m atlas.gguf
pause

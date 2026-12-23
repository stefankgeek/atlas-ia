@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Lance INSTALLER.bat avant de preparer les tests.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m atlas.sandbox
pause

@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv_neural\Scripts\python.exe" (
  echo Lance INSTALLER_NEURONAL.bat en premier.
  pause
  exit /b 1
)
echo Ferme Atlas avant de preparer les poids neuraux.
echo Ce telechargement est distinct des poids quantifies Ollama et peut etre volumineux.
".venv_neural\Scripts\python.exe" -m atlas.neural_runtime prepare
pause

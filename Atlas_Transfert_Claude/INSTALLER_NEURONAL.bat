@echo off
setlocal
cd /d "%~dp0"
echo ======================================================
echo    ATLAS - Environnement neuronal optionnel LoRA
echo ======================================================
echo Necessite Python 3.12 64 bits, GPU NVIDIA compatible CUDA
echo et plusieurs Go de disque. Ne remplace pas Ollama.
echo Pour choisir CUDA selon le pilote : https://pytorch.org/get-started/locally/
echo.
where py >nul 2>nul
if errorlevel 1 (
  set "PYTHON=python"
) else (
  set "PYTHON=py -3.12"
)
%PYTHON% -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,12) else 1)" >nul 2>nul
if errorlevel 1 (
  echo Installe Python 3.12 depuis https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
if not exist ".venv_neural\Scripts\python.exe" (
  %PYTHON% -m venv .venv_neural
  if errorlevel 1 goto failed
)
echo 1. CUDA 12.8 - pilote compatible, GPU recent
echo 2. CUDA 12.6 - pilote compatible
choice /C 12 /N /M "Choisir les roues PyTorch officielles [1/2] : "
if errorlevel 2 (
  set "CUDA=cu126"
) else (
  set "CUDA=cu128"
)
echo Telechargement PyTorch CUDA (plusieurs Go possibles)...
".venv_neural\Scripts\python.exe" -m pip install "torch>=2.7.1,<3" --index-url https://download.pytorch.org/whl/%CUDA%
if errorlevel 1 goto failed
".venv_neural\Scripts\python.exe" -m pip install -r requirements-neural.txt
if errorlevel 1 goto failed
echo.
echo Verification CUDA...
".venv_neural\Scripts\python.exe" -m atlas.neural_runtime probe
echo Si available est true, lance PREPARER_NEURONAL.bat.
pause
exit /b
:failed
echo Installation neuronale incomplete. Atlas avec Ollama et la memoire reste utilisable.
pause
exit /b 1

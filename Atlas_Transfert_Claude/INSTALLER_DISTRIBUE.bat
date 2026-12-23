@echo off
setlocal
cd /d "%~dp0"
echo Atlas-MoE v0.6 - environnement de partition neuronale EXPERIMENTAL
echo Python 3.12 64 bits requis/recommande. Installation sur chaque PC participant et coordinateur.
where py >nul 2>nul
if errorlevel 1 (set "PYTHON=python") else (set "PYTHON=py -3.12")
%PYTHON% -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,12) else 1)"
if errorlevel 1 goto failed
if not exist ".venv_pipeline\Scripts\python.exe" (
  %PYTHON% -m venv .venv_pipeline
  if errorlevel 1 goto failed
)
echo 1. NVIDIA CUDA 12.8
echo 2. NVIDIA CUDA 12.6
echo 3. CPU (pas de CUDA, plus lent)
choice /C 123 /N /M "Choix [1/2/3] : "
if errorlevel 3 (set "WHEEL=cpu") else if errorlevel 2 (set "WHEEL=cu126") else (set "WHEEL=cu128")
".venv_pipeline\Scripts\python.exe" -m pip install "torch>=2.7.1,<3" --index-url https://download.pytorch.org/whl/%WHEEL%
if errorlevel 1 goto failed
".venv_pipeline\Scripts\python.exe" -m pip install -r requirements-pipeline.txt
if errorlevel 1 goto failed
".venv_pipeline\Scripts\python.exe" -m unittest discover -s tests -p test_pipeline_neural.py -v
if errorlevel 1 goto failed
echo Installation et test miniature termines. Voir GUIDE_DISTRIBUE.md.
pause
exit /b
:failed
echo Installation ou test non valide. Consulte le journal ci-dessus. Ne lance pas le grand modele avant correction.
pause
exit /b 1

@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv_pipeline\Scripts\python.exe" (
  echo Lance INSTALLER_DISTRIBUE.bat en premier.
  pause
  exit /b 1
)
echo ATLAS-NATIF - poids independants initialises sans modele telecharge
echo 1. Entrainer un petit modele depuis un corpus local
echo 2. Chat de test du checkpoint natif
choice /C 12 /N /M "Choix : "
if errorlevel 2 goto chat
set /p "CORPUS=Chemin du dossier corpus UTF-8 TXT/JSONL : "
if "%CORPUS%"=="" exit /b 1
".venv_pipeline\Scripts\python.exe" -m atlas.native --corpus "%CORPUS%" --profile tiny --steps 100
goto end
:chat
".venv_pipeline\Scripts\python.exe" -m atlas.native --chat
:end
pause

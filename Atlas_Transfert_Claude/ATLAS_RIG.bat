@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv_pipeline\Scripts\python.exe" (
  echo Lance INSTALLER_DISTRIBUE.bat en premier.
  pause
  exit /b 1
)
echo Atlas Rig - un noeud TLS par GPU/CPU
echo 1. Configurer ce rig
echo 2. Inventaire GPU/CPU/RAM
echo 3. Afficher le plan du rig
echo 4. Demarrer le rig (inscription locale facultative)
echo 5. Importer les identites d'un rig distant sur ce coordinateur
echo 6. Etat du rig
choice /C 123456 /N /M "Choix : "
set "N=%errorlevel%"
if "%N%"=="1" set "OP=configure"
if "%N%"=="2" set "OP=inventory"
if "%N%"=="3" set "OP=plan"
if "%N%"=="4" set "OP=start --register-local"
if "%N%"=="5" set "OP=import"
if "%N%"=="6" set "OP=status"
".venv_pipeline\Scripts\python.exe" -m atlas.rig %OP%
pause

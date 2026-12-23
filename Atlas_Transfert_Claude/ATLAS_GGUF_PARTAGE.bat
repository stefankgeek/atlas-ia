@echo off
setlocal
cd /d "%~dp0"
echo Atlas GGUF - meme modele partage sur PC et telephones via tunnels SSH
echo Prototype isole uniquement. RPC experimental et non securise sans tunnel;
echo meme via SSH, utiliser uniquement des appareils approuves et des donnees non sensibles.
if not exist ".venv\Scripts\python.exe" (
  echo Lance INSTALLER.bat.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m atlas.gguf --ask-rpc --split layer
pause

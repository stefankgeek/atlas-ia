@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv_pipeline\Scripts\python.exe" (
  echo Lance INSTALLER_DISTRIBUE.bat d'abord.
  pause
  exit /b 1
)
set /p "BASE=Modele [mini / light / medium / large / moe / max / native] (moe) : "
if "%BASE%"=="" set "BASE=moe"
set /p "IP=Adresse IPv4 privee de ce PC (LAN ou VPN) : "
if "%IP%"=="" set "IP=127.0.0.1"
set /p "DEVICE=Appareil [auto / cpu / cuda:0] (auto) : "
if "%DEVICE%"=="" set "DEVICE=auto"
".venv_pipeline\Scripts\python.exe" -m atlas.pipeline node --base "%BASE%" --bind "%IP%" --device "%DEVICE%"
pause

@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv_pipeline\Scripts\python.exe" (
  echo Installe d'abord INSTALLER_DISTRIBUE.bat
  pause
  exit /b 1
)
set /p "BASE=Modele [mini / light / medium / large / moe / max / native] (mini conseille pour test) : "
if "%BASE%"=="" set "BASE=mini"
set /p "DTYPE=Precision [bf16 / fp32 / int4] (bf16) : "
if "%DTYPE%"=="" set "DTYPE=bf16"
".venv_pipeline\Scripts\python.exe" -m atlas.pipeline auto --base "%BASE%" --dtype "%DTYPE%"
pause

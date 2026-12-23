@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv_pipeline\Scripts\python.exe" (
  echo Lance INSTALLER_DISTRIBUE.bat d'abord.
  pause
  exit /b 1
)
echo 1. Preparer les poids complets (une copie par PC)
echo 2. Inscrire un PC avec son identifiant et son secret
echo 3. Calculer le plan de repartition
echo 4. Activer le modele partage dans Atlas (laisser ouvert)
echo 5. Chat partage dans la console
echo 6. Exporter les corrections approuvees
echo 7. Entrainer le modele partage
choice /C 1234567 /N /M "Choix : "
set "N=%errorlevel%"
if "%N%"=="1" set "OP=prepare"
if "%N%"=="2" set "OP=register"
if "%N%"=="3" set "OP=plan"
if "%N%"=="4" set "OP=serve"
if "%N%"=="5" set "OP=chat"
if "%N%"=="6" set "OP=export"
if "%N%"=="7" set "OP=train"
set /p "BASE=Modele [mini / light / medium / large / moe / max] (moe) : "
if "%BASE%"=="" set "BASE=moe"
set /p "DTYPE=Precision [bf16 / fp32 / int4] (bf16) : "
if "%DTYPE%"=="" set "DTYPE=bf16"
".venv_pipeline\Scripts\python.exe" -m atlas.pipeline %OP% --base "%BASE%" --dtype "%DTYPE%"
pause

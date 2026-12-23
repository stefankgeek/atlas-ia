@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Lance d'abord INSTALLER.bat.
  pause
  exit /b 1
)
rem Bloc unique : la mise a jour peut remplacer ce fichier pendant son execution.
(
  echo ===================================================
  echo          ATLAS IA LOCAL - Mise a jour GitHub
  echo ===================================================
  echo Ferme Atlas avant de continuer.
  echo.
  ".venv\Scripts\python.exe" -m atlas.updater apply
  pause
  exit /b
)

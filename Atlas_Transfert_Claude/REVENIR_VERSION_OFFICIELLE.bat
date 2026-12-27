@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Lance d'abord INSTALLER.bat.
  pause
  exit /b 1
)
rem Bloc unique : le retour en arriere peut remplacer ce fichier pendant son execution.
(
  echo ===================================================
  echo          ATLAS IA LOCAL - Revenir a la version officielle
  echo ===================================================
  echo A utiliser si une version modifiee d'Atlas ne marche plus.
  echo Ferme Atlas avant de continuer.
  echo.
  ".venv\Scripts\python.exe" -m atlas.updater officielle
  pause
  exit /b
)

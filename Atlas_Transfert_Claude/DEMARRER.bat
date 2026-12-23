@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Lance d'abord INSTALLER.bat.
  pause
  exit /b 1
)
rem Fenetre de bureau Atlas-IA.exe (v0.8.3+) : utilisee par defaut. "DEMARRER.bat /console" garde l'ancien mode.
if exist "Atlas-IA.exe" if /i not "%~1"=="/console" (
  start "" "%~dp0Atlas-IA.exe"
  exit /b
)
rem Tout le reste est un seul bloc : cmd le lit en entier avant de l'executer.
rem Une mise a jour peut donc remplacer ce fichier sans casser le lancement en cours.
(
  echo Recherche d'une mise a jour d'Atlas sur GitHub...
  ".venv\Scripts\python.exe" -m atlas.updater demarrage
  echo.
  echo Demarrage d'Atlas IA Local...
  echo Laisse cette fenetre ouverte.
  ".venv\Scripts\python.exe" lancer.py
  if errorlevel 1 (
    echo Atlas a rencontre une erreur. Consulte les messages ci-dessus.
    pause
  )
  exit /b
)

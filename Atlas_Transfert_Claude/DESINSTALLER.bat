@echo off
setlocal
cd /d "%~dp0"
echo ===================================================
echo        ATLAS IA LOCAL - Desinstallation (dossier)
echo ===================================================
echo Si Atlas a ete installe avec Atlas-IA-Setup.exe, utilise plutot
echo Parametres ^> Applications ^> Atlas IA ^> Desinstaller.
echo.
echo Ferme Atlas avant de continuer.
choice /C ON /N /M "Supprimer les environnements Python d'Atlas (.venv) ? [O/N] "
if errorlevel 2 exit /b 0
for %%D in (.venv .venv_pipeline .venv_neural) do if exist "%%D" rmdir /s /q "%%D"
for /d /r %%D in (__pycache__) do if exist "%%D" rmdir /s /q "%%D"
echo Environnements supprimes.
echo.
echo Tes donnees personnelles (memoire, coffre, modeles, reglages) sont dans :
echo   %LOCALAPPDATA%\Atlas IA Local
echo   %LOCALAPPDATA%\Atlas IA Worker
echo   %USERPROFILE%\.atlas-mobile
echo Par defaut elles sont CONSERVEES. Les modeles Ollama ne sont jamais touches.
choice /C NO /N /M "Supprimer DEFINITIVEMENT ces donnees ? [N=garder / O=supprimer] "
if errorlevel 2 (
  if exist "%LOCALAPPDATA%\Atlas IA Local" rmdir /s /q "%LOCALAPPDATA%\Atlas IA Local"
  if exist "%LOCALAPPDATA%\Atlas IA Worker" rmdir /s /q "%LOCALAPPDATA%\Atlas IA Worker"
  if exist "%USERPROFILE%\.atlas-mobile" rmdir /s /q "%USERPROFILE%\.atlas-mobile"
  echo Donnees supprimees.
) else (
  echo Donnees conservees.
)
echo.
echo Il reste a supprimer ce dossier a la main : %~dp0
echo Le sous-dossier _backups contient tes sauvegardes : garde-le si besoin.
pause

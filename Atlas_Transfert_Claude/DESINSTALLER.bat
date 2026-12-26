@echo off
setlocal
cd /d "%~dp0"
echo ===================================================
echo        ATLAS IA LOCAL - Desinstallation (dossier)
echo ===================================================
echo Si Atlas a ete installe avec Atlas-IA-Setup.exe, utilise plutot
echo Parametres ^> Applications ^> Atlas IA ^> Desinstaller.
echo.
set "PLAN=%TEMP%\atlas-desinstallation.json"
set "RESULTAT=%TEMP%\atlas-desinstallation.ini"
del "%PLAN%" "%RESULTAT%" >nul 2>nul
if not exist ".venv\Scripts\python.exe" goto simple
echo La fenetre de desinstallation s'ouvre : choisis quoi garder, exporter ou supprimer.
".venv\Scripts\python.exe" -B -m atlas.uninstall choisir --plan "%PLAN%"
if errorlevel 3 goto simple
if errorlevel 2 (
  echo Annule : rien n'a ete supprime.
  pause
  exit /b 0
)
if errorlevel 1 goto simple
".venv\Scripts\python.exe" -B -m atlas.uninstall executer --plan "%PLAN%" --resultat "%RESULTAT%"
if errorlevel 1 (
  echo La desinstallation s'est arretee. Le programme Atlas reste en place.
  pause
  exit /b 1
)
set "PYTHON_FIN="
for /f "usebackq tokens=1,* delims==" %%A in ("%RESULTAT%") do if "%%A"=="python" set "PYTHON_FIN=%%B"
call :environnements
if not defined PYTHON_FIN goto python_ok
rem Code 1618 : Windows termine deja une autre installation. Attendre, puis reessayer (5 minutes au plus).
set /a ESSAIS=0
:python_retrait
cmd /c "%PYTHON_FIN%"
if not "%ERRORLEVEL%"=="1618" goto python_ok
set /a ESSAIS+=1
if %ESSAIS% GEQ 20 (echo Windows est occupe : retire Python dans les Parametres de Windows. & goto python_ok)
timeout /t 15 /nobreak >nul
goto python_retrait
:python_ok
del "%PLAN%" "%RESULTAT%" >nul 2>nul
goto fin
:simple
echo La fenetre de desinstallation ne peut pas s'ouvrir : questions simples.
echo Ferme Atlas avant de continuer.
choice /C ON /N /M "Supprimer les environnements Python d'Atlas (.venv) ? [O/N] "
if errorlevel 2 exit /b 0
call :environnements
echo.
echo Tes donnees personnelles (discussions, memoire, projets, apprentissage, reglages) sont dans :
echo   %LOCALAPPDATA%\Atlas IA Local
echo   %LOCALAPPDATA%\Atlas IA Worker
echo   %USERPROFILE%\.atlas-mobile
echo Par defaut elles sont CONSERVEES. Ollama, Docker, WSL, Python et les modeles restent en place.
choice /C NO /N /M "Supprimer DEFINITIVEMENT ces donnees ? [N=garder / O=supprimer] "
if errorlevel 2 (
  for %%D in ("%LOCALAPPDATA%\Atlas IA Local" "%LOCALAPPDATA%\Atlas IA Worker" "%USERPROFILE%\.atlas-mobile" "%LOCALAPPDATA%\fr.atlas.ia.local") do if exist %%D rmdir /s /q %%D
  echo Donnees supprimees.
) else (
  echo Donnees conservees.
)
:fin
echo.
echo Il reste a supprimer ce dossier a la main : %~dp0
echo S'il contient encore _backups ou .env, ce sont tes sauvegardes et tes cles, que tu as gardees.
pause
exit /b 0
:environnements
for %%D in (.venv .venv_pipeline .venv_neural .venv_ancien .venv_neural_ancien) do if exist "%%D" rmdir /s /q "%%D"
for /d /r %%D in (__pycache__) do if exist "%%D" rmdir /s /q "%%D"
echo Environnements Python supprimes.
exit /b 0

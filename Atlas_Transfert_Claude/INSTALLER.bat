@echo off
setlocal
cd /d "%~dp0"
set "AUTO="
if /i "%~1"=="/auto" set "AUTO=1"
echo.
echo ===================================================
echo             ATLAS IA LOCAL - Installation
echo ===================================================
echo.
where py >nul 2>nul
if errorlevel 1 (
  set "PYTHON=python"
) else (
  set "PYTHON=py -3"
)
%PYTHON% -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 call :install_python
%PYTHON% -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 ou plus recent est necessaire.
  echo Installe Python 3.12 depuis https://www.python.org/downloads/windows/
  echo Coche Add Python to PATH, puis relance ce fichier.
  start "" "https://www.python.org/downloads/windows/"
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Creation de l'environnement Python local...
  %PYTHON% -m venv .venv
  if errorlevel 1 goto failed
)
echo Installation des modules : recherche web, PDF, Word, Excel, PowerPoint, images...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo ATTENTION : installation des modules incomplets.
  echo Atlas peut demarrer mais la recherche web ou les PDF peuvent etre indisponibles.
  echo Verifie la connexion Internet et relance INSTALLER.bat.
)
echo.
echo Verification des composants...
".venv\Scripts\python.exe" -m unittest discover -s tests -v
if errorlevel 1 goto failed
echo.
echo Installation Python terminee.
if not defined AUTO (
  echo.
  echo Preparation automatique : PyTorch adapte au materiel, veille web, modele Atlas.
  ".venv\Scripts\python.exe" -m atlas.setup_auto installer --neuronal --modele
)
echo Si Ollama ou le modele manquent encore, Atlas propose "Tout installer" a son ouverture.
echo.
if defined AUTO exit /b 0
choice /C ON /N /M "Demarrer Atlas maintenant ? [O/N]"
if errorlevel 2 exit /b 0
call DEMARRER.bat
exit /b
:failed
echo.
echo Echec de l'installation ou des tests. Lis les erreurs ci-dessus.
pause
exit /b 1
:install_python
rem Installation de Python 3.12 pour l'utilisateur courant : winget si present, sinon installateur officiel de python.org.
echo Python 3.10+ est introuvable.
if not defined AUTO (
  choice /C ON /N /M "Installer Python 3.12 automatiquement (environ 25 Mo) ? [O/N] "
  if errorlevel 2 exit /b 1
)
where winget >nul 2>nul
if not errorlevel 1 (
  winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
  call :find_python
  if defined PYFOUND (
    call :note_python winget
    exit /b 0
  )
)
echo Telechargement direct de Python 3.12 depuis python.org...
set "PYSETUP=%TEMP%\python-3.12.10-amd64.exe"
curl.exe -fL --retry 3 -o "%PYSETUP%" "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"
if errorlevel 1 exit /b 1
rem Signature Windows valide et editeur Python Software Foundation, sinon rien n'est lance.
powershell -NoProfile -Command "$s=Get-AuthenticodeSignature -LiteralPath $env:PYSETUP; if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'Python Software Foundation'){exit 1}"
if errorlevel 1 (
  echo Signature de l'installateur de Python invalide : fichier supprime.
  del "%PYSETUP%" >nul 2>nul
  exit /b 1
)
"%PYSETUP%" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1
del "%PYSETUP%" >nul 2>nul
call :find_python
if defined PYFOUND call :note_python python.org
exit /b 0
:note_python
rem Atlas note qu'il a installe Python lui-meme : une desinstallation complete pourra le retirer.
if not exist "%LOCALAPPDATA%\Atlas IA Local" mkdir "%LOCALAPPDATA%\Atlas IA Local"
> "%LOCALAPPDATA%\Atlas IA Local\python_installe_par_atlas.txt" echo %~1
exit /b 0
:find_python
set "PYFOUND="
if exist "%LOCALAPPDATA%\Programs\Python\Launcher\py.exe" (
  set "PYTHON="%LOCALAPPDATA%\Programs\Python\Launcher\py.exe" -3"
  set "PYFOUND=1"
) else if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
  set "PYTHON="%LOCALAPPDATA%\Programs\Python\Python312\python.exe""
  set "PYFOUND=1"
)
exit /b 0

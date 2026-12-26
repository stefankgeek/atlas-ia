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
rem Python 3.12 : la dictee vocale et PyTorch pour les cartes AMD n'existent pas pour les versions plus recentes.
set "PYTHON=py -3.12"
call :is_312
if errorlevel 1 set "PYTHON=python"
call :is_312
if errorlevel 1 call :find_python
call :is_312
if errorlevel 1 call :install_python
call :is_312
if errorlevel 1 (
  echo Python 3.12 n'a pas pu etre installe : Atlas utilise le Python deja present, la dictee peut manquer.
  set "PYTHON=py -3"
  where py >nul 2>nul
  if errorlevel 1 set "PYTHON=python"
)
%PYTHON% -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 ou plus recent est necessaire.
  echo Installe Python 3.12 depuis https://www.python.org/downloads/windows/
  echo Coche Add Python to PATH, puis relance ce fichier.
  start "" "https://www.python.org/downloads/windows/"
  if not defined AUTO pause
  exit /b 1
)
rem Un ancien .venv fait avec un autre Python est refait. Il est mis de cote, et remis si la suite echoue.
if exist ".venv_ancien" rmdir /s /q ".venv_ancien"
set "ANCIEN="
if not exist ".venv\Scripts\python.exe" goto create_venv
%PYTHON% -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,12) else 1)" >nul 2>nul
if errorlevel 1 goto create_venv
".venv\Scripts\python.exe" -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,12) else 1)" >nul 2>nul
if not errorlevel 1 goto create_venv
echo L'environnement Python d'Atlas utilise une autre version : Atlas le refait avec Python 3.12.
move /y ".venv" ".venv_ancien" >nul 2>nul
if exist ".venv_ancien\Scripts\python.exe" (
  set "ANCIEN=1"
) else (
  echo Atlas est ouvert : ferme-le, puis relance cette installation pour passer a Python 3.12.
)
:create_venv
if not exist ".venv\Scripts\python.exe" (
  echo Creation de l'environnement Python local...
  %PYTHON% -m venv .venv
  if errorlevel 1 goto failed
)
echo Installation des modules : recherche web, PDF, Word, Excel, PowerPoint, images...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  if defined ANCIEN goto failed
  echo ATTENTION : installation des modules incomplets.
  echo Atlas peut demarrer mais la recherche web ou les PDF peuvent etre indisponibles.
  echo Verifie la connexion Internet et relance INSTALLER.bat.
)
echo.
echo Verification de l'essentiel : demarrage, protection, memoire, mises a jour...
".venv\Scripts\python.exe" -m atlas.verification
if errorlevel 1 goto failed
if exist ".venv_ancien" rmdir /s /q ".venv_ancien"
set "ANCIEN="
echo.
echo Installation Python terminee.
if not defined AUTO (
  echo.
  echo Preparation automatique : PyTorch, modele Atlas, dictee, navigateur, 7-Zip, KiCad, Tailscale, WSL 2 et Docker.
  echo Plus de 15 Go en tout. Windows demandera plusieurs fois ton autorisation.
  choice /C ON /N /M "Tout installer maintenant ? N = seulement PyTorch et le modele. [O/N] "
  if errorlevel 2 (
    ".venv\Scripts\python.exe" -m atlas.setup_auto installer --neuronal --modele
  ) else (
    ".venv\Scripts\python.exe" -m atlas.setup_auto installer --neuronal --modele --outils --docker --kicad --telephone
  )
)
echo Si Ollama ou le modele manquent encore, Atlas propose "Tout installer" a son ouverture.
echo.
if defined AUTO exit /b 0
choice /C ON /N /M "Demarrer Atlas maintenant ? [O/N]"
if errorlevel 2 exit /b 0
call DEMARRER.bat
exit /b
:failed
if defined ANCIEN if exist ".venv_ancien\Scripts\python.exe" (
  rmdir /s /q ".venv" >nul 2>nul
  if not exist ".venv" move /y ".venv_ancien" ".venv" >nul 2>nul
  echo L'ancien environnement Python d'Atlas est remis en place.
)
echo.
echo Echec de l'installation ou de la verification. Lis les erreurs ci-dessus.
if not defined AUTO pause
exit /b 1
:is_312
%PYTHON% -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,12) else 1)" >nul 2>nul
exit /b %ERRORLEVEL%
:install_python
rem Installation de Python 3.12 pour l'utilisateur courant : winget si present, sinon installateur officiel de python.org.
echo Python 3.12 est introuvable.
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
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
  set "PYTHON="%LOCALAPPDATA%\Programs\Python\Python312\python.exe""
  set "PYFOUND=1"
)
exit /b 0

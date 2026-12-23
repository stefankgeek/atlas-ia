@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Lance INSTALLER.bat sur ce PC avant de demarrer un noeud.
  pause
  exit /b 1
)
echo Lance Atlas sur ce PC et installe un modele, puis FERME Atlas avant le mode noeud.
echo Le noeud ne lance pas de commandes a distance : inference IA, et entrainement LoRA si tu l'autorises.
echo Pour entrainer : INSTALLER_NEURONAL.bat puis PREPARER_NEURONAL.bat sur CE PC, avec les memes poids que le maitre.
echo Ne partage l'identifiant, le secret et l'empreinte qu'avec ton PC maitre.
".venv\Scripts\python.exe" -m atlas.worker --interactive
pause

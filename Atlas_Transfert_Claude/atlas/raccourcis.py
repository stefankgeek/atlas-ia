"""Réparation des raccourcis Windows d'Atlas (Bureau et menu Démarrer).

Les premières versions créaient un raccourci « Atlas IA » qui lançait DEMARRER.bat avec une
icône générique de Windows. Les mises à jour faites depuis Atlas ne touchent pas aux raccourcis :
au démarrage, Atlas les fait donc pointer vers Atlas-IA.exe, avec son icône « A. ».

Seuls les raccourcis qui visent un fichier du dossier d'Atlas sont modifiés. Rien n'est créé ni
supprimé. Sous Linux, macOS ou Android, la fonction ne fait rien.
"""
import json
import os
import subprocess
from pathlib import Path

EXE = "Atlas-IA.exe"
LANCEUR = "DEMARRER.bat"

# Liste les raccourcis du Bureau et du menu Démarrer de l'utilisateur, en JSON.
_LISTER = r"""
$ErrorActionPreference = 'SilentlyContinue'
$sh = New-Object -ComObject WScript.Shell
$dirs = @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))
$out = @()
foreach ($d in $dirs) {
  if (-not $d -or -not (Test-Path -LiteralPath $d)) { continue }
  foreach ($f in Get-ChildItem -LiteralPath $d -Filter *.lnk -Recurse -Depth 2) {
    $l = $sh.CreateShortcut($f.FullName)
    $out += [pscustomobject]@{ path = $f.FullName; target = $l.TargetPath; arguments = $l.Arguments; icon = $l.IconLocation }
  }
}
ConvertTo-Json -InputObject @($out) -Compress
"""

# Applique les corrections reçues en JSON par la variable d'environnement ATLAS_RACCOURCIS.
_APPLIQUER = r"""
$ErrorActionPreference = 'Stop'
$sh = New-Object -ComObject WScript.Shell
foreach ($c in (ConvertFrom-Json $env:ATLAS_RACCOURCIS)) {
  $l = $sh.CreateShortcut($c.path)
  $l.TargetPath = $c.target
  $l.WorkingDirectory = $c.workdir
  $l.IconLocation = $c.icon
  $l.Save()
}
"""


def _dans(path, app_dir):
    try:
        return Path(path).resolve().parent == Path(app_dir).resolve()
    except (OSError, ValueError):
        return False


def corrections(raccourcis, app_dir):
    """Calcule les raccourcis à corriger (fonction pure, testée sur toutes les plateformes).

    raccourcis : liste de {path, target, arguments, icon} lus sur le PC.
    """
    app_dir = Path(app_dir)
    exe = app_dir / EXE
    icone = f"{exe},0"
    a_faire = []
    for r in raccourcis or []:
        cible = str(r.get("target") or "")
        if not cible or not _dans(cible, app_dir):
            continue
        nom = Path(cible).name.lower()
        args = str(r.get("arguments") or "").strip()
        if nom == LANCEUR.lower() and not args:
            nouvelle = str(exe)  # ancien raccourci principal : on lance la fenêtre Atlas
        elif nom in (LANCEUR.lower(), EXE.lower()):
            nouvelle = cible  # mode console ou raccourci déjà correct : seule l'icône compte
        else:
            continue  # METTRE_A_JOUR.bat, INSTALLER.bat… gardent leur icône
        if nouvelle == cible and str(r.get("icon") or "").strip().lower() == icone.lower():
            continue
        a_faire.append({"path": r["path"], "target": nouvelle, "workdir": str(app_dir), "icon": icone})
    return a_faire


def _powershell(script, env=None, timeout=30):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    # Sans cela, PowerShell répond dans l'encodage de la console (cp850) : un chemin accentué devient illisible.
    script = "try { [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false) } catch { }\n" + script
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env, creationflags=flags)


def reparer(app_dir=None, log=None):
    """Corrige les raccourcis d'Atlas sous Windows. Renvoie le nombre de raccourcis modifiés."""
    if os.name != "nt":
        return 0
    app_dir = Path(app_dir or Path(__file__).resolve().parent.parent)
    if not (app_dir / EXE).exists():
        return 0
    try:
        res = _powershell(_LISTER)
        lus = json.loads(res.stdout or "[]")
        if isinstance(lus, dict):
            lus = [lus]
        a_faire = corrections(lus, app_dir)
        if not a_faire:
            return 0
        env = dict(os.environ, ATLAS_RACCOURCIS=json.dumps(a_faire))
        if _powershell(_APPLIQUER, env=env).returncode != 0:
            return 0
        # Demande à Windows de rafraîchir ses icônes (sinon l'ancienne peut rester en cache).
        subprocess.run(["ie4uinit.exe", "-show"], capture_output=True, timeout=15,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if log:
            log(f"Raccourcis Atlas réparés : {len(a_faire)}")
        return len(a_faire)
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0

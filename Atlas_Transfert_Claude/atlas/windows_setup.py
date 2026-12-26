"""Installations Windows sans intervention (v0.22.0) : téléchargements directs, WSL 2, Docker Desktop, reprise après redémarrage.

Rien ne part sans l'accord donné dans « Tout installer ». Restent à la personne, parce que Windows ou l'éditeur l'exigent :
- la fenêtre « Autoriser cette application à modifier votre appareil ? » (contrôle de compte, UAC) pour WSL et Docker ;
- le contrat de Docker, affiché par Docker Desktop à son premier lancement ;
- l'activation de la virtualisation dans le BIOS/UEFI, si elle est coupée (aucun logiciel ne peut le faire depuis Windows).

Chaque installateur téléchargé est vérifié avant d'être lancé : signature Windows valide et éditeur attendu.
"""
import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

from .tls import refused

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Adresses officielles des installateurs, et éditeur qui doit avoir signé le fichier.
INSTALLERS = {
    "ollama": {"url": "https://ollama.com/download/OllamaSetup.exe", "file": "OllamaSetup.exe", "signer": "Ollama",
               "args": ["/VERYSILENT", "/NORESTART", "/SUPPRESSMSGBOXES", "/SP-"], "admin": False},
    "docker": {"url": "https://desktop.docker.com/win/main/amd64/Docker%20Desktop%20Installer.exe",
               "file": "DockerDesktopInstaller.exe", "signer": "Docker",
               # Sans --accept-license : Docker Desktop affiche son contrat au premier lancement, la personne l'accepte elle-même.
               "args": ["install", "--quiet", "--backend=wsl-2"], "admin": True},
    # v0.35.0 : KiCad pour l'Atelier PCB. Version figée : c'est celle avec laquelle les circuits modèles sont essayés.
    "kicad": {"url": "https://github.com/KiCad/kicad-source-mirror/releases/download/10.0.9/kicad-10.0.9-x86_64.exe", "file": "kicad-10.0.9-x86_64.exe", "signer": "KiCad",
              "args": ["/allusers", "/S"], "admin": True},          # en silence, KiCad refuse de deviner : code 666660 sans /allusers
    # v0.40.0 : accès par téléphone. La personne se connecte elle-même à son compte Tailscale ensuite.
    "tailscale": {"url": "https://pkgs.tailscale.com/stable/tailscale-setup-latest-amd64.msi", "file": "tailscale-setup-amd64.msi", "signer": "Tailscale",
                  "args": ["/quiet", "/norestart", "TS_NOLAUNCH=1"], "admin": True},
}
REBOOT_CODES = (3010, 1641)          # « réussi, redémarrage nécessaire »
CERTIFICATE = ("Windows ne reconnaît pas le certificat de sécurité du site. Vérifie la date et l'heure du PC, puis réessaie. "
               "Un antivirus ou un réseau d'entreprise peut aussi en être la cause.")
UAC_REFUSED = 1223                   # la personne a répondu « Non » à la fenêtre d'autorisation


def powershell(script, timeout=60):
    """Lance un court script PowerShell et renvoie (code, sortie). Code -1 si PowerShell manque."""
    # Lancé depuis PowerShell 7, Atlas hérite de ses modules : le PowerShell de Windows ne trouverait plus Get-AuthenticodeSignature.
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
    try:
        p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
                           capture_output=True, timeout=timeout, creationflags=NO_WINDOW, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return -1, ""
    raw = p.stdout or b""
    for enc in ("utf-8", "oem", "cp850", "latin-1"):
        try:
            return p.returncode, raw.decode(enc).strip()
        except (UnicodeDecodeError, LookupError):
            continue
    return p.returncode, raw.decode("latin-1", "replace").strip()


def _quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def download(key, folder, log=print, opener=None):
    """Télécharge l'installateur officiel dans ``folder`` en notant la progression. Renvoie son chemin, ou None."""
    spec = INSTALLERS[key]
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target, part = folder / spec["file"], folder / (spec["file"] + ".part")
    log(f"Téléchargement direct depuis {spec['url'].split('/')[2]}…")
    try:
        req = urllib.request.Request(spec["url"], headers={"User-Agent": "Atlas-installateur"})
        with (opener or urllib.request.urlopen)(req, timeout=60) as r, part.open("wb") as out:
            total, done, last = int(r.headers.get("Content-Length") or 0), 0, -10
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                pct = int(done * 100 / total) if total else 0
                if total and pct >= last + 10:
                    last = pct
                    log(f"{spec['file']} : {pct} % ({done // (1 << 20)} Mo sur {total // (1 << 20)} Mo)")
        part.replace(target)
    except OSError as exc:
        log(f"Téléchargement impossible : {CERTIFICATE if refused(exc) else exc}")
        try:
            part.unlink()
        except OSError:
            pass
        return None
    return target


def signed_by(path, signer):
    """Vrai si Windows juge la signature du fichier valide et qu'elle vient de l'éditeur attendu."""
    if os.name != "nt":
        return False
    code, out = powershell("$s=Get-AuthenticodeSignature -LiteralPath " + _quote(path)
                           + "; @{status=[string]$s.Status; subject=[string]$s.SignerCertificate.Subject} | ConvertTo-Json -Compress")
    try:
        info = json.loads(out)
    except ValueError:
        return False
    return code == 0 and info.get("status") == "Valid" and signer.lower() in str(info.get("subject", "")).lower()


def run_installer(path, args, admin, log=print, timeout=3600):
    """Lance un installateur. ``admin`` : Windows affiche sa fenêtre d'autorisation. Renvoie le code de sortie (None si impossible)."""
    if not admin:
        log("> " + Path(path).name + " " + " ".join(args))
        try:
            return subprocess.run([str(path), *args], timeout=timeout, creationflags=NO_WINDOW).returncode
        except (OSError, subprocess.TimeoutExpired) as exc:
            log(f"Installateur interrompu : {exc}")
            return None
    log("Windows va te demander l'autorisation (fenêtre « Autoriser cette application à apporter des modifications ? ») : réponds Oui.")
    arglist = ",".join(_quote(a) for a in args) or "@()"
    code, out = powershell(f"try {{ $p=Start-Process -FilePath {_quote(path)} -ArgumentList {arglist} -Verb RunAs -Wait -PassThru; "
                           "exit $p.ExitCode } catch { exit 1223 }", timeout=timeout)
    if code == UAC_REFUSED:
        log("Autorisation refusée dans la fenêtre de Windows : rien n'a été installé. Relance « Tout installer » pour réessayer.")
    return None if code == -1 else code


def install_from_web(key, folder, log=print):
    """Téléchargement direct, vérification de la signature, installation silencieuse. Renvoie (réussi, redémarrage_nécessaire)."""
    spec = INSTALLERS[key]
    path = download(key, folder, log)
    if not path:
        return False, False
    if not signed_by(path, spec["signer"]):
        log(f"Signature de {path.name} invalide ou d'un autre éditeur que « {spec['signer']} » : fichier supprimé, rien n'est lancé.")
        try:
            path.unlink()
        except OSError:
            pass
        return False, False
    log(f"Signature vérifiée : {spec['signer']}.")
    if path.suffix == ".msi":
        msiexec = str(Path(os.getenv("SystemRoot", r"C:\Windows")) / "System32" / "msiexec.exe")
        code = run_installer(msiexec, ["/i", f'"{path}"', *spec["args"]], spec["admin"], log)       # guillemets : le chemin peut contenir une espace
    else:
        code = run_installer(path, spec["args"], spec["admin"], log)
    try:
        path.unlink()                       # l'installateur ne sert plus : place libérée
    except OSError:
        pass
    if code in REBOOT_CODES:
        log("Installation réussie. Windows doit redémarrer pour la terminer.")
        return True, True
    if code == 0:
        return True, False
    log(f"L'installateur s'est arrêté (code {code}).")
    return False, False


# ---------------------------------------------------------------------------- virtualisation et WSL 2
def virtualization():
    """État de la virtualisation : {'hypervisor': bool, 'firmware': bool|None}. Sous un autre système : tout à None."""
    if os.name != "nt":
        return {"hypervisor": None, "firmware": None}
    code, out = powershell("$c=Get-CimInstance Win32_ComputerSystem; $p=Get-CimInstance Win32_Processor | Select-Object -First 1; "
                           "@{hypervisor=[bool]$c.HypervisorPresent; firmware=$p.VirtualizationFirmwareEnabled} | ConvertTo-Json -Compress")
    try:
        info = json.loads(out)
    except ValueError:
        return {"hypervisor": None, "firmware": None}
    fw = info.get("firmware")
    return {"hypervisor": bool(info.get("hypervisor")), "firmware": None if fw is None else bool(fw)}


def virtualization_blocked(v=None):
    """Vrai seulement si Windows dit clairement que la virtualisation est coupée dans le BIOS."""
    v = v or virtualization()
    return v.get("hypervisor") is False and v.get("firmware") is False


def wsl_ready():
    """Vrai si WSL 2 répond (``wsl --status``). None hors Windows."""
    if os.name != "nt":
        return None
    exe = shutil.which("wsl") or str(Path(os.getenv("SystemRoot", r"C:\Windows")) / "System32" / "wsl.exe")
    try:
        p = subprocess.run([exe, "--status"], capture_output=True, timeout=30, creationflags=NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return p.returncode == 0


def install_wsl(log=print):
    """Active WSL 2 sans distribution (Docker apporte la sienne). Renvoie (réussi, redémarrage_nécessaire)."""
    log("Activation de WSL 2 (le sous-système Linux de Windows, dont Docker a besoin)…")
    exe = str(Path(os.getenv("SystemRoot", r"C:\Windows")) / "System32" / "wsl.exe")
    code = run_installer(exe, ["--install", "--no-distribution"], True, log, timeout=1800)
    if code in (0, *REBOOT_CODES):
        log("WSL 2 est activé. Windows doit redémarrer pour le terminer.")
        return True, True
    return False, False


# ---------------------------------------------------------------------------- Docker Desktop
def docker_desktop():
    """Chemin de « Docker Desktop.exe » s'il est installé."""
    for root in (os.getenv("ProgramFiles"), r"C:\Program Files"):
        if root:
            p = Path(root) / "Docker" / "Docker" / "Docker Desktop.exe"
            if p.is_file():
                return p
    return None


def install_docker(folder, log=print):
    """winget si présent, sinon téléchargement direct. Renvoie (réussi, redémarrage_nécessaire)."""
    if docker_desktop():
        log("Docker Desktop est déjà installé.")
        return True, False
    if shutil.which("winget"):
        log("Installation de Docker Desktop avec winget (environ 600 Mo)…")
        from .setup_auto import _run
        _run(["winget", "install", "-e", "--id", "Docker.DockerDesktop", "--accept-package-agreements",
              "--accept-source-agreements"], log, timeout=3600)
        if docker_desktop():
            return True, True        # Docker demande presque toujours de se reconnecter ou de redémarrer
        log("winget n'a pas terminé : essai par téléchargement direct.")
    ok, reboot = install_from_web("docker", folder, log)
    ok = ok and bool(docker_desktop() or reboot)
    return ok, (reboot or ok)


def start_docker(ready, log=print, wait=300, sleep=time.sleep):
    """Lance Docker Desktop et attend que son moteur réponde (``ready()``), jusqu'à ``wait`` secondes."""
    if ready():
        return True
    exe = docker_desktop()
    if not exe:
        log("Docker Desktop n'est pas installé.")
        return False
    log("Démarrage de Docker Desktop… À son premier lancement, il affiche son contrat d'utilisation : lis-le et accepte-le "
        "pour qu'il démarre (gratuit pour un usage personnel).")
    try:
        subprocess.Popen([str(exe)], creationflags=NO_WINDOW)
    except OSError as exc:
        log(f"Lancement impossible : {exc}")
        return False
    end, said = time.monotonic() + wait, 0
    while time.monotonic() < end:
        if ready():
            log("Docker répond.")
            return True
        said += 1
        if said % 12 == 0:
            log("Docker démarre encore (son premier démarrage peut prendre quelques minutes)…")
        sleep(5)
    log("Docker ne répond toujours pas. S'il affiche une fenêtre (contrat, WSL, virtualisation), suis-la, puis appuie sur « Revérifier ».")
    return False


# ---------------------------------------------------------------------------- redémarrage et reprise
def relaunch_after_reboot(app_dir, enable=True):
    """Relance Atlas une fois après le prochain redémarrage (clé RunOnce de l'utilisateur). Vrai si c'est fait."""
    if os.name != "nt":
        return False
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", 0, winreg.KEY_SET_VALUE)
        with key:
            if not enable:
                try:
                    winreg.DeleteValue(key, "AtlasRepriseInstallation")
                except OSError:
                    pass
                return True
            exe = Path(app_dir) / "Atlas-IA.exe"
            if not exe.is_file():
                return False
            winreg.SetValueEx(key, "AtlasRepriseInstallation", 0, winreg.REG_SZ, f'"{exe}"')
        return True
    except (OSError, ImportError):
        return False


def reboot(delay=60, cancel=False):
    """Redémarre Windows dans ``delay`` secondes (annulable), ou annule un redémarrage prévu."""
    if os.name != "nt":
        raise ValueError("Redémarrage automatique disponible seulement sous Windows.")
    cmd = ["shutdown", "/a"] if cancel else ["shutdown", "/r", "/t", str(int(delay)), "/c",
                                             "Atlas : redémarrage pour terminer l'installation. Enregistre ton travail."]
    return subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW).returncode == 0

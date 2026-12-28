"""Préparation automatique d'Atlas : installation, autodiagnostic et réparation.

Utilisé à trois endroits :
- par l'installeur Windows (``python -m atlas.setup_auto installer --neuronal --evolutive --modele``) ;
- par INSTALLER.bat (réparation manuelle) ;
- par le serveur au démarrage (``Setup``) : diagnostic visible dans l'interface, réparations en un clic
  et réparations légères automatiques si le propriétaire les a choisies à l'installation.

Règles :
- rien n'est téléchargé sans un choix explicite (case de l'installeur, bouton « Réparer », ou
  ``auto_repair`` choisi à l'installation) ; le modèle de langage (plusieurs Go) demande toujours
  une confirmation avec sa taille ;
- PyTorch est choisi selon le matériel réellement détecté : CUDA avec un GPU NVIDIA, ROCm avec une carte AMD
  compatible (v0.9.9 : RX 7000/9000 sous Windows, RX 6800 et plus sous Linux), sinon CPU ;
- aucun résultat n'est inventé : chaque vérification rapporte ce qui a été mesuré.
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv("LOCALAPPDATA", Path.home() / ".local/share")) / "Atlas IA Local"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
AMD_DRIVERS = "https://www.amd.com/fr/support/download/drivers.html"
NVIDIA_DRIVERS = "https://www.nvidia.com/fr-fr/drivers/"
TORCH_SPEC = "torch>=2.7.1,<3"
TORCH_INDEX = {"cuda": "https://download.pytorch.org/whl/cu128", "cpu": "https://download.pytorch.org/whl/cpu"}
# Modules Python que l'installation de base doit fournir (nom d'import -> rôle).
LIBS = {"ddgs": "recherche web", "pypdf": "lecture PDF", "psutil": "Guardian (mesures matérielles)",
        "cryptography": "certificats des nœuds", "docx": "documents Word", "openpyxl": "classeurs Excel",
        "pptx": "présentations PowerPoint", "reportlab": "création de PDF", "xlrd": "anciens classeurs Excel", "numpy": "petits réseaux du mini-datacenter", "PIL": "images", "pypdfium2": "miniatures des fichiers"}
# Modules d'entraînement (LoRA) attendus à côté de PyTorch dans .venv_neural.
LORA = ("transformers", "accelerate", "peft", "huggingface_hub", "safetensors")
# Veille de départ, uniquement si aucun thème n'a encore été choisi : documentation publique.
LEARNING_START = {"enabled": True,
                  "topics": ["Bibliothèque standard Python", "Référence JavaScript MDN", "apprentissage automatique"],
                  "domains": ["docs.python.org", "developer.mozilla.org", "fr.wikipedia.org"],
                  "interval_minutes": 60, "pages_per_cycle": 6}


# ---------------------------------------------------------------------------- matériel
_CARDS = []


def video_controllers():
    """Cartes graphiques déclarées à Windows (toutes marques). Liste vide ailleurs ou en cas d'échec."""
    if os.name != "nt":
        return []
    if _CARDS:
        return list(_CARDS[0])
    cmd = ["powershell", "-NoProfile", "-NonInteractive", "-Command",
           "Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,DriverDate | ConvertTo-Json -Compress"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=15, creationflags=NO_WINDOW).stdout.strip()
        rows = json.loads(out) if out else []
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    rows = rows if isinstance(rows, list) else [rows]
    result = []
    for r in rows:
        name = str(r.get("Name") or "").strip()
        if not name:
            continue
        low = name.lower()
        vendor = "nvidia" if "nvidia" in low else "amd" if ("amd" in low or "radeon" in low) else "intel" if "intel" in low else "autre"
        result.append({"name": name, "vendor": vendor, "driver": str(r.get("DriverVersion") or "")})
    _CARDS[:] = [result]
    return result


def detect(hw=None):
    """Profil matériel utilisé pour choisir PyTorch et le modèle. ``hw`` : sortie de resources.hardware()."""
    if hw is None:
        from .resources import hardware
        hw = hardware()
    cards = hw.get("cards")
    if cards is None:
        cards = video_controllers()
    from .gpu import torch_profile
    nvidia = bool(hw.get("gpu"))
    others = [c for c in cards if c["vendor"] != "nvidia"]
    torch = torch_profile(hw)
    notes = []
    if torch == "cpu":
        notes.append("Pas de carte compatible PyTorch (NVIDIA CUDA ou AMD ROCm) : PyTorch est installé en version CPU. "
                     "La croissance neuronale (DNGE/ANRE) et l'entraînement fonctionnent sur le processeur, plus lentement.")
    for g in hw.get("gpu_other", []):
        if g.get("vendor") == "amd" and g.get("support"):
            notes.append(f"{g['name']} : {g['support']['chat']} {g['support']['training']}")
    if any(c["vendor"] == "amd" for c in others) or any(g.get("vendor") == "amd" for g in hw.get("gpu_other", [])):
        notes.append("Garde le pilote AMD Adrenalin à jour (installe-le toi-même) : " + AMD_DRIVERS)
    return {"nvidia": nvidia, "torch": torch, "cards": cards, "ram": hw.get("ram", 0),
            "ram_free": hw.get("ram_free", 0), "cores": hw.get("cores", 1), "notes": notes}


# ---------------------------------------------------------------------------- environnements Python
def venv_python(name):
    return APP / name / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def base_python():
    """Interpréteur de base (hors venv) pour créer .venv_neural."""
    return getattr(sys, "_base_executable", None) or sys.executable


def missing_libs(python=None):
    if python is None:
        return [n for n in LIBS if importlib.util.find_spec(n) is None]
    code = "import importlib.util,json;print(json.dumps([n for n in %r if importlib.util.find_spec(n) is None]))" % list(LIBS)
    try:
        out = subprocess.run([str(python), "-c", code], capture_output=True, text=True, errors="replace", timeout=60, creationflags=NO_WINDOW)
        return json.loads(out.stdout.strip() or "[]")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return list(LIBS)


def torch_status(python=None):
    """Version de PyTorch dans l'environnement neuronal, ou None s'il est absent."""
    if python is None:
        from .evolutive.guardian import worker_python   # même interpréteur que les workers DNGE/ANRE
        python = worker_python()
    py = Path(python)
    if not py.is_file():
        return None
    # torch.cuda est aussi l'interface des cartes AMD avec PyTorch ROCm : torch.version.hip les distingue.
    code = ("import importlib.util,json,sys,torch;print(json.dumps({'version':torch.__version__,'cuda':bool(torch.cuda.is_available()),"
            "'hip':getattr(torch.version,'hip',None),'python':'%d.%d'%sys.version_info[:2],"
            "'missing':[n for n in " + repr(LORA) + " if importlib.util.find_spec(n) is None]}))")
    try:
        out = subprocess.run([str(py), "-c", code], capture_output=True, text=True, errors="replace", timeout=180, creationflags=NO_WINDOW)
        return json.loads(out.stdout.strip().splitlines()[-1]) if out.returncode == 0 and out.stdout.strip() else None
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


def torch_command(python, profile):
    """Commande(s) pip d'installation de PyTorch. ROCm Windows : roues officielles AMD (SDK puis torch)."""
    from . import gpu
    pip = [str(python), "-m", "pip", "install", "--disable-pip-version-check"]
    if profile == "rocm-win":
        return [pip + ["--no-cache-dir", *gpu.ROCM_WINDOWS_SDK], pip + ["--no-cache-dir", *gpu.ROCM_WINDOWS_TORCH]]
    index = gpu.ROCM_LINUX_INDEX if profile == "rocm" else TORCH_INDEX[profile]
    return [pip + [TORCH_SPEC, "--index-url", index]]


def python_version(python):
    try:
        out = subprocess.run([str(python), "-c", "import sys;print('%d.%d'%sys.version_info[:2])"], capture_output=True,
                             text=True, errors="replace", timeout=30, creationflags=NO_WINDOW).stdout.strip()
        return out
    except (OSError, subprocess.TimeoutExpired):
        return ""


TORCH_SIZE = {"cuda": "environ 2,5 Go", "rocm": "environ 3 Go", "rocm-win": "environ 3 Go", "cpu": "environ 200 Mo"}
TORCH_LABEL = {"cuda": "CUDA (NVIDIA)", "rocm": "ROCm (AMD, Linux)", "rocm-win": "ROCm (AMD, Windows)", "cpu": "CPU"}


def _run(cmd, log, timeout=3600):
    log("> " + " ".join(str(c) for c in cmd))
    try:
        proc = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace", creationflags=NO_WINDOW, cwd=str(APP))
    except OSError as exc:
        log(f"Commande impossible : {exc}")
        return False
    start = time.monotonic()
    for line in proc.stdout:
        line = line.rstrip()
        if line:
            log(line[:300])
        if time.monotonic() - start > timeout:
            proc.kill()
            log("Délai dépassé.")
            return False
    return proc.wait() == 0


def install_libs(log=print):
    req = APP / "requirements.txt"
    return _run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-r", req], log)


def install_neural(profile=None, log=print):
    """Crée .venv_neural et y installe PyTorch adapté (CUDA, ROCm ou CPU) ; True si torch est importable ensuite."""
    profile = profile or detect()["torch"]
    if profile == "rocm-win" and python_version(base_python()) != "3.12":
        log("PyTorch ROCm pour Windows exige Python 3.12 (Python " + (python_version(base_python()) or "?")
            + " trouvé) : installation de la version CPU. Installe Python 3.12 puis clique sur Réparer pour utiliser la carte AMD.")
        profile = "cpu"
    py = venv_python(".venv_neural")
    if py.is_file() and python_version(py) != python_version(base_python()):
        # Atlas est passé à une autre version de Python : l'ancien environnement garderait des modules incompatibles.
        log("L'environnement d'entraînement utilise une autre version de Python : Atlas le refait.")
        old = APP / ".venv_neural_ancien"
        shutil.rmtree(old, ignore_errors=True)
        try:
            os.replace(APP / ".venv_neural", old)
        except OSError as exc:
            log(f"Il est utilisé en ce moment ({exc}) : ferme Atlas, puis relance l'installeur.")
            return False
        done = False
        try:
            done = install_neural(profile, log)
        finally:
            if done:
                shutil.rmtree(old, ignore_errors=True)
            else:                                  # hors ligne, par exemple : l'ancien reste utilisable
                shutil.rmtree(APP / ".venv_neural", ignore_errors=True)
                if not (APP / ".venv_neural").exists():
                    os.replace(old, APP / ".venv_neural")
        return done
    created = not py.is_file()
    if created:
        log("Création de l'environnement neuronal .venv_neural…")
        if not _run([base_python(), "-m", "venv", APP / ".venv_neural"], log, timeout=600):
            return False
    if not created and profile != "cpu":
        current = torch_status(py)
        if current and not current.get("cuda"):
            # PyTorch CPU déjà présent : pip le croirait « satisfait » et ne poserait pas la version GPU.
            log("Remplacement de PyTorch CPU par la version adaptée à la carte graphique…")
            _run([py, "-m", "pip", "uninstall", "-y", "torch", "torchvision", "torchaudio"], log, timeout=900)
    log(f"Téléchargement de PyTorch {TORCH_LABEL[profile]} ({TORCH_SIZE[profile]})…")
    if not all(_run(cmd, log) for cmd in torch_command(py, profile)):
        if created:   # pas d'environnement vide : les workers garderaient sinon un Python sans PyTorch
            shutil.rmtree(APP / ".venv_neural", ignore_errors=True)
        log("PyTorch n'a pas pu être téléchargé : vérifie la connexion Internet puis clique sur Réparer.")
        return False
    _run([py, "-m", "pip", "install", "--disable-pip-version-check", "psutil>=5.9,<8"], log, timeout=900)
    # Modules LoRA : v0.10.0, aussi en mode CPU (entraînement lent avec la mémoire) ; un échec ne bloque pas DNGE/ANRE.
    # bitsandbytes (LoRA 4 bits) n'existe ni pour ROCm Windows ni pour le CPU : Atlas y entraîne en 16/32 bits.
    req = [l.strip() for l in (APP / "requirements-neural.txt").read_text(encoding="utf-8").splitlines()
           if l.strip() and not l.lstrip().startswith("#")]
    if profile in ("rocm-win", "cpu"):
        req = [r for r in req if not r.lower().startswith("bitsandbytes")]
    _run([py, "-m", "pip", "install", "--disable-pip-version-check", *req], log)
    status = torch_status(py)
    log("PyTorch prêt : " + json.dumps(status) if status else "PyTorch reste introuvable après installation.")
    if status and status.get("missing"):
        log("Modules d'entraînement encore absents : " + ", ".join(status["missing"]) + ".")
    return bool(status) and not status.get("missing")


# ---------------------------------------------------------------------------- Ollama et modèle
INSTALLED = "logiciels_installes.json"   # ce qu'Atlas a ajouté lui-même (absent avant), pour une désinstallation complète


def record_installed(data_dir, key, method="", item=None):
    """Note qu'Atlas a installé ``key`` (absent avant) : {"ollama": {"date", "methode"}, "modeles": [...], "images": [...]}.

    Les listes (modèles, images) gardent chaque nom une fois. Une erreur d'écriture n'interrompt jamais l'installation."""
    try:
        path = Path(data_dir) / INSTALLED
        data = read_json(path, {})
        if item is not None:
            rows = [x for x in data.get(key, []) if x != item]
            data[key] = rows + [item]
        elif key not in data:                 # la première installation fait foi
            data[key] = {"date": time.strftime("%Y-%m-%dT%H:%M:%S"), "methode": method}
        write_json(path, data)
    except Exception:
        pass


def forget_installed(data_dir, key, item):
    """Élément supprimé : s'il revient par un autre programme, il ne doit plus passer pour un ajout d'Atlas."""
    try:
        path = Path(data_dir) / INSTALLED
        data = read_json(path, {})
        if item in data.get(key, []):
            data[key] = [x for x in data[key] if x != item]
            write_json(path, data)
    except Exception:
        pass


def adopt_python_marker(data_dir):
    """INSTALLER.bat laisse « python_installe_par_atlas.txt » (méthode) quand il a installé Python : on le reporte ici."""
    marker = Path(data_dir) / "python_installe_par_atlas.txt"
    try:
        method = marker.read_text(encoding="utf-8", errors="replace").strip() or "inconnue"
    except OSError:
        return
    record_installed(data_dir, "python", method)
    try:
        marker.unlink()
    except OSError:
        pass


def install_ollama(log=print, folder=None):
    """winget si présent, sinon téléchargement direct de l'installateur officiel (signature vérifiée)."""
    from .ollama import executable
    if executable():
        return True
    if os.name != "nt":
        log("Ollama introuvable. Sous Linux : curl -fsSL https://ollama.com/install.sh | sh, puis relance Atlas.")
        return False
    data_dir = Path(folder).parent if folder else DATA
    if shutil.which("winget"):
        log("Installation d'Ollama avec winget…")
        _run(["winget", "install", "-e", "--id", "Ollama.Ollama", "--scope", "user",
              "--accept-package-agreements", "--accept-source-agreements"], log, timeout=1800)
        if executable():
            record_installed(data_dir, "ollama", "winget")
            return True
        log("winget n'a pas terminé : essai par téléchargement direct.")
    from .windows_setup import install_from_web
    install_from_web("ollama", folder or DATA / "telechargements", log)
    if executable():
        record_installed(data_dir, "ollama", "téléchargement direct")
    return bool(executable())


def choose_model(hw=None):
    from .brain_config import BRAINS, recommended_brain
    if hw is None:
        from .resources import hardware
        hw = hardware()
    key = recommended_brain(hw)
    return key, BRAINS[key]


def confirm(text, title="Atlas IA"):
    """Une seule question oui/non. Boîte Windows si possible, sinon console."""
    if os.name == "nt":
        try:
            import ctypes
            return ctypes.windll.user32.MessageBoxW(None, text, title, 0x04 | 0x20 | 0x40000) == 6   # Oui/Non, premier plan
        except Exception:
            pass
    try:
        return input(text + " [o/N] ").strip().lower() in ("o", "oui", "y", "yes")
    except EOFError:
        return False


def suggested_vision(hw=None, reserve=0, data_dir=None):
    """Modèle de vision à installer sur ce PC : ({"name", "gb", "size"}, "") ou (None, raison). ``reserve`` : Go promis à l'autre IA."""
    try:
        from .gpu import load
        from .model_catalog import disk_free, ollama_folder
        from .vision import affordable
        if hw is None:
            from .resources import hardware
            hw = hardware()
        return affordable(hw, disk_free(ollama_folder()) - reserve * 1.12, cpu_only=load(data_dir or DATA)["device"] == "cpu")
    except Exception as exc:
        return None, f"Choix impossible : {exc}"


def install_model(key=None, ask=True, log=print):
    """Installe une IA générale adaptée au PC ; alias Atlas seulement sur demande explicite."""
    from .brain_config import BRAINS, IDENTITY
    from .ollama import executable, environment, request, OllamaError
    from .model_catalog import disk_free, local_rows, ollama_folder, select
    from .resources import hardware
    exe = executable()
    if not exe:
        log("Ollama absent : modèle non installé.")
        return False
    if key is not None and key not in BRAINS:
        log("Variante Atlas inconnue.")
        return False
    child = None
    try:
        # L'accord (y compris pour la vision proposée ensuite) précède tout démarrage
        # ou téléchargement. Un moteur indisponible ne doit jamais masquer un refus.
        alias = ""
        if key is not None:
            b = BRAINS[key]
            base, alias, size = b["ollama"], b["alias"], b["gb"]
        else:
            row = select(local_rows(hardware(), set(), disk_free(ollama_folder())), "general")
            base, size = (row["name"], row["gb"]) if row else ("", 0)
        name = alias or base
        eyes = suggested_vision(reserve=size)[0]
        also = (f"\n\nAu premier démarrage, Atlas pourra proposer aussi {eyes['name']} (environ {eyes['size']}), pour les images."
                if eyes else "")
        offer = f"{name} (environ {size} Go)" if name else "une IA locale compatible dès que les ressources le permettront"
        if ask and not confirm(f"Atlas va utiliser ou télécharger {offer}, selon la mémoire et l'espace disque de ce PC.{also}\n\nContinuer ?"):
            log("Téléchargement refusé : tu pourras choisir une IA dans le catalogue plus tard.")
            install_model.refused = True
            return False
        try:
            with request("/api/version", timeout=2):
                pass
        except OllamaError:
            child = subprocess.Popen([exe, "serve"], env=environment(DATA), stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
            for _ in range(60):
                time.sleep(1)
                try:
                    with request("/api/version", timeout=2):
                        break
                except OllamaError:
                    continue
            else:
                log("Ollama n'a pas démarré.")
                return False
        def installed_names():
            with request("/api/tags", timeout=15) as r:
                return {m.get("name") for m in json.load(r).get("models", []) if m.get("name")}
        names = installed_names()
        if key is not None:
            if alias in names:
                log(alias + " est déjà installé.")
                return True
        else:
            from .vision import NAMES
            from .uncensored import is_uncensored
            # Réutilise une IA générale existante, sans télécharger inutilement une copie renommée.
            for name in sorted(names):
                if is_uncensored(name) or name in NAMES:
                    continue
                try:
                    with request("/api/show", {"model": name}, timeout=10) as r:
                        caps = json.load(r).get("capabilities") or []
                except (OllamaError, OSError, ValueError):
                    continue
                if "completion" in caps and "vision" not in caps:
                    log(name + " est déjà installée et servira d'IA locale.")
                    return True
            if not base:
                log("Aucune IA générale adaptée à la mémoire et à l'espace disque. Le guide pourra réessayer.")
                return False
        if base not in names:
            log(f"Téléchargement de {base}…")
            last = -10
            with request("/api/pull", {"model": base, "stream": True}, timeout=300) as r:
                for line in r:
                    data = json.loads(line)
                    if data.get("error"):
                        raise OllamaError(data["error"])
                    total = data.get("total") or 0
                    pct = int(data.get("completed", 0) * 100 / total) if total else 0
                    if pct >= last + 10:
                        last = pct
                        log(f"{data.get('status', '')} {pct} %")
            if base not in installed_names():
                raise OllamaError("Le téléchargement n'a pas été confirmé par Ollama.")
            record_installed(DATA, "modeles", item=base)
        if alias:
            with request("/api/create", {"model": alias, "from": base, "system": IDENTITY, "stream": False},
                         timeout=300) as r:
                body = json.load(r)
            if body.get("error"):
                raise OllamaError(body["error"])
            if alias not in installed_names():
                raise OllamaError("Création de l'alias non confirmée par Ollama.")
        log(name + " prêt.")
        return True
    except (OllamaError, OSError, ValueError) as exc:
        log(f"Installation du modèle interrompue : {exc}")
        return False
    finally:
        if child:
            child.terminate()


# ---------------------------------------------------------------------------- choix persistants
def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


install_model.refused = False   # vrai si la personne a répondu Non à la boîte du modèle


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def seed_learning(data_dir):
    """Veille de départ si elle n'a jamais été configurée (aucun thème). Ne remplace jamais un choix existant."""
    path = Path(data_dir) / "learning.json"
    cfg = read_json(path, {})
    if cfg.get("topics"):
        return False
    write_json(path, {**LEARNING_START, "last_run": 0, "cursor": 0})
    return True


def enable_evolutive(data_dir):
    """Active l'intelligence évolutive (mode évolution) : choix explicite du propriétaire à l'installation."""
    path = Path(data_dir) / "evolutive" / "config.json"
    cfg = read_json(path, {})
    cfg.update(active=True, mode=cfg.get("mode") if cfg.get("mode") not in (None, "classique") else "évolution")
    write_json(path, cfg)


def neural_ready(status):
    """PyTorch, ses modules d'entraînement, et la même version de Python qu'Atlas."""
    return bool(status) and not status.get("missing") and status.get("python") in (None, python_version(base_python()))


def install_extras(ids, data_dir, log=print):
    """Logiciels cochés dans l'installeur, avec les mêmes étapes que « Tout installer ». Renvoie (étapes, étapes à finir dans Atlas, redémarrage nécessaire)."""
    s = Setup(data_dir, autostart=False)
    s.on_log = log
    checks = s.extra_checks()
    need = {c["repair"] for c in checks if c.get("repair")}
    blocked = "virtualisation" in {c["id"] for c in checks}
    if "docker" in need:
        need.add("images")
    steps = {}
    for rid in [i for i in INSTALL_ORDER if i in ids and i in need]:
        if blocked and rid in ("wsl", "docker", "images"):
            log("La virtualisation est coupée dans le BIOS : WSL 2 et Docker sont remis à plus tard. Le manuel explique comment l'activer.")
            steps[rid] = False
            continue
        if rid == "images" and (s.reboot_needed or steps.get("docker") is False):
            continue                                       # Docker doit d'abord démarrer : Atlas s'en charge à son ouverture
        log(f"— {rid}")
        try:
            steps[rid] = bool(s._do(rid))
        except Exception as exc:                           # Skipped compris : la raison est affichée
            log(f"Non installé : {exc}")
            steps[rid] = False
    later = [r for r in ("docker", "images") if r in ids and r in need and steps.get("docker", True) and not steps.get("images") and not blocked]
    later += [r for r in ("voice", "tools", "archives") if steps.get(r) is False]        # sans fenêtre d'autorisation : Atlas peut réessayer seul
    return steps, later, s.reboot_needed


EXTRAS = {"outils": ("voice", "tools", "archives"), "docker": ("wsl", "docker", "images"), "kicad": ("kicad",), "telephone": ("tailscale",)}


def installer(neural=False, evolutive=False, model=False, ask=True, data_dir=DATA, log=print, extras=()):
    """Étapes choisies dans l'installeur. Chaque étape est indépendante : un échec n'arrête pas les autres."""
    data_dir = Path(data_dir)
    fresh = not (data_dir / "setup.json").is_file()
    report = {"time": time.time(), "neural": neural, "evolutive": evolutive, "model": model, "auto_repair": True, "steps": {}}
    adopt_python_marker(data_dir)
    prof = detect()
    for note in prof["notes"]:
        log(note)
    missing = missing_libs()
    if missing:
        log("Modules manquants : " + ", ".join(missing))
        report["steps"]["libs"] = install_libs(log)
    if neural:
        report["steps"]["neural"] = neural_ready(torch_status()) or install_neural(prof["torch"], log)
    report["steps"]["learning_seeded"] = seed_learning(data_dir)
    if evolutive:
        enable_evolutive(data_dir)
        report["steps"]["evolutive"] = True
    if model:
        install_model.refused = False
        report["steps"]["ollama"] = install_ollama(log, data_dir / "telechargements")
        report["steps"]["model"] = report["steps"]["ollama"] and install_model(ask=ask, log=log)
        # Refus explicite dans la boîte Oui/Non : Atlas ne retélécharge jamais l'IA de lui-même au démarrage.
        report["model_refused"] = bool(install_model.refused)
        # v0.25.0 : l'accord couvre aussi l'IA de vision, téléchargée au premier démarrage. Une réinstallation sans question n'y touche pas.
        report["vision"] = not install_model.refused and (ask or fresh)
    if extras:
        steps, later, reboot = install_extras([i for name in extras for i in EXTRAS[name]], data_dir, log)
        report["steps"].update(steps)
        if later or reboot:
            if report.get("vision"):
                later.append("vision")                     # la reprise remplace le premier démarrage habituel
            if model and not report["model_refused"] and not report["steps"].get("model"):
                later += ["ollama", "model"]
            write_json(data_dir / PENDING, {"ids": [i for i in INSTALL_ORDER if i in later], "count": 0, "time": time.time(), "reboot": reboot})
        if reboot:
            from .windows_setup import relaunch_after_reboot
            relaunch_after_reboot(APP)
            (data_dir / REBOOT).write_text("1", encoding="ascii")           # l'installeur propose alors de redémarrer
    write_json(data_dir / "setup.json", report)
    log("Préparation terminée : " + json.dumps(report["steps"], ensure_ascii=False))
    return report


# ---------------------------------------------------------------------------- autodiagnostic (serveur)
# Ordre de « Tout installer » : d'abord ce qui fait marcher l'IA, puis l'entraînement, puis les options.
INSTALL_ORDER = ("libs", "ollama", "model", "vision", "neural", "learning", "evolutive", "voice", "tools", "archives", "kicad", "tailscale",
                 "wsl", "docker", "images", "ocr")
PENDING = "installation_en_attente.json"   # étapes à reprendre après un redémarrage de Windows
REBOOT = "redemarrage_requis.txt"          # lu par l'installeur Windows (atlas.iss), qui propose de redémarrer
MAX_RESUMES = 3
OPTIONAL = ("ocr",)
# Fiche du manuel qui explique le logiciel installé par chaque étape (bouton « i » de « Tout installer »).
FICHES = {"libs": "logiciel-python", "ollama": "logiciel-ollama", "model": "logiciel-modele", "vision": "logiciel-vision", "neural": "logiciel-pytorch",
          "learning": "veille", "evolutive": "evolutive-mode", "wsl": "wsl", "docker": "docker-desktop", "images": "docker-images",
          "voice": "logiciel-whisper", "tools": "logiciel-acces", "archives": "logiciel-7zip", "kicad": "installer-kicad",
          "tailscale": "logiciel-tailscale", "ocr": "logiciel-ocr"}

class Skipped(Exception):
    """Étape impossible sur ce PC (mémoire, disque) : ignorée, sans compter comme un échec."""


class Setup:
    """Diagnostic au démarrage et réparations en arrière-plan, pilotés depuis l'interface."""

    REPAIRS = ("libs", "neural", "ollama", "model", "vision", "learning", "evolutive", "wsl", "docker", "images", "voice", "tools", "archives", "kicad", "tailscale", "ocr")
    POLL = 2                  # secondes entre deux lectures de la progression du téléchargement
    catalog = None            # catalogue des modèles, branché par le serveur (même choix d'IA que le guide)

    def __init__(self, data_dir, engine=None, learner=None, evolutive=None, autostart=True):
        self.data = Path(data_dir)
        self.engine, self.learner, self.evolutive = engine, learner, evolutive
        self.lock = threading.Lock()
        self.job = {"active": False, "id": "", "text": "", "log": [], "ok": None}
        self.on_log = None                     # branché par le serveur : activité en direct
        self.last = []
        self.choices = read_json(self.data / "setup.json", {})
        self.reboot_needed = False
        adopt_python_marker(self.data)
        if autostart:
            threading.Thread(target=self._startup, daemon=True).start()

    def _log(self, line):
        if not str(line).strip(" -\\|/\r"):
            return                       # roue d'attente de winget (tiret et barres seuls) : rien à lire, elle noierait le journal
        if self.on_log:
            self.on_log(line)
        with self.lock:
            self.job["log"] = (self.job["log"] + [str(line)])[-200:]
            self.job["text"] = str(line)[:300]

    def _startup(self):
        try:
            checks = self.diagnose()
        except Exception as exc:
            self._log(f"Diagnostic impossible : {exc}")
            return
        if self.resume():
            return
        if self.first_run(checks):
            return
        # Réparations automatiques : modules (léger) et moteur neuronal, sauf si refusées à l'installation.
        auto = self.choices.get("auto_repair", True)
        todo = [c["repair"] for c in checks if c["status"] == "erreur" and c.get("repair") in ("libs", "neural")]
        if auto and "neural" in todo and self.choices.get("neural") is False:
            todo.remove("neural")
        if auto and todo:
            self.repair(todo, automatic=True)

    def diagnose(self):
        checks = []
        prof = detect(self.engine.refresh_hardware() if self.engine else None)
        missing = missing_libs()
        checks.append({"id": "libs", "label": "Modules Python (web, PDF, Word, Excel, PowerPoint, images)",
                       "status": "erreur" if missing else "ok",
                       "detail": ("Manquants : " + ", ".join(f"{m} ({LIBS[m]})" for m in missing)) if missing else "Tous présents.",
                       "repair": "libs" if missing else None})
        ts = torch_status()
        lack = (ts or {}).get("missing") or []
        checks.append({"id": "neural", "label": "Moteur neuronal PyTorch (croissance DNGE/ANRE)",
                       "status": "erreur" if not ts else "attention" if lack else "ok",
                       "detail": (f"PyTorch {ts['version']} ({('ROCm ' + ts['hip']) if ts.get('hip') and ts['cuda'] else 'CUDA' if ts['cuda'] else 'CPU'})"
                                  + (f". Ta carte permet mieux : Réparer installe PyTorch {TORCH_LABEL[prof['torch']]}."
                                     if not ts['cuda'] and prof['torch'] != 'cpu' else "")
                                  + (". Modules d'entraînement manquants : " + ", ".join(lack) + ". Réparer les installe." if lack else "") if ts else
                                  f"Absent : DNGE et ANRE attendent. Réparer installe PyTorch {TORCH_LABEL[prof['torch']]} "
                                  f"({TORCH_SIZE[prof['torch']]})."),
                       "status_hint": "upgrade" if ts and not ts['cuda'] and prof['torch'] != 'cpu' else "",
                       "repair": None if ts and not lack and (ts['cuda'] or prof['torch'] == 'cpu') else "neural"})
        from .ollama import executable
        exe = executable()
        running = bool(self.engine is None or self.engine.ready())
        checks.append({"id": "ollama", "label": "Moteur Ollama",
                       "status": "erreur" if not exe else "ok" if running else "attention",
                       "detail": "Ollama introuvable. Réparer l'installe : winget, ou téléchargement direct sur ollama.com." if not exe else exe if running else
                       "Installé, mais le moteur d'Atlas n'est pas démarré. "
                       + (self.engine.status_message or "") + " Réparer le (re)démarre.",
                       "repair": None if exe and running else "ollama"})
        if self.engine and exe:
            names, reached = self._models()
            atlas = [n for n in names if n.startswith("atlas-")]
            if not reached:
                checks.append({"id": "model", "label": "Modèle Atlas", "status": "attention", "repair": None,
                               "detail": "Ollama ne répond pas encore : liste des modèles inconnue. "
                                         + (self.engine.status_message or "Clique sur Revérifier dans quelques secondes.")})
            else:
                # v0.20.0 : comme le guide « Premiers pas », toute IA locale compte (alias Atlas ou modèle du catalogue).
                # v0.25.0 : l'IA de vision d'Atlas ne compte pas, sinon l'IA principale ne serait plus proposée.
                from .vision import NAMES
                local = atlas + [n for n in names if not n.startswith("atlas-") and n not in NAMES]
                checks.append({"id": "model", "label": "IA locale", "status": "ok" if local else "attention",
                               "detail": ("Installées : " + ", ".join(local[:8])) if local else
                               "Aucune IA installée dans Ollama. « Installer » télécharge celle que conseille le guide pour ce PC.",
                               "repair": None if local else "model"})
                seeing = [n for n in names if n in NAMES] or getattr(self.engine, "vision_models", list)()
                eyes, why = (None, "") if seeing else self._suggested_vision()
                checks.append({"id": "vision", "label": "IA de vision (regarder les images)", "status": "ok" if seeing else "info",
                               "detail": "Installée : " + ", ".join(seeing[:4]) if seeing else
                               f"Absente : Atlas ne voit pas les images. « Installer » télécharge {eyes['name']} ({eyes['size']})." if eyes else why,
                               "size": eyes["size"] if eyes else "", "repair": "vision" if eyes else None})
        if self.learner:
            st = self.learner.status()
            res = st.get("last_result") or {}
            if not st["topics"]:
                status, detail = "attention", "Aucun thème : Réparer active une veille de départ (documentation publique)."
            elif not st["enabled"]:
                status, detail = "attention", "Veille configurée mais arrêtée."
            elif res.get("errors") and not (res.get("added") or res.get("updated") or res.get("duplicate") or res.get("planned")):
                status, detail = "erreur", "Dernier cycle sans page : " + "; ".join(res["errors"][:2])
            else:
                status, detail = "ok", f"{st['stored_sources']} sources apprises."
            checks.append({"id": "learning", "label": "Apprentissage web", "status": status, "detail": detail,
                           "repair": "learning" if status != "ok" else None})
        if self.evolutive:
            on = self.evolutive.mode != "classique"
            checks.append({"id": "evolutive", "label": "Intelligence évolutive", "status": "ok" if on else "attention",
                           "detail": ("Active, mode " + self.evolutive.mode) if on else "Arrêtée (mode classique).",
                           "repair": None if on else "evolutive"})
        checks += self.extra_checks()
        import importlib.util
        has = lambda m: importlib.util.find_spec(m) is not None
        # v0.34.0 : Windows lit lui-même le texte des images et des scans. RapidOCR n'existe pas pour Python 3.13 et suivants.
        rapid, windows, possible = has("rapidocr_onnxruntime"), os.name == "nt", sys.version_info < (3, 13)
        checks.append({"id": "ocr", "label": "Lecture du texte des images et des scans (OCR)", "status": "ok" if rapid or windows else "info",
                       "detail": "RapidOCR présent." if rapid else "Windows lit le texte lui-même : rien à installer." if windows else
                       "Optionnel (un modèle Vision lit aussi les images). Réparer installe RapidOCR (environ 150 Mo)." if possible else
                       "RapidOCR n'existe pas pour cette version de Python. Un modèle Vision lit aussi les images.",
                       "repair": "ocr" if possible and not rapid and not windows else None})
        checks.append({"id": "hardware", "label": "Matériel", "status": "ok" if prof["nvidia"] else "info",
                       "detail": " ".join(prof["notes"]) or "GPU NVIDIA détecté.",
                       "cards": [c["name"] for c in prof["cards"]], "repair": None})
        self.last = checks
        return checks

    def extra_checks(self):
        """Logiciels en plus du moteur et des IA. Sert aussi à l'installeur, avant le premier démarrage d'Atlas."""
        checks = []
        from . import sandbox, windows_setup as win
        dock = sandbox.prepare_status("python")
        if not dock["available"]:
            if os.name == "nt":
                virt = self._virtualization()
                if win.virtualization_blocked(virt):
                    checks.append({"id": "virtualisation", "label": "Virtualisation du processeur", "status": "erreur", "repair": None,
                                   "fiche": "virtualisation",
                                   "detail": "Coupée dans le BIOS/UEFI : Docker et WSL 2 ne peuvent pas démarrer. Aucun logiciel ne peut "
                                             "l'activer depuis Windows : redémarre, entre dans le BIOS (souvent Suppr, F2 ou F10) et active "
                                             "« Intel VT-x » ou « AMD SVM ». Le manuel détaille la marche à suivre."})
                if win.wsl_ready() is False:
                    checks.append({"id": "wsl", "label": "WSL 2 (sous-système Linux de Windows, pour Docker)", "status": "attention",
                                   "repair": "wsl", "fiche": "wsl",
                                   "detail": "Absent. Réparer l'active (Windows demande ton autorisation, puis un redémarrage)."})
            installed = os.name == "nt" and win.docker_desktop() is not None
            checks.append({"id": "docker", "label": "Bac à sable Docker (exécuter et tester du code)", "status": "attention",
                           "fiche": "docker-desktop",
                           "detail": ("Docker Desktop est installé mais son moteur ne répond pas. Réparer le démarre et attend qu'il soit prêt "
                                      "(accepte son contrat s'il l'affiche)." if installed else
                                      dock["message"] + " Réparer installe Docker Desktop (environ 600 Mo) : winget, ou téléchargement direct "
                                      "s'il manque. Windows demandera ton autorisation, puis un redémarrage peut être nécessaire."),
                           "repair": "docker"})
        else:
            ok = dock["images"].get("python")
            checks.append({"id": "docker", "label": "Bac à sable Docker (exécuter et tester du code)", "status": "ok" if ok else "attention",
                           "detail": "Docker prêt, image Python présente." if ok else
                           "Docker prêt. Réparer télécharge les images Python et JavaScript (environ 300 Mo).",
                           "repair": None if ok else "images"})
        from . import archives, voice
        from .pcb import kicad
        from .plus import missing_tools
        from .telephone import tailscale
        heard, possible = voice.available(), voice.possible()
        bad = heard and voice.broken()
        checks.append({"id": "voice", "label": "Dictée vocale locale (Whisper)", "status": "ok" if heard and not bad else "attention" if bad else "info",
                       "detail": "Installée, mais une bibliothèque audio trop récente l'empêche de marcher. Réparer installe la bonne version (environ 30 Mo)." if bad else
                       "faster-whisper présent : bouton micro actif." if heard else
                       "Absente. « Installer » ajoute faster-whisper (environ 100 Mo) et son modèle (environ 470 Mo)." if possible else
                       f"Impossible avec Python {sys.version_info[0]}.{sys.version_info[1]}, trop récent pour elle. Ferme Atlas et relance le dernier Atlas-IA-Setup : "
                       "il lui donne Python 3.12, sans toucher à tes données.",
                       "impossible": not heard and not possible, "repair": "voice" if bad or (not heard and possible) else None})
        lack = missing_tools()
        checks.append({"id": "tools", "label": "Navigateur d'Atlas et contrôle du PC", "status": "info" if lack else "ok",
                       "detail": "Absent : " + ", ".join(lack) + ". « Installer » ajoute ces modules (environ 50 Mo). Aucun accès n'est ouvert pour autant." if lack else
                       "Modules présents. Les accès se donnent dans « Accès d'Atlas ».", "repair": "tools" if lack else None})
        if os.name == "nt":
            seven, found, tail = archives._tool("7z"), kicad.find(), tailscale()
            checks.append({"id": "archives", "label": "7-Zip (archives RAR et 7z)", "status": "ok" if seven else "info", "repair": None if seven else "archives",
                           "detail": seven or "Absent : certaines archives RAR ou 7z ne s'ouvrent pas. « Installer » l'ajoute au dossier d'Atlas (2 Mo)."})
            ready = found and kicad.Router(self.data).ready
            checks.append({"id": "kicad", "label": "KiCad et traceur de pistes (Atelier PCB)", "status": "ok" if ready else "info", "repair": None if ready else "kicad",
                           "detail": f"KiCad {found['version']} présent." if ready else "KiCad est là, mais il manque le traceur de pistes (environ 123 Mo)." if found else
                           f"Absent : pas de schéma ni de carte électronique. « Installer » l'ajoute (1 Go à télécharger, {kicad.GB} Go sur le disque)."})
            checks.append({"id": "tailscale", "label": "Tailscale (Atlas depuis ton téléphone)", "status": "ok" if tail else "info", "repair": None if tail else "tailscale",
                           "detail": "Installé. Connecte-toi à ton compte Tailscale pour relier ton téléphone." if tail else
                           "Absent : Atlas n'est pas accessible depuis ton téléphone. « Installer » l'ajoute, puis tu te connectes à ton compte (gratuit)."})
        return checks

    def _virtualization(self):
        if not hasattr(self, "_virt"):
            from .windows_setup import virtualization
            self._virt = virtualization()
        return self._virt

    def _models(self):
        """Noms des modèles Ollama ; réessaie pendant le démarrage du moteur. Renvoie (noms, joignable)."""
        from .ollama import request, OllamaError
        for attempt in range(4):
            try:
                with request("/api/tags", timeout=4) as r:
                    return [m.get("name", "") for m in json.load(r).get("models", [])], True
            except (OllamaError, OSError, ValueError):
                if attempt < 3:
                    time.sleep(2)
        return [], False

    def status(self):
        with self.lock:
            job = {**self.job, "log": list(self.job["log"][-60:])}
        ai = [c for c in self.last if c["id"] in ("ollama", "model") and c.get("repair")]
        return {"checks": self.last, "job": job, "choices": self.choices,
                "no_ai": bool(ai), "no_ai_reason": ai[0]["detail"] if ai else ""}

    def repair(self, ids, automatic=False):
        ids = [i for i in ids if i in self.REPAIRS]
        if not ids:
            raise ValueError("Aucune réparation demandée.")
        with self.lock:
            if self.job["active"]:
                raise ValueError("Une réparation est déjà en cours.")
            self.job = {"active": True, "id": ",".join(ids), "text": "Démarrage…", "log": [], "ok": None,
                        "automatic": automatic}
        threading.Thread(target=self._repair, args=(ids,), daemon=True).start()
        return self.status()

    def _repair(self, ids):
        ok = True
        try:
            for rid in ids:
                self._log(f"— Réparation : {rid}")
                ok &= self._do(rid)
                if ok and rid in ("model", "vision") and rid != ids[-1]:
                    ok &= self._wait_download(False)      # un seul téléchargement d'IA à la fois
        except Exception as exc:
            ok = False
            self._log(f"Échec : {exc}")
        finally:
            # Revérifier avant d'annoncer la fin : l'interface cesse d'interroger Atlas dès que le travail est terminé.
            try:
                self.diagnose()
            except Exception:
                pass
            with self.lock:
                self.job["active"] = False
                self.job["ok"] = bool(ok)

    ENGINE_TRIES = 4
    ENGINE_PAUSE = 3      # secondes : attente avant un nouvel essai (3, 6, 9) et contrôle que le moteur tient

    def _start_engine(self):
        """Démarre Ollama et attend sa réponse. Juste après son installation, il peut s'arrêter aussitôt (vu sur un Windows
        neuf : sa propre application s'ouvre au même moment) : Atlas le relance alors, quelques secondes plus tard."""
        for attempt in range(1, self.ENGINE_TRIES + 1):
            self.engine.start()
            for _ in range(40):
                if not self.engine.ready():
                    break                     # arrêté ou refusé : inutile d'attendre
                if self._models()[1]:
                    time.sleep(self.ENGINE_PAUSE)
                    if not self.engine.ready():
                        break                 # il a répondu, puis s'est arrêté
                    self._log("Moteur prêt.")
                    return True
                time.sleep(0.5)
            if self.engine.ready():
                self._log("Moteur démarré, mais il ne répond pas encore.")
                return True
            self._log("Moteur non démarré : " + self.engine.status_message)
            why = self._engine_log()
            if why:
                self._log("Journal d'Ollama : " + why)
            if attempt < self.ENGINE_TRIES:
                self._log(f"Nouvel essai ({attempt + 1}/{self.ENGINE_TRIES})…")
                time.sleep(self.ENGINE_PAUSE * attempt)
        return False

    def _engine_log(self):
        """Dernière ligne utile d'ollama.log, pour dire pourquoi le moteur s'est arrêté."""
        try:
            text = (Path(self.engine.path) / "ollama.log").read_bytes()[-4000:].decode("utf-8", "replace")
        except (OSError, AttributeError, TypeError):
            return ""
        lines = [x.strip() for x in text.splitlines() if x.strip()]
        return lines[-1][:300] if lines else ""

    def _do(self, rid):
        """Une réparation. Renvoie True si elle a réussi ; une exception compte comme un échec."""
        from .ollama import executable
        ok = True
        if rid == "libs":
            ok &= install_libs(self._log)
        elif rid == "neural":
            ok &= install_neural(None, self._log)
            if ok and self.evolutive and self.evolutive.mode != "classique":
                self.evolutive.activate()   # redémarre Guardian : les workers trouvent PyTorch
        elif rid == "ollama":
            if not executable():
                ok &= install_ollama(self._log, self.data / "telechargements")
            if ok and self.engine:
                self._log("Démarrage du moteur Atlas (arrêt d'un ancien moteur resté ouvert si besoin)…")
                if self.engine.ready() and not self._models()[1]:
                    self._log("Le moteur est lancé mais ne répond pas : Atlas le redémarre.")
                    self.engine.restart()
                ok &= self._start_engine()
                if ok and self.engine.resume_download():
                    self._log("Téléchargement interrompu : reprise lancée.")
        elif rid == "model":
            if not self.engine:
                raise ValueError("Moteur indisponible.")
            self._wait_other()
            for _ in range(50):          # au démarrage, le serveur branche le catalogue juste après le diagnostic
                if self.catalog is not None:
                    break
                time.sleep(0.1)
            if self.catalog is not None:
                # Même choix que le guide « Premiers pas » : l'IA générale la plus forte qui tient dans ce PC.
                r = self.catalog.install({"backend": "ollama", "id": "auto", "purpose": "general", "confirm": True})
                self._model_started = "" if r.get("installed") else r["model"]
                self._log(f"{r['model']} déjà installée." if r.get("installed") else f"Téléchargement de {r['model']} lancé.")
                planned = getattr(self, "_planned_model", None)
                if planned and planned != r["model"]:
                    # Le plan est calculé avant qu'Ollama tourne ; le choix final mesure la mémoire libre maintenant.
                    self._log(f"{r['model']} au lieu de {planned} : choix ajusté à la mémoire libre mesurée maintenant.")
            else:
                key = self.engine.install_atlas("auto")
                self._log(f"Téléchargement de la variante {key} lancé : suis-le dans Cerveau Atlas.")
        elif rid == "vision":
            if not self.engine:
                raise ValueError("Moteur indisponible.")
            self._wait_other()
            row, why = self._suggested_vision()           # mesuré maintenant : l'IA principale vient peut-être de remplir le disque
            if not row:
                raise Skipped(why)
            self.engine.pull(row["name"])                 # noté dans le registre à la fin, pour la désinstallation
            self._log(f"Téléchargement de {row['name']} lancé.")
        elif rid == "learning":
            st = self.learner.status()
            cfg = dict(LEARNING_START) if not st["topics"] else {**st, "enabled": True}
            self.learner.configure(cfg)
            self.learner.trigger()
            self._log("Veille activée, premier cycle lancé.")
        elif rid == "wsl":
            from . import windows_setup as win
            if os.name != "nt":
                raise ValueError("WSL n'existe que sous Windows.")
            if win.wsl_ready():
                self._log("WSL 2 est déjà prêt.")
            else:
                good, reboot = win.install_wsl(self._log)
                ok &= good
                self.reboot_needed |= reboot
                if good:
                    record_installed(self.data, "wsl", "wsl --install")
        elif rid == "docker":
            from . import windows_setup as win
            if os.name != "nt":
                raise ValueError("Installe Docker Engine avec le gestionnaire de paquets de ta distribution "
                                 "(https://docs.docker.com/engine/install/), puis appuie sur Revérifier.")
            already = win.docker_desktop() is not None
            good, reboot = win.install_docker(self.data / "telechargements", self._log)
            ok &= good
            if good and not already:
                record_installed(self.data, "docker", "winget" if shutil.which("winget") else "téléchargement direct")
            self.reboot_needed |= reboot
            if good and not reboot:
                ok &= win.start_docker(self._docker_ready, self._log)
        elif rid == "images":
            from .sandbox import pull_image
            from . import windows_setup as win
            if not self._docker_ready():
                if os.name != "nt" or not win.start_docker(self._docker_ready, self._log):
                    raise ValueError("Docker ne répond pas : les images seront téléchargées dès qu'il sera prêt.")
            from . import sandbox
            for lang in ("python", "javascript"):
                image = sandbox.RUNTIMES[sandbox.runtime_for(lang)]["image"]
                try:
                    sandbox.capture([sandbox.local_docker(), "image", "inspect", image])
                    present = True
                except sandbox.SandboxError:
                    present = False
                self._log(f"Téléchargement de l'image {lang}…")
                r = pull_image(lang)
                self._log(json.dumps(r))
                if not present and isinstance(r, dict) and r.get("ok"):
                    record_installed(self.data, "images", item=image)
        elif rid == "voice":
            from . import voice
            if not voice.possible():
                raise Skipped("la dictée ne marche pas avec cette version de Python. Relance le dernier Atlas-IA-Setup : il donne Python 3.12 à Atlas.")
            ok &= _run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "faster-whisper>=1.1,<2", "av<19"], self._log)
            if ok:
                importlib.invalidate_caches()
                from .resources import hardware
                voice.fetch_model(self.data, hardware().get("ram", 0), self._log)
        elif rid == "tools":
            from .plus import missing_tools, tool_specs
            ok &= _run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", *tool_specs()], self._log, timeout=1200)
            importlib.invalidate_caches()
            ok &= not missing_tools()
        elif rid == "archives":
            from .archives import install_7zip
            ok &= install_7zip(self.data, self._log)
        elif rid == "kicad":
            from .pcb import kicad
            if not kicad.find() and kicad.room() < kicad.GB + 1:
                raise Skipped(f"il faut {kicad.GB + 1} Go libres sur le disque de Windows, il en reste {kicad.room():.0f}.")
            kicad.install(self.data, self._log)
        elif rid == "tailscale":
            from .telephone import tailscale
            from .windows_setup import install_from_web
            if not tailscale():
                good, reboot = install_from_web("tailscale", self.data / "telechargements", self._log)
                self.reboot_needed |= reboot
                ok &= good and bool(tailscale() or reboot)
                if ok:
                    record_installed(self.data, "tailscale", "téléchargement direct")
                    self._log("Tailscale est installé. Pour ton téléphone : ouvre Tailscale près de l'horloge et connecte-toi à ton compte.")
        elif rid == "ocr":
            ok &= _run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "rapidocr_onnxruntime>=1.3,<2"], self._log)
        elif rid == "evolutive":
            self.evolutive.activate()
            self._log("Intelligence évolutive activée.")
        return bool(ok)

    @staticmethod
    def _docker_ready():
        from . import sandbox
        try:
            return bool(sandbox.prepare_status("python")["available"])
        except Exception:
            return False

    # ------------------------------------------------------------------ v0.20.0 : « Tout installer »
    def _suggested_model(self):
        """IA conseillée par le guide « Premiers pas » (nom, Go), calculée même si Ollama n'est pas encore installé."""
        try:
            from .model_catalog import disk_free, local_rows, ollama_folder, select
            hw = self.engine.refresh_hardware() if self.engine else {}
            installed = {x["name"] for x in self.engine.installed_ollama()} if self.engine and self.engine.ready() else set()
            row = select(local_rows(hw, installed, disk_free(ollama_folder())), "general")
            return (row["id"], row["gb"]) if row else (None, None)
        except Exception:
            return None, None

    def _suggested_vision(self, reserve=0):
        return suggested_vision(self.engine.refresh_hardware() if self.engine else None, reserve, self.data)

    def plan(self, refresh=True):
        """Ce que « Tout installer » ferait sur ce PC : une ligne par étape, dans l'ordre, avec la taille annoncée."""
        checks = self.diagnose() if refresh or not self.last else self.last
        need = {c["repair"] for c in checks if c.get("repair")}
        ids = {c["id"] for c in checks}
        if "ollama" in need and "model" not in ids:
            need |= {"model", "vision"}  # Ollama absent : la liste des modèles est inconnue, donc aucun modèle
        if "docker" in need:
            need.add("images")
        blocked = "virtualisation" in ids
        prof = detect(self.engine.refresh_hardware() if self.engine else None)
        name, gb = self._suggested_model()
        self._planned_model = name
        eyes, why = self._suggested_vision((gb or 0) if "model" in need else 0)
        if not eyes and "vision" in ids and not any(c["id"] == "vision" and c["status"] == "ok" for c in checks):
            need.add("vision")           # absente et impossible ici : la ligne dit pourquoi
        size = lambda g: ("environ " + f"{g:.1f}".rstrip("0").rstrip(".").replace(".", ",") + " Go") if g else "plusieurs Go"
        bios = "Bloqué : la virtualisation est coupée dans le BIOS. Active-la d'abord (voir la fiche), puis relance."
        info = {
            "libs": ("Modules Python (web, PDF, Word, Excel, PowerPoint, images)", "environ 30 Mo", ""),
            "ollama": ("Ollama, le moteur des IA locales", "environ 1 Go",
                       "Installé pour ton compte, sans droits administrateur. Sans winget, Atlas télécharge l'installateur officiel."),
            "model": (f"Ton IA locale : {name}" if name else "Ton IA locale (conseillée pour ce PC)", size(gb),
                      "La plus forte qui tient dans la mémoire et la place libre de ce PC, comme dans « Premiers pas »."
                      if name else "Aucune IA ne tient dans la mémoire ou la place libre actuelles : libère de la place avant."),
            "vision": (f"IA de vision : {eyes['name']}" if eyes else "IA de vision (regarder les images)", size(eyes and eyes["gb"]) if eyes else "non proposée",
                       "Atlas regarde tes images avec elle, sur ce PC, puis revient à ton IA habituelle." if eyes else why),
            "neural": (f"Moteur d'entraînement PyTorch {TORCH_LABEL[prof['torch']]}", TORCH_SIZE[prof["torch"]], ""),
            "learning": ("Veille web de départ (documentation publique)", "petites pages, au fil de l'eau", ""),
            "evolutive": ("Intelligence évolutive", "aucun téléchargement", ""),
            "wsl": ("WSL 2, le sous-système Linux de Windows (pour Docker)", "environ 500 Mo",
                    bios if blocked else "Windows demande ton autorisation, puis un redémarrage. Atlas reprend tout seul après."),
            "docker": ("Docker Desktop, pour exécuter et tester du code", "environ 600 Mo",
                       bios if blocked else "Windows demande ton autorisation. Au premier lancement, Docker affiche son contrat : "
                       "accepte-le. Un redémarrage peut être nécessaire, Atlas reprend ensuite tout seul."),
            "images": ("Images Python et JavaScript pour Docker", "environ 300 Mo",
                       "Atlas démarre Docker et les télécharge dès qu'il répond, au besoin après le redémarrage."),
            "voice": ("Dictée vocale locale (Whisper)", "environ 570 Mo", "Le micro du chat : ta voix reste sur ce PC."),
            "tools": ("Navigateur d'Atlas et contrôle du PC", "environ 50 Mo", "Seulement les modules : aucun site ni logiciel n'est autorisé sans toi."),
            "archives": ("7-Zip, pour les archives RAR et 7z", "2 Mo", "Rangé dans le dossier d'Atlas, sans rien ajouter à Windows."),
            "kicad": ("KiCad et le traceur de pistes, pour l'Atelier PCB", "1 Go à télécharger, 10 Go sur le disque",
                      "Windows demande ton autorisation. Décoche-le si tu ne fabriques pas de cartes électroniques."),
            "tailscale": ("Tailscale, pour Atlas sur ton téléphone", "environ 165 Mo",
                          "Windows demande ton autorisation. Tu te connectes ensuite toi-même à ton compte, gratuit."),
            "ocr": ("Lecture du texte des images et des scans (OCR)", "environ 150 Mo", "Optionnel."),
        }
        seen = ids | need | ({"images"} if "docker" in ids else set())
        rows = []
        for rid in INSTALL_ORDER:
            if rid in ("wsl", "archives", "kicad", "tailscale") and os.name != "nt":
                continue                 # WSL n'existe que sous Windows : pas de ligne « déjà prêt » trompeuse
            label, weight, note = info[rid]
            rows.append({"id": rid, "label": label, "size": weight, "note": note, "needed": rid in need,
                         "optional": rid in OPTIONAL, "admin": rid in ("docker", "wsl", "kicad", "tailscale"), "checked": rid in seen,
                         "impossible": next((c["detail"] for c in checks if c["id"] == rid and c.get("impossible")), ""),
                         "fiche": FICHES.get(rid, ""), "blocked": blocked and rid in ("wsl", "docker", "images"),
                         "default": rid in need and rid not in OPTIONAL and not (rid == "model" and not name)
                                    and not (rid == "vision" and not eyes)
                                    and not (blocked and rid in ("wsl", "docker", "images"))})
        return {"steps": rows, "todo": [r["id"] for r in rows if r["default"]], "job": self.status()["job"],
                "pending": read_json(self.data / PENDING, {}).get("ids", [])}

    def install_all(self, ids=None, simulation=False, resumed=False):
        """Enchaîne toutes les étapes choisies après un seul accord. Une étape en échec n'arrête pas les suivantes."""
        rows = {r["id"]: r for r in self.plan()["steps"]}
        chosen = [rid for rid in INSTALL_ORDER if rid in (ids if ids is not None else [r for r in rows if rows[r]["default"]])
                  and rows[rid]["needed"]]
        if not chosen:
            raise ValueError("Rien à installer : tout est déjà prêt.")
        with self.lock:
            if self.job["active"]:
                raise ValueError("Une installation ou une réparation est déjà en cours.")
            self.job = {"active": True, "id": "tout", "text": "Démarrage…", "log": [], "ok": None, "automatic": resumed,
                        "steps": {rid: "à faire" for rid in chosen}, "simulation": bool(simulation), "reboot": False,
                        "resumed": resumed}
        self.reboot_needed = False
        self.worker = threading.Thread(target=self._install_all, args=(chosen, rows, simulation), daemon=True)
        self.worker.start()
        return self.status()

    def first_run(self, checks):
        """Premier démarrage sans IA locale. Si l'installeur a reçu l'accord (case « Ollama et modèle » cochée, pas de refus),
        Atlas installe seul ce qui manque : Ollama, son démarrage, puis l'IA conseillée. Deux essais au plus.
        Sans cet accord, rien ne part : le bandeau et « Tout installer » le proposent en un clic. Vrai si une installation part."""
        missing = [c["repair"] for c in checks if c["id"] in ("ollama", "model") and c.get("repair")]
        if self.choices.get("vision") is True and any(c["id"] == "vision" and c["status"] == "ok" for c in checks):
            self._forget_vision()
        # L'IA de vision suit le même accord, donné une fois à l'installation. Un Atlas plus ancien ne l'a pas : il la propose à la première image.
        eyes = self.choices.get("vision") is True and (any(c["id"] == "vision" and c.get("repair") for c in checks) or "ollama" in missing)
        if not (missing or eyes) or self.choices.get("model") is not True or self.choices.get("model_refused"):
            return False
        tries = int(self.choices.get("first_run_tries", 0))
        if tries >= 2:
            return False
        self.choices = {**self.choices, "first_run_tries": tries + 1}
        write_json(self.data / "setup.json", self.choices)
        ids = ["ollama", "model"] + (["vision"] if self.choices.get("vision") is True else []) + (["libs"] if any(c["id"] == "libs" and c.get("repair") for c in checks) else [])
        try:
            self.install_all(ids, resumed=True)
        except ValueError:
            return False
        self._log("Premier démarrage : Atlas installe ce qui manque pour avoir une IA sur ce PC (accord donné à l'installation).")
        return True

    def _forget_vision(self):
        """Accord utilisé : si la personne supprime ensuite cette IA, Atlas ne la retélécharge pas de lui-même."""
        self.choices = {**self.choices, "vision": False}
        write_json(self.data / "setup.json", self.choices)

    def resume(self):
        """Au démarrage d'Atlas : reprend les étapes mises en attente par un redémarrage de Windows. Vrai si une reprise part."""
        pending = read_json(self.data / PENDING, {})
        ids = [i for i in pending.get("ids", []) if i in INSTALL_ORDER]
        if not ids:
            return False
        if pending.get("reboot") and not self._rebooted(pending.get("time", 0)):
            # Atlas rouvert avant le redémarrage : Docker ne démarrerait pas. Le reste peut avancer.
            wait = [i for i in ids if i in ("docker", "images")]
            ids = [i for i in ids if i not in wait]
            write_json(self.data / PENDING, {**pending, "ids": wait})
            self._log("Redémarre Windows pour finir d'installer Docker : Atlas se rouvrira et terminera seul.")
            if not ids:
                return False
            try:
                self.install_all(ids, resumed=True)
            except ValueError:
                return False
            return True
        count = int(pending.get("count", 0)) + 1
        try:
            (self.data / PENDING).unlink()
        except OSError:
            pass
        if count > MAX_RESUMES:
            self._log("Reprise de l'installation abandonnée après plusieurs redémarrages : ouvre « Tout installer » pour voir ce qui bloque.")
            return False
        self._resumes = count
        try:
            self.install_all(ids, resumed=True)
        except ValueError:
            return False                 # tout est déjà prêt
        self._log(f"Reprise après redémarrage ({count}/{MAX_RESUMES}) : " + ", ".join(ids) + ".")
        return True

    @staticmethod
    def _rebooted(since):
        """Vrai si Windows a redémarré depuis ``since``."""
        try:
            import psutil
            return psutil.boot_time() > since
        except Exception:
            return True

    def _mark(self, rid, state):
        with self.lock:
            self.job["steps"] = {**self.job.get("steps", {}), rid: state}

    def _wait_other(self):
        """Un téléchargement repris au démarrage peut déjà être en cours : l'étape attend sa fin au lieu d'échouer."""
        if self.engine.download.get("active"):
            self._log("Un téléchargement est déjà en cours : cette étape attend sa fin.")
            self._wait_download(False)

    def _wait_download(self, simulation):
        """Attend la fin du téléchargement du modèle (jusqu'à 6 h) en notant la progression tous les 10 %."""
        if simulation or not self.engine:
            return True
        last, end = -10, time.monotonic() + 6 * 3600
        while time.monotonic() < end:
            d = dict(self.engine.download)
            if not d.get("active"):
                done = not str(d.get("text", "")).startswith("Échec")
                self._log(d.get("text") or ("Téléchargement terminé." if done else "Téléchargement interrompu."))
                return done
            if d.get("progress", 0) >= last + 10:
                last = d.get("progress", 0)
                self._log(f"Téléchargement de l'IA : {last} %")
            time.sleep(self.POLL)
        self._log("Téléchargement toujours en cours après 6 h : il continue en arrière-plan.")
        return False

    def _install_all(self, chosen, rows, simulation):
        results, n = {}, len(chosen)
        try:
            for i, rid in enumerate(chosen, 1):
                self._mark(rid, "en cours")
                self._log(f"— Étape {i}/{n} : {rows[rid]['label']} ({rows[rid]['size']})")
                if rid in ("model", "vision") and results.get("ollama") == "échec":
                    results[rid] = "ignorée"; self._log("Ignorée : Ollama n'est pas prêt."); self._mark(rid, "ignorée"); continue
                if rid == "images" and not simulation and (self.reboot_needed or results.get("docker") == "échec"):
                    results[rid] = "plus tard"
                    self._log("Docker sera prêt après le redémarrage de Windows : Atlas téléchargera les images à ce moment-là."
                              if self.reboot_needed else "Docker n'est pas prêt : images remises à plus tard.")
                    self._mark(rid, "plus tard"); continue
                try:
                    if simulation:
                        self._log("Simulation : rien n'est téléchargé ni modifié.")
                        good = True
                    else:
                        good = self._do(rid)
                        if good and rid in ("model", "vision"):
                            good = self._wait_download(simulation)
                            if good and rid == "vision" and self.choices.get("vision") is True:
                                self._forget_vision()
                            if good and rid == "model" and getattr(self, "_model_started", ""):
                                record_installed(self.data, "modeles", item=self._model_started)
                except Skipped as exc:
                    self._log(f"Ignorée : {exc}")
                    results[rid] = "ignorée"; self._mark(rid, "ignorée")
                    if rid == "vision" and self.choices.get("vision") is True:
                        self._forget_vision()
                    continue
                except Exception as exc:
                    good = False
                    self._log(f"Échec : {exc}")
                results[rid] = "faite" if good else "échec"
                self._mark(rid, results[rid])
            later = [r for r, v in results.items() if v == "plus tard"]
            if self.reboot_needed and not simulation:
                # Après le redémarrage, Atlas se relance (clé RunOnce) et termine seul ce qui attend Windows.
                from .windows_setup import relaunch_after_reboot
                wait = [r for r in ("docker", "images") if r in results and results[r] != "échec"]
                write_json(self.data / PENDING, {"ids": wait or later, "count": getattr(self, "_resumes", 0), "time": time.time(), "reboot": True})
                relaunch_after_reboot(APP)
                with self.lock:
                    self.job["reboot"] = True
                self._log("Redémarre Windows pour terminer : appuie sur « Redémarrer maintenant » (ou redémarre plus tard). "
                          "Atlas se rouvrira tout seul et finira l'installation.")
            failed = [rows[r]["label"] for r, v in results.items() if v == "échec"]
            self._log("Installation terminée." + (" En échec : " + "; ".join(failed) + "." if failed else "")
                      + (" Après le redémarrage : " + "; ".join(rows[r]["label"] for r in later) + "." if later else ""))
        finally:
            if not simulation:
                # Même raison : sinon le bandeau « pas d'IA » pourrait rester affiché après une installation réussie.
                try:
                    self.diagnose()
                except Exception:
                    pass
            with self.lock:
                self.job["active"] = False
                self.job["ok"] = all(v != "échec" for v in results.values())


def printable():
    """Sortie redirigée vers un fichier avec Python 3.12 : un signe inconnu de Windows (barre de winget…) devient « ? » au lieu d'arrêter Atlas."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")


def main(argv=None):
    printable()
    p = argparse.ArgumentParser(description="Préparation automatique d'Atlas")
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("installer", help="étapes de l'installeur")
    i.add_argument("--neuronal", action="store_true", help="installer PyTorch adapté au matériel")
    i.add_argument("--evolutive", action="store_true", help="activer l'intelligence évolutive")
    i.add_argument("--modele", action="store_true", help="installer Ollama et le modèle Atlas recommandé")
    i.add_argument("--outils", action="store_true", help="dictée, navigateur d'Atlas, contrôle du PC et 7-Zip")
    i.add_argument("--docker", action="store_true", help="WSL 2, Docker Desktop et ses images")
    i.add_argument("--kicad", action="store_true", help="KiCad et le traceur de pistes")
    i.add_argument("--telephone", action="store_true", help="Tailscale, pour utiliser Atlas depuis un téléphone")
    i.add_argument("--oui", action="store_true", help="ne pas demander de confirmation pour le modèle")
    i.add_argument("--data-dir", type=Path, default=DATA)
    sub.add_parser("diagnostic", help="afficher le profil matériel et l'état de PyTorch")
    t = sub.add_parser("tout", help="« Tout installer » : afficher le plan de ce PC, ou le dérouler en simulation")
    t.add_argument("--simulation", action="store_true", help="dérouler toutes les étapes sans rien télécharger ni modifier")
    t.add_argument("--data-dir", type=Path, default=DATA)
    a = p.parse_args(argv)
    if a.cmd == "installer":
        installer(a.neuronal, a.evolutive, a.modele, ask=not a.oui, data_dir=a.data_dir,
                  extras=[name for name in EXTRAS if getattr(a, name)])
        return 0
    if a.cmd == "tout":
        from .ollama import Engine
        s = Setup(a.data_dir, Engine(a.data_dir), None, None, autostart=False)
        plan = s.plan()
        for r in plan["steps"]:
            mark = "[x]" if r["default"] else "[ ]" if r["needed"] else " ok" if r["checked"] else "  ?"
            print(f"{mark} {r['label']} — {r['size']}" + (f" ({r['note']})" if r["note"] and r["needed"] else ""))
        if not a.simulation:
            return 0
        if not plan["todo"]:
            print("Rien à installer.")
            return 0
        s.install_all(simulation=True)
        s.worker.join(120)
        print("\n".join(s.status()["job"]["log"]))
        return 0 if s.status()["job"]["ok"] else 1
    print(json.dumps({"materiel": detect(), "torch": torch_status(), "modules_manquants": missing_libs()},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

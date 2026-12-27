"""Désinstallation complète d'Atlas (v0.23.0), en deux temps pour que rien ne parte avant l'accord final.

1. ``choisir`` ouvre la fenêtre (``uninstall_ui.py``) : la personne règle ses données, ses modèles et ses logiciels, lit le résumé,
   confirme. Les exports sont faits et vérifiés à ce moment-là. Si l'un d'eux échoue, rien n'est supprimé.
2. ``executer`` applique le plan : modèles, images, logiciels, données, puis restes techniques.

Le programme lui-même (dossier d'installation, environnements Python) est retiré ensuite par ``installeur/atlas.iss`` ou
``DESINSTALLER.bat``, qui lisent le petit fichier de résultat. Python n'est désinstallé qu'à la toute fin, puisqu'il exécute ce code.

Ce qui ne vient pas d'Atlas (d'après ``logiciels_installes.json``), ou dont l'origine est inconnue, n'est jamais coché d'office.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import mesdonnees as md
from .setup_auto import INSTALLED, adopt_python_marker, read_json, write_json

WINDOWS = os.name == "nt"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
OK, CANCELLED, NO_UI = 0, 2, 3
ACTIONS = ("garder", "exporter", "supprimer")
VOICES = {"kokoro": "Voix Kokoro", "qwen": "Voix Qwen3-TTS"}
UNKNOWN = "Origine inconnue : déjà là avant Atlas, ou ajouté par une ancienne version."


# ---------------------------------------------------------------------------- lecture du PC
def run(cmd, timeout=60):
    """(code, sortie) d'une commande ; code -1 si elle n'existe pas ou ne répond pas."""
    try:
        p = subprocess.run([str(x) for x in cmd], capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        return -1, ""
    raw = p.stdout or b""
    if b"\x00" in raw:                      # wsl.exe écrit en UTF-16
        return p.returncode, raw.decode("utf-16-le", "replace").lstrip("\ufeff")
    return p.returncode, raw.decode("utf-8", "replace")


def programs():
    """Programmes déclarés dans « Applications installées » de Windows."""
    if os.name != "nt":
        return []
    import winreg
    out = []
    base = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
    for hive, path in ((winreg.HKEY_CURRENT_USER, base), (winreg.HKEY_LOCAL_MACHINE, base),
                       (winreg.HKEY_LOCAL_MACHINE, base.replace("Software", r"Software\WOW6432Node", 1))):
        try:
            root = winreg.OpenKey(hive, path)
        except OSError:
            continue
        with root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                try:
                    with winreg.OpenKey(root, winreg.EnumKey(root, i)) as k:
                        def value(name):
                            try:
                                return str(winreg.QueryValueEx(k, name)[0])
                            except OSError:
                                return ""
                        if value("DisplayName") and value("SystemComponent") != "1":
                            out.append({"name": value("DisplayName"), "quiet": value("QuietUninstallString"), "uninstall": value("UninstallString"),
                                        "folder": value("InstallLocation"), "user": hive == winreg.HKEY_CURRENT_USER})
                except OSError:
                    continue
    return out


def _manifest_layers(data, blobs, depth=0):
    """Fichiers cités par une fiche. Une liste de fiches (« manifests ») renvoie à d'autres fiches rangées dans blobs."""
    layers = [x for x in [data.get("config"), *(data.get("layers") or [])] if isinstance(x, dict) and x.get("digest")]
    for child in data.get("manifests") or []:
        if depth > 3:
            raise ValueError("fiches trop imbriquées")
        if child.get("digest"):
            digest = child["digest"].replace("sha256-", "sha256:")
            layers.append({"digest": digest, "size": 0})
            child = json.loads((blobs / digest.replace(":", "-")).read_text(encoding="utf-8"))
        layers += _manifest_layers(child, blobs, depth + 1)
    return layers


def ollama_models(folder=None):
    """Modèles lus dans les fiches d'Ollama sur le disque : le moteur n'a pas besoin de tourner.

    Les versions récentes d'Ollama rangent leurs fiches dans ``manifests-v2``, souvent sous forme de liens vers ``blobs`` ;
    un même modèle peut avoir une fiche dans chaque dossier. Une fiche illisible reste signalée (``readable`` à False)."""
    from .model_catalog import ollama_folder
    base = Path(folder or ollama_folder())
    found = {}
    for root in (base / "manifests-v2", base / "manifests"):
        for p in sorted(root.glob("*/*/*/*")) if root.is_dir() else []:
            if p.is_dir():
                continue
            host, space, model, tag = p.relative_to(root).parts
            host = re.sub("%3a", ":", host, flags=re.I)
            name = ("" if host.lower() in ("registry.ollama.ai", "ollama.com") else host + "/") + ("" if space == "library" else space + "/") + model + ":" + tag
            m = found.setdefault(name, {"name": name, "bytes": 0, "weights": "", "digests": [], "files": [], "readable": True})
            m["files"].append(p)
            try:
                raw = p.read_bytes()
                sizes = {x["digest"]: int(x.get("size", 0)) for x in _manifest_layers(json.loads(raw), base / "blobs")}
            except (OSError, AttributeError, KeyError, TypeError, ValueError):
                m["readable"] = False
                continue
            m["digests"] = list(dict.fromkeys([*m["digests"], *sizes, "sha256:" + hashlib.sha256(raw).hexdigest()]))
            if not m["weights"] and sizes:
                m["bytes"], m["weights"] = sum(sizes.values()), max(sizes, key=sizes.get)
    return [found[n] for n in sorted(found)]


def docker_view():
    """{"answers", "images": {nom: octets affichés}, "foreign": nombre d'éléments qui ne viennent pas d'Atlas}."""
    from .sandbox import RUNTIMES, SandboxError, local_docker
    try:
        exe = local_docker()
    except SandboxError:
        return {"answers": False, "exe": "", "images": {}, "foreign": 0}
    ours = {r["image"] for r in RUNTIMES.values()}
    images, foreign = {}, 0
    code, text = run([exe, "image", "ls", "--format", "{{.Repository}}:{{.Tag}}\t{{.Size}}"])
    for line in text.splitlines():
        name, _, size = line.partition("\t")
        if name in ours:
            images[name] = size
        elif name.strip():
            foreign += 1
    code2, text = run([exe, "ps", "-a", "--format", "{{.Names}}"])
    foreign += sum(1 for n in text.split() if not n.startswith("atlas-"))
    code3, text = run([exe, "volume", "ls", "-q"])
    foreign += len(text.split())
    return {"answers": not (code or code2 or code3), "exe": exe, "images": images, "foreign": foreign}


def wsl_distributions():
    """Systèmes Linux installés dans WSL par la personne (ceux de Docker ne comptent pas)."""
    code, text = run(["wsl.exe", "--list", "--quiet"], timeout=30)
    if code:
        return []
    return [x.strip() for x in text.splitlines() if x.strip() and not x.strip().startswith("docker-desktop")]


def python_program(rows):
    """Le Python qui fait tourner Atlas, s'il figure dans les applications Windows, et les modules ajoutés par d'autres."""
    name = f"Python {sys.version_info.major}.{sys.version_info.minor}"
    row = next((r for r in rows if re.match(re.escape(name) + r"\.\d+ \((32|64)-bit\)", r["name"]) and r["quiet"]), None)
    if not row:
        return None, []
    site = Path(sys.base_prefix) / "Lib" / "site-packages"
    extra = [p.name.split("-")[0] for p in site.glob("*.dist-info")] if site.is_dir() else []
    return row, sorted(x for x in extra if x.lower() not in ("pip", "setuptools", "wheel"))


def _item(kind, name, label, size="", ours=False, warning="", text="", admin=False, **more):
    return {"id": kind + ":" + name, "kind": kind, "name": name, "label": label, "size": size, "origin": "atlas" if ours else "inconnue",
            "checked": bool(ours and not warning), "warning": warning, "text": text or ("Installé par Atlas." if ours else UNKNOWN), "admin": admin, **more}


def items(places):
    """Modèles et logiciels présents sur ce PC, avec leur origine. Ne modifie rien."""
    from .ollama import executable
    adopt_python_marker(places.data)
    known = read_json(places.data / INSTALLED, {})
    known = known if isinstance(known, dict) else {}
    out = []

    for key, label in VOICES.items():
        if (places.data / "voix" / key).is_dir():
            out.append(_item("voix", key, label, md.human(md.size(places.data / "voix" / key)), True, text="Rangée dans le dossier d'Atlas."))
    from .savoir.bibliotheques import LIBRARIES
    for key, row in LIBRARIES.items():
        parts = [f for f in (places.data / "bibliotheques").glob(key + ".*") if f.suffix in (".zim", ".partiel")]
        if parts:
            out.append(_item("bibliotheque", key, "Bibliothèque « " + row["nom"] + " »", md.human(sum(f.stat().st_size for f in parts)), True, text="Rangée dans le dossier d'Atlas."))
    bases = places.data / "neuronal" / "bases"
    for p in sorted(bases.iterdir()) if bases.is_dir() else []:
        if p.name != "native" and p.is_dir():
            out.append(_item("base", p.name, f"Poids d'entraînement « {p.name} »", md.human(md.size(p)), True, text="Rangé dans le dossier d'Atlas."))
    hub = Path(os.getenv("HF_HOME") or places.home / ".cache" / "huggingface") / "hub"
    for p in sorted(hub.glob("models--Systran--faster-whisper-*")) if hub.is_dir() else []:
        ours = p.name in known.get("dictee", [])
        out.append(_item("dictee", p.name, "Dictée vocale (Whisper " + p.name.rsplit("-", 1)[-1] + ")", md.human(md.size(p)), ours, path=str(p)))

    models = ollama_models()
    from .vision import NAMES as VISION
    for m in models:
        ours = m["name"].startswith("atlas-") or m["name"] in known.get("modeles", [])
        shares = [o["name"] for o in models if o is not m and o["weights"] and o["weights"] == m["weights"]]
        text = ("Créé par Atlas." if m["name"].startswith("atlas-") else "Téléchargé par Atlas." if ours else UNKNOWN)
        if shares:
            text += " Partage son fichier avec " + ", ".join(shares) + " : la place n'est libérée que si tous partent."
        out.append(_item("modele", m["name"], "Modèle " + m["name"] + (" (IA de vision)" if m["name"] in VISION else ""), md.human(m["bytes"]), ours, text=text))

    from .llamacpp import LlamaCpp
    second = LlamaCpp(places.data)
    for name, m in second.models().items():
        if m["mine"]:           # un fichier ajouté à la main appartient à la personne : il n'est jamais proposé
            out.append(_item("modele", name, "Modèle " + name, md.human(sum(f["size"] for f in m["files"])), True, text="Téléchargé par Atlas dans " + m["folder"] + "."))

    for name, files in original_files(places).items():
        # Rangés dans un dossier choisi par la personne, et utilisables sans Atlas : montrés, jamais cochés d'office.
        weight = sum(Path(f["path"]).stat().st_size for f in files)
        out.append({**_item("origine", name, "Fichier d'origine de " + name, md.human(weight), True,
                            text="Copie rangée par Atlas dans " + str(Path(files[0]["path"]).parent) + ". Elle s'ouvre aussi avec d'autres programmes."
                            + (" C'est le même fichier que dans Ollama : la place n'est libérée que si les deux partent." if any(f["linked"] for f in files) else "")),
                    "checked": False})

    docker = docker_view()
    for name, size in docker["images"].items():
        out.append(_item("image", name, "Image Docker " + name, size, name in known.get("images", [])))

    rows = programs()
    exe = executable()
    if exe:
        foreign = [m["name"] for m in models if not (m["name"].startswith("atlas-") or m["name"] in known.get("modeles", []))]
        warning = "Des modèles qui ne viennent peut-être pas d'Atlas s'en servent : " + ", ".join(foreign[:4]) + ("…" if len(foreign) > 4 else "") + "." if foreign else ""
        row = next((r for r in rows if r["name"].startswith("Ollama")), None)
        out.append(_item("logiciel", "ollama", "Ollama (moteur des modèles)", md.human(md.size(Path(exe).parent)) if WINDOWS else "", "ollama" in known, warning,
                         command=_ollama_command(row), possible=bool(row)))
    if WINDOWS:
        from . import windows_setup as win
        desktop = win.docker_desktop()
        if desktop:
            warning = (f"{docker['foreign']} image(s), conteneur(s) ou volume(s) ne viennent pas d'Atlas : ils seraient effacés aussi." if docker["foreign"] else
                       "" if docker["answers"] else "Docker est arrêté : impossible de voir si tu as d'autres conteneurs. Démarre-le, puis appuie sur « Revérifier ».")
            out.append(_item("logiciel", "docker", "Docker Desktop (bac à sable)", "", "docker" in known, warning, admin=True,
                             command=str(desktop.parent / "Docker Desktop Installer.exe"), possible=(desktop.parent / "Docker Desktop Installer.exe").is_file()))
        kicad = kicad_uninstaller()
        if kicad:                     # v0.35.0 : installé depuis l'Atelier PCB
            out.append(_item("logiciel", "kicad", "KiCad (cartes électroniques)", "", "kicad" in known, admin=True, command=str(kicad), possible=True))
        row = next((r for r in rows if r["name"].startswith("Tailscale")), None)
        if row:                       # v0.40.0 : installé pour l'accès par téléphone
            code = msi_code(row)
            out.append(_item("logiciel", "tailscale", "Tailscale (accès par téléphone)", "", "tailscale" in known, admin=True, command=code, possible=bool(code)))
        if win.wsl_ready():
            others = wsl_distributions()
            out.append(_item("logiciel", "wsl", "WSL 2 (sous-système Linux)", "", "wsl" in known,
                             "Tu as d'autres systèmes Linux : " + ", ".join(others[:4]) + "." if others else "", admin=True, possible=True))
        row, extra = python_program(rows)
        if row:
            out.append(_item("logiciel", "python", row["name"], "", "python" in known,
                             "D'autres modules y sont installés : " + ", ".join(extra[:4]) + ("…" if len(extra) > 4 else "") + "." if extra else "",
                             command=row["quiet"], possible=True))
    return out


def original_files(places):
    """{IA: fichiers} des copies faites par « Fichiers d'origine » et encore présentes."""
    from types import SimpleNamespace
    from .originals import Originals
    try:
        return {n: f for n, f in Originals(places.data, SimpleNamespace(), None).view()["files"].items() if f}
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        return {}


def remove_originals(name, places):
    base, left = Path(read_json(places.data / "originaux_ia.json", {}).get("folder") or places.home / "IA d'Atlas"), False
    for f in original_files(places).get(name, []):
        path = Path(f["path"])
        left |= not md.remove(path)
        for folder in path.parents:                        # dossiers de rangement devenus vides, sans remonter plus haut
            if folder != base and base not in folder.parents:
                break
            try:
                folder.rmdir()
            except OSError:
                break
    return left


def msi_code(row):
    """Code {…} d'un programme installé par Windows Installer, ou "" s'il a son propre désinstallateur."""
    m = re.search(r"msiexec.*?(\{[0-9A-F-]{36}\})", row["quiet"] + " " + row["uninstall"], re.I)
    return m[1] if m else ""


def remove_tailscale(code, log=print):
    from . import windows_setup as win
    from .telephone import tailscale
    log("Windows va te demander l'autorisation pour désinstaller Tailscale : réponds Oui.")
    msiexec = str(Path(os.getenv("SystemRoot", r"C:\Windows")) / "System32" / "msiexec.exe")
    win.run_installer(msiexec, ["/x", code, "/quiet", "/norestart"], True, lambda t: log("Autorisation refusée : Tailscale reste en place.") if "refusée" in t else None, timeout=900)
    return [] if _wait(lambda: not tailscale(), 60) else ["Tailscale"]


def close_phone(places, log=print):
    """Referme la porte ouverte dans Tailscale pour le téléphone : sans cela, elle resterait dans ses réglages après Atlas."""
    from .telephone import Phone, tailscale
    phone = Phone(places.data, None)
    if not phone.config["on"] or not tailscale():
        return []
    error = phone.disable()["error"]
    if error:
        log("Accès par téléphone : " + error)
        return ["L'accès par téléphone dans Tailscale"]
    log("Accès par téléphone refermé.")
    return []


def close_bell(places, log=print):
    """Retire aussi de Tailscale les deux chemins des autres PC : la sonnette et la porte du mini-datacenter."""
    from .parc.porte import PORT as GATE
    from .parc.sonnette import PORT as BELL
    from .telephone import command, tailscale
    if not tailscale():
        return []
    left = []
    for port in (BELL, GATE):
        try:
            tcp = ((json.loads(command(["serve", "status", "--json"]) or "{}") or {}).get("TCP") or {}).get(str(port)) or {}
            if tcp.get("TCPForward") == f"127.0.0.1:{port}":       # posé par Atlas ; un autre usage du port n'est pas touché
                command(["serve", f"--tcp={port}", "off"])
        except ValueError as exc:
            log(f"Chemin {port} dans Tailscale : {exc}")
            left.append(f"Le chemin {port} dans Tailscale")
    return left


def kicad_uninstaller():
    """Désinstallateur du KiCad trouvé sur ce PC, ou None."""
    from .pcb.kicad import find
    found = find()
    return next(iter(sorted(Path(found["cli"]).parent.parent.glob("uninstall*.exe"))), None) if found and WINDOWS else None


def _ollama_command(row):
    if not row:
        return ""
    return row["quiet"] or (row["uninstall"] + " /VERYSILENT /NORESTART /SUPPRESSMSGBOXES" if row["uninstall"] else "")


# ---------------------------------------------------------------------------- plan
def default_plan(places, rows=None):
    """Ce qui est proposé d'office : toutes les données gardées, et seulement ce qui vient d'Atlas coché."""
    return {"data": {k: "garder" for k in md.IDS}, "items": [r["id"] for r in (items(places) if rows is None else rows) if r["checked"]],
            "destination": str(places.home / "Documents")}


def problems(plan, rows):
    """Choix qui ne vont pas ensemble, en clair. Vide si le plan est applicable."""
    by_id = {r["id"]: r for r in rows}
    chosen = set(plan.get("items", []))
    out = []
    if set(plan.get("data", {})) - set(md.IDS) or any(a not in ACTIONS for a in plan.get("data", {}).values()):
        out.append("Choix inconnu pour une donnée.")
    if chosen - set(by_id):
        out.append("Un élément choisi n'est plus sur ce PC : appuie sur « Revérifier ».")
    if "logiciel:wsl" in chosen and "logiciel:docker" in by_id and "logiciel:docker" not in chosen:
        out.append("Docker a besoin de WSL 2 : coche aussi Docker, ou garde WSL 2.")
    out += [f"{by_id[i]['label']} : désinstallateur introuvable. Retire-le depuis les Paramètres de Windows." for i in sorted(chosen & set(by_id))
            if by_id[i].get("possible") is False]
    return out


def summary(plan, rows, places):
    """Deux listes lisibles : ce qui part, ce qui reste."""
    by_id = {r["id"]: r for r in rows}
    chosen = plan["items"]
    goes = ["Le programme Atlas IA, ses raccourcis, ses environnements Python (PyTorch compris) et ses fichiers temporaires"]
    stays = []
    for row in md.inventory(places):
        action = plan["data"].get(row["id"], "garder")
        text = row["label"] + ("" if row["empty"] else f" ({row['size']})")
        if row["empty"]:
            continue
        if action == "garder":
            stays.append(text)
        else:
            goes.append(text + (" : copiés d'abord dans ton dossier d'export" if action == "exporter" else " : EFFACÉS DÉFINITIVEMENT"))
    for i, r in by_id.items():
        (goes if i in chosen else stays).append(r["label"] + (f" ({r['size']})" if r["size"] else ""))
    return goes, stays


# ---------------------------------------------------------------------------- arrêt d'Atlas
def close_atlas(places, log=print):
    """Ferme Atlas et ses tâches, sinon Windows refuse d'effacer leurs fichiers. Vrai si tout est arrêté."""
    from . import instance
    if places.data.is_dir():
        instance.close(places.data)
    try:
        import psutil
    except ImportError:
        return True
    mine = {os.getpid(), *(p.pid for p in psutil.Process().parents())}
    root = os.path.normcase(os.path.realpath(places.app)) + os.sep
    targets = []
    for p in psutil.process_iter(["pid", "exe", "cmdline"]):
        exe = p.info["exe"]
        if not exe or not os.path.isabs(exe) or p.info["pid"] in mine:
            continue
        if os.path.normcase(os.path.realpath(exe)).startswith(root):
            targets += [p, *_children(p)]
    for p in targets:
        if p.pid in mine:
            continue
        try:
            p.kill()
        except psutil.Error:
            pass
    gone, alive = psutil.wait_procs([p for p in targets if p.pid not in mine], timeout=15)
    from .ollama import _kill, _image_name, listening_pids
    for pid in listening_pids():            # moteur d'Atlas (port 11435), jamais l'Ollama personnel (11434)
        if _image_name(pid).startswith("ollama"):
            _kill(pid)
    if alive:
        log("Encore ouvert : " + ", ".join(sorted({_name(p) for p in alive})))
    return not alive


def _children(p):
    try:
        return p.children(recursive=True)
    except Exception:
        return []


def _name(p):
    try:
        return p.name()
    except Exception:
        return str(p.pid)


# ---------------------------------------------------------------------------- exécution
def remove_models(names, places, log=print):
    """Supprime des modèles par le moteur Ollama. S'il ne démarre pas, efface leurs fiches et leurs fichiers devenus inutiles."""
    from .ollama import OllamaError, environment, executable, port_busy, request
    from .llamacpp import LlamaCpp, is_llama
    second, failed = LlamaCpp(places.data), []
    for n in [n for n in names if is_llama(n)]:
        try:
            second.delete(n)
            log("Supprimé : modèle " + n)
        except (OSError, ValueError) as exc:
            log(f"Modèle {n} : {exc}")
            failed.append("Modèle " + n)
    names = [n for n in names if not is_llama(n)]
    if not names:
        return failed
    exe, child, left = executable(), None, []
    if exe and not port_busy():
        try:
            child = subprocess.Popen([exe, "serve"], env=environment(places.data), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
            for _ in range(60):
                if port_busy():
                    break
                time.sleep(0.5)
        except OSError:
            pass
    try:
        if exe and port_busy():
            for n in names:
                try:
                    with request("/api/delete", {"model": n, "name": n}, timeout=120, method="DELETE"):
                        pass
                    log("Supprimé : modèle " + n)
                except OllamaError as exc:
                    log(f"Modèle {n} : {exc}")
    finally:
        if child:
            child.terminate()
            try:
                child.wait(10)
            except subprocess.TimeoutExpired:
                child.kill()
    rows = ollama_models()
    doomed = [m for m in rows if m["name"] in names]
    if doomed:
        from .model_catalog import ollama_folder
        for f in [f for m in doomed for f in m["files"]]:
            md.remove(f)
        others = ollama_models()
        used = {d for m in others for d in m["digests"]}
        # Une fiche illisible peut citer n'importe quel fichier : dans le doute, aucun fichier n'est effacé.
        for d in {d for m in doomed for d in m["digests"]} - used if all(m["readable"] for m in others) else ():
            if re.fullmatch(r"sha256:[0-9a-f]{64}", d):
                md.remove(Path(ollama_folder()) / "blobs" / d.replace(":", "-"))
    left = [m["name"] for m in ollama_models() if m["name"] in names]
    return failed + ["Modèle " + n for n in left]


def _wait(gone, seconds=180):
    """Un désinstallateur rend souvent la main avant d'avoir fini : attendre le résultat, pas le processus."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if gone():
            return True
        time.sleep(1)
    return gone()


def remove_ollama(row, places, log=print):
    from .model_catalog import ollama_folder
    from .ollama import executable
    log("Désinstallation d'Ollama…")
    try:
        subprocess.run(row["command"], timeout=600, creationflags=NO_WINDOW)       # commande déclarée à Windows par Ollama
    except (OSError, subprocess.TimeoutExpired) as exc:
        log(f"Ollama : {exc}")
    if not _wait(lambda: not executable()):
        return False
    if not os.getenv("OLLAMA_MODELS") and not ollama_models() and Path(ollama_folder()).parent == places.home / ".ollama":
        md.remove(places.home / ".ollama")                  # plus aucun modèle : réglages et historique d'Ollama
    return True


def admin_script(docker="", wsl=False):
    """Script lancé une seule fois en administrateur : une seule fenêtre d'autorisation pour Docker et WSL."""
    lines = ["$ErrorActionPreference='Continue'"]
    if docker:
        lines += ["Get-Process 'Docker Desktop' -ErrorAction SilentlyContinue | Stop-Process -Force",
                  "Start-Process -FilePath '" + docker.replace("'", "''") + "' -ArgumentList 'uninstall','--quiet' -Wait"]
    if wsl:
        lines += ["wsl.exe --shutdown", "wsl.exe --uninstall"]
    return "\n".join(lines)


def remove_admin(docker, wsl, places, log=print):
    """Docker Desktop et WSL 2. Renvoie les noms de ce qui est encore là."""
    import base64
    from . import windows_setup as win
    log("Windows va te demander l'autorisation pour désinstaller " + " et ".join(x for x in ("Docker Desktop" if docker else "", "WSL 2" if wsl else "") if x) + " : réponds Oui.")
    # Le script est passé dans la commande, pas dans un fichier qu'un autre programme pourrait changer avant son lancement.
    code = base64.b64encode(admin_script(docker, wsl).encode("utf-16-le")).decode()
    win.run_installer("powershell.exe", ["-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-EncodedCommand", code], True,
                      lambda t: log("Autorisation refusée : ces logiciels restent en place.") if "refusée" in t else None, timeout=1800)
    left = []
    if docker:
        if _wait(lambda: not win.docker_desktop(), 60):
            roaming = Path(os.getenv("APPDATA") or places.home / "AppData/Roaming")
            for p in (places.local / "Docker", roaming / "Docker", roaming / "Docker Desktop"):
                md.remove(p)                                # disque virtuel de Docker : plusieurs Go
        else:
            left.append("Docker Desktop")
    if wsl and not _wait(lambda: win.wsl_ready() is False, 60):
        left.append("WSL 2")
    return left


def remove_kicad(command, log=print):
    from . import windows_setup as win
    log("Windows va te demander l'autorisation pour désinstaller KiCad : réponds Oui.")
    mine = Path(command).is_relative_to(os.getenv("LOCALAPPDATA") or "?")          # installé à la main pour cette seule personne
    win.run_installer(command, ["/currentuser" if mine else "/allusers", "/S"], not mine, lambda t: log("Autorisation refusée : KiCad reste en place.") if "refusée" in t else None, timeout=1800)
    return [] if _wait(lambda: not kicad_uninstaller(), 120) else ["KiCad"]


def _shortcuts(places):
    """Anciens raccourcis d'Atlas, créés par des versions que l'installeur ne connaît pas."""
    if os.name != "nt":
        return
    from .raccourcis import _LISTER
    from .windows_setup import powershell
    try:
        found = json.loads(powershell(_LISTER)[1] or "[]")
    except ValueError:
        return
    root = os.path.normcase(os.path.realpath(places.app)) + os.sep
    for r in found if isinstance(found, list) else []:
        target = str(r.get("target") or "")
        if os.path.isabs(target) and os.path.normcase(os.path.realpath(target)).startswith(root):
            md.remove(r["path"])


def execute(plan, places, log=print):
    """Applique un plan accepté. Chaque étape est indépendante : un refus n'arrête pas les autres. Renvoie le compte rendu."""
    rows = items(places)
    wrong = problems(plan, rows)
    if wrong:
        raise ValueError(" ".join(wrong))
    if any(a == "exporter" for a in plan["data"].values()):
        folder, data = md.read_export(plan.get("export") or "")            # l'export doit exister et être intact
        missing = [md.LABELS[k] for k, a in plan["data"].items() if a == "exporter" and k not in data["types"]]
        if missing:
            raise ValueError("L'export ne contient pas : " + ", ".join(missing) + ". Rien n'a été supprimé.")
    chosen = [r for r in rows if r["id"] in plan["items"]]
    pick = lambda kind: [r for r in chosen if r["kind"] == kind]
    soft = {r["name"]: r for r in pick("logiciel")}
    left = []

    def step(label, fn):
        try:
            left.extend(fn() or [])
        except Exception as exc:
            log(f"{label} : {exc}")
            left.append(label)

    if not close_atlas(places, log):
        left.append("Une tâche d'Atlas encore ouverte")
    step("Accès par téléphone", lambda: close_phone(places, log))
    step("Accès des autres PC", lambda: close_bell(places, log))
    for r in pick("origine"):                              # avant les modèles et les réglages, qui disent où sont ces copies
        step(r["label"], lambda r=r: [r["label"]] if remove_originals(r["name"], places) else [])
    step("Modèles", lambda: remove_models([r["name"] for r in pick("modele")], places, log))
    if "docker" not in soft:
        for r in pick("image"):
            step(r["label"], lambda r=r: [] if run([docker_view()["exe"] or "docker", "image", "rm", r["name"]], 120)[0] == 0 else [r["label"]])
    if "ollama" in soft:
        step("Ollama", lambda: [] if remove_ollama(soft["ollama"], places, log) else ["Ollama"])
    if "docker" in soft or "wsl" in soft:
        step("Docker et WSL", lambda: remove_admin(soft["docker"]["command"] if "docker" in soft else "", "wsl" in soft, places, log))
    if "kicad" in soft:
        step("KiCad", lambda: remove_kicad(soft["kicad"]["command"], log))
    if "tailscale" in soft:
        step("Tailscale", lambda: remove_tailscale(soft["tailscale"]["command"], log))
    for r in pick("voix"):
        step(r["label"], lambda r=r: [] if md.remove(places.data / "voix" / r["name"]) else [r["label"]])
    for r in pick("bibliotheque"):
        step(r["label"], lambda r=r: [] if all([md.remove(f) for f in (places.data / "bibliotheques").glob(r["name"] + ".*")]) else [r["label"]])
    for r in pick("base"):
        step(r["label"], lambda r=r: [] if md.remove(places.data / "neuronal" / "bases" / r["name"]) else [r["label"]])
    for r in pick("dictee"):
        step(r["label"], lambda r=r: [] if md.remove(r["path"]) else [r["label"]])

    doomed = [k for k, a in plan["data"].items() if a != "garder"]
    if doomed:
        step("Données", lambda: md.delete(places, doomed, log))
    step("Fichiers temporaires", lambda: clean_technical(places, set(doomed) == set(md.IDS)))
    step("Raccourcis", lambda: _shortcuts(places))
    if os.name == "nt":
        from .windows_setup import relaunch_after_reboot
        step("Reprise après redémarrage", lambda: relaunch_after_reboot(places.app, enable=False) and None)
    if not left:
        log("Terminé.")
    return {"left": left, "env": plan["data"].get("reglages", "garder") == "garder", "backups": plan["data"].get("sauvegardes", "garder") == "garder",
            "python": soft["python"]["command"] if "python" in soft else "", "export": plan.get("export", "")}


def clean_technical(places, everything):
    """Journaux, caches et fichiers de service. La base et le registre des logiciels restent si des données sont gardées."""
    left = []
    keep = set() if everything else {md.DB, md.DB + "-wal", md.DB + "-shm", INSTALLED, md.DONE}
    if places.data.is_dir():
        for p in list(places.data.iterdir()):
            if (p.name in md.TECHNICAL or p.name.endswith((".log", ".tmp"))) and p.name not in keep and not md.remove(p):
                left.append(str(p))
        prune(places.data)
    if not md.remove(places.webview):
        left.append(str(places.webview))
    return left


def prune(root):
    """Retire les dossiers vides, du plus profond au plus haut."""
    for folder, dirs, files in os.walk(root, topdown=False):
        if not md.is_link(folder):
            try:
                os.rmdir(folder)            # refuse de lui-même un dossier non vide
            except OSError:
                pass


def write_result(path, report):
    """Fichier lu par atlas.iss et DESINSTALLER.bat : ce qu'il leur reste à garder, et la commande qui retire Python.

    Le dossier de la personne y est écrit %LOCALAPPDATA% : un nom de compte accentué serait mal relu."""
    local = os.getenv("LOCALAPPDATA")
    if local:
        report = {**report, "python": re.sub(re.escape(local), lambda _: "%LOCALAPPDATA%", report["python"], flags=re.I)}
    Path(path).write_text("[atlas]\nenv=%d\nsauvegardes=%d\npython=%s\n" % (report["env"], report["backups"], report["python"]), encoding="utf-8")


def main(argv=None):
    p = argparse.ArgumentParser(description="Désinstaller Atlas")
    p.add_argument("action", choices=["inventaire", "choisir", "executer"])
    p.add_argument("--plan", type=Path, help="fichier où écrire (choisir) ou lire (executer) les choix")
    p.add_argument("--resultat", type=Path)
    p.add_argument("--silencieux", action="store_true", help="executer sans fenêtre")
    a = p.parse_args(argv)
    places = md.Places()
    from .stockage import apply
    apply(places.data)                      # v0.32.0 : IA d'Ollama déplacées sur un autre disque
    if a.action == "inventaire":
        print(json.dumps({"donnees": md.inventory(places), "elements": items(places)}, ensure_ascii=False, indent=2))
        return OK
    if not a.plan:
        p.error("--plan est obligatoire")
    try:
        from . import uninstall_ui as ui
        window = not a.silencieux and ui.available()
    except ImportError:
        window = False
    if a.action == "choisir":
        if not window:
            return NO_UI
        plan = ui.choose(places)
        if plan is None:
            return CANCELLED
        write_json(a.plan, plan)
        return OK
    plan = read_json(a.plan, None)
    if not isinstance(plan, dict) or not isinstance(plan.get("data"), dict) or not isinstance(plan.get("items"), list):
        print("Plan de désinstallation illisible : rien n'est supprimé.")
        return 1
    try:
        report = ui.work(plan, places) if window else execute(plan, places)
    except ValueError as exc:
        print(exc)
        return 1
    if report is None:
        return 1
    if a.resultat:
        write_result(a.resultat, report)
    for x in report["left"]:
        print("Reste à retirer : " + x)
    return OK


if __name__ == "__main__":
    sys.exit(main())

"""Diagnostic du moteur des IA (v0.27.0) : chaque ligne est un contrôle réel, fait au moment où la page s'ouvre.

Le seul appel vers Internet demande à ollama.com si son serveur répond : aucune donnée n'est envoyée.
"""
import os
import re
import tempfile
import time
import urllib.error
import urllib.request

REGISTRY = "https://registry.ollama.ai/v2/"
VARIABLES = ("OLLAMA_MODELS", "OLLAMA_HOST", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY")
LOG_BYTES = 200_000


def row(label, status, detail):
    return {"label": label, "status": status, "detail": detail}


def online(timeout=5):
    """(joignable, détail). Une réponse, même un refus, prouve que la connexion marche."""
    try:
        with urllib.request.urlopen(urllib.request.Request(REGISTRY, method="HEAD"), timeout=timeout):
            return True, ""
    except urllib.error.HTTPError as exc:
        return exc.code < 500, f"réponse {exc.code}"
    except (OSError, ValueError) as exc:
        return False, str(getattr(exc, "reason", exc))[:160]


def log_errors(path, count=3):
    """Dernières erreurs du moteur depuis son dernier démarrage."""
    try:
        with (path / "ollama.log").open("rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - LOG_BYTES))
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    text = text[text.rfind("server config"):] if "server config" in text else text
    lines = [x for x in text.splitlines() if re.search(r"level=ERROR|^Error:|panic:", x)]
    return [re.sub(r"^time=\S+ level=\w+ (source=\S+ )?", "", x)[:300] for x in lines[-count:]]


def proxy_only(value):
    """Un proxy peut contenir un mot de passe : il n'est jamais affiché."""
    return re.sub(r"//[^/@]*@", "//***@", value)


def report(engine):
    from .model_catalog import disk_free, ollama_folder
    from .ollama import PORT, _image_name, executable, listening_pids, request
    rows, exe = [], executable()
    rows.append(row("Programme Ollama", "ok" if exe else "erreur", exe or "Introuvable. « Réparer automatiquement » l'installe."))
    alive, version, delay = engine.ready(), "", 0
    if alive:
        try:
            start = time.monotonic()
            with request("/api/version", timeout=5) as r:
                import json
                version = str(json.load(r).get("version", ""))
            delay = round((time.monotonic() - start) * 1000)
        except Exception:
            pass
    rows.append(row("Moteur d'Atlas", "ok" if version else "erreur",
                    f"Il répond en {delay} ms sur le port {PORT}, version {version}." if version else
                    "Il est lancé, mais il ne répond pas." if alive else engine.status_message or "Il est arrêté."))
    mine = engine.child.pid if alive else None
    others = [p for p in listening_pids() if p != mine]
    if others:
        rows.append(row(f"Port {PORT}", "erreur" if not version else "attention",
                        "Occupé par " + ", ".join(f"{_image_name(p) or 'un programme inconnu'} (numéro {p})" for p in others) + "."))
    second = engine.llama.view() if engine.llama else None
    if second:
        text = (f"llama.cpp {second['version']} est installé." + (f" Il fait tourner {second['loaded']}." if second["loaded"] else "") if second["installed"] else
                "llama.cpp n'est pas installé : Atlas l'ajoute tout seul (30 Mo) quand une IA en a besoin." if second["possible"] else "llama.cpp n'existe pas pour ce type d'ordinateur.")
        rows.append(row("Second moteur", "ok" if second["installed"] else "info", text))
        if second["missing"]:
            rows.append(row("IA introuvables", "attention", ", ".join(second["missing"]) + ". Rebranche le disque où elles sont."))
    folder = ollama_folder()
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=folder):
            pass
        free = disk_free(folder)
        rows.append(row("Dossier des IA", "ok" if free >= 10 else "attention", f"{folder} · {free:.0f} Go libres."))
    except OSError as exc:
        rows.append(row("Dossier des IA", "erreur", f"{folder} : écriture impossible ({exc.strerror or exc})."))
    found = [f"{k} = {proxy_only(os.environ[k])}" for k in VARIABLES if os.environ.get(k)]
    rows.append(row("Réglages de Windows", "info", ("Pris en compte : " + " ; ".join(found) + ".") if found else "Aucun réglage particulier : c'est le cas normal."))
    good, why = online()
    rows.append(row("Internet", "ok" if good else "attention",
                    "Le serveur des IA répond." if good else f"Le serveur des IA ne répond pas ({why}). Les IA déjà installées marchent quand même."))
    wait, now = engine.pending().get("name", ""), engine.download
    if now.get("active"):
        rows.append(row("Téléchargement", "info", now.get("text", "En cours.")))
    elif wait:
        rows.append(row("Téléchargement", "attention", f"{wait} est à reprendre."))
    bad = [f"{n} : {t.get('detail', '')}" for n, t in engine.tests().items() if not t.get("ok")]
    if bad:
        rows.append(row("Essai des IA", "erreur", " ; ".join(bad)))
    errors = log_errors(engine.path)
    rows.append(row("Journal du moteur", "attention" if errors else "ok", " | ".join(errors) if errors else "Aucune erreur depuis son démarrage."))
    return {"rows": rows, "ok": not any(r["status"] == "erreur" for r in rows)}

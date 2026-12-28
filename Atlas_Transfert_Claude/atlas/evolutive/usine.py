"""PyTorch vu depuis Atlas (v0.63.1).

PyTorch est rangé dans ``.venv_neural``, l'environnement des moteurs. Le serveur, lui, tourne dans ``.venv`` et ne peut pas
l'importer : il ne doit donc jamais conclure que PyTorch manque parce que ``import torch`` échoue chez lui.

- ``state`` : ce que la page « Croissance neuronale » affiche, sans lancer PyTorch.
- ``integrate`` : remet à DNGE un réseau entraîné par le mini-datacenter, dans l'environnement qui a PyTorch.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from . import guardian, tasks_data
from .dnge import DNGE, exact_accuracy, torch_available
from .store import Store

ERROR = "pytorch_erreur"        # écrit par les moteurs à leur démarrage : pourquoi PyTorch, présent, refuse de démarrer
ABSENT = "Gardé dans le dossier des données : PyTorch est nécessaire pour l'intégrer à l'usine neuronale."


def version():
    """Version de PyTorch dans l'environnement des moteurs, « » s'il n'y est pas. Lue dans ses fichiers : l'importer prend plusieurs secondes."""
    executable_dir = Path(guardian.worker_python()).parent
    # Un Python Windows standard place python.exe à la racine, contrairement à un venv (Scripts/python.exe).
    # Sous Unix, le Python est normalement dans bin/. Dans tous les cas, ne lire que son propre environnement.
    home = executable_dir.parent if executable_dir.name.lower() in ("scripts", "bin") else executable_dir
    for file in (home / "Lib/site-packages/torch/version.py", *home.glob("lib/python*/site-packages/torch/version.py")):
        try:
            found = re.search(r"__version__\s*=\s*['\"]([^'\"]+)", file.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if found:
            return found[1]
    if torch_available():               # Atlas lancé à la main dans un environnement qui a PyTorch
        import torch
        return str(torch.__version__)
    return ""


def state(store):
    found = version()
    error = (store.get_meta(ERROR) or "") if found else ""
    return {"pytorch": bool(found) and not error, "pytorch_version": found, "pytorch_erreur": error}


def add(store, folder, name, best, machines):
    """Vérifie le réseau reçu, puis le met en service s'il ne fait pas moins bien. (phrase, intégré ?)"""
    from ..parc import appareil
    from ..parc.apprentissage import to_torch
    dnge, task = DNGE(store, folder), tasks_data.get(name)
    model, spec = to_torch(best["plan"], best["poids"], dnge.known_ops())
    again = exact_accuracy(model, task["sealed"])
    if abs(again - best["test_scelle"]) > 0.005:
        return "Refusé : la note recalculée par l'usine neuronale est différente.", False
    before = dnge.active(name)
    old = json.loads(before["metrics"]).get("test_scellé", 0) if before else None
    metrics = {"validation": best["validation"], "test_scellé": again, "paramètres": appareil.count(best["plan"]),
               "durée_s": round(sum(w["secondes"] for w in best["travail"].values()), 1), "appareil": "mini-datacenter", "machines": machines}
    kept = old is None or again >= old
    nid = dnge.save(model, spec, name, metrics, "mini-datacenter", before["id"] if before else None, state="candidat" if kept else "rejeté")
    if kept:
        row = dnge.activate(nid, "entraîné par le mini-datacenter, sans régression", expected_active=before["id"] if before else None)
        if row["state"] != "actif":
            return "Gardé sans activation : le réseau a changé ou a été éteint.", False
        return "Intégré à l'usine neuronale." if old is None else f"Intégré : il remplace un réseau à {old:.0%}.", True
    return f"Non intégré : le réseau en service fait mieux ({old:.0%}).", False


def integrate(store, folder, name, best, machines):
    """Comme ``add``, depuis le serveur : passe par le Python des moteurs quand celui d'Atlas n'a pas PyTorch."""
    if torch_available():
        return add(store, folder, name, best, machines)
    if not version():
        return ABSENT, False
    job = json.dumps({"base": str(Path(store.path).resolve()), "dossier": str(Path(folder).resolve()), "nom": name, "machines": machines,
                      "best": {k: best[k] for k in ("plan", "poids", "validation", "test_scelle", "travail")}})
    try:
        out = subprocess.run([guardian.worker_python(), "-m", "atlas.evolutive.usine"], input=job, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=300, cwd=str(guardian.PROJECT), env={**os.environ, "PYTHONUTF8": "1"},
                             creationflags=0x00004000 | 0x08000000 if os.name == "nt" else 0)          # priorité basse, sans fenêtre
        if out.returncode == 0:
            verdict, kept = json.loads(out.stdout.strip().splitlines()[-1])
            return verdict, kept
        why = (out.stderr.strip().splitlines() or ["arrêt inattendu"])[-1]
    except subprocess.TimeoutExpired:
        why = "aucune réponse en 5 minutes"
    except (OSError, ValueError, IndexError) as exc:
        why = str(exc) or type(exc).__name__
    return f"Gardé dans le dossier des données : PyTorch n'a pas pu l'intégrer ({why[:200]}).", False


def main():
    job = json.loads(sys.stdin.read())
    print(json.dumps(add(Store(job["base"]), job["dossier"], job["nom"], job["best"], job["machines"]), ensure_ascii=False))


if __name__ == "__main__":
    main()

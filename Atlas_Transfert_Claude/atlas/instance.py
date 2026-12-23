"""Un seul Atlas à la fois sur les mêmes données.

Le verrou est tenu par le système tant que le serveur vit : il disparaît avec lui, même après un plantage ou une
coupure. Un fichier ``atlas.verrou`` resté sur le disque ne bloque donc jamais le démarrage suivant.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

NAME = "atlas.verrou"
ALREADY_RUNNING = 23     # code de sortie reconnu par Atlas-IA.exe (bureau/src-tauri/src/main.rs)
_LOCK_AT = 1 << 20       # Windows interdit la lecture de l'octet verrouillé : on le prend loin du texte


def acquire(folder):
    """Fichier verrouillé, à garder ouvert, ou None si un autre Atlas utilise déjà ces données."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    f = open(folder / NAME, "a+", encoding="utf-8")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(_LOCK_AT)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


def announce(f, url):
    """Note l'adresse et le processus de cet Atlas, pour un second lancement."""
    f.seek(0)
    f.truncate()
    f.write(json.dumps({"pid": os.getpid(), "url": url}))
    f.flush()


def running(folder):
    """Ce que l'Atlas ouvert a noté : {"pid", "url"}, ou {}."""
    try:
        data = json.loads((Path(folder) / NAME).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def close(folder, wait=15):
    """Arrête l'Atlas qui tient le verrou, et ses tâches. Vrai si les données sont libres ensuite."""
    f = acquire(folder)
    if f:
        f.close()
        return True
    try:
        import psutil
        p = psutil.Process(int(running(folder)["pid"]))
        # Le numéro peut avoir été repris par un autre programme : ne fermer qu'un serveur d'Atlas.
        if not any(Path(a).name == "lancer.py" or a == "atlas.server" for a in p.cmdline()):
            return False
        for child in p.children(recursive=True) + [p]:
            try:
                child.kill()
            except psutil.Error:
                pass
    except Exception as exc:
        print(f"Atlas déjà ouvert, impossible à fermer : {exc}", flush=True)
        return False
    end = time.time() + wait
    while time.time() < end:
        f = acquire(folder)
        if f:
            f.close()
            return True
        time.sleep(0.2)
    return False


def main(argv=None):
    from .server import DATA
    p = argparse.ArgumentParser(description="Gérer l'Atlas déjà ouvert")
    p.add_argument("action", choices=["fermer"])
    p.add_argument("--data-dir", type=Path, default=DATA)
    return 0 if close(p.parse_args(argv).data_dir) else 1


if __name__ == "__main__":
    sys.exit(main())

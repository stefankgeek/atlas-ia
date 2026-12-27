"""Contrôle de l'essentiel, lancé par la mise à jour : ``python -m atlas.verification``.

Il répond à une seule question : cette version d'Atlas démarre-t-elle, protège-t-elle l'accès, et garde-t-elle
ce qu'on lui confie ? Un échec ici est grave : la mise à jour revient à la version précédente. Les défauts plus
petits sont cherchés par les tests du dossier ``tests``, lancés sous Windows avant chaque publication (voir ``updater.py``).

Tout se passe dans un dossier temporaire : les données de l'utilisateur ne sont ni lues ni modifiées.
"""
import http.client
import json
import os
import sys
import tempfile
import threading
import traceback
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def code_lisible(folder, tmp):
    """Un fichier abîmé ou écrit pour une autre version de Python est repéré ici, même s'il sert rarement."""
    for p in [ROOT / "lancer.py", *sorted((ROOT / "atlas").rglob("*.py"))]:
        compile(p.read_bytes(), str(p), "exec")


def interface_et_memoire(folder, tmp):
    from .memory import Memory
    from .server import AppServer, Handler, State
    state = State(folder)
    state.engine.hw_at = float("-inf")      # /api/status relit le matériel, comme il le fait après 30 secondes
    server = AppServer(("127.0.0.1", 0), Handler)
    server.state = state
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"

    def call(path, body=None, token=True):
        conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=60)
        headers = {"Content-Type": "application/json", "Origin": base}
        if token:
            headers["X-Local-Token"] = state.token
        try:
            conn.request("GET" if body is None else "POST", path, headers=headers,
                         body=None if body is None else json.dumps(body))
            r = conn.getresponse()
            return r.status, r.read()
        finally:
            conn.close()

    def attendu(ok, message):
        if not ok:
            raise RuntimeError(message)

    for path in ("/", "/app.js", "/code.js", "/style.css", "/api/status", "/api/chats"):
        status, data = call(path)
        attendu(status == 200 and data, f"{path} répond {status}")
    attendu(call("/api/chats", token=False)[0] == 403, "l'accès sans jeton n'est plus refusé")
    attendu(call("/api/chats/new", {}, token=False)[0] == 403, "l'écriture sans jeton n'est plus refusée")

    status, data = call("/api/chats/new", {})
    attendu(status == 200, f"une conversation ne peut pas être créée ({status})")
    chat = json.loads(data)["id"]
    status, _ = call("/api/chat", {"chat": chat, "message": "= 6*7", "model": ""})   # calcul : aucun modèle requis
    attendu(status == 200, f"le chat répond {status}")
    # Relu par une nouvelle connexion, comme après un redémarrage.
    attendu("42" in json.dumps(Memory(folder / "atlas.sqlite3").messages(chat)), "la conversation n'est pas conservée")


def prochaine_mise_a_jour(folder, tmp):
    """Une version dont le système de mise à jour est cassé ne pourrait plus jamais être réparée à distance."""
    from . import updater
    app = tmp / "app"
    (app / "atlas").mkdir(parents=True)
    (app / "atlas" / "__init__.py").write_text('__version__="1.0.0"\n', encoding="utf-8")
    archive = tmp / "atlas_v1.0.1.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("atlas/__init__.py", '__version__="1.0.1"\n')
    updater.apply_archive(archive, app, "1.0.0", tests=False, log=lambda *a: None)
    if updater.installed_version(app) != "1.0.1" or not updater.is_newer("1.0.1", "1.0.0"):
        raise RuntimeError("la version suivante ne s'installerait pas")


CONTROLES = (
    ("Le programme est abîmé", code_lisible),
    ("La nouvelle version ne démarre pas correctement", interface_et_memoire),
    ("Les prochaines mises à jour ne marcheraient plus", prochaine_mise_a_jour),
)


def verifier(tmp):
    """None si tout va bien, sinon une phrase lisible. Le détail technique est écrit dans la sortie."""
    for i, (message, controle) in enumerate(CONTROLES):
        work = Path(tmp) / str(i)
        (work / "donnees").mkdir(parents=True)
        try:
            controle(work / "donnees", work)
        except Exception as exc:
            traceback.print_exc()
            return f"{message} ({type(exc).__name__} : {exc})"
    return None


def main():
    # Un fichier encore ouvert au moment du ménage (Windows) n'est pas un défaut d'Atlas.
    with tempfile.TemporaryDirectory(prefix="atlas-verif-", ignore_cleanup_errors=True) as tmp:
        problem = verifier(tmp)
    print("GRAVE: " + " ".join(problem.split()) if problem else "ESSENTIEL OK")
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(1 if problem else 0)   # sans attendre les tâches de fond du serveur d'essai


if __name__ == "__main__":
    main()

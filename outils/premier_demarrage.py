"""Vrai premier démarrage d'Atlas sur un Windows sans Ollama (CI) : python outils/premier_demarrage.py

Simule une installation où la case « Ollama et modèle » a été cochée (setup.json : model = true), puis lance le vrai
serveur d'Atlas. Sans aucun clic, Atlas doit : installer Ollama (winget ou téléchargement direct), le démarrer, télécharger
l'IA conseillée pour ce PC, et cette IA doit répondre. Ensuite, Atlas doit proposer un modèle de vision, l'installer après accord et lire une image. Tout ce qui est téléchargé est réel ; rien n'est simulé.

Sortie : 0 si l'IA répond, 1 sinon. Le journal de « Tout installer » est affiché à la fin.
"""
import base64
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "Atlas_Transfert_Claude"
PORT = 8790
LIMIT = 50 * 60          # Ollama (≈ 1 Go) puis le modèle (2 à 10 Go) : 50 minutes au plus
NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(path, token=None, body=None, timeout=30):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=None if body is None else json.dumps(body).encode(),
                                 headers={"X-Local-Token": token or "", "Content-Type": "application/json",
                                          "Origin": f"http://127.0.0.1:{PORT}"})
    with NO_PROXY.open(req, timeout=timeout) as r:
        raw = r.read()
    return raw.decode("utf-8") if path == "/" else json.loads(raw)


def look(token):
    """v0.25.0 : Atlas propose un modèle de vision, le télécharge après accord, puis lit un prix dans une image."""
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("RGB", (560, 400), "white")
    ImageDraw.Draw(image).text((60, 150), "PRIX 42 EUROS", fill="black", font=ImageFont.load_default(56))
    raw = io.BytesIO()
    image.save(raw, "PNG")
    joined = call("/api/files/upload", token, {"name": "prix.png", "data": base64.b64encode(raw.getvalue()).decode()})
    chat = call("/api/chats/new", token, {})["id"]
    ask = {"chat": chat, "message": "Quel prix est écrit sur cette image ?", "files": [joined["id"]], "model": "auto", "web_mode": "off", "skills_mode": "off"}
    first = call("/api/chat", token, ask, timeout=900)["metadata"]
    offer = first.get("vision_offer")
    print("Modèle de vision proposé :", offer)
    if not offer:
        return False
    call("/api/vision/install", token, {"confirm": True})
    start = time.monotonic()
    while time.monotonic() - start < 15 * 60:
        time.sleep(5)
        state = call("/api/status", token)
        if not state["download"]["active"]:
            break
    print("Téléchargement :", state["download"]["text"])
    if offer["name"] not in state["models"]:
        return False
    seen = call("/api/chat", token, ask, timeout=1200)
    print("Image vue par :", seen["metadata"].get("vision"), "- réponse :", repr(seen["answer"][:300]))
    return "42" in seen["answer"] and (seen["metadata"].get("vision") or {}).get("model") == offer["name"]


def main():
    if shutil.which("ollama"):
        print("Ollama est déjà présent sur ce PC : le test exige un PC sans Ollama.")
        return 1
    data = Path(tempfile.mkdtemp(prefix="atlas-premier-"))
    (data / "setup.json").write_text(json.dumps({"model": True, "model_refused": False, "auto_repair": True}), encoding="utf-8")
    env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    log = open(data / "serveur.log", "wb")
    server = subprocess.Popen([sys.executable, "-m", "atlas.server", "--data-dir", str(data), "--port", str(PORT), "--no-browser"],
                              cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    ok, start, last = False, time.monotonic(), ""
    try:
        token = None
        for _ in range(60):
            try:
                token = re.search(r'name="atlas-token" content="([^"]+)"', call("/")).group(1)
                break
            except (OSError, AttributeError):
                time.sleep(1)
        if not token:
            print("Le serveur d'Atlas n'a pas démarré.")
            return 1
        print("Atlas s'ouvre sans Ollama : interface disponible.")
        first = call("/api/diagnostic", token)
        print("Bandeau « pas d'IA » :", first.get("no_ai"), "-", first.get("no_ai_reason", "")[:120])
        while time.monotonic() - start < LIMIT:
            st = call("/api/diagnostic", token)
            job = st.get("job") or {}
            text = job.get("text", "")
            if text and text != last:
                print(f"[{int(time.monotonic() - start):>4} s] {text}")
                last = text
            if job.get("id") == "tout" and not job.get("active") and job.get("ok") is not None:
                break
            time.sleep(5)
        st = call("/api/diagnostic", token)
        job = st.get("job") or {}
        print("\n--- Journal de « Tout installer » ---\n" + "\n".join(job.get("log", [])))
        print("\nÉtapes :", json.dumps(job.get("steps", {}), ensure_ascii=False))
        print("IA absente après coup :", st.get("no_ai"))
        models = [c for c in st.get("checks", []) if c["id"] == "model"]
        print("Diagnostic du modèle :", models[0]["detail"] if models else "aucun")
        installed = json.loads((data / "logiciels_installes.json").read_text(encoding="utf-8")) \
            if (data / "logiciels_installes.json").is_file() else {}
        print("Registre des logiciels ajoutés par Atlas :", json.dumps(installed, ensure_ascii=False))
        if job.get("ok") and not st.get("no_ai"):
            # L'IA installée répond-elle vraiment ? Question courte au moteur d'Atlas (port 11435).
            name = (installed.get("modeles") or [""])[-1]
            req = urllib.request.Request("http://127.0.0.1:11435/api/generate", data=json.dumps(
                {"model": name, "prompt": "Réponds seulement : bonjour", "stream": False, "think": False,
                 "options": {"num_predict": 16}}).encode(), headers={"Content-Type": "application/json"})
            with NO_PROXY.open(req, timeout=600) as r:
                answer = json.load(r).get("response", "").strip()
            print(f"Réponse de {name} : {answer[:200]!r}")
            ok = bool(answer) and look(token)
    finally:
        server.terminate()
        try:
            server.wait(30)
        except subprocess.TimeoutExpired:
            server.kill()
        log.close()
        engine_log = data / "ollama.log"
        if engine_log.is_file():
            print("\n--- Fin du journal d'Ollama ---\n" + engine_log.read_text(encoding="utf-8", errors="replace")[-3000:])
        print("\n--- Fin du journal du serveur ---\n" + (data / "serveur.log").read_text(encoding="utf-8", errors="replace")[-3000:])
    print("RÉSULTAT :", "l'IA locale répond, installée sans aucun clic, et Atlas lit une image." if ok else "ÉCHEC.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

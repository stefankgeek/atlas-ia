"""Serveurs OpenAI-compatibles contrôlés par la personne, exclusivement sur la boucle locale."""
import http.client
import json
import os
import re
import time
from pathlib import Path
from .worker import secure_write

PREFIX = "atlas-ext:"
PROFILES = ("generic", "strata")
EFFORTS = ("none", "low", "medium", "high")
STRATA_PORT = 8080


def config(root):
    try:
        data = json.loads((Path(root) / "local_backend.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"port": 0}
    except (OSError, ValueError):
        return {"port": 0}


def configure(root, data):
    if not isinstance(data, dict):
        raise ValueError("Réglages du moteur local invalides.")
    old = config(root)
    profile = data.get("profile", old.get("profile", "generic"))
    if profile not in PROFILES:
        raise ValueError("Profil de moteur local inconnu.")
    p = int(data.get("port", old.get("port", 0)))
    if p != 0 and not 1024 <= p <= 65535:
        raise ValueError("Port local 1024–65535 ou 0 pour désactiver.")
    if p == 11435 or (profile == "strata" and p == 11434):
        raise ValueError("Port réservé à Ollama.")
    ctx = int(data.get("ctx", old.get("ctx", 4096)))
    predict = int(data.get("predict", old.get("predict", 1024)))
    if not 512 <= ctx <= 262144 or not 1 <= predict <= 8192:
        raise ValueError("Contexte/réponse externe invalide.")
    effort = data.get("effort", old.get("effort", "low"))
    if effort not in EFFORTS:
        raise ValueError("Niveau de réflexion inconnu.")
    cfg = {"port": p, "ctx": ctx, "predict": predict, "profile": profile, "effort": effort}
    secure_write(Path(root) / "local_backend.json", json.dumps(cfg).encode())
    return cfg


def request(root, path, body=None, timeout=2, *, settings=None):
    cfg = config(root) if settings is None else settings
    port = int(cfg.get("port", 0))
    if not 1024 <= port <= 65535:
        raise ValueError("Serveur externe local non configuré.")
    if path not in ("/v1/models", "/v1/chat/completions"):
        raise ValueError("Route inconnue.")
    headers = {"Content-Type": "application/json"}
    if cfg.get("profile") == "strata":
        # Clé facultative : elle reste dans l'environnement du processus Atlas,
        # jamais dans les réglages, les réponses HTTP ou les sauvegardes.
        key = os.environ.get("ATLAS_STRATA_API_KEY", "")
        if key:
            if len(key) > 1024 or any(ord(c) < 33 or ord(c) > 126 for c in key):
                raise ValueError("ATLAS_STRATA_API_KEY invalide.")
            headers["Authorization"] = "Bearer " + key
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        c.request("GET" if body is None else "POST", path,
                  body=json.dumps(body).encode() if body is not None else None, headers=headers)
        r = c.getresponse()
        raw = r.read(8 * 1024**2 + 1)
        if r.status != 200 or len(raw) > 8 * 1024**2:
            raise RuntimeError("Réponse locale invalide (HTTP " + str(r.status) + ").")
        return json.loads(raw)
    finally:
        c.close()


def _models(root, cfg):
    data = request(root, "/v1/models", settings=cfg)["data"]
    if not isinstance(data, list):
        raise ValueError("Liste de modèles invalide.")
    out = []
    for r in data[:100]:
        if not isinstance(r, dict) or not isinstance(r.get("id"), str) or not re.fullmatch(r"[a-zA-Z0-9._:/-]{1,250}", r["id"]):
            continue
        row = {"name": PREFIX + r["id"], "size": 0, "atlas_external": True}
        if cfg.get("profile") == "strata":
            row["atlas_strata"] = True
        out.append(row)
    return out


_BACKEND_ERRORS = (OSError, RuntimeError, ValueError, TypeError, KeyError, http.client.HTTPException)


def models(root):
    cfg = config(root)
    if not cfg.get("port"):
        return []
    try:
        return _models(root, cfg)
    except _BACKEND_ERRORS:
        return []


def status(root):
    cfg = config(root)
    if not cfg.get("port"):
        return {"ok": False, "models": [], "message": "Moteur externe désactivé."}
    try:
        names = [m["name"] for m in _models(root, cfg)]
        return {"ok": bool(names), "models": names, "message":
                ("API locale accessible : " + str(len(names)) + " modèle(s).") if names else "API accessible, aucun modèle utilisable."}
    except RuntimeError as e:
        return {"ok": False, "models": [], "message": str(e)}
    except _BACKEND_ERRORS:
        return {"ok": False, "models": [], "message": "Serveur local indisponible ou API incompatible. Vérifie le port, le démarrage et la clé éventuelle."}


def chat(root, name, messages, predict, json_mode):
    cfg = config(root)
    if name not in {m["name"] for m in _models(root, cfg)}:
        raise ValueError("Modèle absent du serveur local.")
    body = {"model": name[len(PREFIX):], "messages": [dict(m) for m in messages],
            "stream": False, "max_tokens": min(int(cfg.get("predict", 1024)), 8192, max(1, int(predict)))}
    if cfg.get("profile") == "strata":
        effort = cfg.get("effort", "low")
        body["reasoning_effort"] = "none" if json_mode else (effort if effort in EFFORTS else "low")
    if json_mode:
        body["messages"].insert(0, {"role": "system", "content": "Réponds uniquement en JSON valide."})
    start = time.monotonic()
    r = request(root, "/v1/chat/completions", body, timeout=1800, settings=cfg)
    answer = r["choices"][0]["message"]["content"]
    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError("Réponse textuelle vide.")
    elapsed = time.monotonic() - start
    tokens = r.get("usage", {}).get("completion_tokens")
    return answer, {"model": name, "tokens": tokens,
                    "tokens_per_sec": round(tokens / max(.001, elapsed), 2) if isinstance(tokens, int) else None,
                    "total_sec": round(elapsed, 3), "timestamp": time.time(),
                    "done_reason": r["choices"][0].get("finish_reason")}

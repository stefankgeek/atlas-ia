"""Serveurs OpenAI-compatibles contrôlés par la personne (Strata, llama.cpp, vLLM…), exclusivement sur la boucle locale.

``stream`` rend les réponses dans le format d'Ollama : l'affichage progressif, l'arrêt, les suites, les images et les outils
du chat marchent donc comme avec les autres moteurs.
"""
import contextlib
import http.client
import json
import os
import re
import time
from pathlib import Path
from .llamacpp import messages_for, tool_calls
from .worker import secure_write

PREFIX = "atlas-ext:"
PROFILES = ("generic", "strata")
EFFORTS = ("none", "low", "medium", "high")
VISION = ("auto", "yes", "no")          # images : selon ce que le moteur annonce, toujours, jamais
STRATA_PORT = 8080
LINE = 8 * 1024**2                      # taille maximale d'une ligne reçue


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
    vision = data.get("vision", old.get("vision", "auto"))
    if vision not in VISION:
        raise ValueError("Réglage des images inconnu.")
    cfg = {"port": p, "ctx": ctx, "predict": predict, "profile": profile, "effort": effort, "vision": vision}
    secure_write(Path(root) / "local_backend.json", json.dumps(cfg).encode())
    return cfg


@contextlib.contextmanager
def _open(root, path, body=None, timeout=2, *, settings=None):
    """Connexion au moteur, fermée en sortant du bloc : c'est ce qui arrête une réponse en cours."""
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
        yield c.getresponse()
    finally:
        c.close()


def request(root, path, body=None, timeout=2, *, settings=None):
    with _open(root, path, body, timeout, settings=settings) as r:
        raw = r.read(LINE + 1)
        if r.status != 200 or len(raw) > LINE:
            raise RuntimeError("Réponse locale invalide (HTTP " + str(r.status) + ").")
        return json.loads(raw)


def _sees(row, details):
    """Ce moteur dit-il que cette IA voit les images ? Strata l'annonce dans « architecture », llama.cpp dans « capabilities »."""
    shape = row.get("architecture")
    if isinstance(shape, dict) and "image" in (shape.get("input_modalities") or []):
        return True
    return any(isinstance(m, dict) and row["id"] in (m.get("name"), m.get("model")) and "multimodal" in (m.get("capabilities") or []) for m in details)


def _models(root, cfg):
    reply = request(root, "/v1/models", settings=cfg)
    data, details = reply["data"], reply.get("models")
    if not isinstance(data, list):
        raise ValueError("Liste de modèles invalide.")
    out = []
    for r in data[:100]:
        if not isinstance(r, dict) or not isinstance(r.get("id"), str) or not re.fullmatch(r"[a-zA-Z0-9._:/-]{1,250}", r["id"]):
            continue
        row = {"name": PREFIX + r["id"], "size": 0, "atlas_external": True}
        wish = cfg.get("vision", "auto")
        if wish == "yes" or wish == "auto" and _sees(r, details if isinstance(details, list) else []):
            row["atlas_vision"] = True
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
        rows = _models(root, cfg)
        names, seeing = [m["name"] for m in rows], sum(bool(m.get("atlas_vision")) for m in rows)
        return {"ok": bool(names), "models": names, "message":
                ("API locale accessible : " + str(len(names)) + " modèle(s), " + ("dont " + str(seeing) + " qui voit les images." if seeing else "sans lecture d'images annoncée.")) if names else "API accessible, aucun modèle utilisable."}
    except RuntimeError as e:
        return {"ok": False, "models": [], "message": str(e)}
    except _BACKEND_ERRORS:
        return {"ok": False, "models": [], "message": "Serveur local indisponible ou API incompatible. Vérifie le port, le démarrage et la clé éventuelle."}


def capabilities(root, name):
    """Capacités, au format d'Ollama. Les outils sont essayés d'office : si le moteur les refuse, la réponse se fait sans eux."""
    row = next((m for m in models(root) if m["name"] == name), None)
    return [] if row is None else ["completion", "tools", *(["vision"] if row.get("atlas_vision") else [])]


def body_for(payload, cfg):
    """Demande d'Atlas (format Ollama) -> demande au moteur, dans les limites réglées par la personne."""
    options, json_mode = payload.get("options") or {}, payload.get("format") == "json"
    body = {"model": payload["model"][len(PREFIX):], "messages": messages_for(payload["messages"]), "stream": True,
            "stream_options": {"include_usage": True}, "temperature": options.get("temperature", 0.5),
            "max_tokens": min(int(cfg.get("predict", 1024)), 8192, max(1, int(options.get("num_predict", 1024))))}
    if cfg.get("profile") == "strata":
        effort = cfg.get("effort", "low")
        effort = effort if effort in EFFORTS else "low"
        body["reasoning_effort"] = "none" if json_mode else "low" if payload.get("think") and effort == "none" else effort
    if json_mode:
        body["messages"].insert(0, {"role": "system", "content": "Réponds uniquement en JSON valide."})
    if payload.get("tools"):
        body["tools"] = payload["tools"]
    return body


def _refusal(status, raw, body):
    """Message d'un refus. « tools » y figure si les outils sont en cause : le chat répond alors sans eux."""
    text = raw.decode("utf-8", "replace")
    try:
        error = json.loads(text).get("error")
        text = str(error.get("message") or error) if isinstance(error, dict) else str(error or text)
    except (ValueError, AttributeError):
        pass
    about = "tools : " if body.get("tools") and "tool" in text.lower() else ""
    return f"Le moteur local a refusé la question ({status}). {about}{text[:500]}"


def _events(r):
    """Objets JSON de la réponse. ``None`` pour un signe de vie : le moteur lit encore la question. Accepte une réponse d'un seul bloc."""
    whole = b""
    while line := r.readline(LINE + 1):
        if len(line) > LINE or len(whole) > LINE:
            raise ValueError("réponse trop longue")
        if whole or line.lstrip().startswith(b"{"):
            whole += line
        elif line.startswith(b"data:"):
            data = line[5:].strip()
            if data == b"[DONE]":
                return
            yield json.loads(data)
        else:
            yield None
    if whole:
        yield json.loads(whole)


def stream(root, payload, timeout=900):
    """Réponse morceau par morceau, comme ``/api/chat`` d'Ollama."""
    from .ollama import OllamaError
    cfg = config(root)
    body, begin, first = body_for(payload, cfg), time.monotonic(), 0
    reason, calls, usage, timing = "", {}, {}, {}
    try:
        while True:
            with _open(root, "/v1/chat/completions", body, timeout, settings=cfg) as r:
                if r.status != 200:
                    raw = r.read(4000)
                    if b"stream_options" in raw and body.pop("stream_options", None):
                        continue                    # moteur plus ancien : on se passe du nombre de tokens
                    raise OllamaError(_refusal(r.status, raw, body))
                for data in _events(r):
                    if data is None:
                        yield {"message": {}}       # laisse le chat s'arrêter pendant la lecture de la question
                        continue
                    if data.get("error"):
                        error = data["error"]
                        raise OllamaError(str(error.get("message") or error if isinstance(error, dict) else error)[:500])
                    usage, timing = data.get("usage") or usage, data.get("timings") or timing
                    for choice in data.get("choices") or []:
                        delta = choice.get("delta") or choice.get("message") or {}
                        reason = choice.get("finish_reason") or reason
                        for i, c in enumerate(delta.get("tool_calls") or []):
                            part, f = calls.setdefault(c.get("index", i), {"name": "", "arguments": ""}), c.get("function") or {}
                            part["name"] += f.get("name") or ""
                            args = f.get("arguments") or ""
                            part["arguments"] += args if isinstance(args, str) else json.dumps(args)
                        text, thought = delta.get("content") or "", delta.get("reasoning_content") or delta.get("reasoning") or ""
                        if text or thought or calls:
                            first = first or time.monotonic()
                        if text or thought:
                            yield {"message": {"content": text, "thinking": thought}}
            break
    except (OSError, http.client.HTTPException) as exc:
        raise OllamaError("Le moteur local ne répond plus. Vérifie qu'il est toujours démarré.") from exc
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        raise OllamaError("Réponse du moteur local illisible : " + str(exc)[:200]) from exc
    if not reason:
        raise OllamaError("Le moteur local s'est arrêté avant la fin de sa réponse.")
    end = time.monotonic()
    ns = lambda key, seconds: int(float(timing.get(key) or 0) * 1e6) or int(seconds * 1e9)
    yield {"message": {"tool_calls": tool_calls(calls)} if calls else {}, "done": True, "done_reason": "length" if reason == "length" else "stop",
           "eval_count": int(usage.get("completion_tokens") or timing.get("predicted_n") or 0), "eval_duration": ns("predicted_ms", end - (first or begin)),
           "prompt_eval_count": int(usage.get("prompt_tokens") or timing.get("prompt_n") or 0), "prompt_eval_duration": ns("prompt_ms", 0),
           "total_duration": int((end - begin) * 1e9)}

"""Professeurs temporaires : modèles locaux d'ATLAS (Ollama, port 11435).

Leurs réponses ne sont jamais considérées comme vraies : ACEE les compare toujours à une
vérité vérifiable. En mode indépendance stricte, ce module n'est même pas importable.
"""
import json
import urllib.request

BASE = "http://127.0.0.1:11435"
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _post(path, data, timeout):
    req = urllib.request.Request(BASE + path, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    with _opener.open(req, timeout=timeout) as r:
        return json.load(r)


def available_model(preferred=""):
    with _opener.open(BASE + "/api/tags", timeout=3) as r:
        models = [m["name"] for m in json.load(r).get("models", []) if "cloud" not in m["name"]]
    if preferred and preferred in models:
        return preferred
    if not models:
        raise RuntimeError("Aucun modèle local installé.")
    return sorted(models)[0]


def make_teacher(preferred=""):
    model = available_model(preferred)

    def ask(question):
        r = _post("/api/chat", {"model": model, "stream": False, "messages": [{"role": "user", "content": question}],
                                "options": {"temperature": 0, "num_predict": 64}, "think": False}, timeout=120)
        return r.get("message", {}).get("content", "")
    ask.model = model
    return ask

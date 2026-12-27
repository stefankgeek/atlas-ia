"""Mettre en service ce que l'IA a appris (v0.63.0) : son fichier d'origine, le nouveau modèle dans Ollama, puis l'examen sur ce PC.

``morceaux.py`` calcule, avec PyTorch. Ici tout passe par Ollama, sur ce PC : l'IA d'origine et l'IA qui a appris répondent aux mêmes
questions. C'est ce PC qui note, y compris quand une autre machine a fait l'entraînement.
"""
import json
import re
import urllib.error
import urllib.request
from pathlib import Path

from . import morceaux, ollama
from .brain_config import IDENTITY
from .experience import BENCH, normalized_answer
from .temoins import CULTURE, right

OCTETS = 16 << 20
QUESTIONS = 12                      # questions de vérification posées aux deux IA
_known = {}                         # (fichier, taille, date) : (raison du refus, mesures)


def source(name):
    """L'IA telle qu'Ollama la garde : son fichier, et de quoi refaire le même modèle avec un autre fichier. None si elle ne vient pas d'un fichier."""
    with ollama.request("/api/show", {"model": name}, timeout=20) as r:
        info = json.load(r)
    line = re.search(r"^FROM (.+)$", info.get("modelfile", ""), re.M)
    path = Path(line[1].strip().strip('"')) if line else None
    if not path or not path.is_file():
        return None
    settings = {}
    for row in str(info.get("parameters") or "").splitlines():
        key, _, value = row.strip().partition(" ")
        value = value.strip()
        try:
            value = json.loads(value)
        except ValueError:
            pass
        if key == "stop":
            settings.setdefault("stop", []).append(value)
        elif key:
            settings[key] = value
    digest = re.search(r"sha256-([0-9a-f]{64})$", path.name)
    extra = {k: m[1].strip() for k in ("RENDERER", "PARSER") if (m := re.search(rf"^{k} (.+)$", info["modelfile"], re.M))}
    return {"name": name, "path": str(path), "digest": digest[1] if digest else "", "template": info.get("template") or "", "system": info.get("system") or IDENTITY,
            "parameters": settings, **{k.lower(): v for k, v in extra.items()}}


def facts(path):
    """(raison du refus ou "", mesures du fichier), lues une seule fois par fichier."""
    p = Path(path)
    key = (str(p), p.stat().st_size, p.stat().st_mtime)
    if key not in _known:
        reason = morceaux.why_not(path)
        _known[key] = (reason, None if reason else morceaux.shape_of(path))
    return _known[key]


def publish(name, file, digest, origin):
    """Donne le fichier à Ollama et crée le modèle ``name``, avec la même façon de parler que l'original."""
    file = Path(file)
    url = f"{ollama.BASE}/api/blobs/sha256:{digest}"

    def chunks():
        with file.open("rb") as f:
            while data := f.read(OCTETS):
                yield data
    req = urllib.request.Request(url, data=chunks(), method="POST", headers={"Content-Length": str(file.stat().st_size), "Content-Type": "application/octet-stream"})
    try:
        ollama.LOCAL.open(req, timeout=3600).close()
    except (OSError, urllib.error.URLError) as exc:
        raise RuntimeError("Ollama n'a pas accepté le nouveau fichier : " + str(exc)[:200]) from exc
    body = {"model": name, "files": {"ia.gguf": "sha256:" + digest}, "template": origin["template"], "system": origin["system"], "parameters": origin["parameters"], "stream": False}
    body.update({k: origin[k] for k in ("renderer", "parser") if k in origin})
    with ollama.request("/api/create", body, timeout=1800) as r:
        answer = json.load(r)
    if answer.get("error"):
        raise RuntimeError("Ollama n'a pas créé la nouvelle version : " + str(answer["error"])[:200])


def remove(name):
    """Retire une version apprise d'Ollama. Refuse tout autre modèle : l'IA d'origine ne peut pas être supprimée par ici."""
    if ":rev-" not in name:
        raise ValueError("Seule une version apprise par Atlas se retire ainsi.")
    try:
        ollama.request("/api/delete", {"model": name}, timeout=60, method="DELETE").close()
    except ollama.OllamaError as exc:
        if "404" not in str(exc):
            raise


def names():
    with ollama.request("/api/tags", timeout=10) as r:
        return {m["name"] for m in json.load(r).get("models", [])}


def _ask(model, question, predict, last=False):
    """``last`` : l'IA quitte la mémoire après sa réponse, pour laisser la place à l'autre version."""
    body = {**({"keep_alive": 0} if last else {}), "model": model, "messages": [{"role": "system", "content": IDENTITY}, {"role": "user", "content": question}], "stream": False, "think": False,
            "options": {"temperature": 0, "seed": 1, "num_ctx": 4096, "num_predict": predict}}
    with ollama.request("/api/chat", body, timeout=1200) as r:
        return str(json.load(r).get("message", {}).get("content") or "")


def near(answer, wanted):
    """De 0 à 1 : combien de mots de la bonne réponse sont là, sans mots en trop."""
    words = lambda t: re.findall(r"\w+", t.casefold())
    a, b = words(answer), words(wanted)
    if not a or not b:
        return 0.0
    left, same = list(b), 0
    for w in a:
        if w in left:
            left.remove(w)
            same += 1
    return 2 * same / (len(a) + len(b))


def exam(model, valid, check=lambda: None):
    """{"regression": réussites au petit examen de calcul, "culture": à celui de connaissances générales, "proche": ressemblance moyenne aux réponses attendues}, mesurées avec Ollama."""
    marks = []
    for question, answer in BENCH:
        check()
        marks.append(normalized_answer(_ask(model, question, 24)) == normalized_answer(answer))
    culture = []
    for question, wanted in CULTURE:
        check()
        culture.append(right(_ask(model, question, 80), wanted))
    scores = []
    rows = valid[:QUESTIONS]
    for i, row in enumerate(rows, 1):
        check()
        scores.append(near(_ask(model, row["question"], 160, i == len(rows)), row["answer"]))
    return {"regression": marks, "culture": culture, "proche": round(sum(scores) / len(scores), 4) if scores else 0.0}

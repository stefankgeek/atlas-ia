"""Les échanges réels d'Atlas, un par un : chaque module signale ici ce qu'il envoie et ce qu'il reçoit, au moment où il le fait.

Rien n'est imaginé : sans échange, la liste ne bouge pas. Elle reste en mémoire vive, jamais sur le disque.
Les octets montrés sont ceux du paquet, mais tout texte, tout jeton et tout code y est remplacé par « ·· » : seuls restent la forme
du message et quelques mots techniques connus. Une adresse web est réduite au nom du site.
"""
import re
import threading
import time
from collections import deque
from urllib.parse import urlsplit

KEEP = 600                 # paquets gardés
SHOWN = 48                 # octets montrés par paquet
BEAT = 0.25                # une réponse qui s'écrit est regroupée par quart de seconde
TYPES = {"INF": "Inférence", "CALC": "Calcul", "ROUTE": "Choix d'un expert", "MEM": "Mémoire", "APP": "Apprentissage", "SYNC": "Synchronisation", "PKT": "Paquet", "ETAT": "Activité"}
# Clés dont la valeur est technique. Une valeur texte n'est montrée que si elle est aussi dans WORDS.
OPEN = {b"stream", b"done", b"num_ctx", b"num_predict", b"temperature", b"think", b"keep_alive", b"eval_count", b"prompt_eval_count", b"eval_duration", b"prompt_eval_duration", b"total_duration",
        b"load_duration", b"max_tokens", b"index", b"jsonrpc", b"size", b"size_vram", b"cpu", b"ram", b"progress", b"role", b"object", b"type", b"format", b"done_reason", b"finish_reason", b"method", b"status"}
NAMES = OPEN | {b"model", b"models", b"messages", b"message", b"content", b"thinking", b"options", b"tools", b"choices", b"delta", b"usage", b"response", b"input", b"embeddings", b"context", b"created_at",
                b"params", b"result", b"error", b"name", b"id", b"data", b"version", b"details", b"logprobs", b"timings", b"digest", b"rows", b"devices"}
WORDS = {b"user", b"assistant", b"system", b"tool", b"json", b"stop", b"length", b"load", b"unload", b"function", b"text", b"chat.completion.chunk", b"chat.completion", b"list", b"2.0", b"initialize", b"tools/list",
         b"tools/call", b"ping", b"2m", b"30m", b"-1"}
MAGIC = (b"%PDF-", b"<!DOCTYPE html", b"<!doctype html", b"<html", b"<?xml", b"GGUF", b"\x89PNG", b"\xff\xd8\xff", b"PK\x03\x04", b"wOF2", b"RIFF")
# D'où vient et où va une ligne du journal d'activité (activity.py).
FROM = {"atlas": ("serveur", "s:activite"), "erreur": ("serveur", "s:activite"), "ia": ("s:moteur", "s:activite"), "question": ("s:interface", "s:moteur"), "memoire": ("s:memoire", "s:activite"),
        "souvenir": ("s:memoire", "s:activite"), "telechargement": ("s:telechargement", "s:activite"), "apprentissage": ("s:apprentissage", "s:activite")}
TOKEN = re.compile(rb'"((?:[^"\\]|\\.)*)("?)|([{}\[\]:,\s]+)|([^{}\[\]:,\s"]+)', re.S)


def masked(data):
    """Le début du paquet en hexadécimal. ``··`` : un octet privé, remplacé avant de quitter ce module."""
    data = bytes(data or b"")
    head = data[:SHOWN * 4]
    clear = bytearray(len(head))                   # 1 : cet octet peut être montré
    body = head.lstrip()
    at = len(head) - len(body)
    if body.startswith(b"data:"):                  # flux d'une IA en ligne ou du second moteur
        clear[at:at + 5] = b"\1" * 5
        body, at = head[at + 5:], at + 5
    if body.lstrip()[:1] in (b"{", b"["):
        key, lists = b"", []
        for m in TOKEN.finditer(head, at):
            a, b = m.span()
            if m[3] is not None:                   # structure
                clear[a:b] = b"\1" * (b - a)
                for c in m[3]:
                    if c in b"{[":
                        lists.append(c)
                    elif c in b"}]" and lists:
                        lists.pop()
                    elif c == 44 and lists and lists[-1] == 123:
                        key = b""
            elif m[1] is not None:                 # texte : un nom de champ connu, ou un mot technique d'un champ connu
                whole, word = bool(m[2]), m[1]
                named = whole and head[b:b + 8].lstrip()[:1] == b":"
                if whole:
                    clear[a] = clear[b - 1] = 1
                if named:
                    key = word
                if whole and (word in NAMES if named else key in OPEN and word in WORDS):
                    clear[a:b] = b"\1" * (b - a)
            elif key in OPEN and lists and lists[-1] == 123 and b < len(head):      # nombre, vrai ou faux
                clear[a:b] = b"\1" * (b - a)
    else:
        for word in MAGIC:
            if head.startswith(word):
                clear[:len(word)] = b"\1" * len(word)
    return " ".join(f"{c:02X}" if ok else "··" for c, ok in zip(head[:SHOWN], clear)) + (" …" if len(data) > SHOWN else "")


def host(url):
    """Le nom du site, sans chemin ni paramètres. Une adresse IP publique est abrégée."""
    try:
        name = (urlsplit(str(url)).hostname or "?").lower()[:80]
    except ValueError:
        return "?"
    m = re.fullmatch(r"(\d+\.\d+)\.\d+\.\d+", name)
    return name if not m or name.startswith(("127.", "10.", "192.168.")) else m[1] + ".×.×"


class Bus:
    """La liste des échanges, commune à tous les modules. ``emit`` ne lève jamais : regarder Atlas ne doit pas pouvoir le gêner."""

    def __init__(self):
        self.lock, self.quiet = threading.Lock(), threading.local()
        self.clear()

    def clear(self):
        self.rows, self.count, self.seen, self.hosts, self.notes = deque(maxlen=KEEP), 0, {}, {}, {}
        self.path = {"n": getattr(self, "path", {"n": 0})["n"], "t": 0.0, "steps": []}

    def emit(self, kind, source, target, label, data=None, size=None, ms=None, state="ok"):
        if getattr(self.quiet, "on", False):
            return 0
        try:
            now = time.time()
            size = len(data) if size is None and data is not None else size
            row = {"t": round(now, 3), "type": kind, "source": source, "target": target, "label": " ".join(str(label).split())[:160], "size": size, "ms": None if ms is None else round(ms, 1), "state": state,
                   "hex": masked(data) if data else ""}
            with self.lock:
                self.count += 1
                self.rows.append({"n": self.count, **row})
                for node in {source, target}:
                    q = self.seen.get(node)
                    if q is None:
                        if len(self.seen) > 3000:
                            self.seen.clear()
                        q = self.seen[node] = deque(maxlen=64)
                    q.append((now, size or 0))
                    if node.startswith("site:"):
                        self.hosts[node] = now
                return self.count
        except Exception:
            return 0

    def trail(self, steps):
        """v0.78.0 : le chemin d'une réponse, dans l'ordre : skills et fiches réellement donnés à l'IA, puis l'IA. Des identifiants, jamais un texte."""
        self.path = {"n": self.path["n"] + 1, "t": time.time(), "steps": [str(s)[:200] for s in dict.fromkeys(steps)][:40]}

    def silent(self):
        """Pendant ce bloc, ce fil d'exécution ne signale rien : les propres lectures d'Atlas Neural Live ne sont pas de l'activité d'Atlas."""
        return _Silent(self.quiet)

    def since(self, n):
        with self.lock:
            return [r for r in self.rows if r["n"] > n]

    def recent(self, node, seconds=3.0):
        """(échanges, octets) de cet élément pendant les dernières secondes."""
        q = self.seen.get(node)
        if not q:
            return 0, 0
        limit, n, size = time.time() - seconds, 0, 0
        with self.lock:
            for t, s in reversed(q):
                if t < limit:
                    break
                n, size = n + 1, size + s
        return n, size


class _Silent:
    def __init__(self, local):
        self.local = local

    def __enter__(self):
        self.before, self.local.on = getattr(self.local, "on", False), True

    def __exit__(self, *exc):
        self.local.on = self.before


BUS = Bus()
emit = BUS.emit


class Flow:
    """Une réponse HTTP telle que le module l'attend, dont les morceaux sont comptés au passage. ``reply`` : (type, source, cible, libellé)."""

    def __init__(self, response, reply, start):
        self.response, self.reply, self.start = response, reply, start
        self.pieces, self.size, self.total, self.last, self.at, self.over = 0, 0, 0, b"", time.monotonic(), False

    def __getattr__(self, name):
        return getattr(self.response, name)

    def _got(self, data, final=False):
        if data:
            self.pieces, self.size, self.total, self.last = self.pieces + 1, self.size + len(data), self.total + len(data), data
        now = time.monotonic()
        if self.size and (final or now - self.at >= BEAT):
            kind, source, target, label = self.reply
            emit(kind, source, target, label + (f", {self.pieces} morceaux" if self.pieces > 1 else ""), self.last, self.size, (now - self.start) * 1000 if final else None, "ok" if final else "flux")
            self.pieces, self.size, self.at = 0, 0, now

    def read(self, *a):
        data = self.response.read(*a)
        self._got(data)
        return data

    def __iter__(self):
        for line in self.response:
            self._got(line)
            yield line
        self._end()

    def _end(self):
        if not self.over:
            self.over = True
            self._got(b"", True)

    def close(self):
        self._end()
        self.response.close()

    def __enter__(self):
        self.response.__enter__()
        return self

    def __exit__(self, *exc):
        self._end()
        return self.response.__exit__(*exc)


def model_name(data):
    return str(data.get("model") or "") if isinstance(data, dict) else ""


CALLS = {"/api/chat": ("INF", "Question à l'IA", "Réponse de l'IA"), "/api/generate": ("INF", "Demande à l'IA", "Réponse de l'IA"), "/api/embed": ("INF", "Texte à situer", "Vecteurs"),
         "/v1/chat/completions": ("INF", "Question à l'IA", "Réponse de l'IA")}


def engine_call(open_, path, body, data, engine):
    """Un appel au moteur local : la demande, puis chaque morceau de la réponse."""
    kind, ask, answer = CALLS.get(path, ("SYNC", "Demande " + path, "Réponse à " + path))
    name = model_name(data)
    start = time.monotonic()
    emit(kind, "s:moteur", engine, ask, body, len(body or b""), state="envoi")
    try:
        response = open_()
    except Exception:
        emit(kind, engine, "s:moteur", answer, ms=(time.monotonic() - start) * 1000, state="erreur")
        raise
    return Flow(response, (kind, "m:" + name if kind == "INF" and name else engine, "s:moteur", answer), start)

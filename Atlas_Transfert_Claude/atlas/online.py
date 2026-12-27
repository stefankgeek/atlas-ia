"""v0.11.0 : IA en ligne gratuites et facultatives, désactivées par défaut, avec un routeur interne.

Atlas se connecte directement aux fournisseurs (un module chacun dans ``connexions/``), sans intermédiaire. Le routeur
choisit l'IA d'après la demande et les quotas gratuits restants, passe à la suivante en cas de refus ou de panne, puis
revient au modèle local quand plus aucune n'est disponible.

- Gratuit seulement : aucun modèle payant n'est inscrit et les quotas gratuits connus sont comptés avant chaque envoi.
- Un appel n'est possible que dans un bloc ``allow()`` ouvert par le chat ou le Studio : les tâches de fond (souvenirs,
  mémoire de projet, skills…) n'en ouvrent jamais, donc elles ne peuvent rien envoyer même par erreur.
- Texte qui ressemble à un mot de passe, une clé, une carte ou un IBAN : jamais envoyé (filtre non infaillible).
- Les clés vivent dans le fichier .env d'Atlas ; l'interface n'en reçoit que les quatre derniers caractères.
"""
import calendar
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from .connexions import CONNEXIONS, explication, modele
from .neural_live import paquets
from .ollama import OllamaError
from .uncensored import is_uncensored
from .updater import APP_DIR, read_env
from .worker import secure_write

PREFIX = "en-ligne:"
AUTO = PREFIX + "auto"
ROUTER_LABEL = "Routeur Atlas"
DEFAULT = {"enabled": False, "learn": True, "excluded": [], "activated": []}
MAX_ONLINE_CTX = 32768
THINK_MARGIN = 2000     # certains modèles réfléchissent toujours un peu avant de répondre
TIMEOUT = 75            # au-delà, le routeur passe à une autre IA
MAX_TRIES = 8           # IA réellement appelées pour une même demande avant de revenir au modèle local
REFRESH = 86400         # âge maximal d'une liste d'IA gratuites lue chez un hébergeur
MIN_ROOM = 1500         # place minimale pour une réponse quand un quota par minute la réduit

SECRETS = [
    ("une clé d'accès", re.compile(r"\b(?:sk-[\w-]{12,}|gsk_\w{12,}|nvapi-[\w-]{12,}|(?:ghp|gho|ghs)_\w{12,}|github_pat_\w{12,}|xox[abp]-[\w-]{10,}|AKIA[A-Z0-9]{12,}|AIza[\w-]{20,})")),
    ("une clé privée", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("un IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b")),
    ("un mot de passe", re.compile(r"(?i)\b(?:mot de passe|mdp|code pin)\b[^\n:=]{0,30}(?::|=|\best\b)\s*(?=\S*\d)\S{4,}")),
    ("un mot de passe", re.compile(r"(?i)\b(?:mot de passe|mdp)\s*[:=]\s*[^\s,;.()]{4,}")),
    ("un mot de passe ou une clé", re.compile(
        r"(?i)(?:password|passwd|pwd|secret|token|api[_ -]?key)[\"']?\s*[:=]\s*(?:[\"'][^\"'\s]{8,}[\"']|(?=[\w-]*\d)[\w-]{12,})")),
]
CARD = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")


def is_online(model):
    return str(model or "").startswith(PREFIX)


def local_only(model):
    """Pour les tâches qui lisent des données privées : une IA en ligne est remplacée par le modèle local.
    Un modèle « Non censuré » l'est aussi (v0.22.0) : il est réservé au chat."""
    return "auto" if is_online(model) or is_uncensored(model) else model


def _luhn(digits):
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def find_secret(text):
    """Nom du secret repéré dans le texte, ou chaîne vide."""
    text = str(text)
    for label, rx in SECRETS:
        if rx.search(text):
            return label
    for m in CARD.finditer(text):
        digits = re.sub(r"\D", "", m.group())
        if len(set(digits)) > 1 and _luhn(digits):
            return "un numéro de carte"
    return ""


def write_env(path, key, value):
    """Remplace ou ajoute une ligne CLE=valeur dans .env sans toucher au reste."""
    path = Path(path)
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        lines = []
    out, done = [], False
    for line in lines:
        if line.split("=", 1)[0].strip() == key and "=" in line:
            if value and not done:
                out.append(f"{key}={value}")
                done = True
            continue
        out.append(line)
    if value and not done:
        out.append(f"{key}={value}")
    secure_write(path, ("\n".join(out) + "\n").encode("utf-8"))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None   # la clé ne doit jamais suivre une redirection


OPENER = urllib.request.build_opener(_NoRedirect())


CODE = re.compile(r"(?i)```|\b(?:code|python|javascript|typescript|java|rust|php|html|css|sql|c\+\+|c#|bash|powershell|script|"
                  r"fonction|classe|algorithme|api|regex|bug|débog\w*|compil\w*|traceback|programm\w*)\b")
REASON = re.compile(r"(?i)\b(?:démontr\w*|prouv\w*|calcul\w*|résou\w*|équation|probabilit\w*|logique|raisonn\w*|analys\w*|"
                    r"compar\w*|stratégi\w*|planifi\w*|pourquoi|optimis\w*|architecture)\b")


def task_kind(messages, purpose="", think=False, json_mode=False):
    """Nature de la demande : code, raisonnement, rapide ou general."""
    if purpose == "studio":
        return "code"
    text = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
    text = text.split("\n\n--- ", 1)[0]   # sans les fichiers ni les pages web joints
    if json_mode:
        return "rapide"   # décision courte, par exemple faut-il chercher sur le web
    if CODE.search(text):
        return "code"
    if think or REASON.search(text) or len(text) > 1500:
        return "raisonnement"
    return "rapide" if len(text) < 160 else "general"


def tokens(messages):
    return sum(len(m["content"]) for m in messages) // 3 + 50 * len(messages)


class Refused(OllamaError):
    """Échec d'un fournisseur. ``wait`` : secondes avant de le réessayer ; ``whole`` : toutes ses IA sont concernées."""
    def __init__(self, message, code=0, wait=0, whole=False):
        super().__init__(message)
        self.code, self.wait, self.whole = code, wait, whole
        self.sent = True   # faux quand Atlas a renoncé avant d'appeler le fournisseur


class Online:
    def __init__(self, path, memory, env_file=None):
        self.path = Path(path)
        self.memory = memory
        self.env_file = Path(env_file or APP_DIR / ".env")
        self.config_path = self.path / "online.json"
        self.lock = threading.RLock()
        self.local = threading.local()
        self.found_path = self.path / "online_found.json"
        self.found = {}    # hébergeur -> {"time", "models"} : IA gratuites lues dans sa liste
        self.refreshing = set()
        self._env = (None, {})
        self.paused = {}   # (fournisseur, modèle ou "") -> (fin de la pause, raison)
        self.config = dict(DEFAULT)
        try:
            raw = json.loads(self.config_path.read_text(encoding="utf-8"))
            self.config.update({k: raw[k] for k in DEFAULT if k in raw and type(raw[k]) is type(DEFAULT[k])})
        except (OSError, ValueError, TypeError):
            pass
        try:
            raw = json.loads(self.found_path.read_text(encoding="utf-8"))
            self.found = {p: {"time": float(v["time"]), "models": [{"id": str(m["id"]), "context": int(m["context"])} for m in v["models"]]}
                          for p, v in raw.items() if p in CONNEXIONS}
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            pass
        with memory.connect() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS online_calls(id INTEGER PRIMARY KEY, ts REAL NOT NULL, provider TEXT NOT NULL,
                model TEXT NOT NULL, purpose TEXT NOT NULL, tokens INTEGER NOT NULL, neurons REAL NOT NULL)""")
            c.execute("DELETE FROM online_calls WHERE ts<?", (time.time() - 40 * 86400,))

    # ------------------------------------------------------------------ clés et réglages
    def _secret(self, name):
        if not name:
            return ""
        try:
            info = self.env_file.stat()
            stamp = (str(self.env_file), info.st_mtime_ns, info.st_size)
        except OSError:
            stamp = None
        if stamp is None or stamp != self._env[0]:   # relu seulement s'il a changé : l'état est demandé en continu
            self._env = (stamp, read_env(self.env_file) if stamp else {})
        return (os.getenv(name) or self._env[1].get(name) or "").strip()

    def has_key(self, conn):
        return (not conn.key_name or bool(self._secret(conn.key_name))) and (not conn.account_name or bool(self._secret(conn.account_name)))

    def ready(self, conn):
        return self.has_key(conn) and (not conn.manual or conn.id in self.config["activated"])

    def activate(self, provider, on):
        """Les hébergeurs non vérifiés ou indiscrets restent coupés jusqu'à ce choix explicite."""
        conn = self._connexion(provider)
        with self.lock:
            self._save({**self.config, "activated": sorted(set(self.config["activated"]) - {conn.id} | ({conn.id} if on else set()))})
        if on and self.has_key(conn):
            self.refresh(conn)
        return self.status()

    def _save(self, new):
        secure_write(self.config_path, json.dumps(new, ensure_ascii=False, indent=2).encode())
        self.config = new

    def refresh(self, conn):
        """Relit la liste des IA gratuites d'un hébergeur dont l'offre tourne. En cas d'échec, l'ancienne liste reste."""
        if not conn.discovers:
            return
        try:
            with self._open(conn, self._secret(conn.key_name), self._secret(conn.account_name), None, timeout=20) as r:
                raw = json.loads(r.read(8_000_000))
            rows = conn.discover(raw.get("data", []) if isinstance(raw, dict) else raw)
        except (OllamaError, OSError, ValueError, TypeError):
            return
        if rows:
            with self.lock:
                self.refreshing.discard(conn.id)
                self.found = {**self.found, conn.id: {"time": time.time(), "models": rows}}
                secure_write(self.found_path, json.dumps(self.found, ensure_ascii=False).encode())

    def _refresh_old(self):
        """Une fois par jour au plus, en arrière-plan. Aucune donnée de l'utilisateur n'est envoyée."""
        for conn in CONNEXIONS.values():
            with self.lock:
                if not conn.discovers or not self.ready(conn) or conn.id in self.refreshing \
                        or time.time() - self.found.get(conn.id, {}).get("time", 0) < REFRESH:
                    continue
                self.refreshing.add(conn.id)   # en cas d'échec, pas de nouvel essai avant le prochain démarrage
            threading.Thread(target=self.refresh, args=(conn,), daemon=True).start()

    def _models(self, conn):
        found = self.found.get(conn.id, {}).get("models") if conn.discovers else None
        if not found:
            return conn.models
        known = {m["id"]: m for m in conn.models}
        return tuple(known.get(m["id"]) or modele(m["id"], context=m["context"]) for m in found)

    @staticmethod
    def _connexion(provider):
        if provider not in CONNEXIONS:
            raise ValueError("Fournisseur inconnu.")
        return CONNEXIONS[provider]

    def set_key(self, provider, value, account=""):
        conn = self._connexion(provider)
        if not conn.key_name:
            raise ValueError(f"{conn.label} fonctionne sans clé.")
        value, account = str(value or "").strip(), str(account or "").strip()
        if value and not re.fullmatch(r"[\w.-]{16,300}", value):
            raise ValueError("Cette clé ne semble pas complète : recopie-la en entier, sans espace.")
        if value and conn.account_name and not re.fullmatch(r"[0-9a-fA-F]{32}", account):
            raise ValueError(f"{conn.account_label} : 32 caractères attendus (chiffres et lettres de a à f).")
        if value:
            self._probe(conn, value, account)   # refusée = pas enregistrée
        try:
            write_env(self.env_file, conn.key_name, value)
            if conn.account_name:
                write_env(self.env_file, conn.account_name, account if value else "")
        except OSError as exc:
            raise ValueError(f"Impossible d'écrire dans {self.env_file} : {exc}") from exc
        self._resume(provider)
        return self.activate(provider, bool(value)) if conn.manual else self.status()

    def test(self, provider):
        """Vraie demande minuscule (« Bonjour »), lancée par l'utilisateur depuis l'écran « IA en ligne »."""
        conn = self._connexion(provider)
        if not self.has_key(conn):
            raise ValueError(f"Ajoute d'abord ta clé {conn.label}.")
        if not self.ready(conn):
            raise ValueError(f"Active d'abord {conn.label}.")
        self._resume(provider)
        self.refresh(conn)
        label = self._probe(conn, self._secret(conn.key_name), self._secret(conn.account_name))
        return {**self.status(), "tested": f"{conn.label} répond ({label})."}

    def _probe(self, conn, key, account):
        last = None
        models = self._models(conn)
        if not models and conn.discovers:   # clé pas encore enregistrée : lire la liste avec elle
            try:
                with self._open(conn, key, account, None, timeout=20) as r:
                    raw = json.loads(r.read(8_000_000))
                models = [modele(m["id"], context=m["context"]) for m in conn.discover(raw.get("data", []) if isinstance(raw, dict) else raw)]
            except (OSError, ValueError, TypeError) as exc:
                raise Refused(f"{conn.label} : liste des IA illisible, réessaie.") from exc
        if not models:
            raise Refused(f"{conn.label} : aucune IA gratuite trouvée pour l'instant.")
        for m in models:
            wait = self._quota_reason(conn, m, 60)
            if wait:
                last = Refused(f"{conn.label} : {wait}.")
                continue
            self._record(conn, m, "test", 60, conn.neurons(m, 20, 40))
            body = {"model": m["id"], "messages": [{"role": "user", "content": "Bonjour"}], "max_tokens": 16}
            try:
                with self._open(conn, key, account, body, timeout=40) as r:
                    json.loads(r.read(1_000_000))
                return m["label"]
            except Refused as exc:
                last = exc
                if exc.code not in (404, 410, 429, 503):
                    raise
            except (OSError, ValueError) as exc:
                raise Refused(f"{conn.label} : réponse illisible, réessaie.") from exc
        raise last

    def _resume(self, provider):
        with self.lock:
            self.paused = {k: v for k, v in self.paused.items() if k[0] != provider}

    def configure(self, data):
        with self.lock:
            new = dict(self.config)
            for k in ("enabled", "learn"):
                if k in data:
                    new[k] = data[k] is True
            if "excluded" in data:
                if not isinstance(data["excluded"], list):
                    raise ValueError("Liste d'IA attendue.")
                known = {m["name"] for m in self._all()}
                new["excluded"] = sorted({str(x) for x in data["excluded"]} & known)
            self._save(new)
        return self.status()

    # ------------------------------------------------------------------ réseau
    def _open(self, conn, key, account, body, timeout=TIMEOUT):
        """``body`` à None : lecture de la liste des IA, sinon demande de réponse."""
        req = urllib.request.Request(conn.models_url(account) if body is None else conn.url(account),
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "User-Agent": "Atlas-IA-Local", **conn.headers(key)})
        node, start = "ia:" + conn.id, time.monotonic()
        paquets.emit("PKT" if body is None else "INF", "s:enligne", node, "Liste des IA demandée" if body is None else "Question envoyée", req.data, len(req.data or b""), state="envoi")
        try:
            return paquets.Flow(OPENER.open(req, timeout=timeout), ("PKT" if body is None else "INF", node, "s:enligne", "Liste des IA" if body is None else "Réponse en ligne"), start)
        except urllib.error.HTTPError as exc:
            try:
                raw = json.loads(exc.read(4000))
                detail = raw.get("error") or raw.get("errors") or raw.get("message") or raw.get("detail") or ""
                detail = detail[0] if isinstance(detail, list) and detail else detail
                detail = str(detail.get("message", "") if isinstance(detail, dict) else detail)
            except (ValueError, AttributeError, OSError):
                detail = ""
            for private in (key, account):
                if private:
                    detail = detail.replace(private, "…")
            hint, wait, whole = {401: ("clé refusée", 600, True), 402: ("offre gratuite épuisée ou absente", 3600, True),
                                 403: ("accès refusé", 600, True), 404: ("cette IA n'est plus proposée", 6 * 3600, False),
                                 410: ("cette IA n'est plus proposée", 6 * 3600, False), 413: ("demande trop longue", 0, False),
                                 429: ("quota atteint", 60, False)}.get(exc.code, (f"erreur {exc.code}", 60 if exc.code >= 500 else 0, False))
            if exc.code == 429:
                try:
                    wait = min(86400, max(1, float(exc.headers.get("Retry-After"))))
                except (TypeError, ValueError):
                    pass
            raise Refused(f"{conn.label} : {hint}. {detail[:300]}".strip(), exc.code, wait, whole) from exc
        except (OSError, urllib.error.URLError) as exc:
            raise Refused(f"{conn.label} : injoignable, vérifie ta connexion Internet.", 0, 30, True) from exc

    # ------------------------------------------------------------------ modèles
    def _all(self):
        return [{**m, "name": f"{PREFIX}{c.id}/{m['id']}", "provider": c.id} for c in CONNEXIONS.values() for m in self._models(c)]

    def models(self):
        """IA utilisables : fournisseur prêt et IA non décochée."""
        return [m for m in self._all() if self.ready(CONNEXIONS[m["provider"]]) and m["name"] not in self.config["excluded"]]

    def choices(self):
        """IA à montrer dans le menu du chat ; vide si les IA en ligne sont coupées."""
        rows = self.models() if self.config["enabled"] else []
        return [{"name": AUTO, "label": ROUTER_LABEL + " (choix automatique)", "provider": ""}] * bool(rows) \
            + [{"name": m["name"], "label": m["label"], "provider": CONNEXIONS[m["provider"]].label} for m in rows]

    def info(self, name):
        if name == AUTO:
            return {"name": AUTO, "label": ROUTER_LABEL, "provider": "", "context": MAX_ONLINE_CTX}
        found = next((m for m in self.models() if m["name"] == name), None)
        if not found:
            raise OllamaError("Cette IA en ligne n'est plus disponible : choisis-en une autre dans « IA en ligne ».")
        return found

    def describe(self, name):
        info = self.info(name)
        return {"label": info["label"], "provider": CONNEXIONS[info["provider"]].label if info["provider"] else "choix automatique"}

    def resolve(self, name, ctx=0, predict=0):
        self._require_enabled()
        info = self.info(name)
        limit = min(MAX_ONLINE_CTX, info["context"])
        if info["provider"] and CONNEXIONS[info["provider"]].tokens_minute:
            limit = min(limit, int(CONNEXIONS[info["provider"]].tokens_minute * .95))
        ctx = min(ctx or limit, limit)
        predict = min(predict or 4096, max(512, ctx // 2))
        return name, ctx, predict, {"fit": True, "ctx": ctx, "predict": predict, "budget_gb": 0, "online": True}

    # ------------------------------------------------------------------ quotas
    @staticmethod
    def _day_start():
        return time.time() // 86400 * 86400   # les quotas quotidiens repartent à minuit UTC

    def _snapshot(self):
        """Usage de chaque IA : demandes (minute, heure, jour, mois), tokens (minute, jour) et neurones du jour."""
        now = time.time()
        day, month = self._day_start(), time.strftime("%Y-%m", time.gmtime(now))
        first = calendar.timegm(time.strptime(month, "%Y-%m"))
        with self.memory.connect() as c:
            rows = c.execute("""SELECT provider,model,SUM(ts>=:m),SUM(ts>=:h),SUM(ts>=:d),COUNT(*),SUM(tokens*(ts>=:m)),SUM(tokens*(ts>=:d)),
                SUM(neurons*(ts>=:d)) FROM online_calls WHERE ts>=:f GROUP BY provider,model""",
                             {"m": now - 60, "h": now - 3600, "d": day, "f": min(first, now - 3600)}).fetchall()
        return {(r[0], r[1]): tuple(r)[2:] for r in rows}

    @staticmethod
    def _usage(conn, m, snapshot):
        if conn.per_model:
            return snapshot.get((conn.id, m["id"]), (0,) * 7)
        rows = [v for (p, _), v in snapshot.items() if p == conn.id]
        return tuple(sum(x) for x in zip(*rows)) if rows else (0,) * 7

    def _record(self, conn, m, purpose, count, neurons):
        with self.memory.connect() as c:
            return c.execute("INSERT INTO online_calls(ts,provider,model,purpose,tokens,neurons) VALUES(?,?,?,?,?,?)",
                             (time.time(), conn.id, m["id"], purpose, int(count), neurons)).lastrowid

    def _quota_reason(self, conn, m, need, neurons=0.0, snapshot=None):
        """Pourquoi cette IA ne peut pas répondre maintenant, ou chaîne vide."""
        now = time.time()
        with self.lock:
            for key in ((conn.id, ""), (conn.id, m["id"])):
                until, reason = self.paused.get(key, (0, ""))
                if until > now:
                    return reason
        minute, hour, day, month, used_minute, used_day, spent = self._usage(conn, m, self._snapshot() if snapshot is None else snapshot)
        if conn.per_minute and minute >= conn.per_minute or conn.tokens_minute and used_minute + need > conn.tokens_minute:
            return "quota de la minute atteint"
        if conn.per_hour and hour >= conn.per_hour:
            return "quota de l'heure atteint"
        if conn.per_day and day >= conn.per_day or conn.tokens_day and used_day + need > conn.tokens_day \
                or conn.neurons_day and spent + neurons > conn.neurons_day:
            return "quota gratuit du jour atteint"
        return "quota gratuit du mois atteint" if conn.per_month and month >= conn.per_month else ""

    def _load(self, conn, m, snapshot):
        """Part du quota déjà utilisée, entre 0 et 1."""
        _, hour, day, month, _, used, spent = self._usage(conn, m, snapshot)
        parts = ((hour, conn.per_hour), (day, conn.per_day), (month, conn.per_month), (used, conn.tokens_day), (spent, conn.neurons_day))
        return min(1.0, max(n / limit if limit else 0 for n, limit in parts))

    def _pause(self, conn, m, exc):
        if exc.wait:
            with self.lock:
                self.paused[(conn.id, "" if exc.whole else m["id"])] = (time.time() + exc.wait, str(exc).split(" : ", 1)[-1].split(".")[0])

    def rank(self, kind):
        """IA utilisables, de la mieux placée à la moins bien placée pour ce type de demande."""
        snapshot = self._snapshot()

        def score(m):
            conn = CONNEXIONS[m["provider"]]
            return m["notes"][kind] - 3 * self._load(conn, m, snapshot) - (2 if conn.reuses_data else 0) - (0 if conn.verified else 1)
        return sorted(self.models(), key=score, reverse=True)

    def status(self):
        snapshot = self._snapshot()
        rows = []
        for conn in CONNEXIONS.values():
            key = self._secret(conn.key_name)
            rows.append({"id": conn.id, "label": conn.label, "needs_key": bool(conn.key_name), "ready": self.ready(conn), "has_key": self.has_key(conn),
                         "manual": conn.manual, "verified": conn.verified, "country": conn.country, "max_output": conn.max_output,
                         "hint": "…" + key[-4:] if key else "", "from_system": bool(conn.key_name and os.getenv(conn.key_name)),
                         "url": conn.key_url, "account_label": conn.account_label, "note": conn.note, "quota": conn.quota,
                         "trainable": conn.trainable,
                         "models": [{"name": f"{PREFIX}{conn.id}/{m['id']}", "label": m["label"], "info": explication(m), "today": snapshot.get((conn.id, m["id"]), (0,) * 7)[2],
                                     "allowed": f"{PREFIX}{conn.id}/{m['id']}" not in self.config["excluded"],
                                     "paused": self._quota_reason(conn, m, 0, 0, snapshot)} for m in self._models(conn)]})
        return {"config": dict(self.config), "providers": rows}

    def _require_enabled(self):
        if not self.config["enabled"]:
            raise OllamaError("Les IA en ligne sont coupées. Réactive-les dans « IA en ligne » ou choisis un modèle local.")

    @contextmanager
    def allow(self, purpose):
        """Autorise les appels en ligne dans ce fil d'exécution. ``used`` : IA ayant répondu ; ``skipped`` : refus et pannes."""
        if getattr(self.local, "scope", None) is not None:
            raise RuntimeError("Un échange en ligne est déjà ouvert dans ce fil.")
        scope = self.local.scope = {"purpose": purpose, "used": [], "skipped": [], "notes": []}
        try:
            yield scope
        finally:
            self.local.scope = None

    # ------------------------------------------------------------------ génération
    def chat(self, engine, model, messages, *, json_mode=False, num_predict=4096, think=False):
        scope = getattr(self.local, "scope", None)
        if scope is None:
            raise OllamaError("Envoi en ligne refusé : cette tâche d'Atlas doit rester locale.")
        self._require_enabled()
        clean = [{"role": m["role"], "content": str(m["content"])} for m in messages]
        secret = next(filter(None, (find_secret(m["content"]) for m in clean)), "")
        if model != AUTO:
            if secret:
                raise OllamaError(f"Envoi bloqué : le texte semble contenir {secret}. Retire-le ou choisis un modèle local.")
            return self._ask(engine, scope, self.info(model), clean, json_mode, num_predict, think)
        if secret:
            return self._local(engine, scope, clean, json_mode, num_predict, think,
                               f"Le texte semble contenir {secret} : rien n'a été envoyé en ligne")
        self._refresh_old()
        tries = 0
        for m in self.rank(task_kind(clean, scope["purpose"], think, json_mode)):
            if tries >= MAX_TRIES:
                break
            try:
                return self._ask(engine, scope, m, clean, json_mode, num_predict, think)
            except Refused as exc:
                line = f"{m['label']} — {exc}"
                if line not in scope["skipped"]:
                    scope["skipped"].append(line)
                tries += exc.sent
                engine.partial = engine.partial_thinking = ""
                self._require_enabled()
        return self._local(engine, scope, clean, json_mode, num_predict, think, "Aucune IA en ligne gratuite n'est disponible pour l'instant")

    def _local(self, engine, scope, messages, json_mode, num_predict, think, why):
        """Dernier recours du routeur : le modèle local, gratuit et sans quota."""
        try:
            name, ctx, predict, _ = engine.resolve("auto", 0, 0)
        except (OllamaError, ValueError) as exc:
            raise OllamaError(f"{why}, et le modèle local ne peut pas prendre le relais : {exc}") from exc
        note = f"{why} : réponse du modèle local {name}."
        if note not in scope["notes"]:
            scope["notes"].append(note)
        predict = max(256, min(num_predict, predict))
        if tokens(messages) + predict > ctx:
            scope["notes"].append("La demande dépasse la taille prévue pour le modèle local : il a pu en ignorer une partie.")
        answer = engine.chat(name, messages, json_mode=json_mode, num_ctx=ctx, num_predict=predict, **({"think": True} if think else {}))
        scope["used"].append({"label": name, "provider": "modèle local", "local": True, "trainable": False})
        return answer

    @staticmethod
    def _unsent(message):
        exc = Refused(message)
        exc.sent = False
        return exc

    def _ask(self, engine, scope, info, messages, json_mode, num_predict, think):
        conn = CONNEXIONS[info["provider"]]
        key, account = self._secret(conn.key_name), self._secret(conn.account_name)
        think = bool(think) and not json_mode
        size = tokens(messages)
        wanted = max(1, int(num_predict)) * (3 if think else 1) + (THINK_MARGIN if info["reflexion"] else 0)
        room = min(info["context"], conn.tokens_minute or info["context"]) - size
        if conn.max_output:
            wanted, room = min(wanted, conn.max_output), min(room, conn.max_output)
        # Un code JSON coupé est inutilisable : dans ce cas, pas de réponse raccourcie.
        if room < (min(wanted, num_predict + 200) if json_mode else min(wanted, MIN_ROOM)):
            raise self._unsent(f"{conn.label} : demande trop longue pour cette IA.")
        max_tokens = min(wanted, room)
        worst = conn.neurons(info, size, max_tokens)
        with self.lock:   # vérifié et réservé d'un seul geste, au coût le plus haut
            reason = self._quota_reason(conn, info, size + max_tokens, worst)
            if reason:
                raise self._unsent(f"{conn.label} : {reason}.")
            row = self._record(conn, info, scope["purpose"], size + max_tokens, worst)
        core, extra = conn.body(info, messages, max_tokens, think, json_mode)
        start = time.monotonic()
        state = {"text": [], "thoughts": [], "usage": {}, "finish": ""}
        try:
            try:
                response = self._open(conn, key, account, {**core, **extra})
            except Refused as exc:
                if exc.code not in (400, 422) or not extra:
                    raise
                response = self._open(conn, key, account, core)   # une option facultative est refusée : essai sans elle
            with response:
                self._read(engine, conn, response, state, json_mode, think, (key, account))
        except Refused as exc:
            self._pause(conn, info, exc)
            if exc.code:   # refusée avant toute génération : la demande compte, pas les tokens réservés
                with self.memory.connect() as c:
                    c.execute("UPDATE online_calls SET tokens=0,neurons=0 WHERE id=?", (row,))
            raise
        except (OSError, ValueError, AttributeError, TypeError) as exc:
            raise Refused(f"{conn.label} : la connexion a été interrompue. Réessaie.") from exc
        usage, finish = state["usage"], state["finish"]
        spent = [usage.get("prompt_tokens"), usage.get("completion_tokens")]
        if not all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in spent):
            spent = [size, (len("".join(state["text"])) + len("".join(state["thoughts"]))) // 2 + 100]   # pas de relevé : estimation haute
        with self.memory.connect() as c:
            c.execute("UPDATE online_calls SET tokens=?,neurons=? WHERE id=?", (sum(spent), conn.neurons(info, *spent), row))
        answer = re.sub(r"(?s)^\s*<think>.*?</think>", "", "".join(state["text"])).strip()
        elapsed = time.monotonic() - start
        count = usage.get("completion_tokens")
        if finish != "cancel" and not answer:
            raise Refused(f"{conn.label} : réponse vide" + (" (limite de longueur atteinte pendant la réflexion)." if finish == "length" else "."))
        if json_mode and finish == "length":
            raise Refused(f"{conn.label} : réponse coupée avant la fin.")
        engine.last_thinking = "".join(state["thoughts"]) if think else ""
        engine.last_metrics = {"model": info["label"], "tokens": count, "total_sec": round(elapsed, 2), "timestamp": time.time(),
                               "tokens_per_sec": round(count / max(.001, elapsed), 2) if isinstance(count, int) else None,
                               "done_reason": finish, "truncated": finish == "length", "cancelled": finish == "cancel"}
        if finish == "cancel" and json_mode:
            raise OllamaError("Génération arrêtée par l'utilisateur.")
        scope["used"].append({"label": info["label"], "provider": conn.label, "local": False, "trainable": conn.trainable})
        if finish == "cancel":
            return (answer + "\n\n" if answer else "") + engine.STOPPED
        if finish == "length":
            answer += "\n\n[Réponse incomplète : écris « continue » pour obtenir la fin.]"
        return answer

    def _read(self, engine, conn, response, state, json_mode, think, private):
        cancel = getattr(engine, "cancel_event", None)
        for raw in response:
            if (cancel is not None and cancel.is_set()) or not self.config["enabled"]:
                state["finish"] = "cancel"
                return
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            line = line[5:].strip()
            if line == "[DONE]":
                return
            chunk = json.loads(line)
            if chunk.get("error"):
                err = chunk["error"]
                detail = str(err.get("message", err) if isinstance(err, dict) else err)
                for x in private:
                    detail = detail.replace(x, "…") if x else detail
                raise Refused(f"{conn.label} : " + detail[:300], 0, 30)
            # Groq range son relevé dans « x_groq ».
            state["usage"] = chunk.get("usage") or (chunk.get("x_groq") or {}).get("usage") or state["usage"]
            for choice in (chunk.get("choices") or [])[:1]:
                delta = choice.get("delta") or {}
                if delta.get("content"):
                    state["text"].append(delta["content"])
                    if not json_mode:
                        engine.partial = "".join(state["text"])
                thought = delta.get("reasoning") or delta.get("reasoning_content")
                if isinstance(thought, str) and thought:
                    state["thoughts"].append(thought)
                    if think:
                        engine.partial_thinking = "".join(state["thoughts"])
                state["finish"] = choice.get("finish_reason") or state["finish"]

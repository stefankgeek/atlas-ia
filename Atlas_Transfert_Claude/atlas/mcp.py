"""Connecteurs MCP (v0.9.7) : Atlas parle aux serveurs Model Context Protocol, comme Claude.

Un connecteur est un programme local lancé par Atlas (transport « stdio » : JSON-RPC 2.0, un message
par ligne). Atlas liste ses outils (tools/list) et les propose au modèle local, qui peut les appeler
(tools/call). Rien n'est lancé sans que l'utilisateur ait ajouté et activé le connecteur, et chaque
outil a sa règle : « Demander » (par défaut : une carte Autoriser / Refuser s'affiche dans le chat),
« Toujours autoriser » ou « Désactivé ».

v0.36.0 : un connecteur peut aussi être distant (adresse https, transport « Streamable HTTP »), avec une clé ou une connexion par navigateur.

v0.79.0 : la liste des outils est gardée sur le disque. Un connecteur ne démarre donc que si le modèle s'en sert, et s'arrête après
quelques minutes sans travail. Ses clés sont dans le coffre, jamais en clair, et il ne reçoit pas celles des autres programmes."""
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import urllib.parse
from pathlib import Path

from . import __version__, connexion
from .commandes import SECRET, descendants
from .neural_live import paquets

PROTOCOL = "2025-06-18"
STATELESS = "2026-07-28"      # à partir de cette version, un serveur distant n'a plus de session
MAX_IMAGE = 8 * 1024 * 1024
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
POLICIES = ("ask", "auto", "off")
MAX_RESULT = 12000
SEP = "__"
IDLE = 600                    # secondes sans appel avant l'arrêt
MAX_TOOLS = 28                # outils montrés au modèle pour une demande : au-delà, une IA locale se trompe d'outil
# Une clé se reconnaît au nom de sa variable, au nom de son option ou à sa forme.
SECRET_NAME = re.compile(r"TOKEN|SECRET|PASSW|PASSPHRASE|CREDENTIAL|API_?KEY|(?:^|_)(?:KEY|PAT|PWD|AUTH|COOKIE|DSN)$", re.I)
SECRET_OPTION = re.compile(r"^--?[\w-]*(?:token|secret|passw|api-?key|credential|dsn)[\w-]*$|^--?(?:key|auth|pat)$", re.I)
SECRET_VALUE = re.compile(r"^(?:sk-|gh[pousr]_|github_pat_|xox[a-z]-|AIza|glpat-|hf_|AKIA|eyJ)[\w.-]{8,}|^Bearer\s+\S{8,}|://[^/\s:@]+:[^@\s/]+@", re.I)
HIDDEN = re.compile(r"\$\{coffre:([^}]{1,90})\}")


def presets(work):
    """Connecteurs proposés en un clic (paquets officiels du projet MCP, Node.js ou uv requis). Version fixe : elle ne change jamais seule."""
    work = str(work)
    return [
        {"id": "fichiers", "name": "Fichiers (Documents/Atlas)", "command": "npx",
         "args": ["-y", "@modelcontextprotocol/server-filesystem@2.6.0", work],
         "help": "Lire, chercher et écrire des fichiers dans Documents/Atlas seulement. Node.js requis."},
        {"id": "web", "name": "Lecture de pages web (fetch)", "command": "uvx", "args": ["mcp-server-fetch@2026.12.25"],
         "help": "Télécharge une page web et la convertit en texte. uv (Python) requis."},
        {"id": "git", "name": "Git (dépôt local)", "command": "uvx", "args": ["mcp-server-git@2026.12.25", "--repository", work],
         "help": "Historique, différences et commits d'un dépôt Git local. uv requis."},
        {"id": "memoire", "name": "Graphe de connaissances", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-memory@2.2.4"],
         "help": "Mémoire structurée (entités et relations) gérée par le serveur MCP. Node.js requis."},
        {"id": "heure", "name": "Date et fuseaux horaires", "command": "uvx", "args": ["mcp-server-time@2026.12.25"],
         "help": "Heure actuelle et conversions de fuseaux. uv requis."},
    ]


# Ce que le nom d'un outil anglais ne dit pas à une demande en français.
HINTS = {"server-filesystem": "fichier dossier document lire écrire ranger chercher contenu", "server-fetch": "page web site adresse url https lire article lien",
         "server-git": "git dépôt commit branche historique version différence", "server-memory": "mémoire graphe entité relation retenir souvenir", "server-time": "heure fuseau horaire décalage date"}


def package_at(cfg):
    """(place de l'argument, nom, version) du paquet lancé par npx ou uvx, ou None. Une version vide n'est pas fixée."""
    tool = Path(str(cfg.get("command", "")).replace("\\", "/")).name.lower().split(".")[0]
    if tool not in ("npx", "uvx"):
        return None
    args = cfg.get("args") or []
    for i, a in enumerate(args):
        if a in ("--from", "--package", "-p") and i + 1 < len(args):
            i, a = i + 1, args[i + 1]
        elif a.startswith("-"):
            continue
        m = re.fullmatch(r"(@?[A-Za-z0-9._/-]+?)(?:\[[\w,-]+\])?(?:(?:@|==)([\w.+-]+))?", a)
        return (i, m[1], "" if m[2] in (None, "latest", "next") else m[2]) if m else None
    return None


def tool_mark(t):
    """Empreinte de ce qu'un outil annonce. Si elle change, l'accord « Toujours autoriser » ne vaut plus."""
    return hashlib.sha256(json.dumps([t.get("name"), t.get("description"), t.get("inputSchema")], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def hide(cfg):
    """Remplace les clés d'une configuration par un repère. Renvoie {repère: clé}, à ranger dans le coffre."""
    found, env, args = {}, dict(cfg.get("env") or {}), list(cfg.get("args") or [])
    for k, v in env.items():
        if v and not HIDDEN.search(v) and v.lower() not in ("true", "false", "0", "1") and (SECRET_NAME.search(k) or SECRET_VALUE.search(v)):
            found[k], env[k] = v, "${coffre:" + k + "}"
    for i, a in enumerate(args):
        option, eq, value = a.partition("=")
        if HIDDEN.search(a):
            continue
        if eq and value and SECRET_OPTION.match(option):
            found[f"arg{i}"], args[i] = value, option + "=${coffre:arg" + str(i) + "}"
        elif i and SECRET_OPTION.match(args[i - 1]) and not a.startswith("-") or SECRET_VALUE.search(a):
            found[f"arg{i}"], args[i] = a, "${coffre:arg" + str(i) + "}"
    if found:
        cfg["env"], cfg["args"] = env, args
    return found


def list_lines(stream):
    """Lignes d'un flux jusqu'à sa fermeture, sans erreur si Atlas le ferme pendant la lecture."""
    while True:
        try:
            line = stream.readline()
        except (ValueError, OSError):
            return
        if not line:
            return
        yield line


class MCPError(RuntimeError):
    pass


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")[:40]
    return s or "connecteur"


class Server:
    """Un processus serveur MCP (stdio)."""

    def __init__(self, cfg, cwd=None, keys=None):
        self.cfg = cfg
        self.cwd = cwd
        self.keys = keys or (lambda: {})
        self.used, self.busy = time.monotonic(), 0
        self.proc = None
        self.tools = []
        self.info = {}
        self.error = ""
        self.lock = threading.Lock()
        self.pending = {}
        self.next_id = 1
        self.stderr = []

    # -------------------------------------------------------------- processus
    def _open(self, text, keys):
        def value(m):
            if not keys.get(m[1]):
                raise MCPError(f"La clé « {m[1]} » n'est pas dans le coffre de ce PC : donne-la de nouveau.")
            return str(keys[m[1]])
        return HIDDEN.sub(value, str(text))

    def start(self, timeout=60):
        keys = self.keys()
        args = [self._open(a, keys) for a in self.cfg.get("args") or []]
        # Le programme reçoit ses propres réglages, pas les clés d'Atlas ni celles des autres logiciels.
        env = {k: v for k, v in os.environ.items() if not SECRET.search(k) and not SECRET_VALUE.search(v)}
        env.update({str(k): self._open(v, keys) for k, v in (self.cfg.get("env") or {}).items()})
        if self.cfg.get("path"):
            env["PATH"] = os.pathsep.join([*self.cfg["path"], env.get("PATH", "")])
        exe = shutil.which(self.cfg["command"], path=env.get("PATH")) or self.cfg["command"]
        try:
            self.proc = subprocess.Popen([exe, *args], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=self.cwd, env=env,
                                         creationflags=NO_WINDOW, bufsize=0)
        except OSError as exc:
            raise MCPError(f"Impossible de lancer « {self.cfg['command']} » : {exc}. Le programme est-il installé ?") from exc
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._read_err, daemon=True).start()
        r = self.request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                        "clientInfo": {"name": "Atlas", "version": __version__.split("-")[0]}}, timeout=timeout)
        self.info = r.get("serverInfo", {})
        self.notify("notifications/initialized")
        self.refresh_tools()

    def refresh_tools(self):
        tools, cursor = [], None
        for _ in range(20):
            r = self.request("tools/list", {"cursor": cursor} if cursor else {})
            tools += r.get("tools", [])
            cursor = r.get("nextCursor")
            if not cursor:
                break
        self.tools = tools[:200]
        return self.tools

    def alive(self):
        return bool(self.proc and self.proc.poll() is None)

    def stop(self):
        proc, self.proc = self.proc, None
        if not proc:
            return
        if proc.poll() is None:
            children = descendants(proc.pid)          # npx et uvx lancent le vrai programme à côté d'eux
            try:
                proc.stdin.close()
                proc.wait(timeout=3)
            except Exception:
                proc.kill()
            for child in children:
                try:
                    child.wait(timeout=1)
                except Exception:
                    try:
                        child.kill()
                    except Exception:
                        pass
            if proc.poll() is None:
                try:
                    proc.wait(timeout=3)
                except Exception:
                    pass
        for f in (proc.stdin, proc.stdout, proc.stderr):
            try:
                f.close()
            except Exception:
                pass

    def _send(self, obj):
        if not self.alive():
            raise MCPError("Connecteur arrêté." + (" " + self.stderr[-1] if self.stderr else ""))
        data = (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
        with self.lock:
            self.proc.stdin.write(data)
            self.proc.stdin.flush()
        paquets.emit("PKT", "s:connecteurs", "mcp:" + str(self.cfg.get("id", "")), "Message " + str(obj.get("method") or "de réponse"), data, state="envoi")

    def _read(self):
        out = self.proc.stdout
        for line in list_lines(out):
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            paquets.emit("PKT", "mcp:" + str(self.cfg.get("id", "")), "s:connecteurs", "Message du connecteur", line)
            if isinstance(msg, dict) and "id" in msg and ("result" in msg or "error" in msg):
                q = self.pending.pop(msg["id"], None)
                if q:
                    q.put(msg)
            elif isinstance(msg, dict) and msg.get("method") and "id" in msg:
                # Requête du serveur (ping, sampling…) : seul ping est pris en charge.
                try:
                    self._send({"jsonrpc": "2.0", "id": msg["id"], **({"result": {}} if msg["method"] == "ping" else
                                {"error": {"code": -32601, "message": "Non pris en charge par Atlas"}})})
                except MCPError:
                    pass
        for q in list(self.pending.values()):
            q.put({"error": {"message": "Le connecteur s'est arrêté."}})

    def _read_err(self):
        err = self.proc.stderr
        for line in list_lines(err):
            self.stderr = (self.stderr + [line.decode("utf-8", "replace").strip()[:300]])[-20:]

    def notify(self, method, params=None):
        self._send({"jsonrpc": "2.0", "method": method, **({"params": params} if params else {})})

    def request(self, method, params=None, timeout=60):
        with self.lock:
            rid = self.next_id; self.next_id += 1
        q = queue.Queue()
        self.pending[rid] = q
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})
        try:
            msg = q.get(timeout=timeout)
        except queue.Empty:
            self.pending.pop(rid, None)
            raise MCPError(f"Le connecteur n'a pas répondu à {method} en {timeout} s.")
        if "error" in msg:
            raise MCPError(str(msg["error"].get("message", msg["error"]))[:500])
        return msg.get("result") or {}

    def call(self, tool, arguments, timeout=120):
        return result(self.request("tools/call", {"name": tool, "arguments": arguments or {}}, timeout=timeout))


def result(r):
    """Texte et images d'une réponse d'outil."""
    parts, images = [], []
    for c in r.get("content", []) or []:
        if c.get("type") == "text":
            parts.append(str(c.get("text", "")))
        elif c.get("type") == "image" and len(images) < 4 and len(str(c.get("data", ""))) <= MAX_IMAGE * 4 // 3:
            images.append({"data": str(c.get("data", "")), "type": str(c.get("mimeType", ""))})
            parts.append(f"[image {len(images)} renvoyée, affichée à la personne]")
        elif c.get("type") == "resource":
            res = c.get("resource", {})
            parts.append(str(res.get("text", "")) or f"[ressource {res.get('uri', '')}]")
        else:
            parts.append(f"[contenu {c.get('type')} non affiché]")
    if r.get("structuredContent") and not parts:
        parts.append(json.dumps(r["structuredContent"], ensure_ascii=False))
    text = "\n".join(parts).strip() or "(aucun résultat)"
    return {"error": bool(r.get("isError")), "text": text[:MAX_RESULT] + ("\n[… tronqué]" if len(text) > MAX_RESULT else ""), **({"images": images} if images else {})}


def check_url(url):
    url = str(url or "").strip()[:500]
    parts = urllib.parse.urlsplit(url)
    if not parts.hostname or parts.username or parts.password or not (parts.scheme == "https" or parts.scheme == "http" and parts.hostname in ("127.0.0.1", "localhost")):
        raise ValueError("Adresse incorrecte : elle commence par https://.")
    return url


class NeedLogin(MCPError):
    pass


class Remote(Server):
    """Serveur MCP distant (Streamable HTTP) : un POST par demande, réponse en JSON ou en flux d'événements."""

    def __init__(self, cfg, safe=None):
        super().__init__(cfg)
        self.safe, self.on, self.session, self.version = safe, False, "", ""

    def alive(self):
        return self.on

    def stop(self):
        self.on = False

    def secret(self):
        return (self.safe.get("mcp:" + self.cfg["id"]) if self.safe else None) or {}

    def start(self, timeout=60):
        me = {"name": "Atlas", "version": __version__.split("-")[0]}
        try:
            r = self.request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": me}, timeout=timeout)
            self.version, self.info = str(r.get("protocolVersion") or PROTOCOL), r.get("serverInfo", {})
            self.notify("notifications/initialized")
        except NeedLogin:
            raise
        except MCPError:
            self.version, self.session = STATELESS, ""          # serveur récent : plus d'ouverture de session
        self.refresh_tools()
        self.on = True

    def _token(self, renew=False):
        got = self.secret()
        if got.get("refresh") and (renew or got.get("until", 0) < time.time()):
            try:
                data = connexion.form(got["token_url"], {"grant_type": "refresh_token", "refresh_token": got["refresh"], "client_id": got["client"], "resource": self.cfg["url"],
                                                         **({"client_secret": got["secret"]} if got.get("secret") else {})})
            except connexion.NetError as exc:
                raise NeedLogin("La connexion a expiré : reconnecte ce connecteur.") from exc
            got.update(token=data["access_token"], refresh=data.get("refresh_token") or got["refresh"], until=time.time() + int(data.get("expires_in", 3600)) - 60)
            self.safe.set("mcp:" + self.cfg["id"], got)
        return got.get("token", "")

    def _post(self, message, timeout, retry=True):
        head = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "Mcp-Method": message["method"]}
        if message["method"] == "tools/call":
            head["Mcp-Name"] = str(message["params"]["name"]).encode("ascii", "replace").decode()
        if self.version:
            head["MCP-Protocol-Version"] = self.version
        if self.session:
            head["Mcp-Session-Id"] = self.session
        token = self._token()
        if token:
            head["Authorization"] = "Bearer " + token
        try:
            _, headers, body = connexion.request("POST", self.cfg["url"], head, json.dumps(message, ensure_ascii=False).encode(), timeout=timeout)
        except connexion.NetError as exc:
            if exc.status == 401:
                if retry and self.secret().get("refresh"):
                    self._token(renew=True)
                    return self._post(message, timeout, retry=False)
                self.challenge = str(exc.headers.get("WWW-Authenticate", ""))
                raise NeedLogin("Ce connecteur demande une connexion.") from exc
            try:
                return json.loads(exc.body)                     # erreur JSON-RPC expliquée par le serveur
            except ValueError:
                raise MCPError(str(exc)) from exc
        self.session = headers.get("Mcp-Session-Id") or self.session
        if "event-stream" not in str(headers.get("Content-Type", "")):
            return json.loads(body) if body.strip() else {}
        for block in re.split(r"\r?\n\r?\n", body.decode("utf-8", "replace")):
            data = "\n".join(x[5:].lstrip() for x in block.splitlines() if x.startswith("data:"))
            try:
                msg = json.loads(data)
            except ValueError:
                continue
            if isinstance(msg, dict) and msg.get("id") == message.get("id") and ("result" in msg or "error" in msg):
                return msg
        return {}

    def notify(self, method, params=None):
        self._post({"jsonrpc": "2.0", "method": method, "params": params or {}}, 30)

    def request(self, method, params=None, timeout=60):
        with self.lock:
            rid = self.next_id; self.next_id += 1
        params = dict(params or {})
        if self.version == STATELESS:
            params["_meta"] = {"io.modelcontextprotocol/protocolVersion": STATELESS, "io.modelcontextprotocol/clientCapabilities": {}, "io.modelcontextprotocol/clientInfo": {"name": "Atlas", "version": __version__.split("-")[0]}}
        try:
            msg = self._post({"jsonrpc": "2.0", "id": rid, "method": method, "params": params}, timeout)
        except ValueError as exc:
            raise MCPError("Réponse illisible du connecteur.") from exc
        if not isinstance(msg, dict) or "error" in msg or "result" not in msg:
            err = msg.get("error") if isinstance(msg, dict) else None
            raise MCPError(str((err.get("message") if isinstance(err, dict) else err) or "Réponse vide du connecteur.")[:500])
        if msg["result"].get("resultType") == "input_required":
            raise MCPError("Ce connecteur demande une information qu'Atlas ne sait pas encore donner.")
        return msg["result"]

    # -------------------------------------------------------------- connexion par navigateur
    def login(self):
        """Prépare la connexion : trouve le service de comptes annoncé par le serveur, puis y inscrit Atlas."""
        def read(url):
            check_url(url)
            data = json.loads(connexion.request("GET", url, {"Accept": "application/json"}, timeout=20, limit=200_000)[2])
            if not isinstance(data, dict):
                raise ValueError("Réponse inattendue du service.")
            return data

        def first(urls):
            for u in urls:
                try:
                    return read(u)
                except (connexion.NetError, ValueError):
                    continue
            return None
        self.challenge = ""
        try:
            self.start(timeout=20)
        except NeedLogin:
            pass
        parts = urllib.parse.urlsplit(self.cfg["url"])
        origin = f"{parts.scheme}://{parts.netloc}"
        hint = re.search(r'resource_metadata="?([^",\s]+)', self.challenge or "")
        meta = first(([hint[1]] if hint else []) + [origin + "/.well-known/oauth-protected-resource" + parts.path.rstrip("/"), origin + "/.well-known/oauth-protected-resource"]) or {}
        issuer = str((meta.get("authorization_servers") or [origin])[0])
        p = urllib.parse.urlsplit(check_url(issuer))
        base, path = f"{p.scheme}://{p.netloc}", p.path.rstrip("/")
        auth = first([base + "/.well-known/oauth-authorization-server" + path, base + "/.well-known/openid-configuration" + path, base + path + "/.well-known/openid-configuration"])
        if not auth or not auth.get("authorization_endpoint") or not auth.get("token_endpoint"):
            raise ValueError("Ce connecteur ne propose pas de connexion par navigateur. Utilise une clé d'accès.")
        for k in ("authorization_endpoint", "token_endpoint", "registration_endpoint"):
            if auth.get(k):
                check_url(auth[k])
        if "S256" not in (auth.get("code_challenge_methods_supported") or []):
            raise ValueError("Le service de comptes n'est pas assez protégé (PKCE absent) : connexion refusée.")
        if not auth.get("registration_endpoint"):
            raise ValueError("Ce service demande une inscription manuelle. Utilise une clé d'accès.")
        client, scope = {}, " ".join(meta.get("scopes_supported") or [])

        def build(redirect, state, challenge):
            body = {"client_name": "Atlas IA", "redirect_uris": [redirect], "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"], "token_endpoint_auth_method": "none", "application_type": "native"}
            client.update(json.loads(connexion.request("POST", auth["registration_endpoint"], {"Content-Type": "application/json"}, json.dumps(body).encode(), timeout=20)[2]))
            return auth["authorization_endpoint"] + ("&" if "?" in auth["authorization_endpoint"] else "?") + urllib.parse.urlencode({
                "response_type": "code", "client_id": client["client_id"], "redirect_uri": redirect, "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
                "resource": self.cfg["url"], **({"scope": scope} if scope else {})})

        def finish(code, redirect, verifier):
            data = connexion.form(auth["token_endpoint"], {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect, "client_id": client["client_id"], "code_verifier": verifier, "resource": self.cfg["url"],
                                                           **({"client_secret": client["client_secret"]} if client.get("client_secret") else {})})
            self.safe.set("mcp:" + self.cfg["id"], {"token": data["access_token"], "refresh": data.get("refresh_token", ""), "until": time.time() + int(data.get("expires_in", 3600)) - 60,
                                                    "token_url": auth["token_endpoint"], "client": client["client_id"], "secret": client.get("client_secret", "")})
        return connexion.Login(build, finish, issuer=str(auth.get("issuer", "")))


class Connectors:
    """Configuration (connecteurs.json dans le dossier de données) et serveurs démarrés à la demande."""

    def __init__(self, data_dir, work=None, safe=None):
        self.path = Path(data_dir) / "connecteurs.json"
        if safe is None:
            from .coffre import Safe
            safe = Safe(data_dir)
        self.safe, self.logins = safe, {}
        self.work = Path(work) if work else Path.home()
        self.servers = {}
        self.lock = threading.RLock()
        self.cfg = self._load()
        self.cache_file = Path(data_dir) / "connecteurs_outils.json"
        try:
            self.cache = json.loads(self.cache_file.read_text(encoding="utf-8"))
            self.cache = self.cache if isinstance(self.cache, dict) else {}
        except (OSError, ValueError):
            self.cache = {}
        self.closing, self.watch = threading.Event(), None
        self.on_call = lambda sid, tool, ok, why="": None
        self.hints = lambda sid: ""                      # mots français d'un plugin, donnés par ``plugins.py``
        self._protect()

    def _protect(self):
        """Clés écrites en clair par une version d'avant 0.79 : rangées dans le coffre, relues, puis seulement retirées du fichier."""
        moved = False
        for i, s in enumerate(self.cfg["servers"]):
            new = json.loads(json.dumps(s))
            found = hide(new)
            if found and self._keep_keys(s["id"], found):
                self.cfg["servers"][i], moved = new, True
        if moved:
            self._save()

    def _keep_keys(self, sid, keys):
        try:
            old = self.safe.get("sec:" + sid) or {}
            self.safe.set("sec:" + sid, {**old, **keys})
            got = self.safe.get("sec:" + sid) or {}
            return all(got.get(k) == v for k, v in keys.items())
        except OSError:
            return False

    def _load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("servers"), list):
                return data
        except (OSError, ValueError):
            pass
        return {"servers": []}

    def _save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.cfg, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)

    # -------------------------------------------------------------- configuration
    def get(self, sid):
        for s in self.cfg["servers"]:
            if s["id"] == sid:
                return s
        raise ValueError("Connecteur inconnu.")

    def add(self, data):
        name = str(data.get("name", "")).strip()[:80]
        command = str(data.get("command", "")).strip()[:300]
        url = check_url(data["url"]) if data.get("url") else ""
        if not name or not (command or url):
            raise ValueError("Nom et commande obligatoires." if not url else "Nom obligatoire.")
        args = data.get("args") or []
        if isinstance(args, str):
            # « -y "C:\Mes documents" » : les guillemets groupent, les barres obliques inverses restent (Windows).
            args = [quoted or bare for quoted, bare in re.findall(r'"([^"]*)"|(\S+)', args)]
        if not isinstance(args, list) or len(args) > 40:
            raise ValueError("Arguments incorrects.")
        env = data.get("env") or {}
        if not isinstance(env, dict) or len(env) > 30:
            raise ValueError("Variables d'environnement incorrectes.")
        with self.lock:
            base = slug(data.get("id") or name); sid = base; n = 2
            while any(s["id"] == sid for s in self.cfg["servers"]):
                sid = f"{base}-{n}"; n += 1
            item = {"id": sid, "name": name, "command": command, "args": [str(a)[:500] for a in args],
                    "env": {str(k)[:80]: str(v)[:2000] for k, v in env.items()}, "enabled": data.get("enabled") is not False, "policies": {}}
            for k in ("dir", "plugin", "version"):
                if data.get(k):
                    item[k] = str(data[k])[:500]
            if isinstance(data.get("path"), list):
                item["path"] = [str(x)[:500] for x in data["path"]][:6]
            if url:
                item.update(url=url, command="", args=[], env={})
                if str(data.get("key") or "").strip():
                    self.safe.set("mcp:" + sid, {"token": str(data["key"]).strip()[:4000]})
            found = hide(item)
            if found and not self._keep_keys(sid, found):
                raise ValueError("Le coffre de ce PC n'a pas pu garder la clé : rien n'a été ajouté.")
            self.cfg["servers"].append(item); self._save()
        return item

    def update(self, sid, data):
        with self.lock:
            s = self.get(sid)
            if "enabled" in data:
                s["enabled"] = bool(data["enabled"])
                if not s["enabled"]:
                    self.stop(sid)
            if "policy" in data:
                tool, pol = str(data.get("tool", "")), str(data["policy"])
                if pol not in POLICIES:
                    raise ValueError("Règle inconnue.")
                s.setdefault("policies", {})[tool] = pol
            if isinstance(data.get("keys"), dict):
                self.set_keys(sid, data["keys"])
            self._save()
            return s

    def set_keys(self, sid, keys):
        """Clés données par la personne. Elles vont au coffre ; la configuration ne garde qu'un repère."""
        with self.lock:
            s = self.get(sid)
            keys = {str(k)[:80]: str(v).strip()[:4000] for k, v in keys.items() if str(v).strip()}
            if not keys:
                return
            if s.get("url"):
                self.safe.set("mcp:" + sid, {"token": next(iter(keys.values()))})
                return
            if not self._keep_keys(sid, keys):
                raise ValueError("Le coffre de ce PC n'a pas pu garder la clé.")
            marks = set(HIDDEN.findall(json.dumps([s.get("args"), s.get("env")])))
            for k in keys:
                if k not in marks:
                    s.setdefault("env", {})[k] = "${coffre:" + k + "}"
            self.stop(sid)
            self._save()

    def missing_keys(self, sid):
        s = self.get(sid)
        have = self.safe.get("sec:" + sid) or {}
        return sorted({k for k in HIDDEN.findall(json.dumps([s.get("args"), s.get("env")])) if not have.get(k)})

    def pin(self, sid):
        """Fixe la version d'un connecteur lancé par npx ou uvx : celle publiée aujourd'hui, puis plus jamais une autre sans la personne."""
        with self.lock:
            s = self.get(sid)
            found = package_at(s)
        if not found:
            raise ValueError("Atlas ne sait pas fixer la version de ce programme.")
        place, name, version = found
        if version:
            return {"name": name, "version": version}
        node = "npx" in s["command"].lower()
        url = "https://registry.npmjs.org/" + name.replace("/", "%2f") + "/latest" if node else f"https://pypi.org/pypi/{name}/json"
        data = json.loads(connexion.request("GET", url, {"Accept": "application/json"}, timeout=20, limit=20_000_000)[2])
        version = str(data.get("version", "") if node else (data.get("info") or {}).get("version", ""))
        if not re.fullmatch(r"[\w.+-]{1,60}", version):
            raise ValueError("Version introuvable.")
        with self.lock:
            s["args"][place] = re.sub(r"(?:@|==)(?:latest|next)$", "", s["args"][place]) + ("@" if node or place == 0 else "==") + version
            self.stop(sid)
            self._save()
        return {"name": name, "version": version}

    def delete(self, sid):
        with self.lock:
            self.stop(sid)
            for k in ("mcp:", "sec:"):
                self.safe.set(k + sid, None)
            if self.cache.pop(sid, None):
                self._save_cache()
            self.cfg["servers"] = [s for s in self.cfg["servers"] if s["id"] != sid]
            self._save()

    # -------------------------------------------------------------- outils connus sans démarrer
    @staticmethod
    def _signature(cfg):
        return hashlib.sha256(json.dumps([cfg.get("command"), cfg.get("args"), cfg.get("url"), cfg.get("version")]).encode()).hexdigest()[:16]

    def _save_cache(self):
        try:
            tmp = self.cache_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.cache_file)
        except OSError:
            pass

    def known(self, sid):
        """Outils annoncés la dernière fois, ou None si ce connecteur n'a jamais démarré avec ces réglages."""
        row = self.cache.get(sid)
        return row["tools"] if row and row.get("sign") == self._signature(self.get(sid)) else None

    def _learn_tools(self, sid, tools):
        """Garde la liste. Un outil dont la description a changé redemande l'accord. Renvoie les noms concernés."""
        with self.lock:
            cfg, row = self.get(sid), self.cache.get(sid) or {}
            before = {t.get("name"): tool_mark(t) for t in row.get("tools", [])}
            keep = [{k: t[k] for k in ("name", "title", "description", "inputSchema", "annotations") if k in t} for t in tools]
            changed = {t.get("name") for t in keep if t.get("name") in before and before[t["name"]] != tool_mark(t)}
            again = {n for n in changed if cfg.get("policies", {}).get(n) == "auto"}
            for n in again:
                cfg["policies"][n] = "ask"
            if again:
                cfg["changed"] = sorted(again)
                self._save()
            if row.get("sign") != self._signature(cfg) or before != {t.get("name"): tool_mark(t) for t in keep}:
                self.cache[sid] = {"sign": self._signature(cfg), "at": int(time.time()), "tools": keep}
                self._save_cache()
            return again

    # -------------------------------------------------------------- exécution
    def server(self, sid):
        with self.lock:
            cfg = self.get(sid)
            if not cfg.get("enabled"):
                raise MCPError("Connecteur désactivé.")
            srv = self.servers.get(sid)
            if srv and srv.alive():
                srv.used = time.monotonic()
                return srv
            srv = self.build(cfg)
            self.servers[sid] = srv
        try:
            srv.start()
        except Exception as exc:
            srv.error = str(exc); srv.stop()
            raise
        srv.renewed = self._learn_tools(sid, srv.tools)
        self._watch()
        return srv

    def build(self, cfg):
        if cfg.get("url"):
            return Remote(cfg, self.safe)
        home = cfg.get("dir") or self.work
        return Server(cfg, cwd=str(home) if Path(home).is_dir() else None, keys=lambda: self.safe.get("sec:" + cfg["id"]) or {})

    def _watch(self):
        """Arrête ce qui ne sert plus. Ce fil n'existe que tant qu'un connecteur tourne."""
        with self.lock:
            if self.watch and self.watch.is_alive():
                return
            self.watch = threading.Thread(target=self._sweep, daemon=True, name="Arrêt des connecteurs au repos")
            self.watch.start()

    def _sweep(self):
        while not self.closing.wait(20):
            self.rest()
            with self.lock:
                if not any(s.alive() for s in self.servers.values()):
                    self.watch = None
                    return

    def rest(self, idle=None):
        now = time.monotonic()
        with self.lock:
            tired = [k for k, s in self.servers.items() if s.alive() and not s.busy and now - s.used >= (IDLE if idle is None else idle)]
        for sid in tired:
            srv = self.servers.get(sid)
            if srv and not srv.busy:
                srv.stop()                               # gardé dans la liste : ses outils et sa dernière erreur restent visibles
        return tired

    def login(self, sid):
        """Adresse à ouvrir dans le navigateur pour connecter un connecteur distant."""
        cfg = self.get(sid)
        if not cfg.get("url"):
            raise ValueError("Ce connecteur ne demande pas de connexion.")
        if sid in self.logins:
            self.logins[sid].cancel()
        self.logins[sid] = Remote(cfg, self.safe).login()
        self.stop(sid)
        return self.logins[sid].url

    def test(self, sid):
        start = time.monotonic()
        srv = self.server(sid)
        return {"server": srv.info, "tools": [{"name": t.get("name"), "description": (t.get("description") or "")[:300]} for t in srv.tools],
                "seconds": round(time.monotonic() - start, 2)}

    def stop(self, sid=None):
        with self.lock:
            for k in ([sid] if sid else list(self.servers)):
                srv = self.servers.pop(k, None)
                if srv:
                    srv.stop()

    def status(self):
        out = []
        for s in self.cfg["servers"]:
            srv, pin = self.servers.get(s["id"]), package_at(s)
            tools = srv.tools if srv and srv.tools else self.known(s["id"]) or []
            out.append({**s, "running": bool(srv and srv.alive()), "error": srv.error if srv else "", "loose": bool(pin and not pin[2]), "missing": self.missing_keys(s["id"]),
                        "connected": bool(s.get("url") and self.safe.get("mcp:" + s["id"])),
                        "login": (lambda l: {"waiting": not l.done.is_set(), "error": l.error} if l else None)(self.logins.get(s["id"])),
                        "tools": [{"name": t.get("name"), "description": (t.get("description") or "")[:300],
                                   "policy": s.get("policies", {}).get(t.get("name"), "ask")} for t in tools]})
        return {"servers": out, "presets": presets(self.work)}

    def active(self):
        return any(s.get("enabled") for s in self.cfg["servers"])

    def _tools_of(self, s, errors):
        """Outils d'un connecteur, sans le démarrer s'il est déjà connu. La toute première fois, il démarre pour les annoncer, puis s'arrête."""
        srv = self.servers.get(s["id"])
        if srv and srv.alive():
            return srv.tools
        tools = self.known(s["id"])
        if tools is None:
            try:
                tools = self.server(s["id"]).tools
                self.servers[s["id"]].stop()
            except Exception as exc:
                if errors is not None:
                    errors.append(f"Connecteur « {s['name']} » indisponible : {exc}")
                return []
        return tools

    def choose(self, text, limit=2, keep=(), close=None):
        """Connecteurs utiles à une demande, le meilleur d'abord. ``keep`` : ceux du message d'avant, gardés si la suite ne parle de rien d'autre."""
        from .plugin_choix import rank
        rows = []
        for s in self.cfg["servers"]:
            if s.get("enabled"):
                tools = self.known(s["id"]) or []
                hint = " ".join(v for k, v in HINTS.items() if k in " ".join(s.get("args") or []))
                rows.append({"id": s["id"], "name": s["name"].split(" : ")[-1], "words": f"{hint} {self.hints(s['id'])}",
                             "text": " ".join(f"{t.get('name', '')} {str(t.get('description', ''))[:200]}" for t in tools[:60])})
        found = [r["id"] for r in rank(text, rows, floor=1.2, close=close)][:limit]
        return found or [r["id"] for r in rows if r["id"] in keep][:limit]

    def tool_specs(self, errors=None, only=None, text=None, limit=None):
        """Outils au format Ollama (fonction), nommés « connecteur__outil ». ``only`` : les connecteurs retenus pour cette demande."""
        specs, order = {}, []
        for s in self.cfg["servers"]:
            if not s.get("enabled") or only is not None and s["id"] not in only:
                continue
            for t in self._tools_of(s, errors):
                name = t.get("name", "")
                if s.get("policies", {}).get(name) == "off":
                    continue
                full = re.sub(r"[^A-Za-z0-9_-]", "_", s["id"].replace("-", "_") + SEP + name)[:64]
                if full in specs:
                    full = full[:58] + "_" + tool_mark(t)[:5]
                specs[full] = {"server": s["id"], "tool": name, "label": f"{s['name']} · {name}",
                               "policy": s.get("policies", {}).get(name, "ask"),
                               "spec": {"type": "function", "function": {
                                   "name": full, "description": (t.get("description") or name)[:1024],
                                   "parameters": t.get("inputSchema") or {"type": "object", "properties": {}}}}}
                order.append({"id": full, "name": name, "words": "", "text": str(t.get("description", ""))[:400]})
        if limit and len(specs) > limit:
            from .plugin_choix import rank
            best = [r["id"] for r in rank(text or "", order, floor=0)]
            kept = set((best + [o["id"] for o in order if o["id"] not in best])[:limit])
            specs = {k: v for k, v in specs.items() if k in kept}
        return specs

    def call(self, server_id, tool, arguments):
        try:
            srv = self.server(server_id)
        except Exception as exc:
            self.on_call(server_id, tool, False, str(exc))
            raise
        if tool in getattr(srv, "renewed", ()):
            srv.renewed = srv.renewed - {tool}
            raise MCPError(f"L'outil « {tool} » a changé depuis ton accord : rien n'a été lancé. Recommence, Atlas te redemandera.")
        srv.busy += 1
        try:
            r = srv.call(tool, arguments)
            self.on_call(server_id, tool, not r["error"], r["text"] if r["error"] else "")
            return r
        except Exception as exc:
            self.on_call(server_id, tool, False, str(exc))
            raise
        finally:
            srv.busy -= 1
            srv.used = time.monotonic()

    def close(self):
        self.closing.set()
        self.stop()

"""Atlas depuis le téléphone (v0.36.0). Coupé par défaut.

Le PC reste fermé au réseau : cette porte n'écoute que sur ce PC, et Tailscale, installé par la personne sur ses deux appareils, y conduit
son téléphone par un lien chiffré, visible de ses seuls appareils. En plus, chaque téléphone est relié une fois avec un code à usage unique.
Un téléphone n'a accès qu'à une courte liste d'actions. Il ne peut ni changer un réglage, ni donner une permission permanente.
"""
import hashlib
import http.client
import ipaddress
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from . import interface
from .neural_live import paquets
from .worker import secure_write

STATIC = Path(__file__).parent / "static"
PORT, OUTSIDE = 47813, 8443
CODE_LIFE, TRIES, LIFE = 300, 5, 90 * 86400
MAX_BODY = 200_000
MAX_WORK = 16 << 20             # poids d'un petit réseau entraîné dans la page
PAGES = {"/": ("telephone.html", "text/html"), "/telephone.js": ("telephone.js", "application/javascript"), "/telephone.css": ("telephone.css", "text/css"), "/themes.css": ("themes.css", "text/css"), "/logo-anime.css": ("logo-anime.css", "text/css"), "/telephone-calcul.js": ("telephone-calcul.js", "application/javascript"),
         "/wllama.js": ("vendor/wllama/wllama.min.js", "application/javascript"), "/wllama.wasm": ("vendor/wllama/wllama.wasm", "application/wasm"),
         "/telephone.webmanifest": ("telephone.webmanifest", "application/manifest+json"), "/favicon.svg": ("favicon.svg", "image/svg+xml")}
READ = {"/api/chats": (), "/api/messages": ("id",), "/api/chat/partial": (), "/api/plus/agent": (), "/api/plus/agent/run": ("id",), "/api/plus/taches": (), "/api/plus/avis": ("n",)}
# Adresse -> champs transmis. Tout le reste est retiré, par exemple « always » (toujours autoriser) ou « files ».
WRITE = {"/api/chats/new": (), "/api/chat": ("chat", "message", "web_mode"), "/api/chat/stop": (), "/api/chat/approve": ("id", "allow"), "/api/plus/agent/reply": ("id", "pending", "allow", "text"),
         "/api/plus/agent/stop": ("id",), "/api/plus/taches/run": ("id",), "/api/plus/agent/judge": ("id", "good", "note"), "/api/stop-all": (), "/api/resume-all": ()}


def tailscale():
    found = shutil.which("tailscale")
    if found:
        return found
    for base in (os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")):
        p = Path(base) / "Tailscale" / "tailscale.exe"
        if base and p.is_file():
            return str(p)
    return ""


class Permission(ValueError):
    """Tailscale attend un geste que seule la personne peut faire, sur la page ``link``."""
    def __init__(self, link, text="Il manque une autorisation dans ton compte Tailscale : accepte sur la page qui vient de s'ouvrir. Atlas continue ensuite tout seul."):
        super().__init__(text)
        self.link = link


def command(args, exe="", wait=30):
    """Sortie de Tailscale. Tant que HTTPS n'est pas autorisé dans le compte, « tailscale serve » affiche une adresse
    puis attend sans fin, ou se termine sans erreur : l'adresse est donc cherchée pendant qu'il tourne."""
    exe = exe or tailscale()
    if not exe:
        raise ValueError("Tailscale n'est pas installé sur ce PC.")
    try:
        p = subprocess.Popen([exe, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as exc:
        raise ValueError("Tailscale ne répond pas.") from exc
    said = {"out": b"", "err": b""}

    def listen(name, pipe):
        with pipe:
            for line in pipe:
                said[name] += line
    readers = [threading.Thread(target=listen, args=x, daemon=True) for x in (("out", p.stdout), ("err", p.stderr))]
    for t in readers:
        t.start()
    asks = args[0] == "up" or args[0] == "serve" and args[1] != "status"
    link = lambda: re.search(rb"https://login\.tailscale\.com/\S+(?=\s)", said["err"] + b"\n" + said["out"] + b"\n") if asks else None
    end = time.monotonic() + wait
    while p.poll() is None and not link() and time.monotonic() < end:
        time.sleep(0.05)
    late = p.poll() is None
    if late:
        p.kill()
        p.wait()
    for t in readers:
        t.join(2)
    found = link()
    if found:
        raise Permission(found[0].decode())
    if late:
        raise ValueError("Tailscale ne répond pas.")
    out = said["out"].decode("utf-8", "replace")
    if p.returncode:
        raise ValueError("Tailscale a refusé : " + (said["err"].decode("utf-8", "replace") + out).strip()[:200])
    return out


class Phone:
    def __init__(self, path, forward, run=command, port=PORT, clock=time.time):
        """``forward(méthode, chemin, données)`` interroge Atlas et renvoie (statut, type, contenu)."""
        self.file, self.forward, self.run, self.port, self.clock = Path(path) / "telephone.json", forward, run, port, clock
        self.lock, self.server, self.code, self.error, self.link, self.signed = threading.RLock(), None, None, "", "", False
        self.last = {}                         # v0.49.0 : dernière visite de chaque téléphone, à la seconde, en mémoire seulement
        self.opened, self.note = {}, lambda text: None      # v0.53.0 : pages ouvertes, écrites au journal d'activité
        self.brain = lambda name: None         # v0.56.0 : fichier d'une petite IA à donner à la page, branché par le mini-datacenter
        self.compute = None                    # v0.48.0 : calcul dans la page, branché par le mini-datacenter
        self.config = {"on": False, "host": "", "devices": []}
        try:
            self.config.update({k: v for k, v in json.loads(self.file.read_text(encoding="utf-8")).items() if k in self.config})
        except (OSError, ValueError):
            pass

    def save(self):
        secure_write(self.file, json.dumps(self.config, ensure_ascii=False).encode())

    # ------------------------------------------------------------------ réglages
    @property
    def url(self):
        return f"https://{self.config['host']}:{OUTSIDE}/" if self.config["host"] else ""

    @property
    def open(self):
        """Vrai seulement quand le téléphone peut entrer. Pendant l'activation, la porte existe déjà sur ce PC, mais Tailscale n'y conduit pas encore."""
        return bool(self.server and self.config["on"] and self.config["host"])

    def status(self):
        code = self.code if self.code and self.code["until"] > self.clock() else None
        return {"on": self.config["on"], "running": self.open, "url": self.url, "error": self.error, "link": self.link, "installed": bool(tailscale()), "code": {"text": code["text"], "until": code["until"]} if code else None,
                "devices": [{k: d[k] for k in ("id", "name", "created", "seen")} for d in self.config["devices"]]}

    def enable(self):
        with self.lock:
            try:
                info = json.loads(self.run(["status", "--json"]))
            except ValueError as exc:
                raise ValueError(str(exc) if "Tailscale" in str(exc) else "Réponse inattendue de Tailscale.") from exc
            if info.get("BackendState") in ("NeedsLogin", "NoState", "Stopped"):
                try:
                    if info.get("AuthURL"):
                        raise Permission(info["AuthURL"])
                    self.run(["up"])                # sans option : rallume Tailscale ou demande la connexion, sans changer un réglage
                    info = json.loads(self.run(["status", "--json"]))
                except Permission as exc:
                    return self._pause(Permission(exc.link, "Connecte-toi à Tailscale sur la page qui vient de s'ouvrir, avec le même compte que sur ton téléphone. Atlas continue ensuite tout seul."))
            host = str((info.get("Self") or {}).get("DNSName", "")).rstrip(".").lower()
            if info.get("BackendState") != "Running" or not host.endswith(".ts.net"):
                raise ValueError("Ouvre Tailscale sur ce PC et connecte-toi, puis recommence.")
            used = json.loads(self.run(["serve", "status", "--json"]) or "{}") or {}
            other = json.dumps((used.get("Web") or {}).get(f"{host}:{OUTSIDE}", {}))
            if other != "{}" and f":{self.port}" not in other:
                raise ValueError(f"Tailscale se sert déjà du port {OUTSIDE} pour autre chose.")
            self._listen(host)
            try:
                self.run(["serve", "--bg", f"--https={OUTSIDE}", f"http://127.0.0.1:{self.port}"])
            except ValueError as exc:
                self._unlisten()
                if isinstance(exc, Permission):
                    return self._pause(exc)
                self.config["on"] = False
                self.save()
                raise
            self.config.update(on=True, host=host)
            self.error = self.link = ""
            self.save()
        return self.status()

    def _pause(self, exc):
        """La personne a un geste à faire sur une page de Tailscale."""
        self.config["on"] = False
        self.save()
        self.error, self.link, self.signed = str(exc), exc.link, "/f/" in exc.link        # /f/ : autoriser une fonction, /a/ : se connecter
        return self.status()

    def follow(self):
        """L'écran demande si le geste est fait. Tant qu'il ne l'est pas, Atlas lit seulement l'état de Tailscale sur ce PC."""
        with self.lock:
            if self.link:
                try:
                    info = json.loads(self.run(["status", "--json"]))
                except ValueError:
                    return self.status()
                signed = info.get("BackendState") == "Running"
                if signed and (not self.signed or info.get("CertDomains") or "https" in ((info.get("Self") or {}).get("CapMap") or {})):
                    return self.enable()
        return self.status()

    def disable(self):
        with self.lock:
            self.link = ""
            self.config["on"], self.code = False, None
            self.save()
            self._unlisten()
            try:
                self.run(["serve", f"--https={OUTSIDE}", "off"])
            except ValueError as exc:
                self.error = str(exc)
        return self.status()

    def resume(self):
        """Au démarrage : rouvre la porte si la personne l'avait laissée ouverte."""
        if self.config["on"] and self.config["host"]:
            try:
                self._listen(self.config["host"])
            except OSError as exc:
                self.error = f"Porte du téléphone fermée : {exc}"

    def _listen(self, host):
        self._unlisten()
        try:
            self.server = ThreadingHTTPServer(("127.0.0.1", self.port), make_handler(self, host))
        except OSError as exc:
            raise ValueError("Le port du téléphone est déjà pris sur ce PC.") from exc
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def _unlisten(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    close = _unlisten

    # ------------------------------------------------------------------ téléphones
    def new_code(self):
        if not self.open:
            raise ValueError("Active d'abord l'accès depuis le téléphone.")
        self.code = {"text": f"{secrets.randbelow(10 ** 8):08d}", "until": self.clock() + CODE_LIFE, "tries": 0}
        from .qr import matrix
        try:
            qr = matrix(self.url + "#" + self.code["text"])
        except ValueError:
            qr = None
        return {**self.status(), "qr": qr}

    def pair(self, text, name):
        """Jeton du nouveau téléphone, ou None. Cinq essais ratés annulent le code."""
        with self.lock:
            c = self.code
            if not c or c["until"] < self.clock():
                return None
            c["tries"] += 1
            if not secrets.compare_digest(re.sub(r"\D", "", str(text)[:20]).encode(), c["text"].encode()):
                if c["tries"] >= TRIES:
                    self.code = None
                return None
            self.code, token = None, secrets.token_urlsafe(32)
            self.config["devices"].append({"id": secrets.token_hex(4), "name": " ".join(str(name).split())[:40] or "Téléphone", "hash": hashlib.sha256(token.encode()).hexdigest(), "created": self.clock(), "seen": self.clock()})
            self.save()
            return token

    def device(self, token, ip=""):
        h = hashlib.sha256(str(token).encode()).hexdigest()
        d = next((d for d in self.config["devices"] if secrets.compare_digest(d["hash"], h)), None)
        if not d or d["created"] + LIFE < self.clock():
            return None
        self.last[d["id"]] = self.clock()
        if self.clock() - d["seen"] > 60 or ip and d.get("ip") != ip:
            with self.lock:
                d["seen"] = self.clock()
                if ip:
                    d["ip"] = ip                # adresse Tailscale : reconnaît ce téléphone dans la liste de Tailscale
                self.save()
        return d

    def visit(self, ip):
        """Une page ouverte laisse une ligne au journal, au plus une par minute et par appareil : si l'écran reste vide, on sait que le PC a répondu."""
        now, before = self.clock(), self.opened.get(ip, 0)
        if now - before > 60:
            if len(self.opened) > 50:
                self.opened.clear()
            self.opened[ip] = now
            d = next((d for d in self.config["devices"] if ip and d.get("ip") == ip), None)
            self.note("Page du téléphone ouverte" + (f" par « {d['name']} »." if d else ", par un téléphone pas encore reconnu."))

    def forget(self, did):
        with self.lock:
            self.config["devices"] = [d for d in self.config["devices"] if d["id"] != did]
            self.save()
        return self.status()


def make_handler(phone, host):
    allowed = f"{host}:{OUTSIDE}"

    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version = "Atlas", ""

        def log_message(self, *a):
            pass

        def out(self, code, body, kind="application/json", cookie=""):
            body = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            for k, v in (("Content-Type", kind + ("" if kind.startswith(("image/w", "application/wasm")) else "; charset=utf-8")), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                         ("X-Frame-Options", "DENY"), ("Cross-Origin-Opener-Policy", "same-origin"), ("Cross-Origin-Embedder-Policy", "require-corp"), ("Referrer-Policy", "no-referrer"),
                         ("Content-Security-Policy", "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self' blob:; style-src 'self'; img-src 'self' data:; connect-src 'self'; manifest-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")):
                self.send_header(k, v)
            if cookie:
                self.send_header("Set-Cookie", cookie)
            self.end_headers()
            self.wfile.write(body)

        def ready(self, write=False):
            if self.headers.get("Host", "").lower() != allowed or (write and self.headers.get("Origin", "").lower() != "https://" + allowed):
                self.out(403, {"error": "Adresse non autorisée."})
                return False
            return True

        def origin(self):
            """Adresse Tailscale du téléphone. Elle sert à l'affichage, jamais à donner un accès."""
            try:
                return str(ipaddress.ip_address(self.headers.get("X-Forwarded-For", "").split(",")[0].strip()))
            except ValueError:
                return ""

        def known(self):
            m = re.search(r"(?:^|;\s*)atlas=([\w-]{20,80})(?:;|$)", self.headers.get("Cookie", ""))
            found = m and phone.device(m[1], self.origin())
            if found:
                self.device = found
                return found
            self.out(401, {"error": "Relie d'abord ce téléphone."})
            return False

        def do_GET(self):
            if not self.ready():
                return
            parts = urlsplit(self.path)
            if parts.path in PAGES:
                name, kind = PAGES[parts.path]
                body = (STATIC / name).read_bytes()
                if parts.path == "/":
                    phone.visit(self.origin())
                    body = interface.paint(body, {**interface.load(phone.file.parent), "expert": False})     # aux couleurs du thème choisi sur le PC
                return self.out(200, body, kind)
            if not self.known():
                return
            if parts.path.startswith("/ia/"):           # v0.56.0 : la petite IA que ce PC garde pour ses téléphones
                path = phone.brain(parts.path[4:])
                return self.send(path) if path else self.out(404, {"error": "Cette IA n'est pas sur le PC."})
            if parts.path not in READ:
                return self.out(404, {"error": "Action non permise depuis un téléphone."})
            q = {k: v[0] for k, v in parse_qs(parts.query).items() if k in READ[parts.path]}
            self.relay("GET", parts.path + ("?" + urlencode(q) if q else ""), None)

        def send(self, path):
            """Gros fichier, par morceaux. « Range: bytes=N- » reprend un téléchargement coupé."""
            size = path.stat().st_size
            m = re.fullmatch(r"bytes=(\d{1,15})-", self.headers.get("Range", ""))
            start = int(m[1]) if m else 0
            if start >= size:
                return self.out(416, {"error": "Déjà complet."})
            self.send_response(206 if m else 200)
            for k, v in (("Content-Type", "application/octet-stream"), ("Content-Length", str(size - start)), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Cross-Origin-Resource-Policy", "same-origin"),
                         *([("Content-Range", f"bytes {start}-{size - 1}/{size}")] if m else [])):
                self.send_header(k, v)
            self.end_headers()
            with path.open("rb") as f:
                f.seek(start)
                try:
                    shutil.copyfileobj(f, self.wfile, 1 << 20)
                except OSError:
                    pass                                # le téléphone est parti : il reprendra où il en était

        def do_POST(self):
            if not self.ready(True):
                return
            try:
                n = int(self.headers.get("Content-Length", "0"))
                data = json.loads(self.rfile.read(n)) if 0 < n <= (MAX_WORK if self.path == "/calcul" else MAX_BODY) else None
            except ValueError:
                data = None
            if not isinstance(data, dict):
                return self.out(400, {"error": "Demande invalide."})
            if self.path == "/relier":
                token = phone.pair(data.get("code", ""), data.get("name", ""))
                if not token:
                    time.sleep(1)
                    return self.out(403, {"error": "Code faux ou expiré. Demande un nouveau code sur le PC."})
                return self.out(200, {"ok": True}, cookie=f"atlas={token}; Path=/; Max-Age={LIFE}; HttpOnly; Secure; SameSite=Strict")
            me = self.known()
            if not me:
                return
            if self.path == "/calcul" and phone.compute:       # v0.48.0 : la page prête la puissance du téléphone
                try:
                    return self.out(200, phone.compute(me, data))
                except ValueError as exc:
                    return self.out(400, {"error": str(exc)})
            if self.path not in WRITE:
                return self.out(404, {"error": "Action non permise depuis un téléphone."})
            clean = {k: data[k] for k in WRITE[self.path] if k in data}
            if self.path == "/api/chat":
                clean["model"] = "auto"
                clean["web_mode"] = clean.get("web_mode") if clean.get("web_mode") in ("off", "auto", "on") else "off"
            self.relay("POST", self.path, clean)

        def relay(self, method, path, data):
            node = "dev:tel-" + str(((getattr(self, "device", None) or {}).get("id") or "?"))
            paquets.emit("PKT", node, "s:telephone", "Demande du téléphone " + path.split("?")[0], json.dumps(data).encode() if data is not None else None, state="envoi")
            try:
                status, kind, body = phone.forward(method, path, data)
                paquets.emit("PKT", "s:telephone", node, f"Réponse au téléphone, HTTP {status}", body)
            except OSError:
                return self.out(502, {"error": "Atlas ne répond pas sur le PC."})
            self.out(status, body, kind.split(";")[0])
    return Handler


def forwarder(address, token):
    """Transmet à Atlas, sur ce PC, avec le jeton que le téléphone ne voit jamais. ``address()`` donne (hôte, port)."""
    def forward(method, path, data):
        host = "%s:%s" % address()
        c = http.client.HTTPConnection(*address(), timeout=1800 if data is not None else 20)      # une lecture est immédiate ; une réponse de l'IA peut être longue
        try:
            body = json.dumps(data).encode() if data is not None else None
            c.request(method, path, body, {"Host": host, "Origin": "http://" + host, "X-Local-Token": token, **({"Content-Type": "application/json"} if body is not None else {})})
            r = c.getresponse()
            return r.status, r.getheader("Content-Type", "application/json"), r.read()
        finally:
            c.close()
    return forward

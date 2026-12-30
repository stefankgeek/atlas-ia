"""Porte du mini-datacenter (v0.48.0) : le seul endroit où les appareils parlent à Atlas.

- Fermée par défaut. Ouverte, elle refuse toute adresse qui n'est pas du réseau de la maison ou de Tailscale.
- TLS obligatoire, certificat créé sur ce PC ; son empreinte voyage dans l'invitation, jamais sur le réseau.
- Une invitation sert une fois, pendant 10 minutes. Ensuite chaque appareil a son propre jeton, dont Atlas ne garde que l'empreinte.
- Le programme de partage de llama.cpp n'est jamais visible : il passe dans un tunnel ouvert par l'appareil lui-même.
"""
import base64
import hashlib
import json
import os
import queue
import re
import socket
import socketserver
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ..neural_live import paquets
from ..pipeline import private_ip
from ..worker import server_context, setup
from .appareil import pipe

PORT = 47814
MAX_BODY = 32 << 20
CLIENT = Path(__file__).with_name("appareil.py")


def client_source():
    return CLIENT.read_bytes().replace(b"\r\n", b"\n")


def client_digest(_cache={}):
    stamp = CLIENT.stat().st_mtime_ns
    if stamp not in _cache:
        _cache.clear()
        _cache[stamp] = hashlib.sha256(client_source()).hexdigest()
    return _cache[stamp]


def public_pin(crt):
    """Empreinte de la clé publique, au format de ``curl --pinnedpubkey``."""
    from cryptography import x509
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    key = x509.load_pem_x509_certificate(Path(crt).read_bytes()).public_key()
    return base64.b64encode(hashlib.sha256(key.public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)).digest()).decode()


def addresses():
    """Adresses de ce PC sur le réseau de la maison et sur Tailscale, la plus probable d'abord."""
    found = []
    for target in ("192.168.0.1", "10.0.0.1", "100.100.100.100"):       # aucune donnée ne part : le système dit seulement par où il passerait
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            try:
                s.connect((target, 9))
                found.append(s.getsockname()[0])
            except OSError:
                pass
    try:
        found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    good = [a for a in dict.fromkeys(found) if private_ip(a) and not a.startswith("127.")]
    return sorted(good, key=lambda a: a.startswith("172."))[:4]         # 172.x : souvent un réseau interne de Docker ou WSL


SCRIPT = """set -e
if [ -n "$PREFIX" ] && command -v pkg >/dev/null 2>&1; then command -v python >/dev/null 2>&1 || pkg install -y python; pkg install -y python-numpy >/dev/null 2>&1 || true; fi
PY=$(command -v python3 || command -v python) || { echo "Installe d'abord Python 3."; exit 1; }
D="$HOME/.atlas-appareil"; mkdir -p "$D"
curl -kfsS --pinnedpubkey 'sha256//@PIN@' 'https://@HOST@/client/@CODE@' -o "$D/appareil.py"
"$PY" "$D/appareil.py" relier '@INVITE@' --sans-demarrer
"$PY" "$D/appareil.py" demarrage oui || true
exec "$PY" "$D/appareil.py" travailler
"""


class Gate(ThreadingHTTPServer):
    daemon_threads, request_queue_size, allow_reuse_address = True, 32, os.name != "nt"

    def __init__(self, parc, folder, host="0.0.0.0", port=PORT):
        self.parc = parc
        identity, crt, key = setup(folder)
        self.fingerprint, self.pin, self.tls = identity["fingerprint"], public_pin(crt), server_context(crt, key)
        self.slots = threading.BoundedSemaphore(200)
        super().__init__((host, port), Handler)

    def server_bind(self):
        """Sans la recherche du nom de la machine que fait HTTPServer : elle peut bloquer longtemps, sur macOS surtout."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "atlas", self.server_address[1]

    def verify_request(self, request, address):
        return private_ip(address[0])

    def process_request(self, request, address):
        if not self.slots.acquire(False):
            return self.shutdown_request(request)
        super().process_request(request, address)

    def process_request_thread(self, request, address):
        """La poignée de main TLS se fait dans le fil de l'appareil : un appareil lent ne bloque pas les autres."""
        try:
            request.settimeout(10)
            request.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            request = self.tls.wrap_socket(request, server_side=True)
            request.settimeout(90)
            super().process_request_thread(request, address)
        except (OSError, ssl.SSLError):
            self.shutdown_request(request)
        finally:
            self.slots.release()

    def handle_error(self, request, address):
        pass


class Handler(BaseHTTPRequestHandler):
    protocol_version, server_version, sys_version = "HTTP/1.1", "Atlas", ""

    def log_message(self, *a):
        pass

    def out(self, code, body, kind="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        """Première installation : petit script, puis client. Il faut le code de l'invitation, encore valable."""
        m = re.fullmatch(r"/(a|client)/(\d{8})", self.path)
        parc = self.server.parc
        if not m or not parc.code_ok(m[2]):
            time.sleep(1)
            return self.out(404, b"echo Invitation fausse ou expiree.\n", "text/plain")
        if m[1] == "client":
            return self.out(200, client_source(), "application/octet-stream")
        here = self.connection.getsockname()[0]
        asked = self.headers.get("Host", "").split(":")[0]          # par Tailscale, la prise arrive de 127.0.0.1 : l'adresse demandée est la bonne
        host = "%s:%d" % (asked if here.startswith("127.") and private_ip(asked) else here, self.server.server_port)
        text = SCRIPT
        for k, v in (("@PIN@", self.server.pin), ("@HOST@", host), ("@CODE@", m[2]), ("@INVITE@", parc.invitation(m[2]))):
            text = text.replace(k, v)
        self.out(200, text.encode(), "text/x-shellscript")

    def do_POST(self):
        parc = self.server.parc
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            n = -1
        if not 0 <= n <= MAX_BODY:
            self.close_connection = True
            return self.out(413, {"error": "Message trop gros."})
        if self.path == "/relier":
            data = self.body(n if n <= 100_000 else 0)
            token = parc.pair(data)
            if not token:
                time.sleep(1)
                return self.out(403, {"error": "Invitation fausse ou expirée. Demandes-en une nouvelle dans Atlas."})
            return self.out(200, token)
        device = parc.known(self.headers.get("X-Atlas-Id", ""), self.headers.get("Authorization", "")[7:])
        if not device:
            self.close_connection = True                # le message d'un appareil inconnu est jeté sans être regardé
            if n <= 65536:                              # non lu, il ferait couper la prise net, et Windows perdrait le refus
                self.connection.settimeout(5)
                self.rfile.read(n)
            time.sleep(0.5)
            return self.out(401, {"error": "Appareil inconnu ou retiré."})
        try:
            if self.path == "/echo":
                self.rfile.read(n)
                return self.out(200, {})
            if self.path == "/debit":
                self.rfile.read(n)
                return self.out(200, {}) if n else self.out(200, os.urandom(4 << 20), "application/octet-stream")
            if self.path == "/client":
                self.rfile.read(n)
                return self.out(200, client_source(), "application/octet-stream")
            if self.path == "/tunnel":
                return self.tunnel(parc, device)
            piece = re.fullmatch(r"/ia-morceau\?id=([0-9a-f]{64})&debut=(\d{1,15})", self.path)
            if piece:                                       # v0.70.0 : un morceau d'une IA que ce PC a demandée
                return self.out(200, {"veut": parc.copies.receive(device, piece[1], int(piece[2]), self.rfile.read(n))})
            action = {"/battement": parc.beat, "/tache": parc.next_task, "/resultat": parc.result, "/adieu": parc.goodbye, "/savoir": parc.learn, "/ia": parc.share_models, "/travaux": parc.jobs}.get(self.path)
            if not action:
                return self.out(404, {"error": "Action inconnue."})
            data = self.body(n)
            what = {"/battement": "Battement de cœur", "/tache": "Demande de travail", "/resultat": "Résultat d'un travail", "/adieu": "Fin du prêt", "/savoir": "Apprentissage partagé", "/ia": "Copie d'une IA", "/travaux": "Travail à distance"}[self.path]
            quiet = data.get("action") == "carte"           # v0.78.0 : la vue en 3D ne se montre pas elle-même
            if not quiet:
                paquets.emit("SYNC" if self.path == "/battement" else "PKT", "dev:" + str(device), "s:parc", what, json.dumps(data).encode() if n < 100_000 else None, n, state="envoi")
            answer = action(device, data)
            if isinstance(answer, bytes):
                return self.out(200, answer, "application/octet-stream")
            self.out(200, answer)
            if not quiet:
                paquets.emit("SYNC" if self.path == "/battement" else "PKT", "s:parc", "dev:" + str(device), "Réponse : " + what.lower(), json.dumps(answer, ensure_ascii=False).encode())
        except ValueError as exc:
            self.out(400, {"error": str(exc)[:300]})

    def body(self, n):
        try:
            data = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise ValueError("Message illisible.")
        return data

    def tunnel(self, parc, device):
        self.close_connection = True
        self.send_response(200)
        self.end_headers()
        self.wfile.flush()
        t = parc.tunnels.get(device)
        if not t:
            return
        local = t.offer(self.connection)
        if local:
            pipe(self.connection, local)


class Tunnel:
    """Entrée locale (127.0.0.1) vers le programme de partage d'un appareil. Seul llama-server, sur ce PC, s'y branche."""

    def __init__(self):
        self.server = socket.socket()
        self.server.bind(("127.0.0.1", 0))
        self.server.listen(4)
        self.port, self.closed, self.asked = self.server.getsockname()[1], False, queue.Queue()
        self.ready, self.pipes = 0, []
        self.lock = threading.Lock()
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while not self.closed:
            try:
                s, _ = self.server.accept()
            except OSError:
                return
            self.asked.put((s, time.monotonic()))

    def offer(self, secure):
        """Une prise de l'appareil attend ici qu'on ait besoin d'elle. Rend la prise locale à relier, ou None."""
        with self.lock:
            self.ready += 1
        try:
            while not self.closed:
                try:
                    s, at = self.asked.get(timeout=15)
                except queue.Empty:
                    secure.sendall(b"\0")                    # garde la prise ouverte, et remarque un appareil disparu
                    continue
                if time.monotonic() - at > 20:
                    s.close()
                    continue
                try:
                    secure.sendall(b"\1")
                except OSError:
                    self.asked.put((s, at))
                    raise
                with self.lock:
                    self.pipes = [p for p in self.pipes if p.fileno() >= 0] + [s]
                return s
        except OSError:
            pass
        finally:
            with self.lock:
                self.ready -= 1
        return None

    def cut(self):
        """Coupe les liaisons en cours : llama-server s'arrête aussitôt au lieu d'attendre un appareil disparu."""
        with self.lock:
            for s in self.pipes:
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            self.pipes = []

    def close(self):
        self.closed = True
        self.server.close()
        self.cut()

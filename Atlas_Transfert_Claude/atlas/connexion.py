"""Connexion à un service depuis le navigateur habituel (v0.36.0) : OAuth avec PKCE et retour sur ce PC, sans jamais voir le mot de passe."""
import base64
import hashlib
import http.client
import json
import secrets
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

from .neural_live import paquets

WAIT = 300
DONE = "<!doctype html><meta charset=utf-8><title>Atlas</title><body style='font:18px sans-serif;margin:15vh auto;max-width:32em;text-align:center'><h1>{}</h1><p>{}</p>"


class NetError(RuntimeError):
    def __init__(self, message, status=0, headers=None, body=b""):
        super().__init__(message)
        self.status, self.headers, self.body = status, headers or {}, body


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None                     # un jeton ne suit jamais une redirection vers un autre site


def request(method, url, headers=None, body=None, timeout=60, limit=25 * 1024 * 1024):
    """(statut, en-têtes, contenu). Lève NetError si le service refuse ou ne répond pas."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" and parts.hostname not in ("127.0.0.1", "localhost"):
        raise NetError("Adresse sécurisée (https) attendue.")
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    site, start = "site:" + paquets.host(url), time.monotonic()
    paquets.emit("PKT", "s:connecteurs", site, "Demande à un service", body, len(body or b""), state="envoi")
    try:
        with urllib.request.build_opener(_Stay).open(req, timeout=timeout) as r:
            data = r.read(limit + 1)
            if len(data) > limit:
                raise NetError("Réponse trop volumineuse.")
            paquets.emit("PKT", site, "s:connecteurs", f"Réponse du service, HTTP {r.status}", data, ms=(time.monotonic() - start) * 1000)
            return r.status, r.headers, data
    except urllib.error.HTTPError as exc:
        raise NetError(f"Le service a répondu {exc.code}.", exc.code, exc.headers, exc.read(20000)) from exc
    except (urllib.error.URLError, http.client.HTTPException, socket.timeout, OSError) as exc:
        raise NetError(f"Service injoignable : {getattr(exc, 'reason', exc)}") from exc


def form(url, data):
    _, _, raw = request("POST", url, {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}, urllib.parse.urlencode(data).encode())
    out = json.loads(raw)
    if not isinstance(out, dict) or not out.get("access_token"):
        raise NetError("Le service n'a pas donné de jeton.")
    return out


class Login:
    """Une connexion en cours. ``url`` s'ouvre dans le navigateur ; ``finish(code, redirect, verifier)`` échange le code."""

    def __init__(self, build, finish, issuer=""):
        self.state, self.verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(self.verifier.encode()).digest()).rstrip(b"=").decode()
        login, self.error, self.done, self.finish, self.issuer = self, "", threading.Event(), finish, issuer

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                parts = urllib.parse.urlsplit(self.path)
                q = {k: v[0] for k, v in urllib.parse.parse_qs(parts.query).items()}
                if parts.path != "/retour" or not secrets.compare_digest(q.get("state", ""), login.state) or login.done.is_set():
                    self.send_error(404)
                    return
                login._answer(q)
                ok = not login.error
                page = DONE.format("Connexion réussie" if ok else "Connexion impossible", "Tu peux fermer cet onglet et revenir dans Atlas.").encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.end_headers()
                self.wfile.write(page)

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.server.timeout = 1
        self.redirect = f"http://127.0.0.1:{self.server.server_port}/retour"
        try:
            self.url = build(self.redirect, self.state, challenge)
        except Exception:
            self.server.server_close()
            raise
        threading.Thread(target=self._serve, daemon=True).start()

    def _answer(self, q):
        try:
            if self.issuer and q.get("iss") and q["iss"] != self.issuer:
                raise NetError("Réponse d'un autre service : refusée.")
            if not q.get("code"):
                raise NetError("Accès refusé." if q.get("error") == "access_denied" else "Le service n'a pas donné son accord.")
            self.finish(q["code"], self.redirect, self.verifier)
        except Exception as exc:
            self.error = str(exc)[:300]
        self.done.set()

    def _serve(self):
        end = time.monotonic() + WAIT
        while not self.done.is_set() and time.monotonic() < end:
            self.server.handle_request()
        if not self.done.is_set():
            self.error = "Connexion abandonnée : aucune réponse en cinq minutes."
            self.done.set()
        self.server.server_close()

    def cancel(self):
        self.error = self.error or "Connexion annulée."
        self.done.set()

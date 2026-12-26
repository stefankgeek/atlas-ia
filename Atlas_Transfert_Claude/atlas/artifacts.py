"""Artefacts (v0.9.1) : aperçu en direct des pages HTML, dessins SVG et schémas Mermaid écrits par Atlas.

Chaque aperçu est servi sous /artifact/<id> avec sa propre politique de sécurité, puis affiché dans
une iframe `sandbox="allow-scripts"` : origine opaque, aucun accès à l'interface d'Atlas, à son jeton,
aux fichiers ni à l'API locale (connect-src 'none'). Les identifiants sont aléatoires et ne vivent que
pendant la session (50 derniers aperçus en mémoire)."""
import collections
import html
import secrets
import threading

KINDS = ("html", "svg", "mermaid")
MAX_BYTES = 2 * 1024 * 1024
KEEP = 50
MAX_TOTAL = 120 * 1024 * 1024       # une page avec des photos pèse plusieurs Mo


def csp(port):
    """Politique de l'aperçu : scripts et styles en ligne permis (c'est le but d'une page de démo),
    bibliothèques https (CDN) permises comme dans Claude, mais aucune requête réseau depuis le code
    (fetch/XHR/WebSocket bloqués) et rien qui vise l'API locale."""
    local = f"http://127.0.0.1:{port}/vendor/"
    return ("default-src 'none'; "
            f"script-src 'unsafe-inline' 'unsafe-eval' https: {local}; "
            "style-src 'unsafe-inline' https:; img-src data: blob: https:; font-src data: https:; "
            "media-src data: blob:; connect-src 'none'; frame-src 'none'; worker-src blob:; "
            "form-action 'none'; base-uri 'none'; frame-ancestors 'self'")


# Miniature d'une page (v0.38.0) : ni script, ni adresse Internet. Elle s'affiche sans que personne n'ait cliqué.
STILL = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; form-action 'none'; base-uri 'none'; frame-ancestors 'self'"


def build(kind, content, title, port):
    kind = str(kind).lower()
    if kind not in KINDS:
        raise ValueError("Aperçu possible pour HTML, SVG ou Mermaid uniquement.")
    content = str(content)
    if not content.strip():
        raise ValueError("Contenu vide.")
    if len(content.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Aperçu limité à 2 Mo.")
    title = html.escape(str(title or "Aperçu Atlas")[:120])
    base = ("<style>html,body{margin:0;padding:0;background:#fff;color:#14272c;font-family:'Segoe UI',Arial,sans-serif}"
            ".atlas-center{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:16px;box-sizing:border-box}"
            ".atlas-center>svg{max-width:100%;height:auto}</style>")
    if kind == "html":
        low = content.lstrip()[:300].lower()
        if low.startswith("<!doctype") or low.startswith("<html"):
            return content
        return f"<!doctype html><html lang=\"fr\"><head><meta charset=\"utf-8\"><title>{title}</title></head><body>{content}</body></html>"
    if kind == "svg":
        return f"<!doctype html><html><head><meta charset=\"utf-8\"><title>{title}</title>{base}</head><body><div class=\"atlas-center\">{content}</div></body></html>"
    # Mermaid : le texte du schéma est échappé, Mermaid (livré avec Atlas) le dessine en mode strict.
    return (f"<!doctype html><html><head><meta charset=\"utf-8\"><title>{title}</title>{base}"
            f"<script src=\"http://127.0.0.1:{port}/vendor/mermaid/mermaid.min.js\"></script></head>"
            f"<body><div class=\"atlas-center\"><pre class=\"mermaid\">{html.escape(content)}</pre></div>"
            "<script>try{mermaid.initialize({startOnLoad:true,securityLevel:'strict',theme:'neutral'})}"
            "catch(e){document.body.textContent='Mermaid indisponible : '+e}</script></body></html>")


class Artifacts:
    def __init__(self):
        self.items = collections.OrderedDict()
        self.lock = threading.Lock()

    def add(self, kind, content, title, port):
        return self._keep(build(kind, content, title, port).encode("utf-8"))

    def add_page(self, page):
        """Page déjà mise en forme par l'atelier (v0.45.0), servie avec la même politique d'isolement."""
        return self._keep(page.encode("utf-8"))

    def _keep(self, doc):
        aid = secrets.token_urlsafe(18)
        with self.lock:
            self.items[aid] = doc
            while len(self.items) > 1 and (len(self.items) > KEEP or sum(map(len, self.items.values())) > MAX_TOTAL):
                self.items.popitem(last=False)
        return aid

    def get(self, aid):
        with self.lock:
            return self.items.get(aid)

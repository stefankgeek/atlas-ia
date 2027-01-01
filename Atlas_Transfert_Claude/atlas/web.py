"""Recherche web et lecture en mode public uniquement, sans exécution de scripts."""
import http.client
import io
import ipaddress
import re
import socket
import time
import urllib.parse
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor

from . import tls
from .neural_live import paquets

MAX_BYTES = 30 * 1024 * 1024
MAX_TEXT = 60_000            # page trouvée par une recherche ou apprise ; une adresse donnée par la personne est lue sans limite
USER_AGENT = "Atlas-IA-Local/0.2 (public document reader)"


class WebError(RuntimeError):
    status = 0   # code HTTP renvoyé par le site, s'il a répondu


def public_target(url):
    try:
        p = urllib.parse.urlsplit(url)
        port = p.port or (443 if p.scheme == "https" else 80)
    except ValueError as exc:
        raise WebError("Adresse invalide.") from exc
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
        raise WebError("Seules les adresses HTTP/HTTPS publiques sont autorisées.")
    if port != (443 if p.scheme == "https" else 80):
        raise WebError("Seuls les ports web standards sont autorisés.")
    host = p.hostname
    try:
        records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        ips = list(dict.fromkeys(r[4][0] for r in records))
    except OSError as exc:
        raise WebError("Nom de domaine inaccessible.") from exc
    # Toutes les adresses doivent être publiques; on épingle l'IP de connexion.
    if not ips or any(not ipaddress.ip_address(ip).is_global or ipaddress.ip_address(ip).is_multicast for ip in ips):
        raise WebError("Adresse locale, privée ou réservée bloquée.")
    return p, port, ips


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, port, ip, timeout=12):
        super().__init__(host, port, timeout=timeout, context=tls.context())
        self.ip = ip

    def connect(self):
        sock = socket.create_connection((self.ip, self.port), self.timeout)
        try:
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        except Exception:
            sock.close()
            raise


class PinnedHTTP(http.client.HTTPConnection):
    def __init__(self, host, port, ip, timeout=12):
        super().__init__(host, port, timeout=timeout)
        self.ip = ip

    def connect(self):
        self.sock = socket.create_connection((self.ip, self.port), self.timeout)


def host_allowed(url,domains):
    try:
        p=urllib.parse.urlsplit(url)
        host=(p.hostname or "").rstrip(".").lower()
        return p.scheme=="https" and not p.username and not p.password and p.port in (None,443) and any(host==d or host.endswith("."+d) for d in domains)
    except ValueError:return False


def fetch(url, max_bytes=MAX_BYTES, allowed_hosts=None, check=None):
    """``check(url)`` : règle supplémentaire, appelée avant chaque connexion, redirections comprises ; elle lève WebError pour refuser."""
    for _ in range(5):
        if check is not None:
            check(url)
        if allowed_hosts is not None and not host_allowed(url,allowed_hosts):
            raise WebError("Domaine ou redirection hors liste autorisée.")
        p, port, ips = public_target(url)
        conn = (PinnedHTTPS if p.scheme == "https" else PinnedHTTP)(p.hostname, port, ips[0])
        path = urllib.parse.urlunsplit(("", "", p.path or "/", p.query, ""))
        path = urllib.parse.quote(path, safe="/%?=&;:+,@!$'()*~-._[]")
        try:
            conn.request("GET", path, headers={"User-Agent": USER_AGENT,
                "Accept": "text/html, text/plain, application/pdf, application/json, application/xml, */*;q=0.1",
                "Accept-Encoding": "identity", "Connection": "close"})
            start, site = time.monotonic(), "site:" + paquets.host(url)
            paquets.emit("PKT", "s:web", site, "Page demandée", state="envoi")
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                redirect = response.getheader("Location")
                if not redirect:
                    raise WebError("Redirection invalide.")
                url = urllib.parse.urljoin(url, redirect)
                continue
            if response.status >= 400:
                error = WebError(f"Le site a renvoyé HTTP {response.status}.")
                error.status = response.status
                raise error
            kind = response.getheader("Content-Type", "").lower()
            body = response.read(max_bytes + 1)
            paquets.emit("PKT", site, "s:web", f"Page reçue, HTTP {response.status}", body, ms=(time.monotonic() - start) * 1000)
            if len(body) > max_bytes:
                raise WebError(f"Document trop volumineux (limite {max(1, max_bytes // 1048576)} Mo).")
            return url, kind, body
        except (OSError, http.client.HTTPException) as exc:
            raise WebError(f"Lecture impossible : {exc}") from exc
        finally:
            conn.close()
    raise WebError("Trop de redirections.")


class HTMLText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.title = ""
        self.in_title = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg", "template", "nav", "footer", "header"}:
            self.skip += 1
        if tag == "title":
            self.in_title = True
        if tag in {"p", "div", "article", "section", "li", "h1", "h2", "h3", "br", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg", "template", "nav", "footer", "header"}:
            self.skip = max(0, self.skip - 1)
        if tag == "title":
            self.in_title = False
        if tag in {"p", "div", "article", "section", "li", "h1", "h2", "h3", "tr"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif not self.skip:
            self.parts.append(data)

    def result(self):
        return re.sub(r"\n\s*\n", "\n", re.sub(r"[ \t\r]+", " ", "".join(self.parts))).strip()


def pdf_text(data):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise WebError("Le lecteur PDF manque. Lance INSTALLER.bat.") from exc
    try:
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join(p.extract_text() or "" for p in reader.pages)
        if not text.strip():
            raise WebError("Aucun texte PDF détecté (OCR non intégré).")
        return text
    except WebError:
        raise
    except Exception as exc:
        raise WebError(f"PDF non lisible : {exc}") from exc


def read_page(url, allowed_hosts=None, check=None, limit=MAX_TEXT, parser=None, minimum=50):
    """``parser`` : lecteur HTML à utiliser à la place de HTMLText (l'explorateur y récupère aussi les liens).
    ``minimum`` : caractères sous lesquels la page est refusée ; 0 pour une page qui ne sert que par ses liens ou ses images."""
    final, kind, data = fetch(url, allowed_hosts=allowed_hosts, check=check)
    if "application/pdf" in kind or data.startswith(b"%PDF"):
        title = urllib.parse.urlsplit(final).path.rsplit("/", 1)[-1] or "Document PDF"
        content = pdf_text(data)
    else:
        if kind and not any(k in kind for k in ("text/", "json", "xml", "html")):
            raise WebError(f"Format web non pris en charge : {kind}")
        charset = r"charset\s*=\s*['\"]?([^;\s'\"/>]+)"
        # Beaucoup d'anciens sites ne déclarent leur alphabet que dans la page.
        match = re.search(charset, kind) or re.search(charset, data[:4096].decode("latin-1"), re.I)
        try:
            raw = data.decode(match[1] if match else "utf-8", errors="replace")
        except LookupError:
            raw = data.decode("utf-8", "replace")
        if "html" in kind or "<html" in raw.lower():
            parser = parser or HTMLText()
            parser.feed(raw)
            title, content = parser.title.strip() or final, parser.result()
        else:
            title, content = final, raw
    if len(content.strip()) < minimum:
        raise WebError("Page sans texte exploitable (JavaScript, authentification ou blocage possible).")
    return {"url": final, "title": title[:250], "text": content[:limit], "kind": "page"}


def search(query, max_results=6):
    try:
        from ddgs import DDGS
    except ImportError as exc:
        raise WebError("Module de recherche absent. Lance INSTALLER.bat.") from exc
    rows, errors = None, []
    # DuckDuckGo peut expirer ou limiter les requêtes : on essaie d'autres moteurs avant d'abandonner.
    for backend in ("duckduckgo,brave", "bing,mojeek,yahoo", "auto"):
        try:
            rows = DDGS(timeout=12).text(query[:450], max_results=max_results, region="fr-fr", backend=backend)
            if rows:
                break
        except Exception as exc:
            errors.append(f"{backend.split(',')[0]} : {str(exc)[:120]}")
    if rows is None:
        raise WebError("Aucun moteur de recherche n'a répondu (" + " ; ".join(errors) + "). Essaie une URL directe.")
    output = []
    seen = set()
    for r in rows:
        href = r.get("href") or r.get("url") or ""
        if not href.startswith(("http://", "https://")) or href in seen:
            continue
        seen.add(href)
        output.append({"url": href, "title": str(r.get("title", href))[:250],
                       "text": str(r.get("body", ""))[:1000], "kind": "extrait"})
    return output[:max_results]


URL_PATTERN = re.compile(r"https?://[^\s<>\[\]{}\"']+", re.I)


def urls_in(text):
    return [s.rstrip(".,;:!?)]") for s in URL_PATTERN.findall(text)][:4]


def research(query="", urls=(), *, progress=lambda _: None):
    sources, warnings = [], []
    if query:
        progress("Recherche Internet…")
        try:
            sources = search(query)
            if not sources:
                warnings.append("Aucun résultat trouvé.")
        except WebError as exc:
            warnings.append(str(exc))
    explicit = [{"url": u, "title": u, "text": "", "kind": "url"} for u in urls]
    lookup = explicit + [s for s in sources if s["url"] not in urls]
    selected = lookup[:4]
    progress(f"Lecture de {len(selected)} page(s) web…")
    def enrich(source):
        try:
            mine = source["kind"] == "url"
            return {**read_page(source["url"], limit=None if mine else MAX_TEXT), **({"asked": True} if mine else {})}, ""
        except (WebError, OSError, ValueError) as exc:
            return source, f"{source['url']} : {exc}"
    if selected:
        with ThreadPoolExecutor(max_workers=4) as pool:
            outcomes = list(pool.map(enrich, selected))
    else:
        outcomes = []
    result = []
    for source, warning in outcomes:
        if warning:
            warnings.append(warning)
        if source.get("text"):
            result.append(source)
    result += [x for x in lookup[len(selected):] if x.get("text")]
    return result[:8], warnings[:8]

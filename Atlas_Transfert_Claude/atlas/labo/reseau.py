"""Contrôle des appareils et du site de l'utilisateur. Rien d'autre ne peut être visé :

- ce PC ;
- une adresse privée unique (maison, bureau) déclarée par l'utilisateur, qui confirme en avoir le droit ;
- un site public dont il prouve le contrôle en y déposant un fichier, relu avant chaque contrôle.

Aucune plage, aucun nom public, aucune faille exploitée, aucun mot de passe essayé : une connexion par port connu, puis quelques lectures web.
"""
import http.client
import ipaddress
import re
import socket
import ssl
import time
from concurrent.futures import ThreadPoolExecutor

from ..web import PinnedHTTP, PinnedHTTPS, USER_AGENT, WebError, public_target
from .fichier import finding

PRIVATE = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")]
PROOF = "/.well-known/atlas-labo.txt"
HOST = re.compile(r"(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}")
# port : (service, niveau s'il est joignable depuis le réseau, conseil)
PORTS = {
    21: ("FTP", "moyen", "FTP envoie les mots de passe en clair : préfère SFTP."), 22: ("SSH", "info", "Utilise une clé plutôt qu'un mot de passe."),
    23: ("Telnet", "eleve", "Telnet n'est pas chiffré : désactive-le."), 25: ("Courrier SMTP", "info", "Vérifie qu'il ne sert pas de relais ouvert."),
    53: ("DNS", "info", "Normal sur une box."), 80: ("Web", "info", "Préfère HTTPS."), 110: ("Courrier POP3", "moyen", "Non chiffré : utilise 995."),
    111: ("RPC", "moyen", "Ferme-le si tu n'utilises pas NFS."), 135: ("RPC Windows", "info", "Normal sous Windows, à ne jamais ouvrir sur Internet."),
    139: ("Partage Windows ancien", "moyen", "Désactive NetBIOS si tu n'en as pas besoin."), 143: ("Courrier IMAP", "moyen", "Non chiffré : utilise 993."),
    443: ("Web chiffré", "info", ""), 445: ("Partage Windows", "moyen", "Garde-le sur le réseau de la maison, avec SMBv1 désactivé."),
    515: ("Imprimante", "info", ""), 631: ("Imprimante", "info", ""), 1433: ("SQL Server", "eleve", "Limite l'accès à ce PC."),
    1883: ("Objets connectés MQTT", "moyen", "Ajoute un mot de passe."), 2049: ("Partage NFS", "moyen", "Limite les adresses permises."),
    2375: ("Docker sans protection", "eleve", "N'importe qui sur le réseau peut contrôler le PC : désactive ce port."), 3000: ("Serveur de développement", "moyen", "Fais-le écouter sur 127.0.0.1."),
    3306: ("MySQL", "eleve", "Limite l'accès à ce PC."), 3389: ("Bureau à distance", "moyen", "Active l'authentification réseau et un mot de passe long."),
    5000: ("Serveur de développement ou NAS", "info", ""), 5432: ("PostgreSQL", "eleve", "Limite l'accès à ce PC."), 5900: ("VNC", "eleve", "Souvent mal protégé : passe par un VPN."),
    6379: ("Redis", "eleve", "Redis n'a pas de mot de passe au départ : limite-le à ce PC."), 7860: ("Interface d'IA", "moyen", "Fais-la écouter sur 127.0.0.1."),
    8000: ("Serveur de développement", "moyen", "Fais-le écouter sur 127.0.0.1."), 8080: ("Web", "info", ""), 8443: ("Web chiffré", "info", ""), 8888: ("Jupyter", "eleve", "Il permet de lancer du code : garde-le sur ce PC."),
    9100: ("Imprimante", "info", ""), 9200: ("Elasticsearch", "eleve", "Limite l'accès à ce PC."), 11434: ("Ollama", "moyen", "Garde-le sur ce PC : il n'a pas de mot de passe."),
    27017: ("MongoDB", "eleve", "Limite l'accès à ce PC."),
}


def device(address):
    """Adresse privée unique, normalisée."""
    try:
        ip = ipaddress.ip_address(str(address).strip())
    except ValueError:
        raise ValueError("Écris une seule adresse, par exemple 192.168.1.20.") from None
    if not any(ip.version == n.version and ip in n for n in PRIVATE):
        raise ValueError("Seules les adresses privées de ton réseau sont acceptées (192.168…, 10…, 172.16 à 172.31).")
    return str(ip)


def site(address):
    host = re.sub(r"^https?://", "", str(address).strip().lower()).split("/")[0].rstrip(".")
    if not HOST.fullmatch(host):
        raise ValueError("Écris seulement le nom du site, par exemple monsite.fr.")
    return host


def is_open(ip, port, timeout=0.7):
    try:
        with socket.create_connection((ip, port), timeout):
            return True
    except OSError:
        return False


def open_ports(ip, check=lambda: None):
    out, ports = [], list(PORTS)
    with ThreadPoolExecutor(8) as pool:
        for i in range(0, len(ports), 8):
            check()
            out += [p for p, ok in zip(ports[i:i + 8], pool.map(lambda p: is_open(ip, p), ports[i:i + 8])) if ok]
    return out


def own_address():
    """Adresse de ce PC sur son réseau. connect() en UDP choisit une route sans rien envoyer."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return device(s.getsockname()[0])
        except (OSError, ValueError):
            return ""


def check_device(ip, check=lambda: None):
    found = [finding(PORTS[p][1], f"Port {p} ouvert : {PORTS[p][0]}", "Joignable depuis ton réseau.", PORTS[p][2], f"{ip}:{p}") for p in open_ports(ip, check)]
    return {"facts": [("Adresse", ip), ("Ports essayés", str(len(PORTS)))], "findings": found, "lists": []}


def check_pc(check=lambda: None):
    local, lan = open_ports("127.0.0.1", check), own_address()
    outside = set(open_ports(lan, check)) if lan else set()
    found = []
    for p in sorted(set(local) | outside):
        name, level, advice = PORTS[p]
        found.append(finding(level, f"Port {p} : {name}", "Écoute sur le réseau. Le pare-feu peut quand même le bloquer.", advice, f"{lan}:{p}") if p in outside
                     else finding("info", f"Port {p} : {name}", "Réservé à ce PC, c'est le bon réglage.", "", f"127.0.0.1:{p}"))
    return {"facts": [("Adresse sur le réseau", lan or "inconnue"), ("Ports essayés", str(len(PORTS)))], "findings": found, "lists": []}


def get(url, limit=200_000):
    """Une lecture, sans suivre de redirection : (code, en-têtes, corps, infos TLS)."""
    p, port, ips = public_target(url)
    conn = (PinnedHTTPS if p.scheme == "https" else PinnedHTTP)(p.hostname, port, ips[0])
    try:
        conn.request("GET", p.path or "/", headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity", "Connection": "close"})
        tls = (conn.sock.version(), conn.sock.getpeercert()) if p.scheme == "https" else None
        r = conn.getresponse()
        return r.status, r.getheaders(), r.read(limit), tls
    except (OSError, http.client.HTTPException) as exc:
        raise WebError(f"Lecture impossible : {exc}") from exc
    finally:
        conn.close()


def owned(host, token):
    try:
        status, _, body, _ = get(f"https://{host}{PROOF}", 500)
    except WebError as exc:
        raise ValueError(f"Preuve illisible sur {host} : {exc}") from exc
    if status != 200 or body.decode("ascii", "replace").strip() != token:
        raise ValueError(f"Preuve absente : dépose le fichier https://{host}{PROOF} avec le texte indiqué, puis recommence.")


def check_site(host, token, check=lambda: None):
    owned(host, token)
    status, headers, body, (version, cert) = get(f"https://{host}/")
    names = {k.lower(): v for k, v in headers}
    found, page = [], body.decode("utf-8", "replace")

    def add(level, title, detail, advice):
        found.append(finding(level, title, detail, advice, host))
    days = int((ssl.cert_time_to_seconds(cert["notAfter"]) - time.time()) / 86400) if cert.get("notAfter") else None
    if days is not None and days < 21:
        add("eleve" if days < 7 else "moyen", f"Certificat valable encore {days} jour(s)", "Après, les visiteurs verront une alerte.", "Vérifie le renouvellement automatique.")
    if "strict-transport-security" not in names:
        add("moyen", "HTTPS non imposé (HSTS)", "Le navigateur peut encore essayer la version non chiffrée.", "Ajoute l'en-tête Strict-Transport-Security: max-age=31536000.")
    csp = names.get("content-security-policy", "")
    if not csp:
        add("moyen", "Pas de politique de contenu (CSP)", "Un script injecté pourrait s'exécuter.", "Ajoute Content-Security-Policy, en commençant par default-src 'self'.")
    if "x-frame-options" not in names and "frame-ancestors" not in csp:
        add("moyen", "Page affichable dans un autre site", "Un site piégé peut l'intégrer et tromper tes visiteurs.", "Ajoute X-Frame-Options: DENY.")
    if names.get("x-content-type-options", "").lower() != "nosniff":
        add("info", "Type de fichier deviné par le navigateur", "", "Ajoute X-Content-Type-Options: nosniff.")
    if re.search(r"\d", names.get("server", "") + names.get("x-powered-by", "")):
        add("info", "Version du serveur affichée", (names.get("server", "") + " " + names.get("x-powered-by", "")).strip()[:150], "Masque la version.")
    for k, v in headers:
        if k.lower() == "set-cookie":
            missing = [f for f in ("Secure", "HttpOnly", "SameSite") if f.lower() not in v.lower()]
            if missing:
                add("moyen", "Cookie mal protégé : " + v.split("=")[0][:60], "Il manque " + ", ".join(missing) + ".", "Ajoute ces options au cookie.")
    if re.search(r"<(?:script|img|link|iframe)[^>]+(?:src|href)=[\"']http://", page, re.I):
        add("moyen", "Éléments chargés sans chiffrement", "La page appelle des fichiers en http.", "Passe leurs adresses en https.")
    check()
    for path, title, mark in (("/.git/HEAD", "Dossier .git visible", b"ref:"), ("/.env", "Fichier .env visible", b"=")):
        try:
            code, h, content, _ = get(f"https://{host}{path}", 300)
        except WebError:
            continue
        if code == 200 and mark in content and "html" not in dict((k.lower(), v) for k, v in h).get("content-type", ""):
            add("eleve", title, "Atlas n'a pas gardé son contenu.", "Bloque l'accès, puis change tous les secrets qu'il contenait.")
    check()
    try:
        code, h, _, _ = get(f"http://{host}/", 1000)
        if not (code in (301, 302, 307, 308) and dict((k.lower(), v) for k, v in h).get("location", "").startswith("https://")):
            add("moyen", "La version http ne renvoie pas vers https", "Un visiteur peut rester sur la version non chiffrée.", "Ajoute une redirection permanente vers https.")
    except WebError:
        pass
    return {"facts": [("Site", host), ("Réponse", f"HTTP {status}"), ("Chiffrement", str(version)), ("Certificat", f"encore {days} jours" if days is not None else "inconnu")],
            "findings": found, "lists": []}

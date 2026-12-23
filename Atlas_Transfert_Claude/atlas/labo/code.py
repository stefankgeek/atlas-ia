"""Recherche de failles dans le code de l'utilisateur : lecture seule, par règles. Un résultat est un indice à vérifier."""
import re
from pathlib import Path

from ..online import find_secret
from .fichier import finding

MAX_FILES, MAX_SIZE, MAX_FINDINGS = 3000, 1_000_000, 300
SKIP = {".git", ".hg", "node_modules", "venv", ".venv", "__pycache__", "dist", "build", "target", "vendor", "Library", "Temp", "obj", "bin", ".idea", ".vs"}
PY, JS, PHP, WEB = {".py"}, {".js", ".jsx", ".ts", ".tsx", ".mjs", ".vue"}, {".php"}, {".html", ".htm"}
CS, C, JAVA = {".cs"}, {".c", ".cc", ".cpp", ".h", ".hpp"}, {".java", ".kt"}
CONFIG = {".json", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".env", ".xml", ".properties", ".sh", ".bat", ".ps1", ".sql", ".rb", ".go", ".rs"}
SQL = r"(?i:select\s.+\sfrom|insert\s+into|update\s.+\sset|delete\s+from)"
RULES = [
    ("eleve", PY, re.compile(r"(?:execute|executescript)\(\s*(?:f[\"'].*" + SQL + r"|[\"'].*" + SQL + r".*[\"']\s*(?:%|\+|\.format))"), "Injection SQL possible",
     "Le texte de la requête est fabriqué avec des données.", "Utilise des paramètres : execute(\"… WHERE id=?\", (id,))."),
    ("eleve", JS | PHP | JAVA | CS, re.compile(r"[\"'`].*" + SQL + r".*(?:[\"']\s*(?:\+|\.\s*\$)|\$\{|\$_(?:GET|POST|REQUEST))"), "Injection SQL possible",
     "Le texte de la requête est fabriqué avec des données.", "Utilise une requête préparée avec des paramètres."),
    ("eleve", PY, re.compile(r"\bos\.(?:system|popen)\(|shell\s*=\s*True"), "Commande système", "Une donnée glissée dans la commande pourrait en lancer une autre.",
     "Utilise subprocess.run([programme, argument]) sans shell=True."),
    ("eleve", JS, re.compile(r"\bexec(?:Sync)?\(\s*(?:`[^`]*\$\{|[^)\"']*\+)"), "Commande système", "Une donnée est ajoutée à une commande.", "Utilise execFile avec une liste d'arguments."),
    ("eleve", PHP, re.compile(r"\b(?:system|exec|shell_exec|passthru)\s*\([^)]*\$"), "Commande système", "Une donnée est ajoutée à une commande.", "Utilise escapeshellarg, ou évite la commande."),
    ("eleve", PY | JS | PHP, re.compile(r"(?<![\w.])eval\("), "Code exécuté depuis un texte", "eval lance n'importe quel code reçu.", "Remplace-le par une lecture adaptée : JSON, ast.literal_eval."),
    ("eleve", PY, re.compile(r"\bpickle\.loads?\(|\byaml\.load\((?!.*Safe)"), "Lecture dangereuse de données", "Ces fonctions peuvent lancer du code caché dans le fichier.", "Utilise json, ou yaml.safe_load."),
    ("eleve", PHP, re.compile(r"\bunserialize\(\s*\$"), "Lecture dangereuse de données", "unserialize peut déclencher du code.", "Utilise json_decode."),
    ("eleve", CS, re.compile(r"\bBinaryFormatter\b"), "Lecture dangereuse de données", "BinaryFormatter peut lancer du code, par exemple dans une sauvegarde de jeu modifiée.", "Utilise JsonUtility ou System.Text.Json."),
    ("moyen", JS | WEB, re.compile(r"\.(?:innerHTML|outerHTML)\s*\+?=(?!=|\s*[\"'`][^$+]*[\"'`]\s*;?\s*$)|document\.write\(|dangerouslySetInnerHTML"), "Script injecté dans la page (XSS)",
     "Un texte venu d'ailleurs peut contenir du code.", "Utilise textContent, ou nettoie le HTML."),
    ("eleve", PHP, re.compile(r"\becho\s+[^;]*\$_(?:GET|POST|REQUEST|COOKIE)"), "Script injecté dans la page (XSS)", "Une donnée du visiteur est affichée telle quelle.", "Utilise htmlspecialchars."),
    ("moyen", PY | JS | PHP | JAVA | CS, re.compile(r"(?i)\b(?:md5|sha1)\b.*(?:pass|mdp|pwd)|(?:pass|mdp|pwd)\w*.*\b(?:md5|sha1)\b"), "Mot de passe mal protégé", "MD5 et SHA-1 se cassent vite.",
     "Utilise un hachage lent : argon2, bcrypt, scrypt ou password_hash."),
    ("eleve", PY, re.compile(r"verify\s*=\s*False|_create_unverified_context"), "Certificat non vérifié", "Quelqu'un sur le réseau pourrait se faire passer pour le serveur.", "Laisse la vérification active."),
    ("eleve", JS, re.compile(r"rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED"), "Certificat non vérifié", "Quelqu'un sur le réseau pourrait se faire passer pour le serveur.", "Laisse la vérification active."),
    ("eleve", CS, re.compile(r"ServerCertificateValidationCallback\s*[+=].*true"), "Certificat non vérifié", "Quelqu'un sur le réseau pourrait se faire passer pour le serveur.", "Laisse la vérification active."),
    ("moyen", PY, re.compile(r"\.run\([^)]*debug\s*=\s*True"), "Mode debug laissé actif", "Il montre le code et peut permettre d'en lancer.", "Désactive-le avant de mettre en ligne."),
    ("moyen", PY, re.compile(r"\brandom\.(?:choice|randint|random|choices)\(.*(?i:token|pass|secret|code)|(?i:token|pass|secret)\w*\s*=.*\brandom\."), "Hasard prévisible", "random peut être deviné.", "Utilise le module secrets."),
    ("moyen", JS, re.compile(r"(?i)(?:token|pass|secret)\w*\s*=.*Math\.random"), "Hasard prévisible", "Math.random peut être deviné.", "Utilise crypto.getRandomValues."),
    ("eleve", C, re.compile(r"\b(?:gets|strcpy|strcat|sprintf|vsprintf)\s*\("), "Débordement de mémoire possible", "Cette fonction ne vérifie pas la taille.", "Utilise fgets, snprintf, ou std::string."),
    ("moyen", PY, re.compile(r"\.extractall\((?!.*filter)"), "Extraction d'archive", "Une archive piégée peut écrire hors du dossier.", "Vérifie chaque chemin, ou utilise filter=\"data\" avec tarfile."),
    ("info", JS | CS | PY | JAVA, re.compile(r"[\"']http://(?!localhost|127\.|0\.0\.0\.0|www\.w3\.org|schemas\.)[\w.-]+"), "Adresse sans chiffrement", "Les données circulent en clair.", "Passe en https si le site le permet."),
]
ALL = PY | JS | PHP | WEB | CS | C | JAVA | CONFIG


def scan_text(name, text):
    ext = Path(name).suffix.lower() or (".env" if Path(name).name.startswith(".env") else "")
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if len(line) > 2000 or line.lstrip().startswith(("#", "//", "*", "--")):
            continue                   # code compacté ou commentaire
        where = f"{name}:{n}"
        secret = find_secret(line)
        if secret and secret not in ("un IBAN", "un numéro de carte"):
            out.append(finding("eleve", "Secret écrit dans le code : " + secret, "Atlas ne l'affiche pas.", "Retire-le, change-le, puis lis-le depuis un fichier .env non partagé.", where))
            continue
        for level, kinds, rx, title, detail, advice in RULES:
            if ext in kinds and rx.search(line):
                out.append({**finding(level, title, detail, advice, where), "snippet": line.strip()[:300]})
    return out


def audit(folder, check=lambda: None):
    root = Path(folder).expanduser()
    if not root.is_absolute() or not root.is_dir():
        raise ValueError("Dossier introuvable : colle son chemin complet.")
    root = root.resolve()
    if root == Path(root.anchor) or root == Path.home().resolve():
        raise ValueError("Choisis le dossier d'un projet, pas tout le disque ni tout ton dossier personnel.")
    found, count, cut = [], 0, False
    stack = [root]
    while stack and not cut:
        check()
        try:
            entries = sorted(stack.pop().iterdir())
        except OSError:
            continue
        for p in entries:
            if p.is_symlink():
                continue
            if p.is_dir():
                if p.name not in SKIP:
                    stack.append(p)
                continue
            if p.suffix.lower() not in ALL and not p.name.startswith(".env"):
                continue
            try:
                if p.stat().st_size > MAX_SIZE:
                    continue
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            count += 1
            found += scan_text(p.relative_to(root).as_posix(), text)
            if count >= MAX_FILES or len(found) >= MAX_FINDINGS:
                cut = True
                break
    order = {"eleve": 0, "moyen": 1, "info": 2}
    found = sorted(found, key=lambda f: order[f["level"]])[:MAX_FINDINGS]
    return {"facts": [("Dossier", str(root)), ("Fichiers lus", str(count) + (" (limite atteinte)" if cut else ""))], "findings": found, "lists": []}

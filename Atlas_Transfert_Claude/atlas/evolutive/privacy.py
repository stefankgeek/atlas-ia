"""Filtre des données sensibles avant tout enregistrement d'expérience."""
import re

PATTERNS = [
    ("courriel", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("iban", re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}\b")),
    ("carte", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("téléphone", re.compile(r"(?:\+\d{1,3}[\s.]?)?(?:\(?0\)?[1-9])(?:[\s.-]?\d{2}){4}\b")),
    ("ip", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("clé", re.compile(r"\b(?:sk|pk|ghp|gho|github_pat|xox[bp]|AKIA)[-_A-Za-z0-9]{12,}\b")),
    ("secret", re.compile(r"(?i)\b(mot de passe|password|passwd|token|secret|api[_ -]?key)\s*[:=]\s*\S+")),
]
SKIP_WORDS = re.compile(r"(?i)\b(confidentiel|ne pas enregistrer|privé|secret médical|numéro de sécurité sociale)\b")


def redact(text):
    """Retourne (texte_filtré, nombre_de_remplacements, à_ignorer)."""
    text = str(text)
    if SKIP_WORDS.search(text):
        return "", 0, True
    n = 0
    for name, rx in PATTERNS:
        text, k = rx.subn(f"[{name} masqué]", text)
        n += k
    return text, n, False

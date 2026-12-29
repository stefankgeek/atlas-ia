"""Compétences techniques vérifiables sans LLM, aucune exécution de texte libre."""
import re
import unicodedata

DOMAIN = "calculs techniques"
N = r"(\d{1,6})"


def solve(text):
    if len(text) > 160:
        return None
    t = unicodedata.normalize("NFKC", text).strip().lower().rstrip(" ?.")
    forms = (
        (rf"durée du transfert de {N} mo à {N} mo/s", lambda a,b: a//b if b and a%b == 0 else None),
        (rf"stockage de {N} fichiers de {N} mo", lambda a,b: a*b),
        (rf"énergie de {N} w pendant {N} secondes", lambda a,b: a*b),
        (rf"tension de {N} ohms avec {N} ma", lambda a,b: a*b),
    )
    for pat, fn in forms:
        match = re.fullmatch(pat, t)
        if match:
            value = fn(*map(int, match.groups()))
            if value is not None:
                return value, ("secondes" if pat.startswith("durée") else "Mo" if pat.startswith("stockage") else
                               "joules" if pat.startswith("énergie") else "mV")
    return None


def exercise(rng, level):
    a,b = rng.randint(1, 25*level), rng.randint(1, 30*level)
    return rng.choice((
        (f"Durée du transfert de {a*b} Mo à {b} Mo/s", str(a)),
        (f"Stockage de {a} fichiers de {b} Mo", str(a*b)),
        (f"Énergie de {a} W pendant {b} secondes", str(a*b)),
        (f"Tension de {a} ohms avec {b} mA", str(a*b)),
    ))

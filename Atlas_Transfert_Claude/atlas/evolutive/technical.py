"""Compétences techniques vérifiables sans LLM, aucune exécution de texte libre."""
import re
import unicodedata

DOMAIN = "calculs techniques"
N = r"(\d{1,6})"


def solve(text):
    if len(text) > 160:
        return None
    t = unicodedata.normalize("NFKC", text).strip().lower().rstrip(" ?.")
    # Formes canoniques conservées, plus formulations usuelles françaises.
    # Chaque motif est complet : aucun calcul partiel sur une demande libre.
    forms = (
        (rf"durée du transfert de {N} mo à {N} mo/s", "secondes", "division"),
        (rf"combien de (?:temps|secondes) pour transférer {N} mo à {N} mo/s", "secondes", "division"),
        (rf"stockage de {N} fichiers de {N} mo", "Mo", "produit"),
        (rf"combien de mo pour (?:stocker )?{N} fichiers de {N} mo(?: chacun)?", "Mo", "produit"),
        (rf"énergie de {N} w pendant {N} secondes", "joules", "produit"),
        (rf"quelle énergie en joules (?:pour|consomme) {N} w pendant {N} secondes", "joules", "produit"),
        (rf"tension de {N} ohms avec {N} ma", "mV", "produit"),
        (rf"quelle tension en mv (?:avec|pour) {N} ohms (?:et|avec) {N} ma", "mV", "produit"),
    )
    for pat, unit, operation in forms:
        match = re.fullmatch(pat, t)
        if match:
            a,b = map(int, match.groups())
            value = (a//b if b and a%b == 0 else None) if operation == "division" else a*b
            if value is not None:
                return value, unit
    return None


def exercise(rng, level):
    a,b = rng.randint(1, 25*level), rng.randint(1, 30*level)
    return rng.choice((
        (f"Durée du transfert de {a*b} Mo à {b} Mo/s", str(a)),
        (f"Stockage de {a} fichiers de {b} Mo", str(a*b)),
        (f"Énergie de {a} W pendant {b} secondes", str(a*b)),
        (f"Tension de {a} ohms avec {b} mA", str(a*b)),
    ))

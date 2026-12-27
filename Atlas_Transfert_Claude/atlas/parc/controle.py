"""Contrôle des textes écrits par un autre appareil (v0.63.0), avant qu'ils entrent dans la mémoire du PC principal.

Une petite IA peut inventer une valeur. Chaque information qui contient un nombre doit donc retrouver ce nombre dans le passage lu.
Une information douteuse est retirée ; si la moitié ou plus l'est, tout le texte est refusé et le PC principal refait le travail lui-même.
"""
import re

LISTS = ("facts", "problems", "steps", "know", "method", "care")
SMALL = 12              # « 3 étapes », « 2 pannes » : un petit compte n'est pas une mesure


def numbers(text):
    """Nombres d'un texte, écrits de la même façon : « 1 200,50 », « 1200.5 » et « 1 200,5 » sont le même."""
    text = re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))", "", str(text))
    return {(whole.lstrip("0") or "0") + ("." + part.rstrip("0") if part.rstrip("0") else "") for whole, part in re.findall(r"(\d+)(?:[.,](\d+))?", text)}


def faithful(item, known):
    said = " ".join(str(v) for v in item.values()) if isinstance(item, dict) else str(item)
    said = re.sub(r"\[\d+\]", "", said)             # numéro d'une source
    return all(n in known or n.isdigit() and int(n) <= SMALL for n in numbers(said))


def check(data, source):
    """(texte gardé ou None, nombre d'informations retirées)."""
    if not isinstance(data, dict):
        return None, 0
    known, out, kept, dropped = numbers(source), dict(data), 0, 0
    for key in LISTS:
        if isinstance(data.get(key), list):
            good = [x for x in data[key] if faithful(x, known)]
            kept, dropped = kept + len(good), dropped + len(data[key]) - len(good)
            out[key] = good
    if dropped and dropped >= kept:
        return None, dropped
    if isinstance(data.get("summary"), str) and not faithful(data["summary"], known):       # phrase par phrase
        out["summary"] = " ".join(s for s in re.split(r"(?<=[.!?])\s+", data["summary"]) if faithful(s, known))
        dropped += 1
    return out, dropped

"""Apparence et choix de la personne (v0.30.0) : thème, Mode expert et IA par défaut. Gardés dans ``interface.json``."""
from .installation import read, write

FILE = "interface.json"
# Fond de chaque thème, puis ses couleurs dans themes.css (aucune : l'apparence d'origine). « auto » suit Windows.
ATTRIBUTES = {"clair": ("light", ""), "sombre": ("dark", ""),
              "sable": ("light", "sable"), "ciel": ("light", "ciel"), "lavande": ("light", "lavande"), "menthe": ("light", "menthe"),
              "nuit": ("dark", "nuit"), "braise": ("dark", "braise"), "carbone": ("dark", "carbone"),
              "neon": ("dark", "neon"), "ocean": ("dark", "ocean")}
THEMES = ("auto", *ATTRIBUTES)
QUALITIES = ("auto", "low", "medium", "high", "max")     # qualité de la 3D, gardée d'un démarrage à l'autre (v0.86.0)


def load(path):
    c = read(path, FILE)
    return {"theme": c.get("theme") if c.get("theme") in THEMES else "auto", "expert": c.get("expert") is True, "default_model": str(c.get("default_model") or ""),
            "neural": c.get("neural") if c.get("neural") in QUALITIES else "auto"}


def save(path, data):
    new = {**load(path), **{k: v for k, v in data.items() if k in ("theme", "expert", "default_model", "neural")}}
    if new["theme"] not in THEMES:
        raise ValueError("Thème inconnu.")
    if new["neural"] not in QUALITIES:
        raise ValueError("Qualité inconnue.")
    if not isinstance(new["expert"], bool) or not isinstance(new["default_model"], str) or len(new["default_model"]) > 250:
        raise ValueError("Réglage invalide.")
    write(path, FILE, new)
    return new


def look(config):
    """(fond, couleurs) du thème choisi ; vides avec « Comme Windows »."""
    return ATTRIBUTES.get(config["theme"], ("", ""))


def paint(html, config):
    """Pose le thème et le mode dans la page avant son envoi : elle ne clignote pas à l'ouverture."""
    mode, palette = look(config)
    extra = (f' data-theme="{mode}"' if mode else "") + (f' data-palette="{palette}"' if palette else "") + (' data-expert="1"' if config["expert"] else "") + (f' data-neural="{config["neural"]}"' if config["neural"] != "auto" else "")
    return html.replace(b'<html lang="fr">', b'<html lang="fr"' + extra.encode() + b">", 1)

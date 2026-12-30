"""Diagnostic pas à pas (v0.71.0) : des questions l'une après l'autre, jusqu'à la pièce à contrôler. Aucune IA, aucune connexion.

Les arbres sont dans ``diagnostics.txt``, dont l'en-tête explique la forme. Une mesure écrite par la personne choisit elle-même la suite.
Un arbre mal écrit arrête les tests, jamais Atlas.
"""
import functools
import re
from pathlib import Path

FILE = Path(__file__).with_name("diagnostics.txt")
LEVELS = {"simple": "À faire soi-même", "atelier": "Soudure fine ou carte : atelier conseillé", "arret": "Danger : arrête-toi là"}
ANSWER = re.compile(r"- (?:(\d+(?:\.\d+)?)\.\.(\d+(?:\.\d+)?) )?(.+) > ([\w-]+)$")


def read(text):
    trees, tree, step = {}, None, None
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("== "):
            ident, _, title = line[3:].partition(" | ")
            tree = trees[ident] = {"id": ident, "titre": title, "fiches": [], "etapes": {}}
        elif line.startswith("fiches: "):
            tree["fiches"] = line[8:].split()
        elif m := re.match(r"\[([\w-]+)\] (! )?(.+)$", line):
            if m[1] in tree["etapes"]:
                raise ValueError(f"Ligne {n} : l'étape {m[1]} existe deux fois.")
            step = tree["etapes"][m[1]] = {"fin": bool(m[2]), "texte": m[3], "aide": "", "mesure": "", "niveau": "", "reponses": []}
        elif line.startswith("mesure: "):
            step["mesure"] = line[8:]
        elif line.startswith("niveau: "):
            step["niveau"] = line[8:]
        elif m := ANSWER.match(line):
            step["reponses"].append({"texte": m[3], "vers": m[4], **({"min": float(m[1]), "max": float(m[2])} if m[1] else {})})
        elif line.startswith("- "):
            raise ValueError(f"Ligne {n} : réponse illisible.")
        else:
            step["aide"] += (" " if step["aide"] else "") + line
    return trees


@functools.lru_cache(1)
def trees():
    return read(FILE.read_text(encoding="utf-8"))


def of(sheet):
    """Arbre tiré de cette fiche, ou chaîne vide."""
    return next((k for k, t in trees().items() if sheet in t["fiches"]), "")


def view():
    return {"niveaux": LEVELS, "arbres": list(trees().values())}

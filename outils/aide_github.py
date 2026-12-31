"""Écrit l'aide lisible sur GitHub à partir du code : python outils/aide_github.py [--verifier]

- ``docs/MANUEL.md`` : toutes les fiches du manuel intégré (``atlas/manuel``), avec leurs captures, puis le lexique ;
- ``docs/FONCTIONS.md`` : la liste des hébergeurs en ligne, entre les deux repères « hebergeurs ».

``--verifier`` ne modifie rien et échoue si un fichier est en retard, ou si une fiche n'est pas citée dans docs/FONCTIONS.md.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "Atlas_Transfert_Claude"
sys.path.insert(0, str(APP))
from PIL import Image  # noqa: E402
from atlas.connexions import CONNEXIONS  # noqa: E402
from atlas.manual import manual  # noqa: E402

MANUAL, FEATURES = ROOT / "docs" / "MANUEL.md", ROOT / "docs" / "FONCTIONS.md"
IMAGES = "../Atlas_Transfert_Claude/atlas/static"
START, END = "<!-- hebergeurs : écrit par outils/aide_github.py -->", "<!-- /hebergeurs -->"


def text(value):
    """Texte simple des fiches, sans qu'un caractère soit pris pour du Markdown ou du HTML."""
    return re.sub(r"([\\`*_<>\[\]|~$])", r"\\\1", value)


def width(image):
    """Une capture étroite (menu de gauche) n'est pas agrandie."""
    with Image.open(APP / "atlas" / "static" / image.lstrip("/")) as picture:
        return min(620, round(picture.width / 1.6))


def sheet(s, sheets):
    out = [f'<a name="{s["id"]}"></a>', f"### {text(s['titre'])}", "", text(s["texte"]), ""]
    if s["pourquoi"]:
        out += [f"**Pourquoi ?** {text(s['pourquoi'])}", ""]
    if s["comment"]:
        out += ["**Comment faire**", "", *(f"- {text(x)}" for x in s["comment"]), ""]
    if s["exemple"]:
        out += [f"**Exemple** : {text(s['exemple'])}", ""]
    if s["conseil"]:
        out += [f"**Conseil** : {text(s['conseil'])}", ""]
    if s["image"]:
        out += [f'<img src="{IMAGES}{s["image"]}" alt="Capture : {s["titre"].replace(chr(34), "")}" width="{width(s["image"])}">', ""]
    if s["voir"]:
        out += ["Voir aussi : " + " · ".join(f"[{text(sheets[x]['titre'])}](#{x})" for x in s["voir"]), ""]
    return out


def manual_page():
    m = manual()
    out = ["# Manuel d'Atlas", "", "<!-- Écrit par outils/aide_github.py : modifie les fiches dans Atlas_Transfert_Claude/atlas/manuel. -->", "",
           f"Les {len(m.sheets)} fiches du menu « Manuel » d'Atlas, avec leurs captures, et un lexique de {len(m.words)} mots.",
           "Retour au [README](../README.md).", "",
           "Dans Atlas, ce manuel a en plus une recherche, le bouton « Ouvrir ce réglage » et les valeurs de ton PC (adresse IP, version, dossier).",
           "Quand une fiche parle d'une valeur « affichée ci-dessus », elle n'apparaît donc que dans Atlas. Les captures montrent un PC fictif.", "",
           "## Sommaire", ""]
    for c in m.chapters:
        out += [f"- **[{text(c['titre'])}](#theme-{c['id']})** : " + ", ".join(f"[{text(m.sheets[i]['titre'])}](#{i})" for i in c["fiches"])]
    out += ["- **[Lexique](#lexique)**", ""]
    for c in m.chapters:
        out += [f'<a name="theme-{c["id"]}"></a>', f"## {text(c['titre'])}", ""]
        for i in c["fiches"]:
            out += sheet(m.sheets[i], m.sheets)
    out += ['<a name="lexique"></a>', "## Lexique", "", "| Mot | Ce que ça veut dire |", "|---|---|"]
    out += [f"| [{text(w['mot'])}](#{w['fiche']}) | {text(w['texte'])} |" for w in m.words]
    return "\n".join(out) + "\n"


def hosts():
    out = ["| Hébergeur | Pays | Clé | Limite gratuite annoncée | Vérifié |", "|---|---|---|---|---|"]
    for c in CONNEXIONS.values():
        out.append(f"| {text(c.label)} | {text(c.country)} | {'gratuite' if c.key_name else 'aucune'} | {text(c.quota)} | {'oui' if c.verified else 'non'} |")
    return "\n".join(out)


def features(current):
    before, _, rest = current.partition(START)
    _, found, after = rest.partition(END)
    if not found:
        raise ValueError("Repères « hebergeurs » introuvables dans docs/FONCTIONS.md.")
    return f"{before}{START}\n{hosts()}\n{END}{after}"


def problems():
    out = []
    current = FEATURES.read_text(encoding="utf-8")
    if not MANUAL.is_file() or MANUAL.read_text(encoding="utf-8") != manual_page():
        out.append("docs/MANUEL.md n'est plus à jour : lance python outils/aide_github.py")
    if current != features(current):
        out.append("La liste des hébergeurs de docs/FONCTIONS.md n'est plus à jour : lance python outils/aide_github.py")
    missing = [i for i in manual().sheets if f"](MANUEL.md#{i})" not in current]
    if missing:
        out.append("Fonctions absentes de docs/FONCTIONS.md : " + ", ".join(missing))
    return out


def main():
    if "--verifier" not in sys.argv[1:]:
        MANUAL.parent.mkdir(exist_ok=True)
        MANUAL.write_text(manual_page(), encoding="utf-8", newline="\n")
        FEATURES.write_text(features(FEATURES.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    found = problems()
    print("\n".join(found) or "Aide GitHub à jour.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())

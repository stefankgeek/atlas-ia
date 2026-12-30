"""Savoir intégré (v0.50.0) : fiches courtes, avec leurs sources, livrées avec Atlas, que l'IA locale consulte avant de répondre.

Une petite IA se trompe sur les valeurs. Ici, une fiche donne la règle, le chiffre et sa source. Atlas choisit seulement les fiches utiles à la demande :
trop de texte noierait un petit modèle. Chaque fichier ``*.md`` de ce dossier est lu tout seul :

    # Titre du chapitre
    domaine: conception

    ## identifiant-unique | Titre de la fiche
    mots: mots que la personne écrirait, sans phrase
    pieces: ne555 led                              (facultatif : types de l'atelier PCB concernés)
    source: Nom du document | https://adresse      (au moins une pour le dépannage, plusieurs lignes possibles)
    danger: une phrase à toujours montrer          (facultatif)
    Le texte : phrases courtes, avec les valeurs et leurs unités.

Les grandes bibliothèques à télécharger (iFixit, Electronics Stack Exchange…) sont dans ``bibliotheques.py``.
"""
import functools
import math
import re
import unicodedata
from pathlib import Path

FOLDER = Path(__file__).parent
FIELDS = ("mots", "pieces", "danger")
EMPTY = set("avec dans pour faire fais comment quel quelle quels quelles est sont une des les mon ton son qui que quoi sur pas plus bien tout tous peux peut veux etre avoir marche entre sans sous cette elle vous nous leur donc "
            "par ses mes tes ces nos vos aux chacun chacune entre alors bonjour merci crée cree aide moi circuit carte atlas the and".split())
# Mots courants seuls trop vagues : ils ne suffisent pas à dire que la demande parle d'électronique.
VAGUE = {w[:6] for w in "chauffe image ecran signal lampe lumiere telephone ordinateur machine four eau liquide feu pile disque ligne lignes couleur bruit son chaud froid lent lente morte mort charge batterie methode ordre etapes piece pieces reference "
         "schema mode eteint allume bouton remplacer solution alternative chercher recherche trouver ventilateur poussiere cafe calcaire filtre courroie moteur regler securite danger regles main pro slim bleu bleue jaune blanche rouge orange "
         "vert noir noire bloque erreur code mise froide change changer rien toujours encore essaye essayer programme lit choisir acheter panne  jour jeu jeux tension courant source port porte commande contact contacts etage photo "
         # v0.51.0 : mots des fiches de conception qui servent aussi tous les jours
         "actif adresse ajouter allumer allumage appel appuis attention autonomie avant bilan bus cablage cahier calcul calculer chaleur commencer comparer concevoir conflit contre convertir couper deduire dessin dessiner deux dimensions distance double duree emploi "
         "entree entrees envers essais etapes eviter faces formule formules gain gros humidite isoler largeur libre lire logique longue lumiere luminosite maximum meme minimum minute montage moyen niveau ouvert parallele passer passif perdre perdue perte petit petits "
         "piegeux place placement placer plage plan plusieurs point points portee pose poser pretes prevoir projet quart reduire regler regle relecture repos reserve retour rotation roue ruban seize select sens sept serial serie servir seuil suppression supprimer total trace tracer "
         "trous type usage utile verifier vers via vin vitesse vraiment personne choix "
         # v0.71.0 : façon de répondre, et non sujet : « termine par une ligne courte », « écris seulement le résultat ».
         "ecris ecrire reponse reponds repondre termine terminer commence contient seule seulement courte possible connue connu phrase mot mots resultat texte ".split()}

# Un appareil seul ne dit pas qu'il est en panne (« quel jeu acheter sur Switch ») : il faut un deuxième mot utile.
PRODUCTS = set("ps1 ps2 ps3 ps4 ps5 psp xbox xbox360 switch switch2 wii gameboy game boy ninten playst arduin raspbe esp32 nes snes megadr dreamc gamecu consol manett".split())
TOPIC = {w[:6] for w in "electronique electrique electricite composant resistance condensateur transistor mosfet diode regulateur soudure souder dessouder multimetre oscilloscope panne depanner depannage reparer reparation "
         "datasheet pcb microcontroleur arduino esp32 raspberry alimentation relais fusible disjoncte varistance triac thyristor capteur demonter bobine inductance optocoupleur amplificateur oscillateur firmware bios gpio uart i2c spi "
         "volts ohms amperes ampere watts connecteur nappe".split()}
UNITS = {"volts", "ohms", "ampere", "watts"}      # v0.71.0 : une unité accompagne un sujet, elle n'en est pas un
# v0.58.0 : mots d'électronique qui ont aussi un sens courant (alimentation saine, bobine de fil, relais 4 × 100 m). Seuls, ils ne prouvent rien.
DOUBLE = {w[:6] for w in "resistance alimentation relais bobine composant electrique electricite connecteur nappe demonter capteur reparer reparation".split()}
# Mots d'une suite de conversation : ils ne changent pas de sujet.
FOLLOW = {w[:6] for w in "fait faire essaye compris merci oui non voila voici resultat regarde regarder dis dire explique expliquer detaille detailler ensuite apres maintenant deja encore aussi puis sinon parce cela ceci suite continue continuer "
          "autre autres possible normal pareil idem etape faut dois doit sais sait bon bonne moins lequel laquelle combien pourquoi quand tester teste mesure mesurer verifie marche fonctionne test".split()}
IRREGULAR = {"irf": "mosfet", "irfz": "mosfet", "irl": "mosfet", "bc": "transi", "2n": "transi", "1n": "diode", "lm78": "regula", "l78": "regula", "78": "regula"}   # référence écrite seule : sa famille


def words(text):
    """Mots utiles d'une demande, entiers et dans l'ordre : ceux qu'on cherche dans une bibliothèque."""
    text = re.sub(r"(?i)\b(playstation|xbox|ps|switch) (\d+)\b", r"\1_\2", str(text))
    out = [w for w in re.findall(r"[^\W_][\w-]*", text) if (len(w) > 2 or re.search(r"\d", w)) and not re.fullmatch(r"\d+[a-zA-Z]?", w)]      # « 12 V » se trouve partout
    plain = lambda w: unicodedata.normalize("NFKD", w).encode("ascii", "ignore").decode().lower()
    return [w.replace("_", " ") for w in dict.fromkeys(out) if plain(w) not in EMPTY]


def about(text):
    """La demande parle-t-elle d'électronique ou de réparation ? (pour ouvrir les bibliothèques même sans fiche)"""
    topic = roots(text) & TOPIC
    return bool(topic - DOUBLE) or len(topic) > 1


def follows(text, before, found):
    """Ce message continue-t-il la même panne ? Oui s'il n'apporte aucun sujet nouveau (« et si ça ne change rien ? »), non pour « écris un poème »."""
    strong, weak = _index()[:2]
    known = roots(before).union(*(strong[s["id"]] | weak[s["id"]] for s in found))
    said = roots(text) - FOLLOW
    new = {w for w in said - known - VAGUE if not re.fullmatch(r"\d+[a-z]{0,2}", w)}       # « 12v » est une mesure, pas un sujet
    return not new or len(said & known) >= len(new)


def roots(text):
    """Débuts de mots sans accents : « clignote » et « clignotant » se rejoignent. Les références (l7805, bc547) restent entières."""
    plain = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    plain = re.sub(r"\b(ps|xbox|switch|play ?station) ?(\d)\b", lambda m: ("ps" if m[1].startswith(("ps", "play")) else m[1]) + m[2], plain)   # « ps 5 », « playstation 5 »
    # v0.58.0 : « connecté » n'est pas un connecteur, ni « composition » un composant.
    plain = re.sub(r"\b(?:re|de)?connect(?!eur)[a-z]*|\bcompos(?!ant)[a-z]*", lambda m: "relier" if "connect" in m[0] else "former", plain)
    plain = re.sub(r"\brepara", "repare", plain)          # v0.71.0 : « répare » et « réparation » sont un seul mot utile, pas deux
    # v0.72.0 : le régulateur d'une chambre froide n'est pas un 7805.
    if re.search(r"\b(?:eliwell|dixell|carel|danfoss|frigo\w*|refriger\w*|congel\w*|chambres? froides?|degivr\w*|thermostat\w*|regulateurs? (?:de |du |d )?(?:temperature|froid|pid|vitesse))\b", plain):
        plain = re.sub(r"\bregulateurs?\b", " ", plain)
    found = (w for w in re.findall(r"[a-z0-9]+", plain) if len(w) > 2 or re.search(r"\d", w) and len(w) > 1)
    out = {w if re.search(r"\d", w) else w[:6] for w in found if w not in EMPTY}
    return out | {family for w in out if re.search(r"\d\d", w) for start, family in IRREGULAR.items() if re.fullmatch(start + r"\d+[a-z]*", w)}


@functools.lru_cache(1)
def sheets():
    """{identifiant: fiche} de tout le dossier. Une fiche mal écrite arrête les tests, jamais Atlas."""
    out = {}
    for path in sorted(FOLDER.glob("*.md")):
        domain, chapter, sheet = "", "", None
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                ident, _, title = line[3:].partition("|")
                sheet = {"id": ident.strip(), "titre": title.strip(), "domaine": domain, "chapitre": chapter, "fichier": path.name, "sources": [], "texte": "", **dict.fromkeys(FIELDS, "")}
                if sheet["id"] in out:
                    raise ValueError(f"La fiche {sheet['id']} existe deux fois ({path.name}).")
                out[sheet["id"]] = sheet
            elif line.startswith("# ") and not sheet:
                chapter = line[2:].strip()
            elif line.startswith("domaine:") and not sheet:
                domain = line[8:].strip()
            elif sheet and (m := re.match(r"(mots|pieces|danger|source): ?(.*)", line)):
                if m[1] == "source":
                    name, _, link = m[2].partition("|")
                    sheet["sources"].append({"nom": name.strip(), "lien": link.strip()})
                else:
                    sheet[m[1]] = m[2].strip()
            elif sheet and line.strip():
                sheet["texte"] += ("\n" if sheet["texte"] else "") + line.strip()
    return out


@functools.lru_cache(1)
def _index():
    strong = {k: roots(s["titre"] + " " + s["mots"] + " " + s["pieces"].replace("_", " ")) for k, s in sheets().items()}
    title = {k: roots(s["titre"]) for k, s in sheets().items()}
    weak = {k: roots(s["texte"]) - strong[k] for k, s in sheets().items()}
    count = {}
    for k in strong:
        for w in strong[k] | weak[k]:
            count[w] = count.get(w, 0) + 1
    rare = {w: math.log(1 + len(strong) / n) for w, n in count.items()}
    return strong, weak, title, rare


def find(text, limit=3, domains=(), pieces=(), floor=5.0, strict=True):
    """Fiches utiles à cette demande, la meilleure d'abord. ``pieces`` : types de composants du circuit. Rien plutôt qu'une fiche hors sujet.
    ``strict=False`` : recherche faite exprès par la personne, un seul mot suffit."""
    strong, weak, title, rare = _index()
    # v0.71.0 : « 30 » dans « 3 heures et 30 minutes » n'est pas une référence ; « 7805 » et « 555 » en sont une.
    words, kinds, hits, last = {w for w in roots(text) if not re.fullmatch(r"\d{1,2}|\d+00", w)}, set(pieces), [], []
    for k, s in sheets().items():
        if domains and s["domaine"] not in domains:
            continue
        good, same = words & strong[k], kinds & set(s["pieces"].split())
        score = sum(rare[w] * (3 if w in title[k] else 2) for w in good) + sum(rare[w] * 0.5 for w in words & weak[k]) + 4 * len(same)
        sure = good - VAGUE - UNITS
        # v0.58.0 : un mot isolé ne suffit que s'il est propre à l'électronique ou s'il est une référence ; sinon il en faut un deuxième.
        proof = {w for w in sure - PRODUCTS if w in TOPIC - DOUBLE or re.search(r"\d", w)}
        enough = proof and (len(sure) > 1 or not words & PRODUCTS) or sure - PRODUCTS and len(good - UNITS) > 1 or good & PRODUCTS and len(good) > 1
        if score >= floor and (not strict and good or enough or same):
            hits.append((score, k))
        elif score >= floor and "charge" in good and len(good & title[k]) > 1:
            last.append((score, k))
    hits = hits or last      # « mon téléphone ne charge plus » : deux mots courants, mais une panne. Jamais à côté d'une fiche plus sûre (batterie gonflée).
    hits.sort(key=lambda h: (-h[0], h[1]))
    return [sheets()[k] for score, k in hits[:limit] if score >= hits[0][0] * 0.4]


def block(found, budget=2400):
    """Texte des fiches pour l'IA. Un danger passe avant le reste, et une ligne n'est jamais coupée au milieu."""
    if not found:
        return ""
    dangers = list(dict.fromkeys(s["danger"] for s in found if s["danger"]))
    share, parts = (budget - sum(map(len, dangers))) // len(found), []
    for s in found:
        text = f"[{s['titre']}] "
        for line in s["texte"].split("\n"):
            if len(text) + len(line) > share:
                break
            text += line + "\n"
        parts.append(text.strip())
    return "FICHES D'ATLAS (fie-toi à leurs valeurs plutôt qu'à ta mémoire, n'invente aucune autre valeur, cite la fiche par son titre) :\n" \
        + ("DANGER, à dire en premier : " + " ".join(dangers) + "\n" if dangers else "") + "\n\n".join(parts)


def view():
    """Pour l'écran : chapitres et fiches complètes."""
    chapters = {}
    for s in sheets().values():
        chapters.setdefault((s["fichier"], s["chapitre"]), []).append(s["id"])
    return {"chapitres": [{"titre": title, "fiches": ids} for (_, title), ids in chapters.items()], "fiches": sheets()}

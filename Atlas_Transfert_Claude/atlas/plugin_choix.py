"""Quel plugin convient à une demande ? (v0.79.0)

La demande est en français, la fiche du plugin est souvent en anglais. Le tri se fait en trois temps : les mots des deux langues (mêmes
outils que pour les skills, avec un petit dictionnaire en plus), le nom du plugin s'il est cité, puis la proximité de sens si la personne
a installé l'IA du sens. Le texte d'une fiche ne sert qu'à comparer : il n'est jamais suivi comme une consigne.
"""
import math
import re
from collections import Counter

from .skill_select import SYNONYMS, WEAK, Selector, fold, query_words, tokens

# Mots de tous les domaines, absents du dictionnaire des skills.
WORDS = {
    "classeur": "excel workbook spreadsheet", "feuille": "sheet worksheet spreadsheet", "tableau": "table spreadsheet excel", "cellule": "cell spreadsheet", "formule": "formula",
    "piece": "part cad", "volume": "solid cad 3d", "plan3d": "cad 3d", "3d": "3d model", "mecanique": "mechanical cad", "schema": "schematic diagram", "circuit": "pcb circuit schematic", "soudure": "pcb solder",
    "carte-electronique": "pcb", "carte": "map board pcb card", "geographie": "gis map geographic", "itineraire": "route directions map", "adresse": "address geocode map", "restaurant": "places map",
    "revision": "flashcard anki study", "reviser": "flashcard anki study", "memoriser": "flashcard anki memorize", "langue": "language translation", "anglais": "english translation", "paquet": "deck package",
    "etude": "paper study research", "etudes": "paper study research", "publication": "paper research arxiv", "these": "paper research citation", "bibliographie": "citation bibliography reference zotero", "citation": "citation reference",
    "medicament": "drug medical biomedical", "maladie": "disease medical biomedical clinical", "sante": "health medical", "medical": "medical clinical biomedical", "biologie": "biology biomedical gene", "gene": "gene genomics",
    "sommeil": "sleep health garmin", "sport": "sport activity fitness training", "course": "running activity fitness", "montre": "watch garmin", "cardiaque": "heart rate health",
    "lumiere": "light home smart", "lampe": "light home smart", "volet": "cover home smart", "chauffage": "climate thermostat home", "domotique": "home assistant smart", "maison": "home house",
    "ancetre": "genealogy ancestor family", "ancetres": "genealogy ancestor family", "genealogie": "genealogy family tree", "genealogique": "genealogy family tree", "famille": "family",
    "chanson": "song music audio", "piste": "track audio midi", "melodie": "melody midi music", "batterie": "drum midi battery", "partition": "score music midi", "mixage": "mix audio music", "bruitage": "sound effect audio",
    "film": "video movie", "sous-titres": "subtitles captions", "decouper": "cut trim split", "rogner": "crop image", "detourer": "background remove image", "retoucher": "edit image photo", "logo": "logo design image",
    "bourse": "stock finance market", "cours": "price stock course", "crypto": "crypto finance", "banque": "bank finance", "client": "customer crm", "clients": "customer crm", "vendre": "sales", "devis": "quote sales",
    "courriels": "email", "messagerie": "email chat slack", "agenda": "calendar", "note": "notes note obsidian", "notes": "notes obsidian", "coffre": "vault obsidian", "ticket": "issue ticket", "incident": "incident monitoring",
    "depot": "repository git github", "branche": "branch git", "capture": "screenshot browser", "cliquer": "click browser", "onglet": "tab browser", "scraper": "scrape web crawl", "aspirer": "scrape crawl web",
    "tableur": "excel spreadsheet workbook", "diaporama": "slides presentation powerpoint", "diapositive": "slides presentation", "lettre": "letter", "avocat": "legal lawyer", "loi": "legal law", "impot": "tax", "impots": "tax",
    "stock": "inventory stock", "commande": "order command", "livraison": "shipping delivery", "produit": "product", "sondage": "survey", "enquete": "survey research", "candidat": "recruiting candidate", "salaire": "payroll hr",
    "ville": "city", "meteo": "weather", "recette": "recipe", "plante": "plant garden", "jardin": "garden", "astronomie": "astronomy", "photo": "photo image", "imprimer": "print printing 3d", "arduino": "arduino embedded", "microcontroleur": "microcontroller embedded",
    "personnage": "character", "arme": "weapon game", "vehicule": "vehicle", "terrain": "terrain", "script": "script", "mod": "mod", "serveur": "server", "base": "database", "requetes": "query sql", "graphique": "chart visual",
    "notebook": "jupyter notebook", "cahier": "notebook", "statistiques": "statistics data", "prevision": "forecast", "cartographie": "gis map qgis", "satellite": "satellite gis", "enregistrement": "recording", "transcrire": "transcribe transcription",
}
MIN = 2.2                    # score minimal : en dessous, aucun plugin ne convient
COMMON = 0.25                # un seul mot commun, noyé dans une longue demande, est un hasard


def words_of(text):
    """Mots utiles de la demande, avec leurs traductions."""
    out = []
    for word, terms in query_words(text):
        extra = set()
        for w in (word, word[:-1] if word.endswith("s") else word):
            if w in WORDS:
                extra |= set(WORDS[w].split())
        out.append((word, set(terms) | extra))
    return out


def squash(text):
    return re.sub(r"[^a-z0-9]+", "", fold(text))


def named(text, name):
    """La personne cite-t-elle ce plugin ? Un nom qui est aussi un mot courant ne suffit pas."""
    plain = " ".join(re.findall(r"[a-z0-9]+", fold(name)))
    if len(plain) < 4 or plain in WEAK or plain in SYNONYMS or plain in WORDS:
        return False
    said = " " + " ".join(re.findall(r"[a-z0-9]+", fold(text))) + " "
    return f" {plain} " in said or len(plain) >= 6 and " " in plain and squash(plain) in said.split()


def build(rows):
    docs = {}
    for r in rows:
        docs[r["id"]] = Counter(tokens(" ".join([r["name"].replace("-", " ").replace("_", " ").replace("·", " ")] * 3 + [r.get("words", "")] * 3 + [r.get("text", "").replace("_", " ")])))
    where = {}
    for ident, c in docs.items():
        for term, f in c.items():
            where.setdefault(term, []).append((ident, f))
    length = {i: sum(c.values()) for i, c in docs.items()}
    return {"docs": docs, "where": where, "n": max(len(docs), 12), "length": length, "avg": sum(length.values()) / max(1, len(docs)) or 1}     # 12 : dans une toute petite liste, un mot courant paraîtrait rare


def rank(text, rows, floor=MIN, close=None, index=None):
    """[{id, score, cover, named, words}], le meilleur d'abord. ``rows`` : {id, name, words (français), text (fiche)}."""
    if not rows:
        return []
    index = index or build(rows)
    words = words_of(text)
    found = Selector._bm25(index, words)
    strong = sum(w not in WEAK for w, _ in words)
    out = []
    for r in rows:
        score, cover, shared = found.get(r["id"], (0.0, 0.0, []))
        said, near = named(text, r["name"]), (close or {}).get(r["id"], 0.0)
        if near >= 0.45:
            score += 6 * (near - 0.35)
        solid = [w for w in shared if w not in WEAK]
        lone = len(solid) == 1 and strong > 3 and cover < COMMON and near < 0.45
        if said:
            score += 20
        elif floor and (score < floor or lone or not solid and near < 0.55):
            continue
        elif score <= 0:
            continue
        out.append({"id": r["id"], "score": score, "cover": cover, "named": said, "words": solid, "near": near})
    out.sort(key=lambda r: (-r["score"], r["id"]))
    top = out[0]["score"] if out else 1
    return [r for r in out if not floor or r["named"] or r["score"] >= 0.5 * top]


def sure(row):
    """Proposer un plugin absent dérange la personne : il faut que la fiche couvre nettement la demande."""
    return row["named"] or row["cover"] >= 0.5 and len(row["words"]) >= 2 and row["score"] >= 2 * MIN or row["near"] >= 0.62 and row["cover"] >= 0.3 and math.isfinite(row["score"])

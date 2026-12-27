"""Manuel intégré (v0.21.0) : fiches écrites à l'avance et recherche instantanée, sans aucun modèle.

Les fiches sont dans ``atlas/manuel/*.md``, le lexique dans ``lexique.txt``, les captures dans ``static/manuel``.
Une fiche commence par ``## identifiant | Titre``, puis des lignes ``champ: valeur``. Le reste est le texte « À quoi ça sert ».

- ``reglages`` : identifiants des champs de l'interface expliqués par la fiche (un test vérifie qu'aucun n'est oublié) ;
- ``ouvre`` : bouton du menu qui mène à l'écran (``evotab:nom`` pour un onglet évolutif, ``-`` si l'écran dépend de ce qui est déjà ouvert) ;
- ``montre`` : élément entouré sur la capture et ouvert par « Ouvrir ce réglage » (sinon, le premier réglage ; ``-`` pour aucun) ;
- ``saisie`` : valeurs d'exemple écrites avant la capture (voir ``outils/captures_manuel.py``) ;
- ``questions``, ``mots`` : façons de demander, pour la recherche ; ``valeur`` : information lue sur ce PC.

La recherche compare des mots, avec leurs fautes et leurs synonymes. Elle ne lance rien et n'envoie rien.
"""
import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

FOLDER = Path(__file__).parent / "manuel"
IMAGES = Path(__file__).parent / "static" / "manuel"
FIELDS = {"ouvre", "fenetre", "reglages", "montre", "saisie", "questions", "mots", "valeur", "voir"}
TEXTS = {"Pourquoi": "pourquoi", "Comment": "comment", "Exemple": "exemple", "Conseil": "conseil"}
MIN_SCORE = 0.34            # en dessous, Atlas dit qu'il n'a pas trouvé
MAX_QUESTION = 300

STOP = set("""a ai as au aux avec c ca ce ces cet cette comme comment d dans de des du elle en es est et etre eu fait faire faut il ils
j je l la le les leur lui m ma mais me mes moi mon n ne nos notre nous on ont or ou par pas peut peux pour pourquoi plus qu quand que quel
quelle quelles quels quest qui quoi s sa se ses si son sont sur t ta te tes toi ton tu un une va veut veux vos votre vous y atlas stp svp
bonjour merci dois doit puis aide aider explique expliquer sert servent marche marcher utilise trouve cest jai koi kel kelle ke ki pk pkoi pr ds c'est""".split())
# Mot du langage courant -> mots employés dans les fiches.
SYNONYMS = {
    "ordi": "pc", "ordinateur": "pc", "machine": "pc", "ordinateurs": "pc", "portable": "pc",
    "tel": "telephone", "smartphone": "telephone", "portables": "telephone", "samsung": "android", "ipad": "iphone",
    "rapide": "lent vitesse", "vite": "lent vitesse", "ralentit": "lent", "rame": "lent", "bloque": "lent erreur", "lag": "lent",
    "cg": "carte graphique", "video": "carte graphique", "radeon": "amd", "geforce": "nvidia", "rtx": "nvidia", "gtx": "nvidia",
    "processeur": "cpu", "cle": "cle api", "cles": "cle api", "token": "tokens", "internet": "web", "net": "web", "google": "web",
    "wifi": "reseau", "lan": "reseau", "backup": "sauvegarder", "copie": "sauvegarder", "sauvegarde": "sauvegarder",
    "maj": "mise jour", "update": "mise jour", "upgrade": "mise jour", "crash": "panne erreur", "plante": "panne erreur",
    "bug": "erreur panne", "bogue": "erreur panne", "casse": "panne", "vocal": "dicter micro", "tts": "voix lire",
    "parler": "dicter", "photo": "image", "photos": "image", "dessin": "image", "chaud": "chauffe temperature", "surchauffe": "chauffe temperature",
    "ventilateur": "chauffe temperature", "langue": "francais", "prix": "payant gratuit", "cout": "payant gratuit", "coute": "payant gratuit",
    "prive": "confidentialite donnees", "privee": "confidentialite donnees", "securise": "confidentialite securite", "pirate": "securite faille",
    "hacker": "securite faille", "virus": "fichier dangereux", "enlever": "supprimer", "effacer": "supprimer", "virer": "supprimer",
    "stopper": "arreter", "stop": "arreter", "cerveau": "modele", "ia": "modele", "llm": "modele", "competence": "skill", "competences": "skill",
    "synology": "nas", "autorisation": "acces dossier", "autorisations": "acces dossier", "repertoire": "dossier", "permission": "acces", "permissions": "acces", "telecharger": "installer", "couper": "arreter desactiver", "eteindre": "arreter",
}


def fold(text):
    text = unicodedata.normalize("NFD", str(text).lower().replace("œ", "oe"))
    return "".join(c for c in text if not unicodedata.combining(c))


def stem(word):
    """Racine grossière : rapproche singulier, pluriel et formes verbales courantes."""
    for end in ("issements", "issement", "ements", "ement", "ations", "ation", "eurs", "eur", "ees", "ez", "er", "ee", "es", "e", "s", "x"):
        if word.endswith(end) and len(word) - len(end) >= 4:
            return word[:-len(end)]
    return word


BROKEN = re.compile(r"\b(?:marche(?:nt)?|fonctionne(?:nt)?)\s+(?:pas|plus|mal)\b")


TONE = re.compile(r"\b(?:le|son|du) ton\b")       # « changer le ton », à ne pas confondre avec « ton ip »


def tokens(text):
    return [w for w in re.findall(r"[a-z0-9]+", TONE.sub("personnalite", BROKEN.sub("panne", fold(text)))) if w not in STOP and (len(w) > 1 or w.isdigit())]


@lru_cache(20000)
def distance(a, b, limit):
    """Nombre de fautes entre deux mots (lettre oubliée, ajoutée, changée ou inversée), ou limit + 1."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    before, row = None, list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1):
            cost = min(row[j] + 1, new[-1] + 1, row[j - 1] + (x != y))
            if before and i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                cost = min(cost, before[j - 2] + 1)
            new.append(cost)
        if min(new) > limit:
            return limit + 1
        before, row = row, new
    return row[-1]


def pairs(text):
    out = {}
    for part in text.split(" ; "):
        key, sep, value = part.partition("=")
        if sep:
            out[key.strip()] = value.strip()
    return out


def read_chapter(path):
    chapter, sheet, where = {"id": path.stem, "titre": "", "ouvre": "", "fenetre": ""}, None, None
    sheets = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        if line.startswith("## "):
            sid, sep, title = line[3:].partition(" | ")
            if not sep:
                raise ValueError(f"{path.name}, ligne {number} : « ## identifiant | Titre » attendu.")
            sheet = {"id": sid.strip(), "titre": title.strip(), "chapitre": chapter["id"], "ouvre": chapter["ouvre"], "fenetre": chapter["fenetre"],
                     "texte": "", "reglages": [], "montre": "", "saisie": {}, "questions": [], "mots": "", "valeur": "", "voir": [],
                     "pourquoi": "", "comment": [], "exemple": "", "conseil": ""}
            sheets.append(sheet)
            where = sheet
            continue
        if line.startswith("# "):
            chapter["titre"], where = line[2:].strip(), chapter
            continue
        key, sep, value = line.partition(":")
        value = value.strip()
        if sep and key in FIELDS and where is not None:
            if key in ("reglages", "voir"):
                value = value.split()
            elif key == "questions":
                value = [q.strip() for q in value.split(" ; ") if q.strip()]
            elif key == "saisie":
                value = pairs(value)
            where[key] = value
        elif sep and key in TEXTS and sheet:
            sheet[TEXTS[key]] = [s.strip() for s in value.split(" | ")] if key == "Comment" else value
        elif sheet:
            sheet["texte"] = (sheet["texte"] + " " + line).strip()
        else:
            raise ValueError(f"{path.name}, ligne {number} : texte hors d'une fiche.")
    for s in sheets:
        s["montre"] = "" if s["montre"] == "-" else s["montre"] or ("#" + s["reglages"][0] if s["reglages"] else "")
        s["image"] = f"/manuel/{s['id']}.webp" if (IMAGES / f"{s['id']}.webp").is_file() else ""
    return {**chapter, "fiches": [s["id"] for s in sheets]}, sheets


class Manual:
    def __init__(self, folder=FOLDER):
        self.chapters, self.sheets = [], {}
        for path in sorted(Path(folder).glob("*.md")):
            chapter, sheets = read_chapter(path)
            self.chapters.append(chapter)
            for s in sheets:
                if s["id"] in self.sheets:
                    raise ValueError(f"Fiche en double : {s['id']}")
                self.sheets[s["id"]] = s
        self.words = []
        for line in (Path(folder) / "lexique.txt").read_text(encoding="utf-8").splitlines():
            if line.strip():
                term, text, sheet = (x.strip() for x in line.split(" | "))
                self.words.append({"mot": term, "texte": text, "fiche": sheet})
        self._index()

    def _index(self):
        self.docs, seen = {}, Counter()
        for sid, s in self.sheets.items():
            fields = ((s["titre"], 3.0), (" ".join(s["questions"]), 2.5), (s["mots"], 2.0), (s["texte"], 0.8),
                      (" ".join([s["pourquoi"], *s["comment"], s["exemple"], s["conseil"]]), 0.4))
            weights = {}
            for text, weight in fields:
                for w in tokens(text):
                    key = stem(w)
                    weights[key] = max(weights.get(key, 0), weight)
            self.docs[sid] = weights
            seen.update(weights)
        n = len(self.docs)
        self.idf = {w: math.log(1 + n / c) for w, c in seen.items()}
        self.phrases = {sid: [frozenset(stem(w) for w in tokens(q)) for q in [s["titre"], *s["questions"]]] for sid, s in self.sheets.items()}

    def _close(self, word):
        """Mots connus qui ressemblent à celui de la question, avec leur ressemblance (1 = identique)."""
        root = stem(word)
        if root in self.idf:
            return {root: 1.0}
        if word[0] in "ld" and stem(word[1:]) in self.idf:      # « lip » pour « l'ip »
            return {stem(word[1:]): 0.95}
        found = {}
        if len(root) >= 4:
            limit = 1 if len(root) < 7 else 2
            for known in self.idf:
                if len(known) >= 4 and known[0] == root[0] or len(root) >= 6 and len(known) >= 5:
                    if known.startswith(root) or root.startswith(known) and len(known) >= 5:
                        found[known] = max(found.get(known, 0), 0.8)
                    else:
                        d = distance(root, known, limit)
                        if d <= limit:
                            found[known] = max(found.get(known, 0), 0.85 - 0.15 * (d - 1))
        return found

    def search(self, question, limit=6):
        """Fiches les plus proches de la question : [{"id", "score"}], score entre 0 et 1 environ."""
        asked = []                               # un élément par mot de la question : {mot connu: ressemblance}
        for w in dict.fromkeys(tokens(str(question)[:MAX_QUESTION])):
            options = dict(self._close(w))
            for other in SYNONYMS.get(w, "").split():
                if stem(other) in self.idf:
                    options[stem(other)] = max(options.get(stem(other), 0), 0.75)
            asked.append(options)
        if not asked:
            return []
        # Un mot inconnu du manuel compte aussi : une question hors sujet ne doit pas trouver une fiche au hasard.
        unknown = max(self.idf.values()) * 0.7
        total = sum(max((self.idf[k] for k in o), default=unknown) for o in asked)
        exact = {max(o, key=o.get) for o in asked if o}
        rows = []
        for place, (sid, doc) in enumerate(self.docs.items()):
            gain = sum(max((self.idf[k] * near * doc[k] / 3 for k, near in o.items() if k in doc), default=0) for o in asked)
            score = gain / total
            if score <= 0:
                continue
            # Une façon de demander prévue par la fiche, retrouvée presque mot pour mot, passe devant.
            like = max((len(p & exact) / len(p | exact) for p in self.phrases[sid] if p), default=0) if len(asked) == len([o for o in asked if o]) else 0
            rows.append((round(score * 0.75 + like * 0.5, 3), -place, sid))
        rows.sort(reverse=True)       # à égalité, l'ordre du manuel
        best = rows[0][0] if rows else 0
        return [{"id": sid, "score": score} for score, _, sid in rows[:limit] if score >= MIN_SCORE and score >= best * 0.45]

    def word(self, question):
        """Définition du lexique quand la question porte sur un seul mot : « c'est quoi la VRAM ? »."""
        asked = {stem(w) for w in tokens(question)} - {"definition", "signifi", "dire", "mot", "defini"}
        for w in self.words:
            names = [w["mot"].split(" (")[0], *re.findall(r"\(([^)]+)\)", w["mot"])]
            if asked and any(asked == {stem(x) for x in tokens(n)} for n in names):
                return w
        return None

    def data(self):
        return {"chapitres": self.chapters, "fiches": self.sheets, "lexique": self.words}

    def answer(self, question):
        return {"resultats": self.search(question), "mot": self.word(question)}


_manual = None


def manual():
    """Le manuel est lu une seule fois, à la première ouverture."""
    global _manual
    if _manual is None:
        _manual = Manual()
    return _manual


def live(state, port):
    """Valeurs de ce PC affichées dans les fiches. Lues ici, jamais envoyées ailleurs ni enregistrées."""
    from . import __version__
    from .labo.reseau import own_address
    status = state.engine.status()
    hw, auto = status.get("hardware") or {}, status.get("auto") or {}
    cards = [g.get("name", "") for g in [*hw.get("gpu", []), *hw.get("gpu_other", [])]]
    ip = own_address()
    number = lambda n: f"{n:,}".replace(",", " ")
    return {
        "ip": ["Adresse IP de ce PC", ip or "Aucune adresse trouvée : ce PC n'est relié à aucun réseau."],
        "interface": ["Adresse d'Atlas sur ce PC", f"http://127.0.0.1:{port}/"],
        "dossier": ["Ton dossier de données", str(state.path)],
        "version": ["Ta version d'Atlas", __version__],
        "materiel": ["Ton PC", " · ".join([f"{hw.get('ram', 0):g} Go de mémoire".replace(".", ","), f"{hw.get('cores', '?')} threads",
                                          ", ".join(c for c in cards if c) or "aucune carte graphique détectée"])],
        "modele": ["Modèle choisi en « Automatique »", auto.get("model") or "Aucune IA installée pour l'instant."],
        "contexte": ["Contexte « Automatique » sur ce PC", f"{number(auto['ctx'])} tokens" if auto.get("ctx") else "Connu après l'installation d'une IA."],
        "enligne": ["IA en ligne", "Autorisées" if state.online.config["enabled"] else "Coupées"],
    }

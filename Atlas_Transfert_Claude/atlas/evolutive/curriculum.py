"""Priorités à partir de sujets autorisés, pas de réponses supposées vraies.
Les exercices eux-mêmes restent des calculs reproductibles.
"""
import json
import hashlib
import re
import unicodedata
import sqlite3
from contextlib import closing

from . import eteint, recipes, cooperation

SHEETS = {"conc-led-resistance":"led", "conc-resistance-puissance":"puissance",
          "conc-regulateur-lineaire":"regulateur", "conc-adc-diviseur":"diviseur"}
DOMAINS = {"arithmétique":"calcul","suites":"calcul","comparaison":"calcul",
           "pourcentages":"calcul","équations":"calcul","logique":"logiquenum",
           "tri":"texte","comptage":"texte"}


# Les fiches sont un signal de sujet, jamais une source de réponse d'exercice.
# Vocabulaire limité aux générateurs déterministes effectivement disponibles.
WEB_RULES = {
    "calcul": r"\b(arithmetique|arithmetic|calcul mental|addition|soustraction|multiplication)\b",
    "code": r"\b(programmation|programming|parentheses|boucles? python|python list|listes? python)\b",
    "electronique": r"\b(loi d.?ohm|ohm.?s law|resistances? electriques?|electrical resistance)\b",
    "texte": r"\b(tri de (texte|chaine|chiffres)|inversion de chaine|reverse string|string reversal|tri de nombres)\b",
    "bases": r"\b(hexadecimal|binaire|binary number|conversion de base|octal)\b",
    "led": r"\b(resistance (de|pour|en serie avec) (une |la )?led|led resistor|resistance led|led.{0,30}courant)\b",
    "puissance": r"\b(puissance electrique|electric power|puissance dissipee|power dissipation)\b",
    "regulateur": r"\b(regulateur lineaire|linear regulator|ldo)\b",
    "diviseur": r"\b(diviseur (de )?tension|voltage divider|pont diviseur)\b",
    "unites": r"\b(conversion d.?unites|unit conversion|convertir.{0,35}(ma|mv|kohm))\b",
    "logiquenum": r"\b(logique numerique|digital logic|portes? logiques?|logic gates?|bitwise)\b",
    "proportions": r"\b(proportionnalite|proportion(?:al|ality)|regle de trois|rule of three)\b",
    "decalages": r"\b(decalages? (binaires?|de bits?)|bit shifts?|shift operator)\b",
    "energie": r"\b(energie electrique|electrical energy|joules?)\b",
    "series": r"\b(resistances? en serie|resistors? in series|series resistance)\b",
    "scalaire": r"\b(produit scalaire|dot product|scalar product|linear layer|couche lineaire)\b",
    "activation": r"\b(relu|rectified linear unit|fonction d.?activation)\b",
    "perte": r"\b(erreur quadratique|squared error|mean squared error|loss function|fonction de perte)\b",
    "evaluation": r"\b(matrice de confusion|confusion matrix|true positives|faux positifs|classification accuracy)\b",
}
WEB_RULES.update({"transfert": r"\b(duree du transfert|temps de transfert|transfer time)\b", "stockage": r"\b(dimensionnement du stockage|storage sizing)\b", "tension": r"\b(tension electrique|voltage calculation)\b"})
WEB_RULES["parallele"]=r"\b(resistances? en parallele|parallel resistors?|parallel resistance)\b"
WEB_PATTERNS = {m: re.compile(p) for m,p in WEB_RULES.items()}
ACEES = {"calcul": ("arithmétique",), "code": ("logique",), "electronique": ("arithmétique", "équations"),
         "texte": ("tri", "comptage"), "bases": ("arithmétique",), "led": ("arithmétique", "équations"),
         "puissance": ("arithmétique", "équations"), "regulateur": ("arithmétique",), "diviseur": ("arithmétique", "équations"),
         "unites": ("arithmétique",), "logiquenum": ("logique",), "proportions": ("pourcentages", "arithmétique"),
         "decalages": ("suites", "arithmétique"), "energie": ("arithmétique",), "series": ("arithmétique",),
         **{m: ("mathématiques IA",) for m in ("scalaire", "activation", "perte", "evaluation")}}

ACEES.update({m:("calculs techniques",) for m in ("transfert","stockage","tension","parallele")})
for m in ("bases","logiquenum"):
    ACEES[m] += (cooperation.DOMAIN,)

def web_topics(title, text):
    flat = unicodedata.normalize("NFKD", str(title) + " " + str(text)).encode("ascii", "ignore").decode().lower()
    return {m for m,p in WEB_PATTERNS.items() if p.search(flat)}


def web_evidence(store):
    """Fiches locales/reçues et extraits Web bruts reliés à une collecte réelle, actifs. Aucun texte copié dans la base neuronale."""
    state = store.get_meta("evo_state", {}) or {}
    if not state.get("curriculum_web", True):
        return {}
    db = store.path.parent.parent / "atlas.sqlite3"
    counts, seen = {}, set()
    if not db.is_file():
        return counts
    try:
        # Lecture bornée, sans toucher ni verrouiller la source en écriture. L'oubli/arrêt est pris en compte à chaque appel.
        with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)) as c:
            rows = c.execute("SELECT id,title,substr(text,1,6000) FROM notes WHERE kind='savoir-faire' AND off=0 ORDER BY updated DESC,id DESC LIMIT 300").fetchall()
            raw = c.execute("SELECT n.id,n.title,substr(n.text,1,14500),l.digest FROM learned l JOIN notes n ON n.id=l.note WHERE n.kind='web automatique' AND n.off=0 ORDER BY l.retrieved DESC LIMIT 300").fetchall()
        digests = set()
        for ident, title, text, digest in raw:
            # Une note modifiée localement ne vaut plus comme page collectée.
            excerpt = text.partition("\n\n")[2]
            if not excerpt or digest in digests or hashlib.sha256(excerpt.encode()).hexdigest()!=digest:
                continue
            digests.add(digest)
            for matter in web_topics("", excerpt):
                counts.setdefault(matter,[]).append({"id":ident,"type":"web","preuve":"source non vérifiée"})
        for ident, title, text in rows:
            if title.lower().endswith(" : conclusion") or text.startswith("Conclusion de la lecture") or (title,text) in seen:
                continue
            seen.add((title,text))
            for matter in web_topics(title,text):
                counts.setdefault(matter,[]).append({"id":ident,"type":"fiche","preuve":"thème détecté"})
    except sqlite3.Error:
        pass
    return counts


def web_demands(store):
    return {m:len(rows) for m,rows in web_evidence(store).items()}

def web_acee(store):
    out = {}
    demands = web_demands(store)
    for m,n in demands.items():
        for d in ACEES[m]:
            out[d] = out.get(d,0) + n
    return out


def acee_domains(matter):
    return (recipes.DOMAIN,) if matter in recipes.CHAINS else ACEES.get(matter,())

def network_matters(name):
    return {"addition": ("calcul","proportions"), "ohm": ("electronique",),
            "résistances": ("series","electronique"), "parité": ("logiquenum",),
            "hexadécimal": ("bases",), "parité-hex-somme": ("bases","calcul","logiquenum"), "parenthèses": ("code",), "inversion": ("texte",)}.get(name, ())


def web_priority(name, counts):
    if name.startswith("inv-"):
        matter = name.split("-")[1]
        return sum(counts.get(m,0) for m in recipes.CHAINS[matter]) if matter in recipes.CHAINS else counts.get(matter,0)
    return sum(counts.get(m,0) for m in {"addition": ("calcul","proportions"), "ohm": ("electronique",),
                "résistances": ("series","electronique"), "parité": ("logiquenum",), "hexadécimal": ("bases",), "parité-hex-somme": ("bases","calcul","logiquenum"),
                "parenthèses": ("code",), "inversion": ("texte",)}.get(name, ()))


def topics(question):
    from .. import savoir
    from . import expertise, language
    found = set()
    from . import technical, circuit_skill
    if circuit_skill.solve(question) is not None:
        found.update(("electronique","diviseur") if circuit_skill.parse(question)[0]=="diviseur" else ("electronique","parallele"))
    if recipes.solve(question) is not None:
        found.update(recipes.CHAINS[recipes.parse(question)[0]])
    if (result := technical.solve(question)) is not None:
        found.add({"secondes":"transfert","Mo":"stockage","joules":"energie","mV":"tension"}[result[1]])
    for card in savoir.find(question, limit=3):
        if card["id"] in SHEETS and card["sources"]:
            found.add(SHEETS[card["id"]])
    req = expertise.request(question)
    if req:
        found.add({"addition":"calcul","parité":"logiquenum","inversion":"texte",
                   "parenthèses":"code","hexadécimal":"bases","ohm":"electronique"}[req[0]])
    kind = language.parse(question)["kind"]
    if kind in ("calc","suite","extremum","pourcentage","équation"):
        found.add("calcul")
    elif kind in ("tri","comptage"):
        found.add("texte")
    return sorted(found)


def project_evidence(store):
    """Les notes d'expérience du Studio existent uniquement quand cet apprentissage est autorisé.
    Elles donnent des thèmes, pas des cibles d'entraînement ni des preuves générales."""
    state=store.get_meta("evo_state",{}) or {}
    if not state.get("curriculum_memory"):
        return {}
    db=store.path.parent.parent/"atlas.sqlite3"
    if not db.is_file():
        return {}
    found={}
    try:
        with closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=1)) as c:
            for ident,title,text in c.execute("SELECT id,title,substr(text,1,6000) FROM notes WHERE kind='experience projet' AND off=0 ORDER BY updated DESC,id DESC LIMIT 200"):
                for m in web_topics(title,text):
                    found.setdefault(m,[]).append({"id":ident,"type":"projet","preuve":"tests du projet, portée limitée"})
    except sqlite3.Error:
        pass
    return found


def demands(store):
    state = store.get_meta("evo_state", {}) or {}
    result = {}
    def add(matter, source):
        row = result.setdefault(matter, {"discussions":0,"corrections":0})
        row[source] = row.get(source, 0) + 1
    for matter, count in web_demands(store).items():
        result[matter] = {"discussions": 0, "corrections": 0, "fiches_web": count}
    for matter, rows in project_evidence(store).items():
        for _ in rows:
            add(matter,"projets")
    if state.get("observe_chat"):
        excluded = set(state.get("excluded_chats") or [])
        for r in store.rows("SELECT chat,analysis FROM observations WHERE state='analysée' AND analysis IS NOT NULL ORDER BY id DESC LIMIT 1000"):
            if r["chat"] in excluded:
                continue
            try:
                a = json.loads(r["analysis"])
                for matter in set(a.get("matières_neuronales", []) + ([DOMAINS[a["domain"]]] if a.get("domain") in DOMAINS else [])):
                    add(matter,"discussions")
            except (ValueError,TypeError):
                continue
    if state.get("curriculum_memory"):
        # Corrections approuvées seulement. Lire le sujet, jamais la réponse ; ne pas
        # recopier les notes/discussions dans la base neuronale. Effacement immédiat.
        db = store.path.parent.parent / "atlas.sqlite3"
        if db.is_file():
            try:
                with closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=1)) as c:
                    questions = c.execute("SELECT question FROM experience WHERE split='train' AND note IS NOT NULL ORDER BY updated DESC LIMIT 200").fetchall()
                for (q,) in questions:
                    for m in topics(q):
                        add(m,"corrections")
            except sqlite3.Error:
                pass
    return result


def evidence_for(evidence,matter):
    parts=recipes.CHAINS.get(matter,(matter,))
    return list({(r["type"],r["id"]):r for p in parts for r in evidence.get(p,[])}.values())

def view(store):
    from . import inventer
    need, marks = demands(store), eteint.marks(store)
    known = inventer.known(store)
    web, projects = web_evidence(store), project_evidence(store)
    for m in recipes.CHAINS:
        if m not in need:
            need[m]={"fiches_web":len(evidence_for(web,m)),"projets":len(evidence_for(projects,m))}
    return [{"matière": m, "titre": title, "niveaux": sorted(r["niveau"] for r in known if r["matière"]==m and "exercice:"+r["name"] not in marks),
             "discussions": need.get(m,{}).get("discussions",0), "corrections": need.get(m,{}).get("corrections",0), "fiches_web": need.get(m,{}).get("fiches_web",0), "projets":need.get(m,{}).get("projets",0),
             "fiches": [k for k,v in SHEETS.items() if v==m]}
            for m,title in {**inventer.MATTERS,**{r["matière"]:inventer.matter_title(r["matière"]) for r in known if r["matière"] in recipes.CHAINS}}.items()]

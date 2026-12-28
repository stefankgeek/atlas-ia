"""Priorités à partir de sujets autorisés, pas de réponses supposées vraies.
Les exercices eux-mêmes restent des calculs reproductibles.
"""
import json
import sqlite3
from contextlib import closing

from . import eteint

SHEETS = {"conc-led-resistance":"led", "conc-resistance-puissance":"puissance",
          "conc-regulateur-lineaire":"regulateur", "conc-adc-diviseur":"diviseur"}
DOMAINS = {"arithmétique":"calcul","suites":"calcul","comparaison":"calcul",
           "pourcentages":"calcul","équations":"calcul","logique":"logiquenum",
           "tri":"texte","comptage":"texte"}


def topics(question):
    from .. import savoir
    from . import expertise, language
    found = set()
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


def demands(store):
    state = store.get_meta("evo_state", {}) or {}
    result = {}
    def add(matter, source):
        row = result.setdefault(matter, {"discussions":0,"corrections":0})
        row[source] += 1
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


def view(store):
    from . import inventer
    need, marks = demands(store), eteint.marks(store)
    known = inventer.known(store)
    return [{"matière": m, "titre": title, "niveaux": sorted(r["niveau"] for r in known if r["matière"]==m and "exercice:"+r["name"] not in marks),
             "discussions": need.get(m,{}).get("discussions",0), "corrections": need.get(m,{}).get("corrections",0),
             "fiches": [k for k,v in SHEETS.items() if v==m]}
            for m,title in inventer.MATTERS.items()]

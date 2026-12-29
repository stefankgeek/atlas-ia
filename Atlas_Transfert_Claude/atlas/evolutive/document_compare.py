"""Comparaison locale à deux sujets, par aspect, avec contexte explicite.

Aucun jugement de supériorité ni traduction automatique : on relit les
extraits actifs, cellule par cellule. FR/EN pour les demandes.
"""
import re
import sqlite3

from ..memory import subject
from . import native_answers, context_learning

FR = re.compile(r"^\s*compare\s+([^;\n?]{3,100}?)\s+et\s+([^;\n?]{3,100}?)\s+sur\s+([^;\n?]{3,100})[?.!]*$", re.I)
EN = re.compile(r"^\s*compare\s+([^;\n?]{3,100}?)\s+(?:and|with)\s+([^;\n?]{3,100}?)\s+(?:on|regarding)\s+([^;\n?]{3,100})[?.!]*$", re.I)
MORE = re.compile(r"^\s*(?:et (?:sur|pour)|what about|and regarding)\s+([^;\n?]{3,100})[?.!]*$", re.I)


def fields(values):
    cleaned = tuple(x.strip().rstrip("?.!").strip() for x in values)
    if any(not 3 <= len(x) <= 100 or not subject(x) for x in cleaned):
        raise ValueError("Précise deux sujets et un aspect.")
    a,b,c = cleaned
    if subject(a) == subject(b) or any(re.search(r"\b(?:et|ou|and|or)\b|[,/]",x,re.I) for x in (a,b)):
        raise ValueError("Deux sujets distincts et non ambigus sont nécessaires.")
    return a,b,c


def parse(text):
    if len(text)>400:
        return None
    match = FR.fullmatch(text) or EN.fullmatch(text)
    return fields(match.groups()) if match else None


def recognizes(text):
    return bool(FR.fullmatch(text) or EN.fullmatch(text))


def answer(memory, chat, text, mode, allowed=True, context=True):
    match = MORE.fullmatch(text)
    explicit = recognizes(text)
    if not explicit and not match:
        return None
    meta = {"acee":True,"mode":mode,"llm":False,"route":"comparaison documentaire native",
            "model":"Mémoire locale","sources":[],"memory":[],"unknown":True}
    if not allowed or not context:
        return ("Comparaison indisponible : la mémoire ou le contexte est désactivé.",meta) if explicit else None
    try:
        if explicit:
            a,b,aspect = parse(text)
        else:
            previous = context_learning.last(memory,chat)
            if not previous or previous[1].get("route") != meta["route"]:
                return None
            previous_fields = previous[1].get("comparaison_native",{}).get("sujets",[])
            if type(previous_fields) is not list or len(previous_fields)!=2 or not all(isinstance(x,str) for x in previous_fields):
                return None
            a,b,aspect = fields((*previous_fields,match[1]))
            meta["contexte_natif"]={"message":previous[0],"intention":"nouvel aspect"}
    except (ValueError,TypeError):
        return "Précise deux sujets distincts et un aspect à comparer.",meta
    blocks=[]
    counts=[]
    for i,topic in enumerate((a,b),1):
        try:
            sources,notes=native_answers.retrieve(memory,topic+" "+aspect)
        except (sqlite3.Error,OSError):
            sources,notes=[],[]
        # Une cellule ne peut être documentée par un titre ou un aspect seul.
        needed=subject(topic)|subject(aspect)
        lines=[]
        for s in sources:
            if needed<=subject(s["excerpt"]):
                ident=f"C{i}.{len(lines)+1}"
                meta["sources"].append(dict(s,id=ident))
                lines.append(f"[{ident}] {s['title']}\n{s['excerpt']}")
        for note in notes:
            if needed<=subject(note["excerpt"]):
                if not any(n["id"]==note["id"] for n in meta["memory"]):
                    meta["memory"].append(note)
                lines.append(f"[Note {note['id']}] {note['title']}\n{note['excerpt']}")
        counts.append(len(lines))
        blocks.append("### "+topic+"\n\n"+("\n\n".join(lines) if lines else "Aucun extrait suffisamment pertinent."))
    meta["comparaison_native"]={"sujets":[a,b],"aspect":aspect,"documents":counts}
    meta["unknown"]=not all(counts)
    return "Comparaison locale sur « "+aspect+" ». Extraits non vérifiés, sans conclusion de supériorité.\n\n"+"\n\n".join(blocks),meta

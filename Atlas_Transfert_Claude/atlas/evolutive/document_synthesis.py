"""Synthèse extractive par aspects, sans inférence de faits ni appel externe."""
import re
import sqlite3

from ..memory import subject
from . import native_answers

PREFIX = re.compile(r"^\s*(?:synthèse native|synthese native|native synthesis)\s*:\s*", re.I)
QUEST = re.compile(r"^\s*(?:explique|compare|explain|compare)\s+([^;?\n]{3,100})\s*;\s*(?:aspects?|points?)\s*:\s*", re.I)
MAX_ASPECTS = 5


def parse(text):
    if len(text)>800 or "\n" in text:
        raise ValueError("Demande trop longue ou multiligne.")
    match=PREFIX.match(text)
    if match:
        parts=text[match.end():].split(";")
        if len(parts)<2:
            raise ValueError("Indique un sujet ; aspect 1 ; aspect 2.")
        topic,*aspects=parts
    else:
        match=QUEST.match(text)
        if not match:
            return None
        topic=match[1]
        aspects=text[match.end():].split(";")
    topic=topic.strip()
    aspects=[a.strip().rstrip("?.!") for a in aspects]
    if not 3<=len(topic)<=100 or not subject(topic) or not 1<=len(aspects)<=MAX_ASPECTS or any(not 3<=len(a)<=100 or not subject(a) for a in aspects) or len({tuple(sorted(subject(a))) for a in aspects})!=len(aspects):
        raise ValueError("Sujet et un à cinq aspects distincts attendus.")
    return topic,aspects


def recognizes(text):
    return bool(PREFIX.match(text) or QUEST.match(text))


def answer(memory,text,mode,allowed=True):
    if not recognizes(text):
        return None
    meta={"acee":True,"mode":mode,"llm":False,"route":"synthèse documentaire par aspects",
          "sources":[],"memory":[],"unknown":True,"model":"Mémoire locale"}
    try:
        topic,aspects=parse(text)
    except ValueError as exc:
        return str(exc),meta
    if not allowed:
        return "Synthèse indisponible : la mémoire est exclue de cette discussion.",meta
    trace=[]
    blocks=[]
    for i,aspect in enumerate(aspects,1):
        try:
            sources,notes=native_answers.retrieve(memory,topic+" "+aspect)
        except (sqlite3.Error,OSError):
            sources,notes=[],[]
        # Le titre n'est pas une preuve : exiger sujet ET aspect dans le corps.
        required=subject(topic)|subject(aspect)
        sources=[s for s in sources if required<=subject(s["excerpt"])]
        notes=[n for n in notes if required<=subject(n["excerpt"])]
        lines=[]
        for j,s in enumerate(sources,1):
            ident=f"S{i}.{j}"
            meta["sources"].append(dict(s,id=ident))
            lines.append(f"[{ident}] {s['title']}\n{s['excerpt']}")
        for n in notes:
            if not any(k["id"]==n["id"] for k in meta["memory"]):
                meta["memory"].append(n)
            lines.append(f"[Note {n['id']}] {n['title']}\n{n['excerpt']}")
        trace.append({"aspect":aspect,"documents":len(lines)})
        blocks.append("### "+aspect+"\n\n"+("\n\n".join(lines) if lines else "Aucun extrait suffisamment pertinent."))
    count=sum(bool(t["documents"]) for t in trace)
    meta.update(unknown=count!=len(aspects),synthèse_native={"couverts":count,"total":len(aspects),"aspects":trace})
    return f"Synthèse locale de « {topic} » : {count}/{len(aspects)} aspects documentés. Les extraits sont non vérifiés ; je ne déduis pas de faits manquants.\n\n"+"\n\n".join(blocks),meta

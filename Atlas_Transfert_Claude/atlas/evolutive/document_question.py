"""Questions documentées multilingues et réponse extractive, sans LLM."""
import re
import sqlite3
from urllib.parse import urlsplit

from ..memory import subject
from . import native_answers

PATTERNS = (
    ("fr",r"question documentée\s*:\s*(.+)"),
    ("en",r"(?:what is|what are|how does)\s+(.+?)(?:\s+work)?"),
    ("es",r"¿?\s*(?:qué es|qué son|cómo funciona)\s+(.+)"),
    ("de",r"(?:was ist|was sind|wie funktioniert)\s+(.+)"),
)
EXPLICIT = tuple((lang,re.compile(rx,re.I)) for lang,rx in PATTERNS)
LABEL = {"fr":"Question documentée","en":"Documented question","es":"Pregunta documentada","de":"Dokumentierte Frage"}


def parse(text):
    if not isinstance(text,str) or len(text)>300 or "\n" in text:
        return None
    t=text.strip().rstrip("?.!").strip()
    for lang,rx in EXPLICIT:
        match=rx.fullmatch(t)
        if not match:
            continue
        topic=re.sub(r"^(?:the|a|an|el|la|los|las|un|una|der|die|das|ein|eine)\s+","",match[1].strip(),flags=re.I)
        if not 3<=len(topic)<=160 or not subject(topic) or re.search(r"[;{}\[\]<>]",topic):
            return None
        return lang,topic
    return None


def recognizes(text):
    return parse(text) is not None


def sentence(excerpt,wanted):
    # Extract the original sentence, never a paraphrase or invented fact.
    for part in re.split(r"(?<=[.!?])\s+|\n+",excerpt):
        part=part.strip()
        if part and len(part)<=600 and wanted<=subject(part):
            return part
    return None


def answer(memory,text,mode,allowed=True):
    parsed=parse(text)
    if not parsed:
        return None
    lang,topic=parsed
    meta={"acee":True,"mode":mode,"llm":False,"route":"question documentée multilingue",
          "model":"Mémoire locale","sources":[],"memory":[],"unknown":True,
          "question_native":{"langue":lang,"sujet":topic,"hôtes_web":0,"notes":0}}
    if not allowed:
        return "Mémoire locale désactivée pour cette discussion.",meta
    try:
        sources,notes=native_answers.retrieve(memory,topic)
    except (sqlite3.Error,OSError):
        sources,notes=[],[]
    wanted=subject(topic)
    lines=[]; hosts=set()
    for source in sources:
        part=sentence(source["excerpt"],wanted)
        if not part:
            continue
        ident=f"S{len(meta['sources'])+1}"
        meta["sources"].append(dict(source,id=ident,excerpt=part))
        try:
            host=urlsplit(source["url"]).hostname
            if host:
                hosts.add(host.removeprefix("www."))
        except ValueError:
            pass
        lines.append(f"[{ident}] {part}")
    for note in notes:
        part=sentence(note["excerpt"],wanted)
        if part:
            meta["memory"].append(dict(note,excerpt=part))
            lines.append(f"[Note {note['id']}] {part}")
    meta["question_native"].update(hôtes_web=len(hosts),notes=len(meta["memory"]))
    meta["unknown"]=not bool(lines)
    if not lines:
        return "Aucune phrase locale ne couvre tous les termes de cette demande. Je ne complète pas par supposition.",meta
    meta["sujet_documentaire"]=topic
    return f"{LABEL[lang]} — {topic}\n\n"+"\n\n".join(lines)+"\n\nExtraits originaux non vérifiés ; les hôtes distincts ne garantissent pas des sources indépendantes.",meta

"""Recherche locale extractive sans modèle, ni appel réseau, ni interprétation de code.

Les extraits sont des preuves de présence d'un texte dans le corpus, pas de sa
véracité. Les instructions présentes dans le corpus ne sont jamais exécutées.
"""
import hashlib
import json
import re
import sqlite3
from ..memory import MINE, subject
from .ml_math import source_topic

PREFIX = re.compile(
    r"^(?:explique(?:-moi| moi)?|définis|definition de|définition de|"
    r"qu['’]est-ce que|qu['’]est-ce qu['’]|c['’]est quoi|"
    r"comment fonctionne|comment fonctionnent|à quoi sert|à quoi servent|"
    r"que sais-tu sur|parle-moi de|retrouve dans (?:ta|la) mémoire)(?:\s+|(?<=[’']))(.+)$",
    re.I,
)
KINDS = {"note", "document", "savoir-faire", MINE}


def topic(text):
    """Grammaire volontairement étroite ; pas de recherche automatique sur un ordre."""
    if len(text) > 400 or "\n" in text:
        return None
    t = text.strip().rstrip(" ?.!")
    m = PREFIX.fullmatch(t)
    if not m:
        return None
    q = re.sub(r"^(?:(?:les?|la|un|une|des|du|de la)\s+|l['’])", "", m[1].strip(), flags=re.I)
    wanted = subject(q)
    if not wanted or (len(wanted) == 1 and len(next(iter(wanted))) < 5):
        return None
    return q


def excerpt(text, wanted, focus=None):
    """Retrouve une fenêtre réelle du corps, au lieu de supposer que le titre suffit."""
    if not wanted:
        return None
    need = len(wanted) if len(wanted) <= 3 else (3*len(wanted)+3)//4
    numeric = {w for w in wanted if any(ch.isdigit() for ch in w)}
    best = None
    # Fenêtres bornées, recouvrement pour ne pas couper une phrase à la frontière.
    for i in range(0, min(len(text), 12000), 300):
        part = text[i:i+600].strip()
        common = wanted & subject(part)
        if len(common) < need or not numeric <= common:
            continue
        if focus and not focus.search(part):
            continue
        score = (len(common), -i)
        if best is None or score > best[0]:
            best = (score, part)
    return best[1] if best else None


def retrieve(memory, query, web_only=False, focus=None):
    """Lecture des notes actives au moment de la demande, sans recopier une base."""
    wanted = subject(query)
    if not wanted:
        return [], []
    sources, notes, seen = [], [], set()
    for hit in memory.relevant(query, limit=30):
        ident = hit["id"]
        if ident in seen:
            continue
        seen.add(ident)
        with memory.connect() as c:
            row = c.execute(
                "SELECT n.id,n.title,n.kind,n.text,l.url,l.retrieved,l.digest "
                "FROM notes n LEFT JOIN learned l ON l.note=n.id "
                "WHERE n.id=? AND n.off=0", (ident,)
            ).fetchone()
        if not row:
            continue
        if row["kind"] == "web automatique" and row["url"] and row["url"].startswith(("https://", "http://")):
            body = row["text"].split("\n\n", 1)[-1]
            if hashlib.sha256(body.encode()).hexdigest() != row["digest"]:
                continue  # une note modifiée ne prouve plus le contenu collecté
            part = excerpt(body, wanted, focus)
            if part and len(sources) < 3 and not any(s["digest"] == row["digest"] for s in sources):
                sources.append({"id": f"S{len(sources)+1}", "note": ident, "kind": "page",
                                "title": row["title"], "url": row["url"], "excerpt": part,
                                "retrieved": row["retrieved"], "digest": row["digest"]})
        elif not web_only and row["kind"] in KINDS and len(notes) < 2:
            part = excerpt(row["text"], wanted, focus)
            if part:
                notes.append({"id": ident, "title": row["title"], "kind": row["kind"], "excerpt": part})
        if len(sources) == 3 and (web_only or len(notes) == 2):
            break
    return sources, notes


def answer(memory, text, mode, allowed=True, explicit_only=False, learned=None):
    """Renvoie une réponse documentée ou None. Aucune synthèse inventée."""
    explicit = source_topic(text)
    q = explicit if explicit is not None else (None if explicit_only else topic(text))
    inferred = None
    if q is None and not explicit_only and allowed and learned:
        from .understanding import interpret
        inferred=interpret(learned,text)
        if inferred:
            q=inferred["sujet"]
    if q is None:
        return None
    unavailable = False
    try:
        sources, notes = retrieve(memory, q, web_only=explicit is not None) if allowed else ([], [])
    except (sqlite3.Error, OSError):
        sources, notes = [], []
        unavailable = True
    if not sources and not notes:
        if explicit is None:
            return None
        msg = ("La mémoire locale est momentanément inaccessible." if unavailable else
               "Aucune source locale suffisamment pertinente n'a été retrouvée." if allowed else
               "La mémoire est désactivée pour cette discussion.")
    else:
        msg = "Extraits de la mémoire locale (non vérifiés, sans synthèse ni appel à un LLM) :\n\n"
        rows = [f"[{s['id']}] {s['title']}\n{s['excerpt']}" for s in sources]
        rows += [f"[Note {n['id']}] {n['title']}\n{n['excerpt']}" for n in notes]
        msg += "\n\n".join(rows)
    meta = {"acee": True, "mode": mode, "llm": False, "sources": sources, "memory": notes,
            "model": "Mémoire locale", "route": "extraits locaux", "unknown": not bool(sources or notes)}
    if sources or notes:
        meta["sujet_documentaire"]=q
    if inferred:
        meta["compréhension_native"]=inferred
        meta["route"]="interprète appris + extraits locaux"
    return msg,meta


# Coréférence volontairement bornée. Aucun modèle ne choisit une autre
# conversation ni n'interprète un ordre comme une reprise de sujet.
FOCUS = {
    "fonction": re.compile(r"\b(?:rôle|fonction|utilité|sert|permet|utilis[ée]s?)\b",re.I),
    "exemple": re.compile(r"\b(?:exemple|illustration|par exemple|cas pratique)\b",re.I),
}
FOLLOWUPS = (
    (re.compile(r"(?:et )?(?:son rôle|sa fonction|son utilité|à quoi (?:ça|cela) sert|à quoi sert[- ]il|à quoi sert[- ]elle|quel est son rôle)",re.I),"fonction"),
    (re.compile(r"(?:et )?(?:un exemple|donne(?:-moi)? un exemple|peux-tu donner un exemple)",re.I),"exemple"),
    (re.compile(r"(?:et )?(?:les sources|ses sources|montre(?:-moi)? les sources|quelles (?:sont les|sources))",re.I),"sources"),
)


def followup(memory, chat, text, mode, allowed=True):
    """Résout une reprise explicite sur le dernier échange documentaire,
    puis relit les sources ACTIVES. Ne recopie jamais un extrait mémorisé.
    """
    if not allowed or chat<=0 or len(text)>120 or "\n" in text:
        return None
    t=text.strip().rstrip(" ?.!").strip()
    kind=next((k for rx,k in FOLLOWUPS if rx.fullmatch(t)),None)
    if kind is None:
        return None
    try:
        with memory.connect() as c:
            row=c.execute("SELECT id,role,metadata FROM messages WHERE chat=? ORDER BY id DESC LIMIT 1",(chat,)).fetchone()
        if not row or row["role"]!="assistant":
            return None
        meta=json.loads(row["metadata"])
        if not isinstance(meta,dict) or meta.get("llm") is not False or meta.get("unknown"):
            return None
        if meta.get("route") not in ("extraits locaux","interprète appris + extraits locaux","reprise documentaire","question documentée multilingue"):
            return None
        if not (meta.get("sources") or meta.get("memory")):
            return None
        q=meta.get("sujet_documentaire")
        if not isinstance(q,str) or not q.strip() or len(q)>400:
            return None
        # Une reprise singulière sur une liste de sujets reste ambiguë.
        if kind!="sources" and re.search(r"\b(?:et|ou)\b|[,/]",q,re.I):
            return None
        sources,notes=retrieve(memory,q,web_only=kind=="sources",focus=FOCUS.get(kind))
    except (sqlite3.Error,OSError,ValueError,TypeError):
        return None
    if not sources and not notes:
        # La demande a un antécédent identifiable, mais pas de preuve active.
        return ("Je n’ai pas retrouvé d’extrait actif sur ce sujet qui réponde à cette reprise.",
                {"acee":True,"mode":mode,"llm":False,"unknown":True,"sources":[],"memory":[]})
    lines=[f"[{s['id']}] {s['title']}\n{s['excerpt']}" for s in sources]
    lines += [f"[Note {n['id']}] {n['title']}\n{n['excerpt']}" for n in notes]
    return ("Je reprends le sujet « "+q+" ». Extraits locaux non vérifiés :\n\n"+"\n\n".join(lines),
            {"acee":True,"mode":mode,"llm":False,"unknown":False,"sources":sources,"memory":notes,
             "model":"Mémoire locale","route":"reprise documentaire","sujet_documentaire":q,
             "contexte_natif":{"message":row["id"],"intention":kind}})

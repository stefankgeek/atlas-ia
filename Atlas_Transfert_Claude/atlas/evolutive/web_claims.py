"""Repérage de déclarations françaises simples; aucune promotion en faits ACEE.

Les rapprochements sont lexicaux, non une preuve logique de contradiction.
Lecture bornée des notes web actives, sans accès réseau ni écriture de faits.
"""
import hashlib
import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from urllib.parse import urlsplit

from . import language

# Volontairement étroit : sujet et attribut nominaux (un seul mot),
# article explicite, relation de classification ou possession.
WORD = r"[a-zà-öø-ÿ][a-zà-öø-ÿ-]{1,39}"
SUB = rf"(?:le |la |un |une |l')?{WORD}"
CLAIM = re.compile(rf"({SUB}) (est (?:un|une) |n'est pas (?:un|une) |a (?:un|une) |n'a pas (?:de |d'))({WORD})")
QUESTION = re.compile(rf"(?:est-ce que |est-ce qu')({SUB}) (est (?:un|une) |a (?:un|une) )({WORD})")
OPPOSITE = {"est-un":"non-est-un", "a":"non-a"}
MAX_NOTES = 60
MAX_SENTENCES = 1500


def claim_key(match):
    subject, verb, obj = match.groups()
    rel = "est-un" if "est " in verb else "a"
    if verb.startswith("n'"):
        rel = OPPOSITE[rel]
    # No stemming: two different words must never be treated as opposites.
    return rel, language.concept(subject), obj


def collect(connection):
    groups = defaultdict(list)
    digests, hosts = set(), set()
    count = 0
    rows = connection.execute(
        "SELECT n.id,n.title,n.text,l.url,l.digest,l.retrieved "
        "FROM learned l JOIN notes n ON n.id=l.note "
        "WHERE n.off=0 AND n.kind='web automatique' "
        "ORDER BY l.retrieved DESC,n.id DESC LIMIT ?", (MAX_NOTES,))
    for row in rows:
        try:
            url = urlsplit(row["url"])
            if url.scheme not in ("http","https") or not url.hostname or url.username or url.password:
                continue
        except ValueError:
            continue
        body = row["text"].partition("\n\n")[2]
        digest = hashlib.sha256(body.encode()).hexdigest()
        if not body or digest != row["digest"] or digest in digests or len(body)>12000:
            continue
        digests.add(digest)
        hosts.add(url.hostname)
        seen = set()
        # Do not strip arbitrary quotes, prefixes, or punctuation: they can
        # change the interpretation of a sentence.
        for sentence in re.split(r"(?<=[.!?])\s+|\n+",body):
            if count >= MAX_SENTENCES:
                break
            count += 1
            sentence = sentence.strip()
            match = CLAIM.fullmatch(language.norm(sentence[:-1])) if sentence.endswith(".") else None
            if not match:
                continue
            key = claim_key(match)
            if key in seen:
                continue
            seen.add(key)
            groups[key].append({"note":row["id"],"kind":"page","title":row["title"],
                                "url":row["url"],"digest":digest,"retrieved":row["retrieved"],
                                "excerpt":sentence})
        if count >= MAX_SENTENCES:
            break
    return groups, {"pages":len(digests),"hôtes":len(hosts),"phrases":count,
                    "déclarations":len(groups),
                    "oppositions":sum((negative,s,o) in groups for rel,s,o in groups
                                      if (negative:=OPPOSITE.get(rel)))}


def answer(memory, text, mode, allowed=True):
    if not allowed or len(text)>200 or "\n" in text:
        return None
    match = QUESTION.fullmatch(language.norm(text).rstrip(" ?"))
    if not match:
        return None
    rel,s,o = claim_key(match)
    if rel not in OPPOSITE:
        return None
    try:
        with memory.connect() as conn:
            groups,_ = collect(conn)
    except (sqlite3.Error,OSError):
        return None
    positive = groups.get((rel,s,o),[])
    negative = groups.get((OPPOSITE[rel],s,o),[])
    if not positive and not negative:
        return None
    sources = []
    lines = []
    for label,items in (("Affirmation retrouvée",positive),("Négation retrouvée",negative)):
        for original in items[:2]:
            source = dict(original,id=f"S{len(sources)+1}")
            sources.append(source)
            lines.append(f"[{source['id']}] {label} : {source['excerpt']}")
    conflict = bool(positive and negative)
    lead = ("Opposition lexicale détectée dans les sources locales." if conflict else
            "Déclaration correspondante retrouvée dans les sources locales.")
    return (lead+"\n\n"+"\n".join(lines)+
            "\n\nCes extraits ne prouvent ni la vérité ni la fausseté de la proposition. "
            "Le contexte et l'indépendance des sources restent à vérifier.",
            {"acee":True,"mode":mode,"llm":False,"unknown":True,"conflict":conflict,
             "sources":sources,"memory":[],"route":"déclarations web non vérifiées",
             "model":"Mémoire locale"})


def report(store):
    state = store.get_meta("evo_state",{}) or {}
    if not state.get("curriculum_web",True):
        return {"état":"désactivé"}
    path = store.path.parent.parent / "atlas.sqlite3"
    try:
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            _,stats = collect(conn)
    except (sqlite3.Error,OSError):
        return {"état":"indisponible"}
    return dict(stats,état="extraits non vérifiés")

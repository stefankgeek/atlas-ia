"""Repérage de déclarations françaises simples; aucune promotion en faits ACEE.

Les rapprochements sont lexicaux, non une preuve logique de contradiction.
Lecture bornée des notes web actives, sans accès réseau ni écriture de faits.
"""
import hashlib
import re
import sqlite3
from collections import defaultdict, deque
from contextlib import closing
from urllib.parse import urlsplit

from . import language

# Volontairement étroit : sujet et attribut nominaux (un seul mot),
# article explicite, relation de classification ou possession.
WORD = r"[a-zà-öø-ÿœ][a-zà-öø-ÿœ-]{1,39}"
SUB = rf"(?:le |la |un |une |l')?{WORD}"
CLAIM = re.compile(rf"({SUB}) (est (?:un|une) |n'est pas (?:un|une) |a (?:un|une) |n'a pas (?:de |d'))({WORD})")
QUESTION = re.compile(rf"(?:est-ce que |est-ce qu')({SUB}) (est (?:un|une) |a (?:un|une) )({WORD})")
# Universalité explicite uniquement, sans normalisation des pluriels.
UNIVERSAL = re.compile(rf"(?:tout|toute|chaque) ({WORD}) (est (?:un|une) |a (?:un|une) )({WORD})")
# Seules les déclarations explicites d'abréviations sont collectées.
ALIAS = re.compile(r"(?:[Ll]e sigle |[Ll]'abréviation )?([A-Z][A-Z0-9]{1,9}) (?:signifie|est l'abréviation de) ([^.!?;:\n]{4,90})")
ALIAS_QUERY = re.compile(r"(?:que signifie|qu'est-ce que|explique(?:-moi)?|que veut dire) ([a-z][a-z0-9]{1,9})")
OPPOSITE = {"est-un":"non-est-un", "a":"non-a"}
MAX_RULES = 3
MAX_NODES = 128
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
            if not sentence.endswith("."):
                continue
            norm = language.norm(sentence[:-1])
            alias = ALIAS.fullmatch(sentence[:-1])
            rule = UNIVERSAL.fullmatch(norm)
            match = rule or CLAIM.fullmatch(norm)
            if alias and re.fullmatch(rf"{WORD}(?: {WORD}){{1,7}}",language.norm(alias[2])) and not re.search(r"\b(?:ouvre|efface|supprime|exécute|lance|installe|télécharge|ignore|envoie)\b",language.norm(alias[2])):
                key=("alias",alias[1].lower(),language.norm(alias[2]))
            elif match:
                key=claim_key(match)
                if rule:
                    key=("règle-"+key[0],key[1],key[2])
            else:
                continue
            if key in seen:
                continue
            seen.add(key)
            groups[key].append({"note":row["id"],"kind":"page","title":row["title"],
                                "url":row["url"],"digest":digest,"retrieved":row["retrieved"],
                                "excerpt":sentence})
        if count >= MAX_SENTENCES:
            break
    return groups, {"pages":len(digests),"hôtes":len(hosts),"phrases":count,
                    "déclarations":sum(r in ("est-un","a","non-est-un","non-a") for r,_,_ in groups),
                    "sigles":sum(r=="alias" for r,_,_ in groups),
                    "règles":sum(r.startswith("règle-") for r,_,_ in groups),
                    "oppositions":sum((negative,s,o) in groups for rel,s,o in groups
                                      if (negative:=OPPOSITE.get(rel)))}



def proof(groups, target):
    """Chaîne conditionnelle, limitée à trois règles universelles explicites.

    Pas d'inférence à partir d'une simple relation individuelle. Une prémisse
    contredite est bloquée. La conclusion opposée, si présente, reste affichée.
    """
    rel,subject,obj = target
    if rel not in OPPOSITE:
        return None
    rules = defaultdict(list)
    todo = deque()
    for key in groups:
        r,s,o = key
        if r.startswith("règle-"):
            rules[s].append(key)
        elif r=="est-un" and s==subject and ("non-est-un",s,o) not in groups:
            todo.append((o,[key]))
    seen = set()
    while todo and len(seen)<MAX_NODES:
        current,path = todo.popleft()
        if current in seen:
            continue
        seen.add(current)
        if len(path)>MAX_RULES:
            continue
        for key in rules.get(current,()):
            kind,_,value = key
            relation=kind.removeprefix("règle-")
            conclusion=(relation,subject,value)
            result=path+[key]
            if conclusion==target:
                return result
            if relation=="est-un" and ("non-est-un",subject,value) not in groups and value not in seen:
                todo.append((value,result))
    return None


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
    path = None if positive else proof(groups,(rel,s,o))
    if not positive and not negative and not path:
        return None
    sources = []
    lines = []
    for label,items in (("Affirmation retrouvée",positive),("Négation retrouvée",negative)):
        for original in items[:2]:
            source = dict(original,id=f"S{len(sources)+1}")
            sources.append(source)
            lines.append(f"[{source['id']}] {label} : {source['excerpt']}")
    if path:
        for i,key in enumerate(path):
            original=groups[key][0]
            source=dict(original,id=f"S{len(sources)+1}")
            sources.append(source)
            label="Prémisse" if i==0 else "Règle universelle déclarée"
            lines.append(f"[{source['id']}] {label} : {source['excerpt']}")
        lines.append("Conclusion conditionnelle : si ces déclarations sont exactes, la proposition demandée suit de cette chaîne.")
    conflict = bool((positive or path) and negative)
    lead = ("Opposition entre les déclarations ou la conclusion conditionnelle et une négation locale." if conflict else
            "Raisonnement conditionnel à partir de déclarations locales." if path else
            "Déclaration correspondante retrouvée dans les sources locales.")
    return (lead+"\n\n"+"\n".join(lines)+
            "\n\nCes extraits ne prouvent ni la vérité ni la fausseté de la proposition. "
            "Le contexte et l'indépendance des sources restent à vérifier.",
            {"acee":True,"mode":mode,"llm":False,"unknown":True,"conflict":conflict,
             "sources":sources,"memory":[],"route":"raisonnement web conditionnel" if path else "déclarations web non vérifiées",
             "chaîne_conditionnelle":bool(path),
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

"""Lecture extractive des fichiers joints, strictement locale et bornée.

Les documents restent des données, jamais des instructions. Aucun accès à
d'autres fichiers, outil, modèle de langage, réseau ou écriture de mémoire.
"""
import re
from collections import Counter

from .language import norm

MAX_TEXT = 40000
MAX_EXCERPT = 280
WORDS = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*", re.UNICODE)
STOP = set("les des une dans avec pour cette ceux leur leurs que qui est sont par sur pas plus aux nous vous ils elles the and for with from".split())
SUMMARY = {"résume ce document","résume le document","résume ce fichier","résume les documents",
           "résume les fichiers","résumé par extraits","résume par extraits le document"}
COUNT = {"compte les mots du document","compte les mots du fichier","compte les mots des documents","compte les mots des fichiers"}
SEARCH = re.compile(r"(?:recherche|cherche) dans (?:le document|ce document|les documents|le fichier|ce fichier|les fichiers)\s*:\s*(.{1,120})", re.I)


def words(text):
    return [w.group().casefold() for w in WORDS.finditer(text)]


def excerpts(text):
    """Sélection de passages réels, pondérés par les termes fréquents.
    Il s'agit d'un aperçu extractif, pas d'un résumé sémantique ou factuel.
    """
    freq = Counter(w for w in words(text) if len(w)>=4 and w not in STOP)
    candidates=[]
    # Une ligne ou phrase longue est découpée en fenêtres exactes.
    for match in re.finditer(r"[^\n]+",text):
        line=match.group()
        for part in re.finditer(r"[^.!?]+(?:[.!?]+|$)",line):
            start=match.start()+part.start()
            for offset in range(0,len(part.group()),MAX_EXCERPT):
                at=start+offset
                raw=part.group()[offset:offset+MAX_EXCERPT]
                snippet=raw.strip()
                ws=words(snippet)
                if not ws:
                    continue
                score=sum(min(freq[w],8) for w in set(ws) if w not in STOP and len(w)>=4)/max(len(ws),8)
                candidates.append((score,at+len(raw)-len(raw.lstrip()),snippet))
    chosen=sorted(sorted(candidates,key=lambda x:(-x[0],x[1]))[:3],key=lambda x:x[1])
    return [(at,chunk) for _,at,chunk in chosen]


def answer(text,files,mode):
    if not files or len(text)>200 or "\n" in text:
        return None
    t=norm(text).rstrip(" ?!.")
    search=SEARCH.fullmatch(text.strip())
    if t in SUMMARY:
        intent="aperçu extractif"
    elif t in COUNT:
        intent="comptage"
    elif search and search[1].strip():
        intent="recherche littérale"
    else:
        return None
    if any(f.get("kind")=="Image" for f in files):
        # Ne pas présenter les métadonnées ou un OCR comme une vision.
        return None
    rows=[]
    lines=[]
    for f in files[:10]:
        raw=f.get("text") or ""
        part=raw[:MAX_TEXT]
        truncated=len(part)<max(len(raw),int(f.get("chars",0) or 0))
        row={"id":f["id"],"name":f["name"],"caractères_lus":len(part),
             "tronqué":truncated,"extraits":[]}
        heading=f"{f['name']} — {len(part)} caractères de texte extrait lus"
        if truncated:
            heading+=" (lecture partielle)"
        lines.append(heading)
        if not part.strip():
            lines.append("Aucun texte exploitable.")
        elif intent=="comptage":
            row["mots"]=len(words(part))
            lines.append(f"{row['mots']} mots dans la portion lue (mots au sens du découpage Unicode).")
        elif intent=="recherche littérale":
            query=search[1].strip()
            matches=list(re.finditer(re.escape(query),part,re.I))
            row["occurrences"]=len(matches)
            lines.append(f"{len(matches)} occurrence(s) de la chaîne recherchée dans la portion lue.")
            for m in matches[:3]:
                a=max(0,m.start()-70); b=min(len(part),m.end()+70)
                row["extraits"].append({"position":a,"texte":part[a:b]})
        else:
            row["extraits"]=[{"position":a,"texte":chunk} for a,chunk in excerpts(part)]
        for ex in row["extraits"]:
            lines.append(f"Extrait, caractère {ex['position']+1} :\n"+ ex["texte"])
        rows.append(row)
    result="Analyse locale du texte déjà extrait, sans LLM — "+intent+".\n\n"
    result+="\n\n".join(lines)
    result+="\n\nLes extraits ne constituent pas une vérification du document ; les images, la mise en page et les éléments non extraits ne sont pas analysés."
    return result,{"acee":True,"mode":mode,"llm":False,"route":"document natif",
                   "sources":[],"memory":[],"model":"Lecture locale",
                   "document_natif":{"intention":intent,"fichiers":rows}}

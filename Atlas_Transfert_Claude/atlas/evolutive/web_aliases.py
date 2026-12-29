"""Recherche documentaire à partir d'abréviations explicitement déclarées.

Pas de synonymie inventée ni d'expansion automatique en cas d'ambiguïté.
Les données sont relues à chaque demande ; aucun LLM ni corpus recopié.
"""
import sqlite3

from . import language, web_claims, native_answers


def answer(memory,text,mode,allowed=True):
    if not allowed or len(text)>120 or "\n" in text:
        return None
    match=web_claims.ALIAS_QUERY.fullmatch(language.norm(text).rstrip(" ?"))
    if not match:
        return None
    acronym=match[1]
    try:
        with memory.connect() as conn:
            groups,_=web_claims.collect(conn)
        mappings=[(long,items[0]) for (kind,short,long),items in groups.items()
                  if kind=="alias" and short==acronym]
        if not mappings:
            return None
        ambiguous=len(mappings)>1
        sources=[]
        for term,source in mappings[:3]:
            sources.append(dict(source,id=f"S{len(sources)+1}",expansion=term))
        lines=[f"[{s['id']}] {s['excerpt']}" for s in sources]
        if not ambiguous:
            term=mappings[0][0]
            extra,_=native_answers.retrieve(memory,term,web_only=True)
            for original in extra:
                if len(sources)>=3:
                    break
                if any(s["digest"]==original["digest"] for s in sources):
                    continue
                source=dict(original,id=f"S{len(sources)+1}")
                sources.append(source)
                lines.append(f"[{source['id']}] {source['excerpt']}")
    except (sqlite3.Error,OSError):
        return None
    lead=("Plusieurs développements déclarés pour ce sigle : je ne peux pas choisir sans contexte."
          if ambiguous else "Développement du sigle retrouvé dans les fiches locales, non vérifié.")
    return (lead+"\n\n"+"\n\n".join(lines)+"\n\nLes correspondances sont déclarées par les pages, pas validées par Atlas.",
            {"acee":True,"mode":mode,"llm":False,"unknown":True,"conflict":False,
             "sources":sources,"memory":[],"route":"sigle documentaire","model":"Mémoire locale",
             "sigle":acronym.upper(),"ambigu":ambiguous})

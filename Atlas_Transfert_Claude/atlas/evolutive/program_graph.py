"""Composition de pipelines natifs en graphe acyclique explicite.
Pas d'exécution de code fourni, d'accès disque ou de réseau.
"""
import json
import re
from . import structured_program as sp

PREFIX=re.compile(r"^\s*(?:graphe de programme natif|native program graph)\s*:\s*",re.I)


def recognizes(text):
    return bool(PREFIX.match(text))


def compile_graph(payload):
    if type(payload) is not dict or set(payload)!={"noeuds","sortie","validation"}:
        raise ValueError("Objet avec noeuds, sortie et validation attendu.")
    nodes=payload["noeuds"]
    if type(nodes) is not list or not 1<=len(nodes)<=8:
        raise ValueError("Un à huit nœuds attendus.")
    known={"entree"}
    parsed=[]
    for node in nodes:
        if type(node) is not dict or set(node)!={"nom","source","etapes"}:
            raise ValueError("Chaque nœud contient nom, source et etapes.")
        name,src=node["nom"],node["source"]
        if type(name) is not str or not re.fullmatch(r"[a-z][a-z0-9_]{0,20}",name) or name in known or type(src) is not str or src not in known:
            raise ValueError("Nom unique et source antérieure obligatoires.")
        phases=sp.plan(node["etapes"])
        known.add(name)
        parsed.append((name,src,phases))
    out=payload["sortie"]
    if type(out) is not list or not 1<=len(out)<=8 or any(type(n) is not str or n not in known or n=="entree" for n in out) or len(set(out))!=len(out):
        raise ValueError("Sorties uniques et calculées attendues.")
    # Chaque nœud intermédiaire doit appartenir à au moins un chemin de sortie.
    needed=set(out)
    for name,src,_ in reversed(parsed):
        if name not in needed:
            raise ValueError("Nœud inutilisé.")
        needed.add(src)
    functions=[sp.build(phases).replace("def traiter(donnees):",f"def etape_{name}(donnees):",1) for name,_,phases in parsed]
    source="\n".join(functions)+"\ndef traiter(entree):\n"
    source+="    v_entree = list(entree)\n"
    source+="".join(f"    v_{name} = etape_{name}(v_{src})\n" for name,src,_ in parsed)
    source+="    return {"+", ".join(repr(n)+": v_"+n for n in out)+"}\n"
    return parsed,out,source


def interpret(parsed,out,values):
    if not sp.data(values):
        raise ValueError("Entrée invalide.")
    state={"entree":values}
    for name,src,phases in parsed:
        state[name]=sp.interpret(phases,state[src])
    return {n:state[n] for n in out}


def validate(payload):
    parsed,out,source=compile_graph(payload)
    rows=payload["validation"]
    if type(rows) is not list or not 3<=len(rows)<=16:
        raise ValueError("Trois à seize contrôles attendus.")
    seen=set()
    results=[]
    for row in rows:
        if type(row) is not list or len(row)!=2 or not sp.data(row[0]) or type(row[1]) is not dict or set(row[1])!=set(out) or any(not (sp.scalar(v) or sp.data(v)) for v in row[1].values()):
            raise ValueError("Cas [liste, objet de sorties] attendu.")
        key=json.dumps(row[0],sort_keys=True)
        if key in seen:
            raise ValueError("Contrôles dupliqués.")
        seen.add(key)
        try:
            results.append(sp.equal(interpret(parsed,out,row[0]),row[1]))
        except (ValueError,TypeError,ArithmeticError,KeyError):
            results.append(False)
    report={"correct":sum(results),"total":len(rows),"noeuds":len(parsed),"validé":False}
    if not all(results):
        return None,report
    env={"__builtins__":{"list":list,"sorted":sorted,**sp.FUN,**{k:v for k,v in sp.REDUCE.items() if k!="count"}}}
    exec(compile(source,"<atlas-graphe-natif>","exec"),env)
    for values,expected in rows:
        try:
            if not sp.equal(env["traiter"](values),expected):
                return None,report
        except (ValueError,TypeError,ArithmeticError,KeyError):
            return None,report
    report["validé"]=True
    return source,report


def answer(text,mode):
    if not recognizes(text):
        return None
    meta={"acee":True,"mode":mode,"llm":False,"route":"graphe de programme natif","unknown":True,"sources":[],"memory":[]}
    try:
        if len(text)>sp.MAX_INPUT:
            raise ValueError("Projet trop long.")
        code,report=validate(json.loads(text[PREFIX.match(text).end():]))
    except (ValueError,TypeError,RecursionError,SyntaxError) as exc:
        return "Spécification non admissible : "+str(exc),meta
    meta["graphe_programme"]=report
    if code is None:
        return "Les contrôles ont échoué ; aucun programme validé remis.",meta
    meta["unknown"]=False
    return f"Programme généré avec {report['noeuds']} étapes ; {report['correct']}/{report['total']} contrôles réussis avec deux moteurs.\n\n```python\n{code}\n```\n\nAucun fichier modifié ; aucune garantie hors des cas testés.",meta

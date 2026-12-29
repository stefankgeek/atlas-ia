"""Inférence exacte sur un petit réseau causal binaire fourni par l'utilisateur.

Les relations et probabilités sont des hypothèses explicites, pas des
causes découvertes sur Internet. Aucune action réelle n'est effectuée.
"""
from fractions import Fraction
from itertools import product
import json
import re

PREFIX=re.compile(r"^\s*(?:modèle causal natif|modele causal natif|native causal model)\s*:\s*",re.I)
MAX_N=8
MAX_TEXT=16000
IDENT=re.compile(r"[A-Za-z][A-Za-z0-9_]{0,23}")
PROB=re.compile(r"(?:[01]|[0-9]{1,4}/[1-9][0-9]{0,4}|0\.[0-9]{1,4}|1\.0{1,4})")


def probability(x):
    if type(x) is int and x in (0,1):
        return Fraction(x)
    if type(x) is not str or not PROB.fullmatch(x):
        raise ValueError("Probabilité attendue entre 0 et 1 (entier, décimal ou fraction en chaîne).")
    v=Fraction(x)
    if not 0<=v<=1:
        raise ValueError("Probabilité hors de l'intervalle [0,1].")
    return v


def validate(spec):
    if type(spec) is not dict or set(spec)!={"variables","requete","observation","intervention"}:
        raise ValueError("Champs attendus : variables, requete, observation et intervention.")
    raw=spec["variables"]
    if type(raw) is not list or not 1<=len(raw)<=MAX_N:
        raise ValueError("Une à huit variables binaires attendues.")
    original={}
    for row in raw:
        if type(row) is not dict or set(row)!={"nom","parents","p"}:
            raise ValueError("Chaque variable contient nom, parents et p.")
        name,parents,ps=row["nom"],row["parents"],row["p"]
        if type(name) is not str or not IDENT.fullmatch(name) or name in original:
            raise ValueError("Nom de variable invalide ou dupliqué.")
        if type(parents) is not list or len(parents)>3 or any(type(p) is not str or not IDENT.fullmatch(p) for p in parents) or len(set(parents))!=len(parents) or name in parents:
            raise ValueError("Au plus trois parents distincts et sans boucle directe.")
        if type(ps) is not list or len(ps)!=2**len(parents):
            raise ValueError("La table doit avoir une valeur par configuration binaire des parents.")
        original[name]=(parents,[probability(v) for v in ps])
    # Tri topologique, indépendant de l'ordre des variables de l'entrée.
    remaining=dict(original)
    ordered={}
    while remaining:
        ready=[k for k,(parents,_) in remaining.items() if all(p in ordered for p in parents)]
        if not ready:
            raise ValueError("Cycle causal ou parent inconnu.")
        for k in ready:
            ordered[k]=remaining.pop(k)
    q=spec["requete"]
    if type(q) is not str or q not in ordered:
        raise ValueError("La requête doit désigner une variable connue.")
    for key in ("observation","intervention"):
        values=spec[key]
        if type(values) is not dict or any(k not in ordered or type(v) is not int or v not in (0,1) for k,v in values.items()):
            raise ValueError("Observations et interventions : variables connues, valeurs binaires 0 ou 1.")
    return ordered,q,spec["observation"],spec["intervention"]


def infer(spec):
    graph,q,obs,do=validate(spec)
    support=joint=Fraction()
    for bits in product((0,1),repeat=len(graph)):
        state=dict(zip(graph,bits))
        if any(state[k]!=v for k,v in obs.items()) or any(state[k]!=v for k,v in do.items()):
            continue
        mass=Fraction(1)
        for k,(parents,table) in graph.items():
            if k in do:
                continue   # intervention : remplacement du mécanisme causal local
            idx=0
            for parent in parents:
                idx=2*idx+state[parent]
            p=table[idx]
            mass*=p if state[k] else 1-p
        support+=mass
        if state[q]:
            joint+=mass
    return (joint/support if support else None),support


def recognizes(text):
    return bool(PREFIX.match(text))


def answer(text,mode):
    if not recognizes(text):
        return None
    meta={"acee":True,"mode":mode,"llm":False,"route":"raisonnement causal natif 067",
          "model":"Inférence probabiliste exacte","unknown":True,"sources":[],"memory":[]}
    try:
        if len(text)>MAX_TEXT:
            raise ValueError("Modèle trop grand.")
        spec=json.loads(text[PREFIX.match(text).end():])
        value,mass=infer(spec)
    except (ValueError,TypeError,KeyError,RecursionError,OverflowError,ZeroDivisionError) as exc:
        return "Modèle causal non admissible : "+str(exc),meta
    meta["probabilite"]={"fraction":str(value) if value is not None else None,"support":str(mass)}
    if value is None:
        return "La condition a une probabilité nulle dans ce modèle ; aucune probabilité conditionnelle définie.",meta
    meta["unknown"]=False
    return (f"Probabilité exacte que {spec['requete']} = 1 : {value} ({float(value):.2%}). "
            "Résultat déduit des tables et relations fournies, sous les observations et interventions demandées. "
            "Il ne prouve pas une causalité dans le monde réel.",meta)


def benchmark(store,day):
    # Oracle analytique indépendant : marginalisation de deux états du confondeur.
    base={"variables":[{"nom":"C","parents":[],"p":["1/2"]},
                       {"nom":"X","parents":["C"],"p":["1/10","9/10"]},
                       {"nom":"Y","parents":["C"],"p":["1/5","4/5"]}],
          "requete":"Y","observation":{},"intervention":{}}
    cases=[(base,Fraction(1,2)),
           ({**base,"observation":{"X":1}},Fraction(37,50)),
           ({**base,"intervention":{"X":1}},Fraction(1,2)),
           ({**base,"observation":{"C":0}},Fraction(1,5)),
           ({**base,"observation":{"X":0},"intervention":{"X":1}},None)]
    r={"jour":day,"correct":sum(infer(a)[0]==b for a,b in cases),"total":len(cases),"llm":False,
       "type":"modèles causaux binaires synthétiques"}
    store.set_meta("causal_067_report",r)
    return r

"""Banc d'essai numérique CC idéal, basse tension, sans ngspice ni LLM.

Le solveur nodal général borné est indépendant des formules fermées
utilisées comme oracle. Aucun circuit réel ni validation de fabrication.
"""
from fractions import Fraction
import hashlib
import random
import re

N=r"([0-9]{1,6})"
PATTERNS = (
    ("diviseur",re.compile(rf"pont diviseur de {N} mv avec {N} et {N} ohms",re.I)),
    ("parallele",re.compile(rf"résistance équivalente de {N} et {N} ohms en parallèle",re.I)),
)


def parse(text):
    if len(text)>160:
        return None
    t=text.strip().rstrip(" ?.")
    for kind,rx in PATTERNS:
        m=rx.fullmatch(t)
        if m:
            vals=tuple(map(int,m.groups()))
            if all(1<=x<=100000 for x in vals) and (kind!="diviseur" or vals[0]<=12000):
                return kind,vals
    return None


def nodal(edges, fixed):
    """Résolution exacte de G V=I, résistances positives, 1..8 nœuds libres."""
    edges=list(edges)
    if not 1<=len(edges)<=24 or not fixed or any(type(r) is not int or not 1<=r<=100000 or a==b for a,b,r in edges):
        return None
    nodes=sorted({n for a,b,_ in edges for n in (a,b)}-set(fixed))
    if not 1<=len(nodes)<=8:
        return None
    n=len(nodes)
    pos={name:i for i,name in enumerate(nodes)}
    matrix=[[Fraction(0) for _ in range(n+1)] for _ in nodes]
    for a,b,r in edges:
        g=Fraction(1,r)
        for u,v in ((a,b),(b,a)):
            if u not in pos:
                continue
            i=pos[u]
            matrix[i][i]+=g
            if v in pos:
                matrix[i][pos[v]]-=g
            else:
                matrix[i][-1]+=g*fixed[v]
    # Gauss-Jordan : circuit flottant => aucune réponse.
    for i in range(n):
        pivot=next((k for k in range(i,n) if matrix[k][i]),None)
        if pivot is None:
            return None
        matrix[i],matrix[pivot]=matrix[pivot],matrix[i]
        p=matrix[i][i]
        matrix[i]=[x/p for x in matrix[i]]
        for k in range(n):
            if k!=i and matrix[k][i]:
                p=matrix[k][i]
                matrix[k]=[a-p*b for a,b in zip(matrix[k],matrix[i])]
    v={**fixed,**{name:matrix[i][-1] for i,name in enumerate(nodes)}}
    # Vérification directe des lois des nœuds, indépendamment de l'élimination.
    for node in nodes:
        current=sum((v[node]-v[b if a==node else a])/r for a,b,r in edges if node in (a,b))
        if current:
            return None
    return v


def solve(text):
    req=parse(text)
    if req is None:
        return None
    kind,vals=req
    if kind=="diviseur":
        supply,r1,r2=vals
        v=nodal([("source","sortie",r1),("sortie","masse",r2)],{"source":Fraction(supply),"masse":Fraction(0)})
        answer=v["sortie"] if v else None
        expected=Fraction(supply*r2,r1+r2)
        unit="mV"
    else:
        r1,r2=vals
        # Applique 1 V à l'ensemble des branches via une résistance de référence
        # 1 ohm ; le courant traversant cette résistance donne R équivalente.
        v=nodal([("source","sortie",1),("sortie","masse",r1),("sortie","masse",r2)],{"source":Fraction(1),"masse":Fraction(0)})
        answer=v["sortie"]/(1-v["sortie"]) if v and v["sortie"]!=1 else None
        expected=Fraction(r1*r2,r1+r2)
        unit="ohms"
    return (answer,unit,kind) if answer==expected else None


def benchmark(acee, day):
    rng=random.Random(6605)
    items=[]
    for _ in range(24):
        r1,r2=rng.randint(10,10000),rng.randint(10,10000)
        supply=rng.randint(1,12000)
        items.extend([
            (f"Pont diviseur de {supply} mV avec {r1} et {r2} ohms",Fraction(supply*r2,r1+r2)),
            (f"Résistance équivalente de {r1} et {r2} ohms en parallèle",Fraction(r1*r2,r1+r2))])
    correct=answered=0
    for q,value in items:
        r=acee.solve(q)
        answered+=r["value"] is not None
        correct+=r["kind"]=="circuit_skill" and r["value"]==value
    result={"jour":day,"correct":correct,"réponses":answered,"total":len(items),
            "empreinte":hashlib.sha256(repr(items).encode()).hexdigest(),"llm":False}
    acee.store.set_meta("benchmark_circuit_natif",result)
    return result

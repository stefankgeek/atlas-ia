"""Contrôle natif indépendant pour le nouveau domaine des procédures.
Le jeu est réservé dès son introduction et jamais utilisé pour sélectionner
un réseau, une stratégie ou une matière. Ne mesure pas une intelligence générale.
"""
import hashlib
from functools import lru_cache

from . import exercises, recipes


@lru_cache(maxsize=5)
def challenge(level):
    seen=set().union(*(exercises.sealed(recipes.DOMAIN,n)[1] for n in range(1,exercises.max_level(recipes.DOMAIN)+1)))
    items=[]
    for i in range(1000):
        x=exercises.make(recipes.DOMAIN,level,exercises.SEALED_BASE+100000+i)
        h=exercises.digest(x["question"])
        if h in seen:
            continue
        seen.add(h); items.append(x)
        if len(items)==50:
            break
    return tuple(items)


def all_hashes():
    return set().union(*(hashes(n) for n in range(1,exercises.max_level(recipes.DOMAIN)+1)))

def hashes(level):
    return {exercises.digest(x["question"]) for x in challenge(level)}


def run(acee, day):
    level=acee.competence(recipes.DOMAIN)["level"]
    items=challenge(level)
    correct=answered=0
    for x in items:
        r=acee.solve(x["question"])
        v=r.get("value")
        answered+=v is not None
        correct+=str(v)==x["answer"]
    seal=hashlib.sha256("|".join(x["question"]+"="+x["answer"] for x in items).encode()).hexdigest()
    result={"jour":day,"domaine":recipes.DOMAIN,"niveau":level,"empreinte":seal,"correct":correct,"réponses":answered,"total":len(items),"llm":False}
    acee.store.set_meta("benchmark_natif",result)
    return result

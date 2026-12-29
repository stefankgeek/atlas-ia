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


def run_language(acee, day):
    """Évaluation de compréhension FORMELLE : formulations distinctes des exercices
    ACEE et oracle indépendant, sans appel au professeur ni mise à jour des poids.
    Le score ne mesure pas une compréhension générale de la langue.
    """
    import random
    rng = random.Random(66127)
    items = []
    for _ in range(12):
        a,b = rng.randint(2, 100), rng.randint(2, 100)
        items.extend([
            (f"Combien de secondes pour transférer {a*b} Mo à {b} Mo/s ?", a, "secondes"),
            (f"Combien de Mo pour stocker {a} fichiers de {b} Mo chacun ?", a*b, "Mo"),
            (f"Quelle énergie en joules pour {a} W pendant {b} secondes ?", a*b, "joules"),
            (f"Quelle tension en mV avec {a} ohms et {b} mA ?", a*b, "mV"),
        ])
    for _ in range(6):
        a,b,c,d = (rng.randint(2, 50) for _ in range(4))
        rate = rng.choice((2,4,5,8,10,20,25,40,50,100))
        items.extend([
            (f"Combien de millisecondes pour transférer {a} fichiers de {b} Mo à {rate} Mo/s ?", a*b*1000//rate, "ms"),
            (f"Quelle tension en mV pour deux résistances en série de {a} et {b} ohms avec {c} mA ?", (a+b)*c, "mV"),
            (f"Quelle puissance en uW pour deux résistances en série de {a} et {b} ohms avec {c} mA ?", (a+b)*c*c, "uW"),
            (f"Quelle énergie en µJ pour deux résistances en série de {a} et {b} ohms avec {c} mA pendant {d} secondes ?", (a+b)*c*c*d, "uJ"),
        ])
    # Demandes hors grammaire : distinguer une abstention d'une bonne réponse.
    unknown = ["Explique la théorie des champs", "Quel est mon mot de passe ?",
               "Écris un roman", "Comment régler mon routeur ?", "Décris le futur",
               "Combien de Mo pour stocker des fichiers de taille inconnue ?",
               "Quelle tension en mV avec une résistance inconnue ?", "Définis le bonheur"]
    correct = answered = abstentions = 0
    for q, value, unit in items:
        r = acee.solve(q, context_only=True, open_world=True, use_memory_rules=False)
        answered += r["value"] is not None
        correct += r["domain"] in ("calculs techniques", recipes.DOMAIN) and r["value"] == value and r["text"].endswith(f" {unit}.")
    for q in unknown:
        r = acee.solve(q, context_only=True, open_world=True, use_memory_rules=False)
        abstentions += r["value"] is None
    seal = hashlib.sha256(repr((items,unknown)).encode()).hexdigest()
    result = {"jour":day,"empreinte":seal,"correct":correct,"réponses":answered,"total":len(items),
              "abstentions":abstentions,"hors_scope":len(unknown),"llm":False}
    acee.store.set_meta("benchmark_langage_natif",result)
    return result

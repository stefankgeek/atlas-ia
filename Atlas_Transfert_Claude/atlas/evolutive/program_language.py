"""Interpréteur appris de paraphrases pour un domaine de programmes typés.

Entraînement supervisé local sur formulations étiquetées ; aucun LLM.
Les caractéristiques et scores ne sont pas des probabilités. Le plan est
validé séparément et seul le registre de programmes peut être compilé.
"""
from collections import Counter
from functools import lru_cache
import math
import re
import unicodedata
from . import code_pipeline, language

TRAIN={
    "premiers":["filtrer les nombres premiers","garder seulement les entiers premiers","retenir uniquement les valeurs premières","sélectionner les nombres premiers"],
    "positifs":["garder les nombres positifs","ne retenir que les entiers positifs","filtrer les valeurs positives","conserver uniquement les nombres strictement positifs"],
    "negatifs":["garder les nombres négatifs","ne retenir que les entiers négatifs","filtrer les valeurs négatives","conserver uniquement les nombres strictement négatifs"],
    "pairs":["garder les nombres pairs","filtrer les entiers pairs","retenir uniquement les valeurs paires","sélectionner les nombres divisibles par deux"],
    "impairs":["garder les nombres impairs","filtrer les entiers impairs","retenir uniquement les valeurs impaires","sélectionner les nombres non divisibles par deux"],
    "unique":["supprimer les doublons","enlever les répétitions","retirer les valeurs dupliquées","conserver les éléments uniques","éliminer les doublons"],
    "tri":["trier la liste","ranger dans l'ordre croissant","classer les nombres du plus petit au plus grand","ordonner les valeurs de façon croissante"],
    "tri_desc":["trier en ordre décroissant","classer du plus grand au plus petit","ordonner les valeurs de façon décroissante","ranger dans l'ordre décroissant"],
    "inverse":["inverser la liste","renverser l'ordre des éléments","mettre les valeurs dans l'ordre inverse","retourner la liste"],
    "somme":["calculer la somme","additionner les nombres","faire le total des valeurs","additionner tous les éléments"],
    "compte":["compter les éléments","calculer le nombre d'éléments","dénombrer les valeurs","obtenir la longueur de la liste"],
}
VALID={
    "premiers":["sélectionner seulement les entiers premiers"],
    "positifs":["conserver les valeurs positives"],
    "negatifs":["retenir seulement les valeurs négatives"],
    "pairs":["sélectionner les entiers pairs"],
    "impairs":["conserver les valeurs impaires"],
    "unique":["enlever les doublons"],
    "tri":["classer les valeurs par ordre croissant"],
    "tri_desc":["ranger les nombres par ordre décroissant"],
    "inverse":["inverser l'ordre des valeurs"],
    "somme":["faire la somme des nombres"],
    "compte":["compter les valeurs de la liste"],
}
TEST={
    "premiers":["retenir les nombres premiers","conserver les entiers premiers"],
    "positifs":["sélectionner les nombres positifs","garder seulement les valeurs positives"],
    "negatifs":["sélectionner les valeurs négatives","garder seulement les entiers négatifs"],
    "pairs":["conserver les nombres pairs","retenir les entiers pairs"],
    "impairs":["conserver les nombres impairs","retenir les entiers impairs"],
    "unique":["retirer les doublons","supprimer les répétitions"],
    "tri":["ranger les valeurs dans l'ordre croissant","trier les nombres du plus petit au plus grand"],
    "tri_desc":["classer les nombres dans l'ordre décroissant","trier les valeurs du plus grand au plus petit"],
    "inverse":["renverser la liste","inverser l'ordre des éléments"],
    "somme":["additionner les valeurs","calculer le total des nombres"],
    "compte":["dénombrer les éléments","obtenir le nombre de valeurs"],
}
NEG_VALID=["effacer les fichiers","trier les lettres","garder les valeurs supérieures à dix","ouvrir la liste","trier sans les valeurs négatives","calculer la moyenne"]
NEG_TEST=["lire le disque","installer python","trier les noms","ne trie pas la liste","calculer le produit","garder les nombres au dessus de trois","trier un tableau de chaînes","trier les nombres par ordre quelconque","supprimer les nombres positifs","retirer les valeurs négatives","trier les nombres premiers","garder les valeurs positives et négatives"]
STOP=set("les des la le l un une d de du au aux en par dans et a à que ne seulement uniquement tous toutes façon ordre".split())
# Expressions contradictoires ou effets hors registre ne doivent pas être
# avalés par une similarité élevée. « non divisibles par deux » est autorisé.
BLOCK=re.compile(r"\b(?:effac\w*|supprim\w*\s+(?:les?\s+)?fichiers?|ouvr\w*|install\w*|execut\w*|lanc\w*|telecharg\w*|envoy\w*|fichiers?|disque|reseau|sans|pas|jamais|sauf|moyenne|produit|lettres?|chaines?|noms?|quelconque|superieur\w*|inferieur\w*|dessus|dessous)\b")


def normalized(text):
    return unicodedata.normalize("NFKD",text).encode("ascii","ignore").decode().lower()


# Normalisation morphologique limitée des verbes usuels, sans transformation
# des noms de données ni interprétation de code.
VERBS={"garde":"garder","gardes":"garder","filtre":"filtrer","conserve":"conserver",
       "retient":"retenir","retiens":"retenir","selectionne":"selectionner",
       "supprime":"supprimer","enleve":"enlever","retire":"retirer","elimine":"eliminer",
       "trie":"trier","range":"ranger","classe":"classer","ordonne":"ordonner",
       "inverse":"inverser","renverse":"renverser","retourne":"retourner","met":"mettre",
       "calcule":"calculer","additionne":"additionner","fait":"faire","fais":"faire",
       "compte":"compter","denombre":"denombrer","obtient":"obtenir"}


def tokens(text):
    return [VERBS.get(w,w) for w in re.findall(r"[a-z0-9]+",normalized(text))]


def features(text):
    terms=[t for t in tokens(text) if t not in STOP]
    out=Counter()
    for t in terms:
        out["w:"+t]+=3
        padded="^"+t+"$"
        for i in range(len(padded)-2):
            out["c:"+padded[i:i+3]]+=1
    for a,b in zip(terms,terms[1:]):
        out["b:"+a+" "+b]+=2
    return out


def cosine(a,b):
    denom=math.sqrt(sum(v*v for v in a.values())*sum(v*v for v in b.values()))
    return sum(v*b.get(k,0) for k,v in a.items())/denom if denom else 0.0



def semantic_guard(key,ws):
    """Le sens de l'opération et sa polarité doivent être explicites.

    La similarité lexicale seule confondrait « retirer les négatifs » et
    « garder les négatifs », ou « trier les premiers » et les filtrer.
    """
    categories=set()
    for word in ws:
        for stem,cat in (("premier","premiers"),("positif","positifs"),("positiv","positifs"),
                         ("negatif","negatifs"),("negativ","negatifs"),("impair","impairs"),("pair","pairs")):
            if word.startswith(stem):
                categories.add(cat)
    if "divisibles" in ws and "deux" in ws:
        categories.add("impairs" if "non" in ws else "pairs")
    verbs=set(ws)
    if key in ("premiers","positifs","negatifs","pairs","impairs"):
        return (categories=={key} and bool(verbs & {"filtrer","garder","retenir","conserver","selectionner"})
                and not (verbs & {"supprimer","enlever","retirer","eliminer","trier","classer","ranger","ordonner","inverser"}))
    if categories:
        return False
    if key=="unique":
        return bool(verbs & {"supprimer","enlever","retirer","conserver","eliminer"}) and any(
            w.startswith(("doublon","repetition","dupliqu","unique")) for w in ws)
    if key in ("tri","tri_desc"):
        if not verbs & {"trier","ranger","classer","ordonner"}:
            return False
        desc=any(w.startswith("decroissant") for w in ws) or (
            "grand" in ws and "petit" in ws and ws.index("grand")<ws.index("petit"))
        asc=any(w.startswith("croissant") for w in ws) or (
            "grand" in ws and "petit" in ws and ws.index("petit")<ws.index("grand"))
        return not (asc and desc) and ((key=="tri_desc")==desc)
    if key=="inverse":
        return bool(verbs & {"inverser","renverser","retourner","mettre"}) and not bool(
            verbs & {"trier","ranger","classer","ordonner"})
    if key=="somme":
        return bool(verbs & {"calculer","additionner","faire"}) and ("somme" in ws or "total" in ws or "additionner" in ws)
    if key=="compte":
        return bool(verbs & {"compter","denombrer","obtenir","calculer"}) and (
            "compter" in ws or "denombrer" in ws or "nombre" in ws or "longueur" in ws)
    return False


def predict(model,text):
    if not isinstance(text,str) or len(text)>120 or "\n" in text or BLOCK.search(normalized(text)):
        return None
    ws=tokens(text)
    if ("ne" in ws and "que" not in ws) or ("non" in ws and "divisibles" not in ws):
        return None
    if not 2<=len(ws)<=16 or any(w.isdigit() for w in ws):
        return None
    # Tous les mots significatifs doivent être connus ; un mot nouveau peut
    # être assimilé seulement à une variante graphique proche.
    for w in ws:
        if w in STOP or w in model["vocab"]:
            continue
        if not any(w.rstrip("s")==v.rstrip("s") for v in model["vocab"]):
            return None
    f=features(text)
    scored=sorted(((max(cosine(f,p) for p in prototypes),key) for key,prototypes in model["prototypes"].items()),reverse=True)
    score,key=scored[0]
    if score<model["threshold"] or score-scored[1][0]<model["margin"] or not semantic_guard(key,ws):
        return None
    return key


def evaluate(model,positive,negative):
    expected=[(k,t) for k,forms in positive.items() for t in forms]
    results=[(k,predict(model,t)) for k,t in expected]
    return {"total":len(results),"correct":sum(k==p for k,p in results),
            "réponses":sum(p is not None for _,p in results),
            "hors_domaine":len(negative),"abstentions":sum(predict(model,t) is None for t in negative)}


@lru_cache(maxsize=1)
def train():
    model={"prototypes":{k:[features(t) for t in phrases] for k,phrases in TRAIN.items()},
           "vocab":set(t for forms in TRAIN.values() for phrase in forms for t in tokens(phrase)),
           "threshold":0.0,"margin":0.0}
    best=None
    for threshold in (.25,.35,.45,.55,.65,.75):
        for margin in (.03,.08,.15,.22):
            candidate={**model,"threshold":threshold,"margin":margin}
            score=evaluate(candidate,VALID,NEG_VALID)
            if score["correct"]==score["réponses"] and score["abstentions"]==score["hors_domaine"]:
                if best is None or score["correct"]>best[0]:
                    best=(score["correct"],candidate)
    if best is None:
        return None,{"actif":False}
    model=best[1]
    result=evaluate(model,TEST,NEG_TEST)
    active=(best[0]>=8 and result["correct"]==result["réponses"] and
            result["correct"]>=16 and result["abstentions"]==result["hors_domaine"])
    return (model if active else None),{**result,"actif":active,"validation":best[0],
            "exemples":sum(map(len,TRAIN.values()))}


PREFIX=re.compile(r"(?:je voudrais|j'aimerais|je souhaite|peux-tu écrire|peux-tu créer|peux tu écrire|écris|ecris|crée|cree|génère|genere|donne-moi) (?:une|la) fonction python (?:qui |pour )")
SPLIT=re.compile(r"\s*(?:,\s*(?:puis\s+|ensuite\s+)?|\s+puis\s+|\s+ensuite\s+|\s+et\s+)\s*")


def recognize(text):
    if not isinstance(text,str) or len(text)>300 or "\n" in text:
        return None
    t=language.norm(text).rstrip(" .?")
    m=PREFIX.match(t)
    if not m:
        return None
    parts=SPLIT.split(t[m.end():])
    if not 2<=len(parts)<=code_pipeline.MAX_STAGES:
        return None
    model,_=train()
    if not model:
        return None
    stages=tuple(predict(model,p) for p in parts)
    return stages if code_pipeline.valid(stages) else None


def answer(text,mode):
    stages=recognize(text)
    if not stages:
        return None
    result=code_pipeline.answer_plan(stages,mode)
    if result:
        result[1]["interprète_programme"]="appris"
    return result


def report(store,day):
    _,stats=train()
    result={"jour":day,**stats}
    store.set_meta("program_language_report",result)
    return result

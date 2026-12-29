"""Interpréteur entraînable de questions documentaires, sans LLM ni dépendance GPU.

Apprentissage discriminant d'une intention et d'un segment sujet à partir de
questions construites. Le modèle ne génère ni fait, ni commande, ni réponse.
Seule la recherche documentaire vivante peut ensuite fournir un extrait.
"""
from collections import Counter
import hashlib
import json
import random
import re
import unicodedata

VERSION = 1
KEY = "understanding_v1"
MAX_WORDS = 22
# Corpus initial conçu par les développeurs. Les sujets et cadres de l'examen
# sont séparés du corpus d'entraînement ; les résultats ne prouvent pas le langage général.
TRAIN = {
    "définition": ["je voudrais une définition de {x}", "donne une définition de {x}", "peux tu définir {x}", "que signifie {x}", "quelle est la définition de {x}", "j aimerais comprendre ce que signifie {x}"],
    "explication": ["je voudrais comprendre {x}", "j aimerais comprendre {x}", "aide moi à comprendre {x}", "peux tu m expliquer {x}", "je souhaite comprendre {x}", "explique moi le principe de {x}"],
    "fonction": ["quel est le rôle de {x}", "à quoi correspond {x}", "quelle est la fonction de {x}", "je veux connaître le rôle de {x}", "quel est l usage de {x}", "à quoi sert {x}"],
}
TOPICS = ["réseau neuronal", "python", "circuit électrique", "photosynthèse", "langage informatique", "gestion des fichiers", "mémoire vive", "tension", "moteur électrique", "base de données", "énergie solaire", "propagation des ondes"]
NEGATIVE = ["supprime {x}", "installe {x}", "écris un programme pour {x}", "ouvre {x}", "exécute {x}", "modifie {x}", "traduis {x}", "télécharge {x}", "bonjour", "merci", "quel temps fait il", "envoie {x}", "je ne veux pas comprendre {x}", "ne me parle pas de {x}", "cherche puis efface {x}"]
VALIDATION = {
    "définition": ["je voudrais connaître la définition de {x}", "quelle définition donner à {x}"],
    "explication": ["j aimerais mieux comprendre {x}", "peux tu expliquer le principe de {x}"],
    "fonction": ["quelle est l utilité de {x}", "je voudrais connaître le rôle de {x}"],
}
VALIDATION_TOPICS = ["régulateur linéaire", "archivage", "structure atomique", "filtre passe bas", "quadrature"]
VALIDATION_NEG = ["efface {x}", "crée un fichier sur {x}", "ne définis pas {x}", "je veux supprimer {x}", "lance {x}", "bonjour atlas", "déplace {x}"]
TEST = {
    "définition": ["je souhaite une définition de {x}", "quelle est la définition précise de {x}"],
    "explication": ["je veux comprendre {x}", "aide moi à mieux comprendre {x}"],
    "fonction": ["je souhaite connaître le rôle de {x}", "quelle est la véritable fonction de {x}"],
}
TEST_TOPICS = ["pression atmosphérique","batterie","réaction chimique","réseau de neurones","microscope"]
TEST_NEG = ["répare {x}","je ne souhaite pas de définition de {x}","fabrique {x}","change {x}","comment vas tu","je veux commander {x}"]
# Aucun traitement d'ordres, même si le modèle se trompe.
BLOCK = re.compile(r"\b(?:efface|supprime|delete|rm|execute|lance|installe|telecharge|envoie|modifie|ouvre|deplace|ecris|cree|traduis|ignore|mot de passe|password|token|secret|repare|fabrique|change|commande|commander|ne|pas)\b")


def normalized(text):
    return unicodedata.normalize("NFKD", text).encode("ascii","ignore").decode().lower()


def tokens(text):
    return re.findall(r"[a-z0-9]+", normalized(text))


def sample(templates, topics, negatives):
    """Les labels sont construits sans professeur, et le segment est exact."""
    rows = []
    for intent, forms in templates.items():
        for form in forms:
            left,right = form.split("{x}")
            for topic in topics:
                a,b,c = tokens(left),tokens(topic),tokens(right)
                if b and len(a+b+c)<=MAX_WORDS:
                    rows.append((a+b+c,(intent,len(a),len(a+b))))
    for form in negatives:
        for topic in topics if "{x}" in form else [""]:
            rows.append((tokens(form.format(x=topic)),None))
    return rows


def features(words, start, end):
    """Caractéristiques du cadre autour du sujet, indépendantes du sujet lui-même."""
    left,right=words[:start],words[end:]
    f=["bias", "start:"+str(start), "end:"+str(len(right)), "left:"+ " ".join(left[-2:]),
       "right:"+ " ".join(right[:2]), "frame:"+ " ".join(left)+"|"+ " ".join(right)]
    f += ["l:"+w for w in left] + ["r:"+w for w in right]
    f += ["lb:"+a+" "+b for a,b in zip(left,left[1:])] + ["rb:"+a+" "+b for a,b in zip(right,right[1:])]
    f += ["first:"+left[0]] if left else []
    f += ["neighbor:"+left[-1]] if left else []
    f += ["length:"+str(min(end-start,5))]
    return f


def candidates(words):
    # La demande doit avoir au moins un marqueur de cadre avant le sujet.
    for a in range(1,len(words)):
        for b in range(a+1,min(len(words),a+8)+1):
            yield a,b,features(words,a,b)


def prediction(weights, words):
    best,score,second = None,0,0
    for a,b,fs in candidates(words):
        for intent,ww in weights.items():
            value=sum(ww.get(f,0) for f in fs)
            if value>score:
                second,score,best=score,value,(intent,a,b)
            elif value>second:
                second=value
    return best,score,score-second


def fit(rows, stop=None):
    weights={k:Counter() for k in TRAIN}
    order=list(rows)
    rng=random.Random(6604)
    for _ in range(10):
        rng.shuffle(order)
        for i,(words,label) in enumerate(order):
            if stop and i%32==0 and stop():
                return None
            pred,_,_=prediction(weights,words)
            if pred==label:
                continue
            if pred:
                k,a,b=pred
                weights[k].subtract(features(words,a,b))
            if label:
                k,a,b=label
                weights[k].update(features(words,a,b))
    return {k:{f:v for f,v in w.items() if v} for k,w in weights.items()}


def interpret(model, text):
    if not model or model.get("version")!=VERSION or not model.get("active") or len(text)>300 or "\n" in text:
        return None
    if BLOCK.search(normalized(text)):
        return None
    words=tokens(text)
    if not 3<=len(words)<=MAX_WORDS:
        return None
    p,score,margin=prediction(model["weights"],words)
    if not p or score<model["threshold"] or margin<model["margin"]:
        return None
    k,a,b=p
    # Préserver l'orthographe originale du sujet (notamment les accents).
    parts=list(re.finditer(r"[^\W_]+",text,re.UNICODE))
    if len(parts)!=len(words) or [normalized(x.group()) for x in parts]!=words:
        return None
    return {"intention":k,"sujet":text[parts[a].start():parts[b-1].end()],"score":score,"marge":margin}


def evaluate(model, rows):
    total=correct=answered=unknown=abstentions=0
    for words,label in rows:
        result=interpret(model," ".join(words))
        if label:
            total+=1
            if result:
                answered+=1
                k,a,b=label
                correct+=result["intention"]==k and result["sujet"]==" ".join(words[a:b])
        else:
            unknown+=1
            abstentions+=result is None
    return {"total":total,"correct":correct,"réponses":answered,"hors_domaine":unknown,"abstentions":abstentions}


def public_topics(store):
    """Titres de pages publiques actives, pas les conversations ni les réponses.
    Le titre sert uniquement de sujet d'exercice, jamais d'instruction ou de vérité."""
    from contextlib import closing
    import sqlite3
    if not (store.get_meta("evo_state",{}) or {}).get("curriculum_web",True):
        return []
    db=store.path.parent.parent/"atlas.sqlite3"
    if not db.is_file():
        return []
    out=[]
    try:
        with closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=1)) as c:
            for title,body,digest in c.execute("SELECT n.title,n.text,l.digest FROM notes n JOIN learned l ON l.note=n.id WHERE n.off=0 AND n.kind='web automatique' ORDER BY l.retrieved DESC LIMIT 48"):
                if hashlib.sha256(body.split("\n\n",1)[-1].encode()).hexdigest()!=digest:
                    continue
                title=re.sub(r"^Web\s*:\s*","",title)
                w=tokens(title)
                if 1<=len(w)<=6 and not BLOCK.search(normalized(title)) and not any(t in title for t in (":","/","@","\n")):
                    out.append(" ".join(w))
    except sqlite3.Error:
        pass
    return sorted(set(out))[:24]


def eligible_topics(store):
    reserved={tuple(tokens(t)) for t in TEST_TOPICS+VALIDATION_TOPICS}
    return [t for t in public_topics(store) if tuple(tokens(t)) not in reserved]


def fingerprint(topics):
    return hashlib.sha256(json.dumps(topics,ensure_ascii=False).encode()).hexdigest()


def build(topics, stop=None):
    rows=sample(TRAIN,TOPICS+topics,NEGATIVE)
    weights=fit(rows,stop)
    if weights is None or (stop and stop()):
        return None
    validation=sample(VALIDATION,VALIDATION_TOPICS,VALIDATION_NEG)
    model={"version":VERSION,"weights":weights,"active":True,"threshold":4,"margin":2}
    best=-1
    for threshold in (1,2,3,4,5):
        for margin in (1,2,3):
            candidate={**model,"threshold":threshold,"margin":margin}
            v=evaluate(candidate,validation)
            if v["correct"]==v["réponses"] and v["abstentions"]==v["hors_domaine"] and v["correct"]>best:
                model,best=candidate,v["correct"]
    exam=sample(TEST,TEST_TOPICS,TEST_NEG)
    score=evaluate(model,exam)
    model["active"]=(best>=len(VALIDATION_TOPICS)*2 and score["correct"]==score["réponses"]
                     and score["correct"]>=score["total"]//3 and score["abstentions"]==score["hors_domaine"])
    model["corpus"]=fingerprint(topics)
    report={**score,"exemples":len(rows),"sujets_web":len(topics),"candidat_validé":model["active"],
            "validation_correct":best,"empreinte":hashlib.sha256(json.dumps(exam,ensure_ascii=False).encode()).hexdigest()}
    return model,report


def train(store, day, stop=None):
    topics=eligible_topics(store)
    seed=store.get_meta(KEY+"_seed")
    if not seed or seed.get("version")!=VERSION or not seed.get("active"):
        result=build([],stop)
        if result is None:
            return None
        seed,seed_report=result
        if stop and stop():
            return None
        store.set_meta(KEY+"_seed",seed)
    result=build(topics,stop)
    if result is None or (stop and stop()):
        return None
    model,report=result
    # Une source modifiée/supprimée ne laisse pas un candidat obsolète actif.
    # Le modèle de départ, sans corpus local, reste disponible.
    store.set_meta(KEY,model)
    report.update(jour=day,actif=bool(model["active"] or seed.get("active")),repli_initial=not model["active"] and bool(seed.get("active")))
    store.set_meta("understanding_report",report)
    return report


def active_model(store):
    model=store.get_meta(KEY)
    if model and model.get("version")==VERSION and model.get("active") and model.get("corpus")==fingerprint(eligible_topics(store)):
        return model
    return store.get_meta(KEY+"_seed")

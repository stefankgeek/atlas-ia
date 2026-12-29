"""Savoir-faire natifs réutilisables dans la bibliothèque de skills existante.

Commande explicite du propriétaire uniquement ; données numériques bornées.
Le SKILL.md ne contient pas de code exécutable. À chaque utilisation la
fonction est reconstruite par la synthèse typée et ses exemples réservés
sont vérifiés. Un skill arrêté, supprimé ou altéré ne s'exécute pas.
"""
import json
import re
from . import synthesis

LEARN=re.compile(r"^\s*(?:mémorise un savoir-faire natif|memorise un savoir-faire natif|save native skill)\s*:\s*",re.I)
USE=re.compile(r"^\s*(?:utilise un savoir-faire natif|use native skill)\s*:\s*",re.I)
NAME=re.compile(r"[a-z0-9][a-z0-9-]{0,40}")
CATEGORY="Savoir-faire natif vérifié"
MARKER="ATLAS-NATIF-067\n"


def recognizes(text):
    return bool(LEARN.match(text) or USE.match(text))


def skill_name(name):
    if type(name) is not str or not NAME.fullmatch(name):
        raise ValueError("Nom attendu : minuscules, chiffres et tirets.")
    return "natif-"+name


def verify(payload):
    train,validation,types=synthesis.parse(payload)
    # Les exemples restent numériques ; aucune chaîne privée ou consigne
    # destinée au LLM ne se retrouve dans le fichier de bibliothèque.
    if any(t is not int for t in types[0]) or types[1] not in (int,bool):
        raise ValueError("Ce type de savoir-faire accepte des entrées entières et une sortie entière ou booléenne.")
    code,report=synthesis.synthesize(payload)
    if not code:
        raise ValueError("La synthèse n'a pas passé les contrôles réservés ; aucun skill validé.")
    return code,report,types


def answer(library,text,mode,allowed=True):
    if not recognizes(text):
        return None
    meta={"acee":True,"mode":mode,"llm":False,"route":"savoir-faire natif 067",
          "model":"Bibliothèque native Atlas","unknown":True,"sources":[],"memory":[]}
    if not allowed or library is None:
        return "Les savoir-faire conservés ne sont pas accessibles sans mémoire autorisée.",meta
    try:
        if len(text)>synthesis.MAX_TEXT:
            raise ValueError("Demande trop longue.")
        learn=LEARN.match(text)
        payload=json.loads(text[(learn or USE.match(text)).end():])
        if type(payload) is not dict:
            raise ValueError("Objet JSON attendu.")
        name=skill_name(payload.get("nom"))
        if learn:
            if set(payload)!={"nom","entrainement","validation"}:
                raise ValueError("Champs attendus : nom, entrainement, validation.")
            data={k:payload[k] for k in ("entrainement","validation")}
            _,report,_=verify(data)
            # API existante : pas d'écrasement, le skill reste visible et
            # supprimable dans l'interface existante.
            item=library.save({"kind":"skill","name":name,"category":CATEGORY,
                         "description":"Procédure numérique native issue d'exemples et de contrôles.",
                         "body":MARKER+json.dumps(data,ensure_ascii=True,separators=(",",":"))})
            meta.update(unknown=False,skill_natif=item["id"],contrôles=report)
            return "Savoir-faire « "+name+" » enregistré dans la bibliothèque de skills après validation. Aucun modèle de langage appelé.",meta
        if set(payload)!={"nom","entrees"} or type(payload["entrees"]) is not list:
            raise ValueError("Champs attendus : nom et entrees.")
        item=library.get("user:skill:"+name)
        if not item["enabled"] or item["category"]!=CATEGORY or not item["body"].startswith(MARKER):
            raise ValueError("Savoir-faire absent, désactivé ou format non admissible.")
        raw=item["body"][len(MARKER):].strip()
        if len(raw)>synthesis.MAX_TEXT:
            raise ValueError("Savoir-faire trop grand.")
        code,report,types=verify(json.loads(raw))
        args=payload["entrees"]
        if len(args)!=len(types[0]) or any(not synthesis.bounded(a,t) for a,t in zip(args,types[0])):
            raise ValueError("Entrées incompatibles avec les types vérifiés.")
        # Seul le code tout juste produit par la grammaire interne est
        # compilé ; le texte du SKILL.md n'est jamais exécuté.
        env={"__builtins__":{"abs":abs,"min":min,"max":max,"len":len}}
        exec(compile(code,"<savoir-faire-natif>","exec"),env)
        result=env["fonction"](*args)
        if not synthesis.bounded(result,types[1]):
            raise ValueError("Résultat hors limites.")
        meta.update(unknown=False,skill_natif=item["id"],contrôles=report,valeur=result)
        return ("Résultat du savoir-faire natif « "+name+" » : "+json.dumps(result,ensure_ascii=False)+
                ". Les anciens exemples réservés ont été revérifiés ; la généralisation à cette entrée n'est pas une preuve indépendante."),meta
    except (ValueError,TypeError,KeyError,RecursionError,ArithmeticError,OSError) as exc:
        return "Savoir-faire non utilisable : "+str(exc),meta

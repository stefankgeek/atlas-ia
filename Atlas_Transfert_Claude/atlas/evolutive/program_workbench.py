"""Révision et essai de programmes natifs dans la même conversation.

La mémoire ne contient qu'un plan de primitives, jamais du code à exécuter.
Les essais ne lancent ni projet utilisateur, ni fichier, ni commande système.
"""
import json
import re
import sqlite3

from . import code_pipeline, language, program_language

APPEND=re.compile(r"(?:ajoute(?: ensuite)?|et ensuite|puis) (.{2,120})")
TEST=re.compile(r"(?:teste|essaie) (?:ce|le) programme (?:sur|avec) (\[.*\])",re.I)
REMOVE={"retire la dernière étape","supprime la dernière étape","enlève la dernière étape"}
ROUTES={"composition Python native","test de programme natif"}


def previous(memory,chat):
    if chat<=0:
        return None
    try:
        with memory.connect() as c:
            row=c.execute("SELECT id,role,metadata FROM messages WHERE chat=? ORDER BY id DESC LIMIT 1",(chat,)).fetchone()
        if not row or row["role"]!="assistant":
            return None
        meta=json.loads(row["metadata"])
        if meta.get("route") not in ROUTES or meta.get("llm") is not False or meta.get("unknown"):
            return None
        plan=meta.get("composition_python",{}).get("étapes")
        if not isinstance(plan,list) or not all(isinstance(s,str) for s in plan) or not code_pipeline.valid(plan):
            return None
        variant=meta.get("composition_python",{}).get("variante","base")
        if variant not in code_pipeline.VARIANTS:
            return None
        return tuple(plan),row["id"],variant
    except (sqlite3.Error,OSError,ValueError,TypeError,AttributeError):
        return None


def run_case(stages,values,variant="base"):
    if not code_pipeline.valid(stages) or not isinstance(values,list) or len(values)>100:
        return None
    if any(type(x) is not int or abs(x)>10000 for x in values):
        return None
    original=values[:]
    env={"__builtins__":{"any":any,"isinstance":isinstance,"int":int,"ValueError":ValueError,
                         "range":range,"abs":abs,"list":list,"len":len,"set":set}}
    try:
        exec(compile(code_pipeline.build(stages,variant),"<atlas-essai>","exec"),env)
        actual=env["traiter"](values)
        expected=code_pipeline.oracle(stages,original)
        if values!=original or type(actual) is not type(expected) or actual!=expected:
            return None
        return actual
    except Exception:
        return None


def answer(memory,chat,text,mode,allowed=True):
    if not allowed or not isinstance(text,str) or len(text)>1200 or "\n" in text:
        return None
    normalized=language.norm(text).rstrip(" ?.")
    add=APPEND.fullmatch(normalized)
    test=TEST.fullmatch(text.strip().rstrip(" ?."))
    remove=normalized in REMOVE
    if not add and not test and not remove:
        return None
    prev=previous(memory,chat)
    if not prev:
        return None
    plan,ident,variant=prev
    if test:
        try:
            values=json.loads(test[1])
        except (ValueError,TypeError):
            return None
        actual=run_case(plan,values,variant)
        meta={"acee":True,"mode":mode,"llm":False,"route":"test de programme natif",
              "model":"Registre Python local","composition_python":{"étapes":list(plan),"variante":variant},
              "contexte_programme":{"message":ident},"sources":[],"memory":[]}
        if actual is None:
            return ("Essai refusé ou échoué : liste d'au plus 100 entiers entre -10000 et 10000 attendue. "
                    "Atlas ne lance pas de code libre.",dict(meta,unknown=True))
        meta["essai_programme"]={"entrée":values,"résultat":actual,"oracle":True}
        return ("Essai local du programme précédent, confirmé par l'oracle indépendant.\n\n"
                "Entrée : "+json.dumps(values,ensure_ascii=False)+"\n\n"
                "Résultat : "+json.dumps(actual,ensure_ascii=False),meta)
    if add:
        stage=code_pipeline.PHRASES.get(add[1])
        if not stage:
            model,_=program_language.train()
            stage=program_language.predict(model,add[1]) if model else None
        if not stage:
            return None
        plan=plan+(stage,)
    else:
        plan=plan[:-1]
    result=code_pipeline.answer_plan(plan,mode)
    if not result:
        return ("La modification rend les étapes incompatibles : les opérations après un résultat entier "
                "ou les chaînes de moins de deux ou plus de quatre étapes ne sont pas prises en charge.",
                {"acee":True,"mode":mode,"llm":False,"unknown":True,"route":"révision de programme natif"})
    result[1]["contexte_programme"]={"message":ident}
    return result

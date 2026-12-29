"""Conservation des acquis par niveau, sans réutiliser les réponses scellées pour l'entraînement.

La base reste la source de vérité ; seuls les scores et empreintes des examens sont lus.
Aucun texte de conversation n'est dupliqué. Le contrôle n'avance ni ne rétrograde le niveau courant.
"""
import json
import time

from . import exercises

INTERVAL = 7 * 86400
THRESHOLD = .95


def history(store, domain=None):
    rows = {}
    sql = "SELECT ts,data,message FROM events WHERE engine='acee' AND message IN ('Examen autonome terminé','Révision des acquis terminée')"
    args = ()
    if domain is not None:
        sql += " AND CASE WHEN json_valid(data) THEN json_extract(data,'$.evaluation.domain')=? ELSE 0 END"
        args = (domain,)
    for event in store.rows(sql+" ORDER BY id",args):
        try:
            e = json.loads(event["data"])["evaluation"]
            domain, level, seal = e["domain"], int(e["level"]), e["seal"]
            correct, total = int(e["correct"]), int(e["total"])
            if domain not in exercises.DOMAINS or not 1 <= level <= exercises.max_level(domain) or not seal or not 0 <= correct <= total or total <= 0:
                continue
        except (ValueError, KeyError, TypeError):
            continue
        key = domain, level, seal
        score = correct / total
        row = rows.setdefault(key, {"domain":domain,"level":level,"seal":seal,"mastered":False})
        row.update(score=score,correct=correct,total=total,ts=event["ts"])
        row["mastered"] |= score >= THRESHOLD
    return sorted((r for r in rows.values() if r["mastered"]), key=lambda r:(r["ts"],r["domain"],r["level"]))


def current(store, domain=None):
    """Ne pas traiter une ancienne empreinte comme le même examen après changement du générateur."""
    return [r for r in history(store,domain) if exercises.sealed(r["domain"],r["level"])[2] == r["seal"]]


def due(store, now=None):
    now = time.time() if now is None else now
    levels = {r["domain"]:r["level"] for r in store.rows("SELECT domain,level FROM competences")}
    return next((r for r in current(store) if r["level"] < levels.get(r["domain"],1) and r["ts"] <= now-INTERVAL), None)


def regressions(store, domain):
    return [r for r in current(store,domain) if r["domain"] == domain and r["score"] < THRESHOLD]


def review(acee, domain, level):
    from .acee import normalize_answer
    from . import acl
    from fractions import Fraction
    if not any(r["domain"] == domain and r["level"] == level for r in current(acee.store)):
        return {"non_applicable":"aucun acquis validé pour ce niveau"}
    if level >= acee.competence(domain)["level"]:
        return {"non_applicable":"niveau courant : examen normal"}
    # Révision par des exemples d'entraînement distincts, sans toucher à l'état du niveau supérieur.
    acee.study(domain, level=level, n=20, teacher_allowed=False, preserve_progress=True)
    items, _, seal = exercises.sealed(domain, level)
    ok = 0
    for ex in items:
        r = acee.solve(ex["question"], context_only=domain == "logique", use_memory_rules=domain != "logique")
        value = r["value"]
        good = value is not None and normalize_answer(acl.fmt_num(value) if isinstance(value,Fraction) else value) == normalize_answer(ex["answer"])
        ok += good
        acee._record(ex,"revision",good,r["confidence"],"symbolique",False,r["duration"])
    result = {"domain":domain,"level":level,"correct":ok,"total":len(items),"seal":seal,"accuracy":ok/len(items)}
    acee.store.log("acee","Révision des acquis terminée",evaluation=result)
    return result

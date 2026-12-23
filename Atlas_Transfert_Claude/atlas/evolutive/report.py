"""Rapport d'évolution quotidien, construit uniquement à partir des données enregistrées."""
import json
import time
from datetime import datetime, timedelta


def day_bounds(day=None):
    d = datetime.strptime(day, "%Y-%m-%d") if day else datetime.now()
    start = datetime(d.year, d.month, d.day)
    return start.timestamp(), (start + timedelta(days=1)).timestamp(), start.strftime("%Y-%m-%d")


def daily(store, acee=None, day=None):
    a, b, label = day_bounds(day)
    q = lambda sql, args=(): store.rows(sql, args)
    attempts = q("SELECT domain, route, SUM(correct) ok, COUNT(*) n FROM attempts WHERE ts>=? AND ts<? GROUP BY domain, route", (a, b))
    facts = q("SELECT relation, subject, object, source FROM facts WHERE created>=? AND created<?", (a, b))
    corrections = q("SELECT * FROM fact_history WHERE ts>=? AND ts<? AND action IN ('correction','contradiction')", (a, b))
    nets = q("SELECT name, domain, params, state, origin, metrics FROM networks WHERE created>=? AND created<?", (a, b))
    exps = q("SELECT engine, title, verdict, explanation FROM experiments WHERE ts>=? AND ts<? ORDER BY id", (a, b))
    archs = q("SELECT COUNT(*) n FROM archs WHERE created>=? AND created<?", (a, b))[0]["n"]
    comps = []
    for r in q("SELECT domain, history FROM competences"):
        for h in json.loads(r["history"]):
            if a <= h["ts"] < b:
                comps.append({"domaine": r["domain"], "état": h["state"], "niveau": h["level"], "note": h["note"]})
    alerts = q("SELECT ts, level, message FROM events WHERE engine='guardian' AND ts>=? AND ts<? AND level!='info'", (a, b))
    llm = q("SELECT mode, allowed, COUNT(*) n FROM llm_calls WHERE ts>=? AND ts<? GROUP BY mode, allowed", (a, b))
    validated = [e for e in exps if any(w in e["verdict"] for w in ("intégré", "validé", "confirmée"))]
    rejected = [e for e in exps if "rejet" in e["verdict"] or "pas d'amélioration" in e["verdict"]]
    trained = sum(n["params"] for n in nets)
    report = {
        "jour": label,
        "acee": {"essais": attempts, "connaissances_obtenues": facts[:200], "nombre_connaissances": len(facts),
                 "erreurs_et_corrections": corrections[:100], "évolution_autonomie": comps},
        "dnge": {"réseaux_créés": [n for n in nets if n["origin"].startswith("usine")], "réseaux_agrandis": [n for n in nets if n["origin"].startswith("croissance")],
                 "paramètres_entraînés": trained},
        "anre": {"architectures_imaginées": archs, "expériences": [e for e in exps if e["engine"] == "anre"]},
        "améliorations_validées": validated, "améliorations_rejetées": rejected,
        "ressources": {"alertes_guardian": alerts}, "appels_llm": llm,
        "prochains_objectifs": (acee.curiosity()["sujets"][:3] if acee else []),
    }
    report["résumé"] = (f"{len(validated)} amélioration(s) validée(s) par une mesure, {len(rejected)} rejetée(s), "
                        f"{sum(x['n'] for x in attempts)} exercice(s) faits, {len(facts)} connaissance(s) ajoutée(s), {len(nets)} réseau(x) entraîné(s)."
                        if (validated or attempts or facts or nets) else "Aucune progression démontrée ce jour-là.")
    return report

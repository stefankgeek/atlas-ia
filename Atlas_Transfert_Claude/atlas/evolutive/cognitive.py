"""Vue unifiée non destructive du curriculum, des preuves et des réseaux.

Les liens sont des correspondances de matières, pas des synapses mesurées. Aucun contenu
privé ou document web n'est copié dans la base évolutive, et aucune connaissance n'est
déclarée vraie sur la seule foi d'une fiche.
"""
import json

from . import consolidation, curriculum, eteint


def view(store, program=None):
    program = curriculum.view(store) if program is None else program
    marks = eteint.marks(store)
    active = store.rows("SELECT id,domain,version,origin,created,metrics FROM networks WHERE state='actif' ORDER BY id")
    comps = {r["domain"]:r for r in store.rows("SELECT domain,state,level FROM competences")}
    revisions = consolidation.current(store)
    evidence = curriculum.web_evidence(store)
    projects = curriculum.project_evidence(store)
    matters = []
    for row in program:
        m = row["matière"]
        networks = []
        for n in active:
            domain = n["domain"]
            if "réseau:"+domain in marks or "exercice:"+domain in marks:
                continue
            if domain.startswith("inv-"+m+"-") or m in curriculum.network_matters(domain):
                try:
                    score = json.loads(n["metrics"] or "{}").get("test_scellé")
                except (ValueError,TypeError):
                    score = None
                networks.append({k:n[k] for k in ("id","domain","version","origin","created")} | {"score":score})
        domains = curriculum.acee_domains(m)
        matters.append({"matière":m,"titre":row["titre"],"sources":row["fiches_web"],"provenance":curriculum.evidence_for(evidence,m)+curriculum.evidence_for(projects,m),"projets":row.get("projets",0),
                        "corrections":row["corrections"],"discussions":row["discussions"],
                        "acee":[comps[d] for d in domains if d in comps],
                        "dnge":networks,
                        "régressions":sum(r["domain"] in domains and r["score"] < consolidation.THRESHOLD for r in revisions)})
    return {"matières":matters,"révisions":revisions,"benchmark":store.get_meta("benchmark_natif"),
            "benchmark_langage":store.get_meta("benchmark_langage_natif"),
            "compréhension_native":store.get_meta("understanding_report"),
            "benchmark_circuit":store.get_meta("benchmark_circuit_natif"),
            "benchmark_code":store.get_meta("benchmark_code_natif"),
            "benchmark_pipeline":store.get_meta("benchmark_pipeline_natif"),
            "coopération_native":store.get_meta("cooperation_067_benchmark"),
            "examen_multimoteur":store.get_meta("autonomy_067_report"),
            "routeur_appris":store.get_meta("routeur_appris_067_rapport"),
            "raisonnement_causal":store.get_meta("causal_067_report"),
            "benchmark_projets":store.get_meta("benchmark_projets_nat"),
            "benchmark_synthese":store.get_meta("benchmark_synthese_natif"),
            "program_language":store.get_meta("program_language_report"),
            "déclarations_web":store.get_meta("web_claims_report") if (store.get_meta("evo_state",{}) or {}).get("curriculum_web",True) else None,
            "architectures":store.rows("SELECT status,COUNT(*) n FROM archs GROUP BY status ORDER BY status"),
            "faits":store.rows("SELECT status,COUNT(*) n FROM facts GROUP BY status ORDER BY status")}


def chat_usage(memory, excluded=()):
    """Échantillon des 1000 dernières réponses conservées (hors discussions exclues).
    Aucune copie de texte, ni de metadata dans les résultats. Un résultat natif
    n'est pas nécessairement correct ; on ne déduit pas de score global.
    """
    excluded = set(excluded)
    counts = {"natif":0,"inconnu_natif":0,"llm":0,"non_classe":0}
    with memory.connect() as c:
        for row in c.execute("SELECT chat,metadata FROM messages WHERE role='assistant' ORDER BY id DESC LIMIT 1000"):
            if row["chat"] in excluded:
                continue
            try:
                meta = json.loads(row["metadata"])
                if not isinstance(meta,dict):
                    meta = {}
            except (TypeError,ValueError):
                meta = {}
            key = "inconnu_natif" if meta.get("llm") is False and meta.get("unknown") else "natif" if meta.get("llm") is False else "llm" if meta.get("llm") is True else "non_classe"
            counts[key] += 1
    return counts

"""« Ses progrès » (v0.63.0) : ce que ton IA a gagné, d'où elle partait, et ce que chaque matériel débloque.

Rien n'est estimé ici : les scores viennent des examens déjà passés, les dates de la base, le matériel de ce PC.
"""
import json
import time

from .brain_config import BRAINS, cpu_training_profile, training_profile
from .evolutive import tasks_data
from .evolutive.dnge import neurons
from .resources import CATALOG, model_profile

LABELS = {"mini": "1,7 milliard", "light": "4 milliards", "medium": "8 milliards", "large": "14 milliards", "moe": "30 milliards"}


def title(store, name):
    if name.startswith("inv-"):
        from .evolutive.inventer import MATTERS
        _, matter, level = name.split("-")
        return f"{MATTERS.get(matter, matter)}, inventé par Atlas, niveau {level}"
    return {"machines": "Quelle machine pour quelle tâche"}.get(name) or (tasks_data.get(name)["titre"] if name in tasks_data.TASKS else name)


def machine(net):
    m = net["metrics"]
    return m.get("machines") or m.get("machine") or ("les appareils reliés" if net["origin"] == "mini-datacenter" else "ce PC")


def networks(store):
    """Un réseau par matière : son premier score, son score d'aujourd'hui et ce qui s'est passé entre les deux."""
    rows = store.rows("SELECT id,name,domain,version,params,state,origin,created,parent,spec,metrics FROM networks WHERE state!='rejeté' ORDER BY id")
    out = {}
    for n in rows:
        n["metrics"] = json.loads(n["metrics"] or "{}")
        try:
            n["neurones"] = neurons(json.loads(n.pop("spec"))["couches"])
        except (ValueError, KeyError, TypeError):
            n["neurones"] = None
        out.setdefault(n["domain"], []).append(n)
    result = []
    for name, steps in out.items():
        now = next((n for n in reversed(steps) if n["state"] == "actif"), None)
        if not now:
            continue
        first, score = steps[0], lambda n: n["metrics"].get("test_scellé")
        result.append({"id": now["id"], "matière": name, "titre": title(store, name), "avant": score(first), "après": score(now), "neurones_avant": first["neurones"], "neurones": now["neurones"],
                       "étapes": len(steps), "né_le": first["created"], "changé_le": now["created"], "machine": machine(now), "inventé": name.startswith("inv-")})
    return sorted(result, key=lambda r: -r["changé_le"])


def levels(hw, helpers=0):
    """Ce qui marche maintenant et ce que le prochain matériel débloque. Les seuils sont ceux qu'Atlas applique vraiment."""
    cards = [*hw.get("gpu", []), *hw.get("gpu_other", [])]
    vram = max((float(g.get("vram") or g.get("free") or 0) for g in cards), default=0)
    total = {**hw, "ram_free": hw.get("ram", 0), "gpu": [{**g, "free": g.get("vram") or g.get("free", 0)} for g in hw.get("gpu", [])]}
    rows = []
    fits = [(v["rank"], k, v["gb"]) for k, v in CATALOG.items() if "coder" not in k and not v.get("vision") and model_profile(total, v["gb"])["fit"]]
    best = max(fits, default=None)
    if best:
        ctx = model_profile(total, best[2])["ctx"]
        rows.append({"nom": "Taille de l'IA qui te parle", "actif": True, "détail": f"Jusqu'à {best[1]} ({best[2]:g} Go) sur ce PC."})
        rows.append({"nom": "Longueur de discussion relue", "actif": True, "détail": f"{ctx:,} tokens avec cette IA, environ {round(ctx * .55 / 500)} pages. Elle s'allonge seule quand la carte a plus de mémoire.".replace(",", " ")})
    bigger = min(((v["gb"], v["rank"], k) for k, v in CATALOG.items() if "coder" not in k and not v.get("vision") and best and v["rank"] > best[0] and not model_profile(total, v["gb"])["fit"]), default=None)
    if bigger:
        rows.append({"nom": f"IA plus grande : {bigger[2]}", "actif": False, "détail": f"Demande environ {round(bigger[0] / .85 + 1)} Go de mémoire sur la carte graphique, ou {round(bigger[0] / .72 + 2)} Go de mémoire vive libre, plus lentement."})
    for key in ("mini", "light", "medium", "large", "moe"):
        card, slow = training_profile(total, key, total=True), cpu_training_profile(total, key)
        b, name = BRAINS[key], f"Entraîner une IA de {LABELS[key]} de paramètres"
        if card["eligible"]:
            rows.append({"nom": name, "actif": True, "détail": "Sur la carte graphique, avec tes corrections et ta mémoire."})
        elif slow["eligible"]:
            rows.append({"nom": name, "actif": True, "détail": f"Sur le processeur, lentement : environ {slow['estimated_minutes']} minutes par séance, selon une estimation."})
        else:
            rows.append({"nom": name, "actif": False, "détail": f"Demande {b['train_vram']} Go sur une carte NVIDIA, ou {b['train_vram16']} Go sur une carte AMD compatible, et {b['train_ram']} Go de mémoire vive."})
    rows.append({"nom": "Faire grandir ses petits réseaux", "actif": True, "détail": "Sur ce PC, en permanence quand l'intelligence évolutive est active."})
    rows.append({"nom": "Faire travailler les machines reliées", "actif": helpers > 0, "détail": f"{helpers} appareil{'s' if helpers > 1 else ''} relié{'s' if helpers > 1 else ''} au mini-datacenter en ce moment." if helpers else "Relie un appareil dans « Appareils connectés » : il entraînera des petits réseaux."})
    return {"carte_go": round(vram, 1), "ram_go": round(float(hw.get("ram", 0) or 0), 1), "lignes": rows}


def view(state):
    store = state.evolutive.store
    nets = networks(store)
    known = store.get_meta("exercices_inventés", []) or []
    lessons = state.evolution.experience.stats()
    try:
        helpers = sum(state.parc.seen(d["id"]) for d in state.parc.config["devices"])
    except Exception:
        helpers = 0
    steps = store.rows("SELECT ts,engine,title,verdict,explanation FROM experiments WHERE engine!='anre' OR verdict='amélioration confirmée' ORDER BY id DESC LIMIT 25")
    versions = [r for r in state.evolution.revisions() if r.get("state") == "accepted"]
    return {"actif": state.evolutive.config["active"] and state.evolutive.mode in ("strict", "recherche", "évolution"), "réseaux": nets, "inventés": len(known), "étapes": steps,
            "réglage": store.get_meta("réglage"), "machines": store.get_meta("machines_bilan"), "mesures": store.one("SELECT COUNT(*) n FROM machine_runs")["n"], "à_vide": store.get_meta("tâches_à_vide", 0),
            "compréhension": state.journal.view(), "corrections": {"total": lessons["total"], "besoin": 25, "prêt": lessons["ready"]}, "versions": len(versions),
            "paliers": levels(state.engine.hw or {}, helpers), "ts": time.time()}

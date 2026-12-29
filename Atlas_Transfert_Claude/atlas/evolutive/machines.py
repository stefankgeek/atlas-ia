"""Le réseau du réseau (v0.63.0) : quelle machine est la plus à l'aise pour quelle tâche.

Un petit réseau DNGE apprend, sur les durées mesurées par le mini-datacenter, combien de temps chaque appareil met pour chaque
genre de tâche. Il n'entre en service que s'il devine mieux que la règle simple (la durée habituelle de cet appareil), sur des
mesures jamais vues. Sinon la règle simple reste, et Atlas le dit.

Les durées restent sur ce PC. Aucune donnée d'une tâche n'est gardée : seulement son genre, sa taille, l'appareil et le temps passé.
"""
import hashlib
import json
import math
import statistics
import time

from . import tasks_data

NAME = "machines"
MIN_RUNS, KEEP = 150, 5000
STEPS = (1, 2, 4, 8, 16, 32, 64, 128, 256)          # secondes : dix cases, de « moins d'une seconde » à « plus de quatre minutes »


def effort(kind, data):
    """Taille d'une tâche, en puissances de deux."""
    try:
        if kind == "reseau":
            p = data["plan"]
            sizes = [p["longueur"] * p["dim"], *p["couches"], p["positions"] * p["classes"]]
            n = data.get("pas", p["pas"]) * sum(a * b for a, b in zip(sizes, sizes[1:]))
        else:
            n = sum(len(v) if isinstance(v, str) else 0 for v in data.values()) + 4 * int(data.get("predict") or 0)
    except (KeyError, TypeError, ValueError, AttributeError):
        n = 0
    return min(99, int(math.log2(n + 1)))


def bucket(seconds):
    return sum(seconds >= s for s in STEPS)


def record(store, kind, data, device, seconds):
    """Appelée à la fin de chaque tâche du mini-datacenter."""
    store.execute("INSERT INTO machine_runs(ts,device,kind,effort,seconds) VALUES(?,?,?,?,?)", (time.time(), str(device), str(kind), effort(kind, data), float(seconds)))


def rows(store):
    return store.rows("SELECT id,device,kind,effort,seconds FROM machine_runs ORDER BY id DESC LIMIT ?", (KEEP,))


def ready(store):
    r = store.one("SELECT COUNT(*) n, COUNT(DISTINCT device) d FROM machine_runs")
    return r["n"] >= MIN_RUNS and r["d"] >= 2


def encode(device, kind, size):
    """Douze octets : l'appareil (une empreinte), le genre et la taille."""
    return list((hashlib.sha256(device.encode()).hexdigest()[:4] + kind.encode("ascii", "ignore").decode()[:6].ljust(6) + f"{size:02d}").encode())


def refresh(store):
    """Range les mesures en trois parts et mesure la règle simple sur la part scellée. Rend (tâche, score de la règle)."""
    split, usual = {"train": [], "valid": [], "sealed": []}, {}
    for r in rows(store):
        k = tasks_data._bucket(NAME, r["id"])
        part = "sealed" if k < 20 else "valid" if k < 30 else "train"
        split[part].append((encode(r["device"], r["kind"], r["effort"]), [bucket(r["seconds"])]))
        if part == "train":
            usual.setdefault((r["device"], r["kind"]), []).append(r["seconds"])
    guess = {bytes(encode(d, k, 0)[:10]): bucket(statistics.median(v)) for (d, k), v in usual.items()}
    rule = sum(guess.get(bytes(x[:10]), 0) == y[0] for x, y in split["sealed"]) / max(1, len(split["sealed"]))
    task = {"name": NAME, "titre": "Réseau d'appareils : combien de temps chaque machine met pour chaque tâche", "length": 12, "positions": 1, "classes": len(STEPS) + 1, **split}
    tasks_data.register(task)
    return task, round(rule, 4)


def build(store, dnge):
    """Crée le réseau, puis ne le garde en service que s'il bat la règle simple."""
    _, rule = refresh(store)
    r = dnge.create_for(NAME, "choisir la machine la plus à l'aise", steps=600)
    good = r["sealed"] > rule
    store.set_meta("machines_bilan", {"ts": time.time(), "réseau": r["sealed"], "règle": rule, "utilisé": good, "mesures": store.one("SELECT COUNT(*) n FROM machine_runs")["n"]})
    if good:
        publish(store, dnge)
    else:
        with store.connect() as c:
            c.execute("UPDATE networks SET state='rejeté' WHERE domain=? AND state='actif'", (NAME,))
        store.log("dnge", f"Réseau « quelle machine » écarté : {r['sealed']:.0%} de bonnes réponses, contre {rule:.0%} pour la règle simple. Atlas garde la règle.")
        books = store.get_meta("dnge_carnet", {}) or {}
        store.set_meta("dnge_carnet", {**books, NAME: {"échecs": 0, "tours": 0, "repos": time.time() + 86400}})
    return {"id": r["id"], "accepted": good, "sealed": r["sealed"], "règle": rule}


def publish(store, dnge):
    """Écrit la table des durées devinées. Le serveur la lit sans PyTorch : {appareil: {genre: {taille: case}}}."""
    import torch
    net = dnge.active(NAME)
    if not net:                                 # éteint entre-temps
        return
    seen = store.rows("SELECT DISTINCT kind, effort FROM machine_runs")
    who = [r["device"] for r in store.rows("SELECT DISTINCT device FROM machine_runs")]
    asks = [(d, r["kind"], r["effort"]) for d in who for r in seen]
    model, _, _ = dnge.load(net["id"])
    model.eval()
    with torch.no_grad():
        got = model(torch.tensor([encode(*a) for a in asks])).argmax(-1)[:, 0].tolist()
    table = {}
    for (d, k, e), b in zip(asks, got):
        table.setdefault(d, {}).setdefault(k, {})[str(e)] = b
    store.set_meta("machines_table", {"réseau": net["id"], "table": table})


def handicap(table, device, kind, size):
    """Cases de retard de cet appareil sur le plus rapide pour cette tâche. 0 quand on ne sait pas."""
    known = {d: v[kind][str(size)] for d, v in table.items() if str(size) in v.get(kind, {})}
    return known[device] - min(known.values()) if device in known else 0


def measured_table(store):
    """Médiane récente des durées observées, par appareil, type et taille exacte.

    Trois observations au minimum : aucun débit, watt ou puissance ne sont inventés.
    Le conseil est seulement un départage des tâches de priorité égale.
    """
    samples = {}
    for r in rows(store):
        if not math.isfinite(r["seconds"]) or r["seconds"] <= 0:
            continue
        key = r["device"],r["kind"],str(r["effort"])
        sample = samples.setdefault(key,[])
        if len(sample) < 20:
            sample.append(r["seconds"])
    table = {}
    for (device,kind,size), times in samples.items():
        if len(times) >= 3:
            table.setdefault(device,{}).setdefault(kind,{})[size] = bucket(statistics.median(times))
    return table

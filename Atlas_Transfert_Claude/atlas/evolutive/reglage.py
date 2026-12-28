"""Atlas règle ses propres moteurs (v0.63.0) : il essaie les façons d'entraîner permises sur ce PC et garde la plus rapide.

Guardian fixe les limites (processeur, carte graphique) et ce module ne les dépasse pas : il choisit seulement à l'intérieur.
Il recommence quand le matériel change, donc une nouvelle carte est essayée toute seule. Seule la mesure décide.
"""
import os
import time

from . import eteint, tasks_data
from .dnge import templates

EVERY = 14 * 86400


def signature():
    import torch
    cards = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())] if torch.cuda.is_available() else []
    return f"{os.cpu_count()} cœurs, {limit()} permis, " + (", ".join(cards) or "sans carte utilisable")


def limit():
    return max(1, int(os.environ.get("ATLAS_EVO_THREADS", "1")))


def due(store):
    if eteint.off(store, "réglage"):
        return False
    row = store.get_meta("réglage", {}) or {}
    return time.time() - row.get("ts", 0) > EVERY or row.get("matériel") != signature()


def use(store, dnge):
    """Remet le réglage gagnant au démarrage des moteurs, s'il a été mesuré sur ce matériel."""
    import torch
    row = store.get_meta("réglage", {}) or {}
    if not eteint.off(store, "réglage") and row.get("matériel") == signature():
        threads, device = row.get("threads"), row.get("appareil")
        if type(threads) is int and 1 <= threads <= limit() and (
            device == "cpu" or device == "cuda" and torch.cuda.is_available()
        ):
            torch.set_num_threads(threads)
            dnge.device = device
            return
    # Matériel/limites changés, réglage éteint ou données invalides : retour prudent.
    torch.set_num_threads(limit())
    dnge.device = "cpu"


def tune(store, dnge, steps=250):
    import torch
    task = tasks_data.get("addition")
    spec = templates(task)[0]
    ways = [("cpu", n) for n in sorted({1, max(1, limit() // 2), limit()})] + ([("cuda", 1)] if torch.cuda.is_available() else [])
    before = (dnge.device, torch.get_num_threads())
    rows = []
    try:
        dnge.train(spec, task, steps=30, device="cpu")  # mise en route, non comptée
        for device, threads in ways:
            torch.set_num_threads(threads)
            try:
                _, _, m = dnge.train(spec, task, steps=steps, device=device)
            except RuntimeError:                        # carte trop pleine ou refusée
                continue
            rows.append({"appareil": device, "threads": threads, "pas_par_seconde": round(steps / max(m["durée_s"], 1e-3), 1)})
    finally:
        # Même interrompu par Guardian, le test ne laisse jamais un réglage provisoire.
        torch.set_num_threads(min(limit(), max(1, before[1])))
        dnge.device = before[0] if before[0] != "cuda" or torch.cuda.is_available() else "cpu"
    if not rows:
        raise RuntimeError("Aucun réglage d'entraînement n'a pu être mesuré.")
    now = next((r for r in rows if (r["appareil"], r["threads"]) == before), rows[0])
    best = max(rows, key=lambda r: r["pas_par_seconde"])
    if best["pas_par_seconde"] < now["pas_par_seconde"] * 1.1:
        best = now                                      # moins de 10 % de gain : c'est du bruit de mesure, rien ne change
    torch.set_num_threads(best["threads"])
    dnge.device = best["appareil"]
    store.set_meta("réglage", {**best, "ts": time.time(), "matériel": signature(), "avant": now["pas_par_seconde"], "essais": rows})
    changed = best is not now
    name = lambda r: ("carte graphique" if r["appareil"] == "cuda" else f"{r['threads']} fil{'s' if r['threads'] > 1 else ''} du processeur")
    store.experiment("atlas", "Réglage de l'entraînement sur ce PC", "Une autre façon d'entraîner est plus rapide ici.", f"{len(rows)} façons essayées sur le même réseau.",
                     {"essais": rows}, "validé" if changed else "réglage gardé", {"durée_s": round(sum(steps / r["pas_par_seconde"] for r in rows), 1)},
                     f"{now['pas_par_seconde']:g} pas par seconde avant ({name(now)}), {best['pas_par_seconde']:g} avec le réglage retenu ({name(best)}).")
    return {"avant": now, "après": best, "changé": changed}

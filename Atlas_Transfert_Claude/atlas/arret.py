"""« Tout arrêter » (v0.30.0) : coupe d'un coup ce qu'Atlas est en train de faire et rend la mémoire.

Rien n'est effacé et aucun réglage ne change. Un téléchargement garde ce qu'il a reçu. Les tâches automatiques attendent leur prochain horaire.
Une installation de logiciel (Ollama, Docker, Python) n'est jamais coupée au milieu : Atlas le dit.
"""
import threading
import time


def running(state):
    """{nom affiché: fonction d'arrêt} de tout ce qui travaille en ce moment."""
    out, engine = {}, state.engine
    for key, label in (("explorer", "Explorateur web"), ("sites", "Apprendre un site"), ("topics", "Lecture approfondie"), ("teacher", "Mode Professeur"), ("exam", "Examen"), ("lab", "Labo sécurité"), ("neurolab", "Laboratoire neuronal"), ("pcb", "Atelier PCB"), ("agent", "Agent")):
        job = getattr(state, key)
        if job.running:
            out[label] = lambda job=job: halt(job)
    if state.parc.running or state.parc.strategy.running:
        out["Mini-datacenter"] = state.parc.halt
    if state.learner.running:
        out["Apprentissage web"] = state.learner.cancel_cycle.set
    if state.studio.active:
        out["Studio autonome"] = state.studio.cancel_event.set
    if state.evolution.running:
        out["Entraînement"] = state.evolution.cancel
    if engine.download["active"] and engine.download.get("can_cancel"):
        out["Téléchargement"] = engine.pause_download
    if state.speech.speaking():
        out["Voix"] = state.speech.silence
    if state.chat_lock.locked() and state.share.holder is None and not state.studio.active and not state.evolution.running:
        out["Réponse en cours"] = engine.cancel_event.set
    return out


def halt(job):
    job.halt()
    job.last_run = time.time()          # une tâche automatique ne repart pas aussitôt


def stop_all(state, wait=8):
    found, problems = running(state), []
    for label, stop in found.items():
        try:
            stop()
        except Exception as exc:
            problems.append(f"{label} : {exc}")
    end = time.monotonic() + wait
    while time.monotonic() < end and running(state).keys() & found.keys():
        time.sleep(0.1)
    left = [x for x in running(state) if x in found]
    if state.setup.job.get("active"):
        problems.append("Une installation de logiciel se termine : la couper au milieu l'abîmerait.")
    if not state.chat_lock.locked():
        threading.Thread(target=state.engine.unload, daemon=True).start()       # rend la mémoire sans faire attendre
    return {"stopped": [x for x in found if x not in left], "left": left, "notes": problems}

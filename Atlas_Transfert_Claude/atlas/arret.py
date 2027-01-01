"""« Tout arrêter » (v0.30.0) : coupe d'un coup ce qu'Atlas est en train de faire et rend la mémoire.

Rien n'est effacé. Un téléchargement garde ce qu'il a reçu. Depuis la v0.68.0, plus rien ne repart tout seul avant « Reprendre » :
apprentissages, tâches programmées, intelligence évolutive et prêt de ce PC. « Extrême » est coupé et le reste ; les autres réglages ne changent pas.
Le chat répond toujours, et un simple rappel sonne quand même.
Une installation de logiciel (Ollama, Docker, Python) n'est jamais coupée au milieu : Atlas le dit.
"""
import threading
import time


def running(state):
    """{nom affiché: fonction d'arrêt} de tout ce qui travaille en ce moment."""
    out, engine = {}, state.engine
    for key, label in (("explorer", "Explorateur web"), ("sites", "Apprendre un site"), ("topics", "Lecture approfondie"), ("teacher", "Mode Professeur"), ("exam", "Examen"), ("mistakes", "Erreurs corrigées"), ("tableau", "Tableau de notes"), ("reviewer", "Relecture des fiches"), ("sense", "Index de la mémoire"), ("pc_learner", "Apprendre le PC"), ("pc_sorter", "Rangement"), ("lab", "Labo sécurité"), ("neurolab", "Laboratoire neuronal"), ("pcb", "Atelier PCB"), ("agent", "Agent")):
        job = getattr(state, key)
        if job.running:
            out[label] = lambda job=job: halt(job)
    if state.parc.running or state.parc.strategy.running:
        out["Mini-datacenter"] = state.parc.halt
    if state.learner.running:
        out["Apprentissage web"] = state.learner.cancel_cycle.set
    if state.skill_select.index.running:
        out["Indexation des skills"] = state.skill_select.index.halt
    if state.plus.ajouts.running:
        out["Mes ajouts"] = state.plus.ajouts.halt
    if state.plus.plugins.job["active"]:
        out["Installation d'un plugin"] = state.plus.plugins.stop_job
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
    # Noté et bloqué avant de couper : une tâche automatique ne peut pas repartir entre les deux.
    halted = {"sites": state.sites.pending(), "topics": state.topics.pending(), "parc": state.parc.strategy.active if "Mini-datacenter" in found else None}
    state.power.hold(halted)
    others = []
    for label, stop in (("Intelligence évolutive", state.evolutive.hold), ("Prêt de ce PC", state.parc.stop_lending)):
        try:
            if stop():
                others.append(label)
        except Exception as exc:
            problems.append(f"{label} : {exc}")
    for label, stop in found.items():
        try:
            stop()
        except Exception as exc:
            problems.append(f"{label} : {exc}")
    end = time.monotonic() + wait
    while time.monotonic() < end and running(state).keys() & found.keys():
        time.sleep(0.1)
    if "Réponse en cours" in found and state.chat_lock.locked() and state.engine.abort_load():
        # v0.71.0 : une IA qui se charge n'écoute pas la demande d'arrêt, et c'est elle qui remplit la mémoire.
        end = time.monotonic() + 5
        while time.monotonic() < end and state.chat_lock.locked():
            time.sleep(0.1)
    left = [x for x in running(state) if x in found]
    if state.setup.job.get("active"):
        problems.append("Une installation de logiciel se termine : la couper au milieu l'abîmerait.")
    if not state.chat_lock.locked():
        threading.Thread(target=state.engine.unload, daemon=True).start()       # rend la mémoire sans faire attendre
    return {"stopped": [x for x in found if x not in left] + others, "left": left, "notes": problems}


def resume_all(state):
    """« Reprendre » : les réglages de base s'appliquent de nouveau, sans « Extrême ». Une séance lancée à la main n'est pas relancée."""
    was, halted = state.power.paused, state.power.release()
    state.sites.wake(halted.get("sites") or [])
    state.topics.wake(halted.get("topics") or [])
    state.parc.wake(halted.get("parc"))
    if was:
        state.evolutive.wake()
    state.power.apply()
    return {"resumed": was, "sites": len(halted.get("sites") or [])}

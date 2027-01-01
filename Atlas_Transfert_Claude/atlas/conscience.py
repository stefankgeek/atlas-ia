"""Conscience (v0.83.0) : Atlas sait ce qu'il fait, ce qu'il a fait et ce qui le bloque. Il prévient, se répare, et ses petits réseaux apprennent de ses relevés.

Deux choses ne sont jamais mélangées :
- les relevés, lus à l'instant dans l'état réel d'Atlas : une information absente est dite absente ;
- les prévisions de ses réseaux (reflexes.py), toujours annoncées comme des estimations.

Le journal garde des noms de travaux, des durées, des nombres et le motif d'un échec. Jamais une question, une réponse ni l'objectif confié à un agent.
Se réparer, c'est choisir dans CURES. Rien d'autre n'est tenté : ni réglage changé, ni donnée effacée, ni code écrit, et jamais après « Tout arrêter ».
"""
import json
import os
import re
import sys
import threading
import time
from collections import Counter
from pathlib import Path

from .activity import clean
from .fidelite import plain
from .neural_live import paquets
from .routes import key, same
from .worker import secure_write

EVERY, WINDOW = 5, 300              # secondes entre deux relevés ; entre deux exemples « avance ou non »
GAP, SHORT = 90, 15                 # un travail qui repart avant 90 s est le même ; en dessous de 15 s, il n'est pas noté
KEEP, OLD = 5000, 365 * 86400       # lignes du journal, et leur âge ; « Journaux » enlève plus tôt, selon la durée choisie
STILL = 20 * 60                     # sans aucun signe de progrès ni raison connue : anormal
AGAIN, MOST_ALERTS = 1800, 4        # la même alerte attend 30 minutes ; au plus 4 par heure
CHECK, TRIES, REST = 300, 3, 6 * 3600   # une réparation est jugée après 5 minutes ; 3 essais, puis 6 heures sans y toucher
SPANS = ((120, "moins de 2 minutes"), (600, "2 à 10 minutes"), (1800, "10 à 30 minutes"), (7200, "30 minutes à 2 heures"), (float("inf"), "plus de 2 heures"))
NETS = {"duree": "prévoir la durée de ses travaux", "avance": "prévoir si un travail va avancer ou rester sur place", "etat": "reconnaître une question qui parle de lui"}
ANSWERING = "Réponse en cours"
CHAT = "Le chat répond"             # début des raisons données par l'index et la relecture

# Ce qu'une question nomme : (travaux concernés, mots).
FOCUS = (("Index de la mémoire", r"\bindex(?:ation)?\b"), ("Relecture des fiches", r"\brelectures?\b|\brelis\b"), ("Entraînement", r"\bentrainements?\b|\bt ?entraines?\b"), ("Téléchargement", r"\btelechargements?\b|\btelecharges?\b"),
         ("Apprendre un site", r"\bsites?\b"), ("Examen", r"\bexamens?\b"), ("Apprendre le PC", r"\bdisques?\b"), ("Mode Professeur", r"\bprofesseur\b"))
SHEETS = ("Apprendre un site", "Explorateur web", "Lecture approfondie", "Relecture des fiches", "Index de la mémoire", "Mode Professeur")
WORK = r"(?:index|indexation|relectures?|entrainements?|telechargements?|fiches?|examens?|lectures?|apprentissages?|travaux|travail|taches?)"
NOW = re.compile(r"\b(?:que|qu est ce que|qu|quoi) (?:fais|fait|fai|fabriques?) ?tu\b|\btu (?:fais|fait|fai) quoi\b|\bqu est ce que tu (?:fais|fait|fai)\b|\bc est quoi que tu (?:fais|fait)\b"
                 r"|\bque se passe t il\b|\bqu est ce qu(?:i|il) se passe\b|\bce qui se passe\b(?=.*\b(?:en ce moment|temps reel|actuellement|chez toi)\b)|\bsa(?:is|it) (?:tu |il |atlas )?ce qui se passe\b|\btu travailles? sur quoi\b|\bsur quoi (?:travailles? tu|tu travailles?)\b|\btu (?:es )?en train de (?:faire )?quoi\b"
                 r"|\bou en (?:es|est) tu\b|\btu en es ou\b|\bou en (?:est|sont) (?:l |la |les |le |ton |ta |tes )?" + WORK + r"\b|\b(?:es tu|tu es|t es) en train (?:de |d )(?:creer|faire|ecrire|lire|apprendre|indexer|relire|telecharger|t entrainer)\b"
                 r"|\b(?:quels?|quelles?|tes) (?:sont )?(?:tes )?(?:travaux|taches) en cours\b|\btu (?:crees?|ecris) (?:des|combien de) fiches\b|\bas tu (?:fini|termine)\b.*\b" + WORK + r"\b|\btu as (?:fini|termine)\b.*\b" + WORK + r"\b")
PAST = re.compile(r"\b(?:qu as tu|qu a tu|tu as|t as|as tu) (?:fait|fai|fini|termine|appris) (?:quoi )?\b.*\b(?:aujourd hui|hier|cette nuit|ce matin|cet apres midi|cette semaine|pendant (?:la nuit|mon absence|que))\b"
                  r"|\b(?:qu as tu|qu a tu|qu est ce que (?:tu as|t as)) (?:fait|fai|appris|fini|termine)\b(?=.*\b(?:aujourd hui|hier|nuit|matin|apres midi|semaine|absence|journee)\b|$)"
                  r"|\b(?:resume|bilan|raconte|recapitulatif)\b.*\bt(?:a|on|es) (?:journee|nuit|activites?|semaine|travail|travaux)\b|\bqu est ce qui a (?:echoue|rate)\b.*\b(?:aujourd hui|hier|nuit|matin|semaine)\b")
STUCK = re.compile(r"\b(?:pourquoi|qu est ce qui|qui)\b.*\b(?:n avances? (?:pas|plus)|avances? (?:pas|plus)|bloques?|bloquee?s?|en pause|en attente|arretee?s?|ne (?:fais|fait) rien|fais rien|dort|dors|coince\w*)\b")
SELF = re.compile(r"\b(?:tu|te|t|ton|ta|tes|toi|atlas|" + WORK[3:-1] + r")\b")
TIMED = re.compile(r"\b(?:en ce moment|temps reel|actuellement|aujourd hui|hier|nuit|matin|apres midi|semaine|journee|absence|atlas|chez toi|travaux|" + WORK[3:-1] + r")\b")
ELSE = re.compile(r"\b(?:quand on|ecris (?:un|une|moi|le|la)|comment|code|script|programme|fonction|python|javascript|recette|vie|voiture|film|livre|monde|actualites?|si je|quand je|avec (?:un|une|mon|ma|ces|ce)|dans (?:la|le|les|un|une|mon|ma|ce|cette) (?!memoire|index|fond))\b")
LOOSE = re.compile(r"\b(?:en ce moment|actuellement|en train de|en cours|temps reel|avance(?:ment|r)?|bloquee?s?|en pause|taches? de fond|arriere plan)\b")

CURES = {"moteur": ("Le moteur local s'est arrêté", {"redemarrer": "redémarrer le moteur"}),
         "immobile": ("Un travail ne bougeait plus", {"refaire": "refaire l'étape en cours", "recharger": "décharger l'IA, puis refaire l'étape"}),
         "relecture": ("La relecture s'est mise en pause sur une erreur", {"relancer": "relancer la relecture", "recharger": "décharger l'IA, puis relancer la relecture"}),
         "telechargement": ("Un téléchargement a échoué", {"reprendre": "reprendre là où il en était"})}


def words(seconds):
    """Une durée, dite simplement."""
    m = round(seconds / 60)
    if seconds < 60:
        return "moins d'une minute"
    if m < 90:
        return f"{m} minute{'s' if m > 1 else ''}"
    h = round(seconds / 3600)
    return f"{h} heure{'s' if h > 1 else ''}" if h < 48 else f"{round(h / 24)} jours"


def span(seconds):
    return next(name for top, name in SPANS if seconds < top)


def hour(at):
    return time.strftime("%H h %M", time.localtime(at))


def many(n, one, more=None):
    return f"{n} {one if n < 2 else more or one + 's'}"


def intent(question):
    """« maintenant », « passe », « bloque » ou "". Une question sur autre chose qu'Atlas rend ""."""
    q = plain(question.replace("’", " ").replace("'", " "))
    if not q or len(question) > 160 or "\n" in question.strip() or ELSE.search(q):
        return ""
    if PAST.search(q):
        return "passe"
    if STUCK.search(q) and SELF.search(q):
        return "bloque"
    return "maintenant" if NOW.search(q) else ""


def vague(question):
    """« Que se passe-t-il ? », « Qu'as-tu fait ? » : au milieu d'une discussion, la question parle sans doute de la réponse d'avant."""
    q = plain(question.replace("’", " ").replace("'", " "))
    return bool(re.search(r"\bse passe\b", q) or PAST.search(q)) and not TIMED.search(q)


def period(question, now=None):
    """(début, fin, nom) de la période dont parle la question ; aujourd'hui si elle ne dit rien."""
    q, now = plain(question.replace("’", " ").replace("'", " ")), now or time.time()
    t = time.localtime(now)
    day = lambda back, h=0: time.mktime((t.tm_year, t.tm_mon, t.tm_mday - back, h, 0, 0, 0, 0, -1))
    if "nuit" in q:
        return (day(1, 21), min(now, day(0, 8)), "Cette nuit") if t.tm_hour < 21 else (day(0, 21), now, "Ce soir")
    if re.search(r"\bhier\b", q):
        return day(1), day(0), "Hier"
    if "matin" in q:
        return day(0, 5), min(now, day(0, 12)) if t.tm_hour >= 5 else now, "Ce matin"
    if "semaine" in q:
        return day(6), now, "Ces 7 derniers jours"
    return day(0), now, "Aujourd'hui"


class Awareness:
    def __init__(self, state, clock=time.time):
        self.state, self.clock = state, clock
        self.dir = Path(state.path) / "conscience"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.lock, self.stop, self.turn = threading.RLock(), threading.Event(), 0
        try:
            data = json.loads((self.dir / "etat.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        data = data if isinstance(data, dict) else {}
        self.on, self.alerts, self.repair = (data.get(k) is not False for k in ("on", "alerts", "repair"))
        self.refused = [str(x) for x in data.get("refused", [])][-200:]           # empreintes des questions que la personne a dites hors sujet
        self.cures = data["cures"] if isinstance(data.get("cures"), dict) else {}  # ce qui a marché : {problème: {remède: [réussites, essais]}}
        self.done = self._read()
        self.open, self.seen, self.sent, self.trying, self.gave_up = {}, {}, [], {}, {}
        self.was = {}                                                             # dernier état connu de chaque appareil
        self.engine_ran = False
        lost = data.get("open") or []
        for e in lost:                                                            # Atlas s'est fermé pendant ces travaux
            if isinstance(e, dict) and {"name", "start", "last"} <= e.keys():
                self._write({**e, "end": e["last"], "state": "coupé", "why": "Atlas s'est fermé"})
        if lost:
            self.save()

    # ------------------------------------------------------------------ fichiers
    def _read(self):
        rows, old = [], self.clock() - OLD
        try:
            for line in (self.dir / "journal.jsonl").read_text(encoding="utf-8").splitlines():
                try:
                    r = json.loads(line)
                    if r["end"] >= old and r["name"] and r["start"] and r["state"]:
                        rows.append(r)
                except (ValueError, KeyError, TypeError):
                    continue
        except OSError:
            pass
        return rows[-KEEP:]

    def save(self):
        with self.lock:
            data = {"on": self.on, "alerts": self.alerts, "repair": self.repair, "refused": self.refused, "cures": self.cures,
                    "open": [{k: e.get(k) for k in ("name", "start", "last", "from", "to", "total")} for e in self.open.values()]}
            secure_write(self.dir / "etat.json", json.dumps(data, ensure_ascii=False).encode())

    def _write(self, e):
        row = {k: e.get(k) for k in ("name", "start", "end", "state", "why", "from", "to", "total")}
        with self.lock:
            self.done.append(row)
            if len(self.done) > KEEP + 200:
                self.done = self.done[-KEEP:]
                secure_write(self.dir / "journal.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in self.done).encode())
            else:
                with open(self.dir / "journal.jsonl", "a", encoding="utf-8") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
        if row["state"] == "raté":
            self.state.journaux.failed(row["name"], row["why"])

    def trim(self, before):
        """Enlève du journal les lignes plus vieilles que ``before`` (« Journaux »). Les réseaux et les réparations apprises restent."""
        with self.lock:
            kept = [r for r in self.done if r["end"] >= before]
            if len(kept) != len(self.done):
                self.done = kept
                secure_write(self.dir / "journal.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept).encode())

    def note(self, name, state="fini", why=""):
        """Un fait sans durée : un appareil qui part, une réparation."""
        now = self.clock()
        self._write({"name": name, "start": now, "end": now, "state": state, "why": clean(why)[:200]})

    # ------------------------------------------------------------------ relevés
    def works(self, answering=False):
        """Ce qui travaille ou attend, lu maintenant. ``answering`` : Atlas est justement en train de répondre, ce n'est pas une raison d'attente à donner."""
        from .arret import running
        s, rows = self.state, []
        jobs = {"Explorateur web": s.explorer, "Apprendre un site": s.sites, "Lecture approfondie": s.topics, "Mode Professeur": s.teacher, "Examen": s.exam, "Erreurs corrigées": s.mistakes, "Tableau de notes": s.tableau,
                "Apprendre le PC": s.pc_learner, "Rangement": s.pc_sorter, "Agent": s.agent, "Laboratoire neuronal": s.neurolab, "Labo sécurité": s.lab, "Mini-datacenter": next((j for j in (s.parc.strategy, s.parc.learning) if j.running), None)}     # celui qui travaille : l'autre garde son dernier message et sa dernière erreur
        for name, r in (("Index de la mémoire", s.sense.progress()), ("Relecture des fiches", s.reviewer.status())):
            if r["state"] not in ("travail", "attente", "pause", "bloquee", "telechargement") or name.startswith("Index") and r["left"] < 20 and r["state"] != "telechargement":
                continue                             # quelques textes ajoutés : l'index suit tout seul en quelques secondes
            why = "" if answering and r["message"].startswith(CHAT) else r["message"]
            state = {"travail": "attend" if why else "travaille", "pause": "pause", "bloquee": "bloqué", "telechargement": "travaille"}.get(r["state"], "attend")
            rows.append({"name": name, "state": state, "done": r["done"], "total": r["total"], "unit": "textes", "eta": r["eta"], "why": why, "detail": "", "job": s.sense if name.startswith("Index") else s.reviewer})
        busy = running(s)
        for name in busy:
            if name in ("Index de la mémoire", "Relecture des fiches", "Voix") or name == ANSWERING and answering:
                continue
            row = {"name": name, "state": "travaille", "done": None, "total": None, "unit": "", "eta": None, "why": "", "detail": "", "job": jobs.get(name)}
            job = row["job"]
            text = str(getattr(job, "message", "") or "")
            if name == "Entraînement":
                text = " ".join(x for x in ((s.evolution.progress() or {}).get("message"), (s.evolution.progress() or {}).get("last")) if x)
            elif name == "Téléchargement":
                d = s.engine.download
                text, row["done"], row["total"], row["unit"], row["eta"] = str(d.get("name") or ""), round(d.get("progress") or 0), 100, "%", d.get("eta")
            elif name == "Studio autonome":
                text = str(s.studio._load(s.studio.active)["message"])
            if getattr(job, "resting", False) or getattr(job, "pacing", False):
                row.update(state="attend", why=text)
                text = str(getattr(job, "_message", "") or "")
            elif name == "Agent" and s.agent.waiting:
                row.update(state="attend", why="Il attend ton accord ou ta réponse.")
            elif job is not None and s.share.lock.locked() and s.share.holder is not job and not answering and hasattr(job, "share"):
                row["busy"] = True                   # une autre partie se sert de l'IA : ce n'est pas une panne
            count = re.search(r"(\d+) sur (\d+)", text)
            if count and row["done"] is None and int(count[2]):
                row.update(done=int(count[1]), total=int(count[2]), unit="fiches" if re.search(r"\bfiche \d+ sur", text) else "étapes")
            row["detail"] = clean(text)[:200]
            rows.append(row)
        if "Apprendre un site" not in busy and s.sites.pending():
            waits = "Une autre lecture ou le moteur local passe avant."
            if s.power.paused:
                waits = "« Tout arrêter » est actif."
            elif not s.sites._open_hours(None):
                waits = "Hors des heures que tu as choisies."
            elif s.sites.message:
                waits = s.sites.message
            rows.append({"name": "Apprendre un site", "state": "attend", "done": None, "total": None, "unit": "", "eta": None, "why": waits, "detail": "", "job": s.sites})
        if s.plus.reflexes.busy:
            rows.append({"name": "Création d'un petit réseau", "state": "travaille", "done": None, "total": None, "unit": "", "eta": None, "why": "", "detail": s.plus.reflexes.busy, "job": None})
        evo = s.evolutive
        if evo.config["active"] and evo.mode != "classique":
            guard = evo.guardian_status()
            why = ", ".join(guard.get("pause_reasons") or [])
            rows.append({"name": "Intelligence évolutive", "state": "attend" if why else "travaille" if guard.get("state") == "actif" else "pause", "done": None, "total": None, "unit": "", "eta": None, "why": why, "detail": "", "job": None})
        if s.power.paused:
            for r in rows:
                if r["name"] != ANSWERING and r["state"] != "travaille":
                    r.update(state="bloqué", why="« Tout arrêter » est actif.")
        now = self.clock()
        for r in rows:
            r["why"] = re.sub(r"^En (?:attente|pause)(?: : |\.\s*$|\. )", "", r["why"])      # l'état le dit déjà
            r["why"] = r["why"][:1].upper() + r["why"][1:]
            seen, e = self.seen.get(r["name"]), self.open.get(r["name"])
            r["since"] = e and e["start"]
            r["still"] = now - seen["at"] if seen and r["state"] == "travaille" else 0
            if r["eta"] is None and e and r["total"] and r["done"] is not None and r["done"] > (e["from"] or 0) and now - e["start"] >= 300:
                r["eta"], r["pace"] = (now - e["start"]) / (r["done"] - (e["from"] or 0)) * (r["total"] - r["done"]), True
        return rows

    @staticmethod
    def public(r):
        return {k: v for k, v in r.items() if k != "job"}

    def look(self):
        """Un relevé : ouvre et ferme les lignes du journal, donne des exemples aux réseaux, prévient et répare si c'est permis."""
        if not self.on:
            return
        now, s = self.clock(), self.state
        rows = {r["name"]: r for r in self.works() if r["name"] != ANSWERING}
        with self.lock:
            for name, r in rows.items():
                self._moves(name, r, now)
                if r["state"] in ("pause", "bloqué"):
                    continue                         # arrêté par la personne : ce temps n'est pas du travail
                e = self.open.get(name)
                if not e:
                    e = self.open[name] = {"name": name, "start": now, "from": r["done"], "tags": self._tags(name, r)}
                e.update(last=now, to=r["done"], total=r["total"], job=r["job"] or e.get("job"), detail=r["detail"])
            for name, e in list(self.open.items()):
                r = rows.get(name)
                if now - e["last"] > (GAP if not r else 0) and (not r or r["state"] in ("pause", "bloqué")):
                    del self.open[name]
                    self.seen.pop(name, None)
                    self._close(e, r)
        self._forecast(rows, now)
        if self.turn % 3 == 0:
            self._devices(now)
        self._health(rows, now)
        if self.turn % 12 == 0:
            self.save()
        self.turn += 1

    def _moves(self, name, r, now):
        """Le dernier signe de progrès : un nombre, une étape, ou du texte que l'IA écrit pour ce travail."""
        s = self.state
        mine = r["job"] is not None and s.share.holder is r["job"]
        sign = (r["done"], r["detail"], r["state"], mine and len(getattr(s.engine, "partial", "") or ""), mine and len(getattr(s.engine, "partial_thinking", "") or ""))
        old = self.seen.get(name)
        if not old or old["sign"] != sign or r["state"] != "travaille" or r.get("busy"):
            self.seen[name] = {"sign": sign, "at": now}

    def _close(self, e, r):
        why, state = self._outcome(e, r)
        if e["last"] - e["start"] < SHORT and state == "fini":
            return
        self._write({**e, "end": e["last"], "state": state, "why": clean(why)[:200]})
        self.save()
        if state == "raté":
            self.tell("raté:" + e["name"], f"{e['name']} s'est arrêté", why or "Il n'a pas donné de raison.")
        if state == "fini" and e.get("tags"):
            past = Counter(span(d["end"] - d["start"]) for d in self.done[:-1] if d["name"] == e["name"] and d["state"] == "fini" and d["end"] > d["start"])
            usual = past.most_common(1)[0][0] if past else SPANS[1][1]
            self.state.plus.reflexes.add("duree", self._x(e["tags"]), span(e["last"] - e["start"]), usual)

    def _outcome(self, e, r):
        """(raison, fini | arrêté | raté). Un échec n'est annoncé que si le travail l'a dit lui-même."""
        s, job = self.state, e.get("job")
        if s.power.paused:
            return "« Tout arrêter »", "arrêté"
        if e["name"] == "Relecture des fiches":
            note = s.reviewer.note
            return (note, "raté") if note.startswith("En pause : ") else (note, "arrêté" if s.reviewer.paused or "arrêtée" in note else "fini")
        if e["name"] == "Téléchargement":
            text = str(s.engine.download.get("text", ""))
            return (text, "raté") if text.startswith("Échec") else (text, "arrêté" if "en pause" in text else "fini")
        if e["name"] == "Entraînement":
            try:
                last = (s.evolution.revisions() or [{}])[0]
            except (OSError, ValueError, KeyError):
                last = {}
            return str(last.get("message", "")), {"error": "raté", "cancelled": "arrêté"}.get(last.get("state"), "fini")
        if e["name"] == "Examen":
            with s.memory.connect() as c:
                row = c.execute("SELECT state,why FROM exam_runs ORDER BY id DESC LIMIT 1").fetchone()
            return (row["why"], {"echec": "raté", "interrompu": "arrêté"}.get(row["state"], "fini")) if row else ("", "fini")
        if r and r["state"] == "pause":
            return r["why"], "arrêté"
        if getattr(getattr(job, "cancel", None), "is_set", lambda: False)():
            return "", "arrêté"
        problem = str(getattr(job, "problem", "") or getattr(job, "error", "") or "")
        return problem, "raté" if problem else "fini"

    def _devices(self, now):
        try:
            rows = self.state.core.devices()
        except Exception:
            return
        for d in rows:
            before = self.was.get(d["id"])
            self.was[d["id"]] = {"state": d["state"], "work": d["work"], "name": d["name"]}
            if before is None or before["state"] == d["state"] or d["via"] == "tailscale":
                continue
            if before["state"] == "absent" and d["connected"]:
                self.note(d["name"], "connecté")
            elif d["state"] == "absent":
                self.note(d["name"], "déconnecté", before["work"])
                if before["state"] == "calcule":
                    self.tell("appareil:" + d["id"], f"{d['name']} s'est déconnecté", self._taken(before["work"]))

    def _taken(self, label):
        """Ce que devient vraiment son travail, lu dans la file du mini-datacenter."""
        t = next((t for t in self.state.parc.queue.view()["rows"] if t["label"] == label), None)
        if not t:
            return "Il était en plein travail. Atlas continue sans lui."
        names = {d["id"]: d["name"] for d in self.state.parc.config["devices"]}
        return f"Son travail « {label} » " + (f"est repris par {'ce PC' if t['device'] == 'pc' else names.get(t['device'], 'un autre appareil')}." if t["state"] == "encours" else "attend un autre appareil.")

    # ------------------------------------------------------------------ ses propres réseaux
    def _tags(self, name, r):
        s, t = self.state, time.localtime(self.clock())
        load = s.load.read()
        level = lambda v: "?" if v is None else str(int(v // 25))
        return [name, name + ":" + str(len(str(r["total"] or 0))) + (str(r["total"])[0] if r["total"] else ""), f"h{t.tm_hour // 6}", "week-end" if t.tm_wday > 4 else "semaine", "cpu" + level(load["cpu"]["percent"]), "ram" + level(load["ram"]["percent"]),
                "gpu" + level((load["gpus"] or [{}])[0].get("percent")), "extreme" if s.power.extreme else "normal", "utilisé" if s.fluidity.in_use() else "libre", "chat" if s.chat_lock.locked() else "calme"]

    def _x(self, tags):
        return self.state.plus.reflexes.features("", tags)

    def _forecast(self, rows, now):
        """Toutes les 5 minutes : ce que le relevé d'avant annonçait, comparé à ce qui s'est vraiment passé."""
        for name, r in rows.items():
            e = self.open.get(name)
            if not e or r["done"] is None or r["name"] == "Téléchargement":
                continue
            last = e.get("probe")
            if last and now - last["at"] < WINDOW:
                continue
            tags = [name, name + ":" + r["state"], r["state"], "raison:" + r["why"][:40], *self._tags(name, r)[2:]]
            if last:
                truth = "avance" if r["done"] != last["done"] else "sur place"
                if now - last["at"] < 2 * WINDOW:            # le PC s'est peut-être mis en veille : ce cas n'apprend rien
                    self.state.plus.reflexes.add("avance", last["x"], truth, last["moved"], f"{name}:{int(e['start'])}:{int(last['at'] // 3600)}")
                moved = truth
            else:
                moved = "avance" if r["state"] == "travaille" else "sur place"
            e["probe"] = {"at": now, "done": r["done"], "x": self._x([*tags, "avant:" + moved]), "moved": moved}

    def guess(self, r):
        """La phrase d'un réseau en service sur ce travail, ou "". Toujours une estimation."""
        reflexes, e, out = self.state.plus.reflexes, self.open.get(r["name"]), []
        if not self.on or not e:
            return ""
        if r["eta"] is None and r["state"] == "travaille" and e.get("tags"):
            label = reflexes.predict("duree", self._x(e["tags"]))
            if label:
                out.append(f"d'habitude, un travail comme celui-ci prend {label}")
        if r["state"] == "attend" and e.get("probe"):
            label = reflexes.predict("avance", e["probe"]["x"])
            if label:
                out.append("il devrait repartir dans les 5 minutes" if label == "avance" else "il devrait rester sur place encore au moins 5 minutes")
        return " ; ".join(out)

    def about_me(self, question):
        """La règle ou le réseau pense que la question parle de l'état d'Atlas."""
        q = plain(question.replace("’", " ").replace("'", " "))
        if key(same(question)) in self.refused:
            return False
        if intent(question) or LOOSE.search(q) and SELF.search(q) and not ELSE.search(q):
            return True
        return self.on and len(question) <= 300 and self.state.plus.reflexes.predict("etat", self.state.plus.reflexes.features(question), .85) == "etat"

    def learn(self, question, mine):
        """La personne a dit de quoi parlait sa question."""
        if self.on:
            self.state.plus.reflexes.add("etat", self.state.plus.reflexes.features(question), "etat" if mine else "autre", "etat" if intent(question) else "autre")

    def opinion(self, d):
        """« C'était ma question » ou « Ce n'était pas ma question », sous une réponse donnée par ce module."""
        rows = self.state.memory.messages(int(d["chat"]))
        i = next((i for i, m in enumerate(rows) if m["id"] == int(d["message"]) and m["role"] == "assistant"), 0)
        if not i or not (rows[i].get("metadata") or {}).get("conscience"):
            raise ValueError("Message introuvable.")
        question, ok = rows[i - 1]["content"], d.get("ok") is True
        if int(d["chat"]) not in self.state.evolutive.config.get("excluded_chats", []) and int(d["chat"]) > 0:
            self.learn(question, ok)
        with self.lock:
            mark = key(same(question))
            self.refused = [x for x in self.refused if x != mark] + ([] if ok else [mark])
            self.save()
        return {"ok": True}

    # ------------------------------------------------------------------ prévenir
    def tell(self, what, title, text):
        """Prévient la personne : seulement l'important, jamais deux fois de suite, au plus quelques fois par heure."""
        now = self.clock()
        self.state.activity.say("atlas", f"{title}. {text}", repeat=AGAIN)
        with self.lock:
            self.sent = [(k, t) for k, t in self.sent if now - t < 3600]
            if not self.alerts or any(k == what and now - t < AGAIN for k, t in self.sent) or len(self.sent) >= MOST_ALERTS:
                return False
            self.sent.append((what, now))
        self.state.plus.notices.add(title, text, kind="conscience")
        return True

    # ------------------------------------------------------------------ se réparer
    def _health(self, rows, now):
        s = self.state
        problems = {}
        child = getattr(s.engine, "child", None)
        if s.engine.ready():
            self.engine_ran = True
        elif self.engine_ran and child is not None and child.poll() is not None and not s.engine.closing:
            problems["moteur"] = ("moteur", None)          # arrêté sans que personne ne l'ait demandé
        if s.reviewer.paused and s.reviewer.note.startswith("En pause : ") and s.reviewer.todo:
            problems["relecture"] = ("relecture", s.reviewer)
        d = s.engine.download
        if not d.get("active") and str(d.get("text", "")).startswith("Échec") and d.get("can_resume"):
            problems["telechargement"] = ("telechargement", None)
        for name, r in rows.items():
            seen = self.seen.get(name)
            if r["state"] == "travaille" and seen and now - seen["at"] >= STILL and r["name"] not in ("Intelligence évolutive", "Agent"):
                if r["job"] is not None and s.share.holder is r["job"]:
                    problems["immobile:" + name] = ("immobile", r["job"])
                else:                                      # un long calcul peut être normal : Atlas le dit, sans y toucher
                    self.tell("immobile:" + name, f"{name} n'a pas bougé depuis {words(now - seen['at'])}", "Je ne sais pas pourquoi. S'il reste ainsi, arrête-le puis relance-le.")
        for ident, t in list(self.trying.items()):
            if ident not in problems:
                if now - t["at"] >= min(CHECK, 60):        # le problème a disparu, et n'est pas revenu tout de suite
                    self._judge(ident, t, True)
            elif now - t["at"] >= CHECK or t["error"]:
                self._judge(ident, t, False)
        if s.power.paused:
            return
        for ident, (kind, job) in problems.items():
            if ident in self.trying or now - self.gave_up.get(ident, -REST) < REST:
                continue
            if not self.repair:
                self.gave_up[ident] = now
                self.tell(ident, CURES[kind][0], "Je peux essayer de le réparer moi-même si tu coches « Se réparer tout seul » dans « Activité en direct ».")
                continue
            self._cure(ident, kind, job, now)

    def order(self, kind, tried=()):
        """Les remèdes pas encore essayés, ceux qui ont le mieux marché ici d'abord."""
        past = self.cures.get(kind, {})
        rate = lambda c: (past.get(c, [0, 0])[0] + 1) / (past.get(c, [0, 0])[1] + 2)
        return sorted((c for c in CURES[kind][1] if c not in tried), key=lambda c: -rate(c))

    def _cure(self, ident, kind, job, now, tried=()):
        choice = next(iter(self.order(kind, tried)), None)
        if choice is None or len(tried) >= TRIES:
            return self._give_up(ident, kind, now)
        t = self.trying[ident] = {"kind": kind, "cure": choice, "at": now, "tried": [*tried, choice], "job": job, "error": ""}
        self.state.activity.say("atlas", f"{CURES[kind][0]}. J'essaie de {CURES[kind][1][choice]}.", repeat=2)
        try:
            self._apply(kind, choice, job)
        except Exception as exc:
            t["error"] = str(exc)[:200] or type(exc).__name__

    def _apply(self, kind, choice, job):
        s = self.state
        if kind == "moteur":
            s.engine.start()
            return
        if kind == "telechargement":
            s.engine.resume_download()
            return
        if choice == "recharger":
            if kind == "immobile":
                s.share.rest(job)
            if s.chat_lock.acquire(timeout=20):            # jamais pendant une réponse à la personne
                try:
                    s.engine.unload()
                finally:
                    s.chat_lock.release()
            elif kind == "immobile":
                raise RuntimeError("l'IA ne rend pas la main")
        if kind == "relecture":
            job.pause(False)
        elif choice == "refaire":
            s.share.rest(job)                              # l'étape coupée est reposée, rien n'est perdu

    def _judge(self, ident, t, ok):
        now, kind = self.clock(), t["kind"]
        self.trying.pop(ident, None)
        wins = self.cures.setdefault(kind, {}).setdefault(t["cure"], [0, 0])
        wins[0], wins[1] = wins[0] + ok, wins[1] + 1
        if wins[1] > 40:
            wins[:] = [round(wins[0] / 2), round(wins[1] / 2)]                 # le passé récent compte davantage
        what = CURES[kind][1][t["cure"]]
        if ok:
            self.note("Réparation", "réparé", f"{CURES[kind][0]} : {what} a suffi")
            self.tell("réparé:" + ident, "Problème réparé", f"{CURES[kind][0]}. J'ai choisi de {what}, et ça marche.")
        elif self.state.power.paused:
            self.save()
            return
        else:
            self._cure(ident, kind, t["job"], now, t["tried"])
        self.save()

    def _give_up(self, ident, kind, now):
        self.gave_up[ident] = now
        self.note("Réparation", "raté", CURES[kind][0])
        self.tell("abandon:" + ident, CURES[kind][0], "J'ai essayé tout ce que je sais faire, sans succès. Ouvre « Tout vérifier » pour chercher la cause.")

    # ------------------------------------------------------------------ réponses
    @staticmethod
    def _amount(r):
        if r["done"] is None or not r["total"]:
            return ""
        return f"{r['done']} %" if r["unit"] == "%" else f"{r['done']} sur {r['total']} {r['unit']} ({100 * r['done'] / r['total']:.0f} %)"

    def _line(self, r):
        head = {"travaille": "en cours", "attend": "en attente", "pause": "en pause", "bloqué": "bloqué"}[r["state"]]
        told = r["done"] is not None and f"{r['done']} sur {r['total']}" in r["detail"]        # l'étape donne déjà le compte
        parts = [head, f"{r['detail'].rstrip('.')} ({100 * r['done'] / r['total']:.0f} %)" if told else ", ".join(x for x in (self._amount(r), r["detail"]) if x),
                 f"commencé à {hour(r['since'])}" if r["since"] else "",
                 f"encore environ {words(r['eta'])}" + (" à ce rythme" if r.get("pace") else "") if r["eta"] and r["state"] == "travaille" else "",
                 f"aucun signe d'avancée depuis {words(r['still'])}" if r["still"] >= 600 else ""]
        line = f"- **{r['name']}** : " + ", ".join(p for p in parts if p).rstrip(".") + "." + (f" {r['why'].rstrip('.')}." if r["why"] else "")
        guess = self.guess(r)
        return line + (f" *Mon estimation, pas un relevé : {guess}.*" if guess else "")

    def _people(self):
        """Les appareils connectés, en une ligne chacun."""
        out = []
        for d in self.state.core.devices():
            if d["connected"]:
                out.append(f"- **{d['name']}** : {d['label'].lower()}" + (f", {d['work']}" if d["work"] and d["work"] != d["label"] else "") + (f", {d['progress']:.0%}".replace("%", " %") if d["progress"] else "") + ".")
        return out

    def _pick(self, question, rows):
        """Les travaux que la question nomme, ou tous."""
        q = plain(question.replace("’", " ").replace("'", " "))
        named = [n for n, rx in FOCUS if re.search(rx, q)]
        if not named and re.search(r"\bfiches?\b", q):
            named = list(SHEETS)
        return named, [r for r in rows if r["name"] in named] if named else rows

    def now(self, question=""):
        rows = self.works(answering=True)
        named, mine = self._pick(question, rows)
        out = []
        if self.state.power.paused:
            out += ["« Tout arrêter » est actif : rien ne part tout seul avant « Reprendre ».", ""]
        if named and not mine:
            last = next((e for e in reversed(self.done) if e["name"] in named), None)
            what = "ce travail" if len(named) > 1 else f"« {named[0]} »"
            out.append(f"Rien en cours pour {what} en ce moment." + (f" La dernière fois : {self._past(last)}." if last else ""))
            mine = rows
            if rows:
                out += ["", "Ce que je fais d'autre :"]
        elif mine:
            out.append("Voici ce que je fais, lu à l'instant :")
        else:
            out.append("Aucun travail de fond en ce moment : je réponds à ta question, c'est tout.")
        if mine:
            out += ["", *map(self._line, sorted(mine, key=lambda r: r["state"] != "travaille"))]
        people = self._people()
        out += ["", "Appareils connectés :", *people] if people else ["", "Aucun appareil relié n'est connecté."]
        return "\n".join(out)

    def _past(self, e):
        amount = e["to"] - (e["from"] or 0) if isinstance(e.get("to"), int) and e["to"] > (e["from"] or 0) else 0
        long = e["end"] - e["start"]
        return {"fini": "terminé", "arrêté": "arrêté", "raté": "échoué", "coupé": "coupé"}.get(e["state"], e["state"]) + f" le {time.strftime('%d/%m', time.localtime(e['end']))} à {hour(e['end'])}" + (f", après {words(long)}" if long >= 60 else "") + (f", {amount} de plus" if amount else "") \
            + (f" ({e['why'].rstrip('.')})" if e["why"] else "")

    def past(self, question=""):
        start, end, label = period(question, self.clock())
        with self.lock:
            rows = [e for e in self.done if e["end"] >= start and e["start"] <= end]
        named, picked = self._pick(question, [e for e in rows if e["name"]])
        rows = picked if named else rows
        out, groups = [], {}
        for e in rows:
            if e["state"] in ("connecté", "déconnecté"):
                continue
            groups.setdefault((e["name"], e["state"]), []).append(e)
        good = [(n, es) for (n, st), es in groups.items() if st == "fini"]
        if good:
            out += ["**Terminé**", *(f"- {n}" + (f", {len(es)} fois" if len(es) > 1 else "") + f" : {words(sum(e['end'] - e['start'] for e in es))} de travail" + (f", {added} de plus" if (added := sum(max(0, (e.get('to') or 0) - (e.get('from') or 0)) for e in es)) else "") + "." for n, es in good), ""]
        fixed = [e for (n, st), es in groups.items() if st == "réparé" for e in es]
        if fixed:
            out += ["**Réparé tout seul**", *(f"- À {hour(e['end'])} : {e['why'].rstrip('.')}." for e in fixed[-8:]), ""]
        bad = [e for (n, st), es in groups.items() if st in ("raté", "arrêté", "coupé") for e in es]
        if bad:
            out += ["**Pas terminé**", *(f"- {e['name']} : {self._past(e)}." for e in bad[-8:]), ""]
        if not named:
            for e in [e for e in rows if e["state"] in ("connecté", "déconnecté")][-8:]:
                out.append(f"- {e['name']} : {e['state']} à {hour(e['end'])}.")
        with self.state.memory.connect() as c:
            sheets = c.execute("SELECT COUNT(*) FROM notes WHERE updated>=? AND updated<?", (start, end)).fetchone()[0]
        days = [time.strftime("%Y-%m-%d", time.localtime(start + 86400 * i + 3600)) for i in range(8) if start + 86400 * i + 3600 < end]
        replies = sum(self.state.journal.days.get(d, {}).get("réponses", 0) for d in days) if label in ("Aujourd'hui", "Hier", "Ces 7 derniers jours") else 0
        facts = [f"{sheets} fiches ou notes ajoutées ou mises à jour" if sheets > 1 else "1 fiche ou note ajoutée ou mise à jour" if sheets else "", many(replies, "réponse") + " dans le chat" if replies else ""]
        facts = [f for f in facts if f]
        first = f"{label} : " + (", ".join(facts) + "." if facts else "aucun travail noté dans mon journal." if not out else "voici mon journal.")
        going = [r["name"] for r in self.works(answering=True) if r["state"] == "travaille"] if end >= self.clock() - 60 else []
        since = min((e["start"] for e in self.done), default=None)
        tail = ["Encore en cours : " + ", ".join(going) + "."] if going else []
        if not self.on:
            tail.append("Mon journal est éteint : je ne note plus mes travaux. Tu peux le rallumer dans « Activité en direct ».")
        elif since is None or since > start:
            tail.append("Mon journal ne remonte qu'" + (f"au {time.strftime('%d/%m', time.localtime(since))} à {hour(since)}." if since else "à maintenant."))
        return "\n".join([first, "", *out, *tail]).strip()

    def blocked(self, question=""):
        rows = self.works(answering=True)
        named, mine = self._pick(question, rows)
        if named and not mine:
            return self.now(question)
        stuck = [r for r in mine if r["state"] != "travaille" or r["still"] >= 600]
        out = []
        if self.state.power.paused:
            out += ["« Tout arrêter » est actif : rien ne part tout seul. Appuie sur « Reprendre ».", ""]
        if stuck:
            out += ["Voici ce qui n'avance pas, et pourquoi :", "", *(self._line(r) + ("" if r["why"] or self.state.power.paused else " Je ne connais pas la raison.") for r in stuck)]
        elif mine:
            out += ["Rien n'est bloqué. Ces travaux avancent :", "", *map(self._line, mine)]
        elif not out:
            out.append("Rien n'est bloqué : je n'ai aucun travail de fond en ce moment.")
        if any(r["job"] is not None for r in rows):
            out += ["", "Quand tu me parles, je te réponds d'abord : les travaux qui utilisent l'IA attendent, puis reprennent tout seuls."]
        for t in self.trying.values():
            out.append(f"Réparation en cours : {CURES[t['kind']][0].lower()}, j'essaie de {CURES[t['kind']][1][t['cure']]}.")
        return "\n".join(out)

    def answer(self, question, follow=False):
        """La réponse d'Atlas sur lui-même, écrite sans IA à partir de ses relevés. None pour toute autre question."""
        kind = intent(question)
        if not kind or follow and vague(question) or key(same(question)) in self.refused:
            return None
        try:
            text = {"maintenant": self.now, "passe": self.past, "bloque": self.blocked}[kind](question)
        except Exception as exc:                           # mieux vaut la réponse habituelle qu'une panne
            print("Conscience :", repr(exc), file=sys.stderr)
            return None
        paquets.emit("ETAT", "s:conscience", "s:interface", "Atlas lit son propre état")
        return text

    def brief(self, question):
        """Pour l'IA locale : l'état réel, si la question en parle. Rien pour une IA en ligne."""
        try:
            if not self.about_me(question):
                return ""
            rows = self.works(answering=True)
            lines = [self._line({**r, "eta": r["eta"]}).replace("**", "").replace("*", "") for r in rows[:12]]
            return ("CE QUE TU FAIS EN CE MOMENT. Atlas vient de lire ces valeurs. Si on te parle de ton activité, réponds avec elles, n'en invente aucune et dis que tu ne sais pas pour le reste.\n" + ("\n".join(lines) or "- aucun travail de fond"))
        except Exception as exc:
            print("Conscience :", repr(exc), file=sys.stderr)
            return ""

    # ------------------------------------------------------------------ écran et boutons
    def view(self):
        rows = self.works()
        nets = {t["id"]: t for t in self.state.plus.reflexes.status()["tasks"]}
        start = period("", self.clock())[0]
        with self.lock:
            today = [{**e, "text": self._past(e) if e["state"] not in ("connecté", "déconnecté", "réparé") else (e["state"] if e["state"] != "réparé" else e["why"]) + f", à {hour(e['end'])}"} for e in self.done if e["end"] >= start][-30:][::-1]
        return {"on": self.on, "alerts": self.alerts, "repair": self.repair, "paused": self.state.power.paused,
                "works": [{**self.public(r), "amount": "" if r["done"] is not None and f"{r['done']} sur {r['total']}" in r["detail"] else self._amount(r), "guess": self.guess(r), "left": words(r["eta"]) if r["eta"] and r["state"] == "travaille" else ""} for r in rows],
                "today": today, "kept": len(self.done),
                "nets": [{"id": k, "what": v, **{f: nets[k][f] for f in ("examples", "needed", "state", "weights", "score")}} for k, v in NETS.items()],
                "cures": [{"problem": CURES[k][0], "cure": CURES[k][1][c], "wins": n[0], "tries": n[1]} for k, cs in self.cures.items() if k in CURES for c, n in cs.items() if c in CURES[k][1]]}

    def configure(self, d):
        with self.lock:
            for k in ("on", "alerts", "repair"):
                if k in d:
                    setattr(self, k, d[k] is True)
            if not self.on:
                self.open, self.seen, self.trying = {}, {}, {}
            self.save()
        return self.view()

    def forget(self):
        """Efface le journal, ce que les réparations ont appris, et les trois réseaux."""
        with self.lock:
            self.done, self.open, self.seen, self.refused, self.cures, self.gave_up = [], {}, {}, [], {}, {}
            (self.dir / "journal.jsonl").unlink(missing_ok=True)
            for t in NETS:
                self.state.plus.reflexes.forget(t)
            self.save()
        return self.view()

    # ------------------------------------------------------------------ vie
    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while not self.stop.wait(EVERY):
            try:
                self.look()
            except Exception as exc:
                print("Conscience :", repr(exc), file=sys.stderr)

    def close(self):
        self.stop.set()
        try:
            self.save()
        except OSError:
            pass

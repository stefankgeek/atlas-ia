"""Routes (v0.81.0) : Atlas chronomètre chaque réponse, puis se crée des chemins plus courts. Il ne garde que ceux qui font vraiment gagner du temps.

Le cycle est toujours le même :
1. chronométrer : la durée de chaque étape, sans la question ni la réponse ;
2. ouvrir une route là où l'attente est la plus longue ;
3. comparer : la route sert un message sur deux (ou un groupe sur deux), l'autre moitié passe par le chemin habituel ;
4. garder si c'est nettement plus rapide, sans réponse plus souvent à côté ; sinon annuler, et ne pas réessayer avant un mois ;
5. surveiller : une route en service repasse de temps en temps par le chemin habituel, et s'annule si elle ne sert plus.

Une route n'est jamais du code écrit par une IA : elle vient de KINDS, et ne touche ni aux protections, ni aux réglages, ni aux IA en ligne.
"""
import hashlib
import json
import statistics
import threading
import time
from pathlib import Path

from .neural_live import paquets
from .worker import secure_write

STAGES = {"comprendre": "Comprendre la demande", "recherches": "Choisir les skills et chercher en mémoire", "outils": "Choisir les plugins et les fiches", "decision": "Décider s'il faut Internet", "web": "Lire des pages web",
          "chargement": "Charger l'IA", "lecture": "Lire la demande et son contexte", "ecriture": "Écrire la réponse", "autre": "Le reste"}
# type : (nom, forme, ce qu'elle fait, étape raccourcie, éléments reliés dans Neural Live, secondes d'attente à partir desquelles elle vaut un essai, messages d'affilée par le même chemin)
KINDS = {
    "avance": ("Préparation à l'avance", "Raccourci", "Charge l'IA dès que tu commences à écrire.", "chargement", ("s:interface", "s:moteur"), 3, 1),
    "debut": ("Début gardé", "Raccourci", "Garde le début de la discussion toujours pareil : l'IA ne relit que la fin.", "lecture", ("s:memoire", "s:moteur"), 3, 4),
    "groupe": ("Recherches en même temps", "Groupe", "Cherche dans la mémoire pendant le choix des skills.", "recherches", ("s:skills", "s:memoire"), .3, 1),
    "decision": ("Décision Internet", "Petit réseau", "Un réseau créé par Atlas répond à la place de l'IA quand Internet est inutile.", "decision", ("s:interface", "s:web"), 0, 1),
    "reponse": ("Réponse gardée", "Réponse gardée", "Redonne une réponse que tu as approuvée, si tu reposes la même question.", "", ("s:interface", "s:memoire"), 0, 1)}
SEEN, NEED, WATCH, CHECK = 5, 6, 12, 10      # mesures avant d'ouvrir une route ; essais de chaque côté ; mesures relues ensuite ; un groupe de contrôle sur dix
FASTER, WORSE = .85, 2                       # au moins 15 % plus rapide ; réponses à côté en trop qui annulent la route
KEEP, MOST, ANSWERS, AGAIN = 200, 40, 30, 30 * 86400
OLD = 30 * 86400                             # une réponse gardée a un mois au plus


def key(*parts):
    return hashlib.blake2b("\0".join(map(str, parts)).encode(), digest_size=6).hexdigest()


def same(text):
    """La question, sans la casse, les espaces ni la ponctuation finale."""
    return " ".join(str(text).lower().split()).rstrip(" ?!.…")


class Clock:
    """Le chronomètre d'une réponse. ``mark`` donne à une étape le temps écoulé depuis la marque précédente."""

    def __init__(self):
        self.start = self.last = time.monotonic()
        self.spent, self.arms, self.size = {}, {}, 0
        self.steady = True                        # faux quand « Début gardé » ne peut pas servir : très petite IA, fichiers joints

    def mark(self, stage):
        now = time.monotonic()
        self.spent[stage] = self.spent.get(stage, 0) + now - self.last
        self.last = now

    def move(self, source, target, seconds):
        """Une part de ``source`` appartient en fait à ``target`` : le chargement de l'IA pendant la décision, par exemple."""
        seconds = min(max(0, seconds), self.spent.get(source, 0))
        self.spent[source] = self.spent.get(source, 0) - seconds
        self.spent[target] = self.spent.get(target, 0) + seconds


class Routes:
    def __init__(self, path, reflexes, halted=lambda: False, say=lambda *a, **k: None):
        self.file, self.reflexes, self.halted, self.say = Path(path) / "routes.json", reflexes, halted, say
        self.lock, self.loading, self.typed = threading.RLock(), None, {}
        try:
            data = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        data = data if isinstance(data, dict) else {}
        self.on = data.get("on") is not False
        self.times = [r for r in data.get("times", []) if isinstance(r, dict) and isinstance(r.get("s"), dict)][-KEEP:]
        self.routes = {k: r for k, r in (data.get("routes") or {}).items() if isinstance(r, dict) and r.get("kind") in KINDS and isinstance(r.get("with"), list) and isinstance(r.get("without"), list)}
        self.chats = {}                       # dernière réponse de chaque discussion : quelles routes l'ont servie

    def save(self):
        secure_write(self.file, json.dumps({"on": self.on, "times": self.times, "routes": self.routes}, ensure_ascii=False).encode())

    # ------------------------------------------------------------------ usage
    def arm(self, kind, subject="", clock=None):
        """True : passer par la route. False : par le chemin habituel, pour comparer. None : pas de route."""
        with self.lock:
            r = self.routes.get(kind + ":" + key(subject))
            if not self.on or self.halted() or not r or r["state"] not in ("essai", "active"):
                return None
            block = r["turn"] // KINDS[kind][6]
            use = block % 2 == 0 if r["state"] == "essai" else block % CHECK != CHECK - 1
            first = r["turn"] % KINDS[kind][6] == 0
            r["turn"] += 1
            if clock is not None:
                clock.arms[kind + ":" + key(subject)] = (use, first)
            if use:
                self._used(r)
            return use

    def _used(self, r):
        r["uses"], r["last"] = r["uses"] + 1, time.time()
        paquets.emit("ROUTE", "route:" + r["id"], KINDS[r["kind"]][4][1], "Route d'Atlas : " + KINDS[r["kind"]][0])

    def used(self, ident):
        with self.lock:
            if ident in self.routes:
                self._used(self.routes[ident])

    def open(self, kind, subject="", label="", state="essai", **more):
        """Ouvre une route, sauf si elle existe, si elle vient d'être annulée ou si la limite est atteinte."""
        ident = kind + ":" + key(subject)
        with self.lock:
            old = self.routes.get(ident)
            if old and (old["state"] in ("essai", "active", "coupée") or time.time() - old["judged"] < AGAIN):
                return None
            if not old and len(self.routes) >= MOST + ANSWERS:
                gone = min((r for r in self.routes.values() if r["state"] == "annulée"), key=lambda r: r["judged"], default=None)
                if not gone:
                    return None
                del self.routes[gone["id"]]
            self.routes[ident] = r = {"id": ident, "kind": kind, "label": str(label)[:120], "state": state, "born": time.time(), "judged": time.time(), "last": 0, "turn": 0, "uses": 0,
                                      "with": [], "without": [], "bad": [0, 0], "why": "", **more}
            if state == "essai":
                self.say("apprentissage", f"Atlas essaie une nouvelle route : {KINDS[kind][0].lower()}.")
            return r

    # ------------------------------------------------------------------ mesure
    @staticmethod
    def split(clock, calls):
        """Sépare le chargement et la lecture du temps d'écriture, d'après le moteur. ``calls`` : voir Engine.chat."""
        clock.mark("ecriture")
        for c in calls:
            clock.move("decision" if c["json"] else "ecriture", "chargement", c["load"])
        first = next((c for c in calls if not c["json"]), None)
        if first:
            clock.move("ecriture", "lecture", first["read"])

    def finish(self, clock, chat=0, model="", follow=False, missed=False, cancelled=False):
        """Fin d'une réponse : range les durées, juge les routes, en ouvre une s'il le faut. ``missed`` : la personne dit que la réponse d'avant était à côté."""
        with self.lock:
            if missed:
                for ident, use in self.chats.pop(chat, {}).items():
                    if ident in self.routes:
                        self.routes[ident]["bad"][0 if use else 1] += 1
                        self._judge(self.routes[ident])
            if cancelled:
                self.save()
                return
            self.times = (self.times + [{"at": round(time.time()), "m": key(model), "f": bool(follow and clock.steady), "s": {k: round(v, 3) for k, v in clock.spent.items() if v >= .001}}])[-KEEP:]
            for ident, (use, first) in clock.arms.items():
                r = self.routes.get(ident)
                if not r or r["state"] not in ("essai", "active"):
                    continue
                stage, block = KINDS[r["kind"]][3], KINDS[r["kind"]][6]
                if block > 1 and (first or not follow or not clock.size):
                    continue                              # le premier message d'un groupe paie encore l'autre chemin
                # La lecture se compare à longueur égale : une question plus longue n'est pas une route plus lente.
                value = clock.spent.get(stage, 0) / (clock.size / 1000 if r["kind"] == "debut" else 1)
                side = "with" if use else "without"
                r[side] = (r[side] + [round(value, 4)])[-WATCH:]
                r["real"] = (r.get("real", []) + ([] if use else [round(clock.spent.get(stage, 0), 3)]))[-WATCH:]
                self._judge(r)
            if chat > 0:
                if len(self.chats) > 200:
                    self.chats.clear()
                self.chats[chat] = {i: use for i, (use, _) in clock.arms.items()}
            self._grow(model)
            self.save()

    def _judge(self, r):
        a, b = r["with"], r["without"]
        if r["bad"][0] - r["bad"][1] >= WORSE:
            return self._end(r, "annulée", "Des réponses étaient plus souvent à côté avec elle.")
        if len(a) < NEED or len(b) < (NEED if r["state"] == "essai" else 3):
            return None
        mine, usual = statistics.median(a), statistics.median(b)
        if r["state"] == "active":
            return self._end(r, "annulée", "Elle ne faisait plus gagner de temps.") if mine >= usual else None
        # Il faut un vrai écart, et presque tous les essais du bon côté : une seule mesure chanceuse ne suffit pas.
        if mine <= FASTER * usual and sum(x < usual for x in a) >= .75 * len(a):
            return self._end(r, "active", "Plus rapide que le chemin habituel.")
        return self._end(r, "annulée", "Pas assez de temps gagné.")

    def _end(self, r, state, why):
        r.update(state=state, why=why, judged=time.time(), turn=0)
        if state == "active":
            r["bad"] = [0, 0]
        self.say("apprentissage", f"Route « {KINDS[r['kind']][0]} » : {'gardée' if state == 'active' else 'annulée'}. {why}")

    def _grow(self, model):
        """Ouvre au plus une route : celle de l'étape la plus longue parmi celles qu'Atlas sait raccourcir."""
        if not self.on or self.halted() or any(r["state"] == "essai" and r["label"] in ("", model) for r in self.routes.values() if r["kind"] != "avance"):
            return
        waits = []
        for kind in ("debut", "groupe", "avance"):
            stage, least, own = KINDS[kind][3], KINDS[kind][5], kind != "groupe"
            rows = [t["s"].get(stage, 0) for t in self.times[-60:] if (not own or t["m"] == key(model)) and (kind != "debut" or t["f"])]
            rows = [v for v in rows if v >= least] if kind == "avance" else rows       # l'IA n'est chargée que de temps en temps
            if len(rows) >= (2 if kind == "avance" else SEEN) and statistics.median(rows) >= least:
                waits.append((statistics.median(rows), kind))
        for _, kind in sorted(waits, reverse=True):
            if self.open(kind, model if kind != "groupe" else "", model if kind != "groupe" else ""):
                return

    # ------------------------------------------------------------------ préparation pendant que la personne écrit
    def prepare(self, engine, share, model, ctx):
        """La personne écrit. Charge l'IA si une route le permet, et retient si ce message sert à comparer."""
        if not self.on or self.halted() or getattr(share, "halted", False) or getattr(share, "short", False) or share.lock.locked() or self.loading and self.loading.is_alive():
            return False
        if ("avance:" + key(model)) not in self.routes or engine.holds(model, ctx):
            return False
        use = self.arm("avance", model)
        if use is None:
            return False
        self.typed[model] = (use, time.monotonic())
        if use:
            def work():
                try:
                    engine.prepare(model, ctx)
                except Exception:
                    self.typed.pop(model, None)               # pas de place, moteur arrêté : la vraie demande le dira
            self.loading = threading.Thread(target=work, daemon=True)
            self.loading.start()
        return use

    def ready(self, model, clock):
        """Le message part : la préparation de ces dix dernières minutes est comparée avec lui."""
        use, at = self.typed.pop(model, (None, 0))
        if use is not None and time.monotonic() - at < 600:
            clock.arms["avance:" + key(model)] = (use, False)

    # ------------------------------------------------------------------ petit réseau : faut-il Internet ?
    def skip_web(self, text, follow, clock):
        """True quand le réseau est sûr qu'Internet ne sert pas. Il ne décide jamais d'envoyer une recherche."""
        s = self.reflexes.state["tasks"]["web"]
        if not self.on or self.halted() or not s["active"] or s.get("off"):
            return False
        with self.lock:
            r = self.routes.get("decision:" + key("")) or self.open("decision", state="active", why="Son réseau a réussi l'examen et l'essai.")
            if not r or r["state"] != "active":
                return False
            r["turn"] += 1
            sure = self.reflexes.predict("web", self._words(text, follow), .9) == "non"
            use = sure and r["turn"] % CHECK != 0             # de temps en temps, l'IA décide quand même : le réseau reste contrôlé
            if sure:
                clock.arms[r["id"]] = (use, False)
            if use:
                self._used(r)
            return use

    def learn_web(self, text, follow, searched):
        if self.on and not self.halted():
            rows = [r["y"] for r in self.reflexes.data["web"]]
            self.reflexes.add("web", self._words(text, follow), "oui" if searched else "non", max(("non", "oui"), key=rows.count))

    def _words(self, text, follow):
        return self.reflexes.features(text, ["suite"] if follow else [])

    # ------------------------------------------------------------------ réponses approuvées
    def keep_answer(self, question, chat, message, setup):
        """La personne a approuvé cette réponse. Seul son numéro est gardé : le texte reste dans la discussion."""
        with self.lock:
            rows = sorted((r for r in self.routes.values() if r["kind"] == "reponse"), key=lambda r: r["last"] or r["born"])
            for r in rows[:max(0, len(rows) - ANSWERS + 1)]:
                del self.routes[r["id"]]
            self.routes.pop("reponse:" + key(same(question), setup), None)
            if self.on and self.open("reponse", "\0".join((same(question), setup)), state="active", why="Tu as approuvé cette réponse.", chat=chat, message=message):
                self.save()

    def answer(self, question, setup, memory):
        """(texte, route) d'une réponse gardée, ou (None, None)."""
        with self.lock:
            r = self.routes.get("reponse:" + key(same(question), setup))
            if not r or not self.on or self.halted() or r["state"] != "active":
                return None, None
            row = next((m for m in memory.messages(r["chat"]) if m["id"] == r["message"] and m["role"] == "assistant"), None)
            if not row or time.time() - r["born"] > OLD:
                del self.routes[r["id"]]                      # discussion effacée, ou réponse trop ancienne
                self.save()
                return None, None
            self._used(r)
            self.save()
            return row["content"], r

    def drop_answer(self, question, setup):
        with self.lock:
            if self.routes.pop("reponse:" + key(same(question), setup), None):
                self.save()

    # ------------------------------------------------------------------ boutons
    def configure(self, d):
        with self.lock:
            if "on" in d:
                self.on = d["on"] is True
            self.save()
        return self.status()

    def switch(self, ident):
        with self.lock:
            r = self.routes.get(ident)
            if not r:
                raise ValueError("Cette route n'existe plus.")
            if r["state"] == "coupée":
                r.update(state="active" if r["kind"] in ("reponse", "decision") else "essai", why="Rallumée par toi.", turn=0, bad=[0, 0])
                r["with"], r["without"] = [], []
            else:
                r.update(state="coupée", why="Coupée par toi.")
            self.save()
        return self.status()

    def forget(self):
        with self.lock:
            self.routes, self.times, self.chats = {}, [], {}
            self.save()
        return self.status()

    # ------------------------------------------------------------------ affichage
    def gain(self, r):
        """(secondes gagnées, secondes habituelles) mesurées, ou (None, None)."""
        if len(r["with"]) < 3 or len(r["without"]) < 3:
            return None, None
        usual, real = statistics.median(r["without"]), statistics.median(r.get("real") or r["without"])
        return (round(real * (1 - statistics.median(r["with"]) / usual), 2) if usual else 0), round(real, 2)

    def rows(self):
        with self.lock:
            out = []
            for r in self.routes.values():
                name, shape, does, _, ends, _, _ = KINDS[r["kind"]]
                won, usual = self.gain(r)
                out.append({"id": r["id"], "kind": r["kind"], "name": name, "shape": shape, "does": does, "ends": list(ends), "label": r["label"], "state": r["state"], "why": r["why"], "uses": r["uses"], "last": r["last"], "born": r["born"],
                            "won": won, "usual": usual, "tries": [len(r["with"]), len(r["without"])], "need": NEED})
        order = {"active": 0, "essai": 1, "coupée": 2, "annulée": 3}
        return sorted(out, key=lambda r: (order.get(r["state"], 4), -r["born"]))

    def status(self):
        with self.lock:
            recent = self.times[-30:]
            stages = [{"id": s, "name": name, "seconds": round(statistics.median(v), 2)} for s, name in STAGES.items() if (v := [t["s"].get(s, 0) for t in recent]) and statistics.median(v) >= .05]
        return {"on": self.on, "answers": len(recent), "stages": stages, "routes": self.rows(), "most": MOST}

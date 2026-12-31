"""Réflexes (v0.36.0) : de petits réseaux de neurones qu'Atlas crée lui-même à partir de son usage réel, et qu'il utilise vraiment.

Chaque réflexe répond à une seule question. Le cycle est toujours le même :
1. récolter : seuls des numéros de mots brouillés avec une clé propre à ce PC sont gardés, jamais la phrase ;
2. créer : plusieurs tailles de réseau sont entraînées, dont une version agrandie de l'actuel (l'agrandissement ne change pas ses réponses) ;
3. vérifier : l'examen utilise les exemples les plus récents, jamais montrés au réseau, et n'est pas réutilisé ;
4. essayer : le gagnant prédit en silence pendant ESSAI nouveaux exemples, sans rien décider ;
5. adopter : la personne donne son accord (ou l'a donné d'avance) ; 6. surveiller : s'il devient moins bon que la méthode habituelle, il est retiré.

Sans PyTorch : ces réseaux ont quelques milliers de poids et s'entraînent en quelques secondes sur le processeur.
"""
import hashlib
import json
import math
import random
import secrets
import threading
import time
from collections import Counter
from pathlib import Path

from .memory import words
from .neural_live import paquets
from .worker import secure_write

BUCKETS = 1024
MIN_ROWS, MIN_SEALED, ESSAI, WATCH = 60, 20, 15, 30
GAIN = 0.05             # il faut battre la méthode habituelle d'au moins 5 points
KEEP_ROWS = 4000
TASKS = {"sujet": ("Reconnaître le sujet d'une demande", "les mots-clés d'Atlas", "Tu corriges le sujet sous une réponse, ou tu approuves une réponse."),
         "outil": ("Prévoir la prochaine action de l'agent", "l'action la plus fréquente", "Tu dis « Bon résultat » à la fin d'un travail de l'agent."),
         "risque": ("Repérer un travail à surveiller", "l'avis le plus fréquent", "Tu donnes ton avis à la fin d'un travail de l'agent."),
         "plugin": ("Choisir le bon plugin", "la recherche par mots", "Tu dis « Bon choix » ou « Mauvais choix » d'un plugin sous une réponse."),
         "web": ("Savoir si Internet est utile", "la décision la plus fréquente", "Tu poses des questions avec Internet sur « Automatique ». Ce réseau sert aux routes d'Atlas."),
         "duree": ("Prévoir la durée de ses travaux", "la durée la plus fréquente de ce travail", "Laisse Atlas travailler : chaque travail terminé est un exemple."),
         "avance": ("Prévoir si un travail va avancer", "ce que le travail faisait 5 minutes avant", "Laisse Atlas travailler : il compare ses prévisions à la réalité toutes les 5 minutes."),
         "etat": ("Reconnaître une question sur lui-même", "les tournures qu'Atlas connaît", "Tu dis si une réponse d'Atlas sur lui-même était bien ta question, ou tu corriges le sujet d'une réponse.")}
OWN = {"web", "duree", "avance", "etat"}           # leur propre case vaut accord : routes.py et conscience.py
FAMILIES = ({"sujet", "outil", "risque", "plugin", "web", "etat"}, {"duree", "avance"})        # v0.83.0 : réseaux qui lisent le même genre d'entrée, donc reliables entre eux


class Net:
    """Réseau « moyenne des mots, puis couche cachée facultative ». ``h`` = 0 : couche unique."""

    def __init__(self, labels, h=0, seed=0):
        r = random.Random(seed)
        self.labels, self.h, self.links = list(labels), h, []      # links : réseaux dont il écoute la réponse, [question, version]
        n = len(self.labels)
        if h:
            self.E = [[r.uniform(-0.3, 0.3) for _ in range(h)] for _ in range(BUCKETS)]
            self.W = [[r.uniform(-0.1, 0.1) for _ in range(h)] for _ in range(n)]
        else:
            self.E, self.W = [[0.0] * n for _ in range(BUCKETS)], None
        self.b = [0.0] * n

    @property
    def size(self):
        return BUCKETS * (self.h or len(self.labels)) + (len(self.labels) * self.h if self.h else 0) + len(self.labels)

    def forward(self, x):
        width = self.h or len(self.labels)
        k = 1 / math.sqrt(len(x) or 1)
        s = [0.0] * width
        for f in x:
            row = self.E[f]
            for j in range(width):
                s[j] += row[j]
        s = [v * k for v in s]
        a = [math.tanh(v) for v in s] if self.h else s
        o = [sum(w * v for w, v in zip(row, a)) + b for row, b in zip(self.W, self.b)] if self.h else [v + b for v, b in zip(a, self.b)]
        top = max(o)
        e = [math.exp(v - top) for v in o]
        t = sum(e)
        return [v / t for v in e], a, k

    def predict(self, x):
        p = self.forward(x)[0]
        i = max(range(len(p)), key=p.__getitem__)
        return self.labels[i], p[i]

    def step(self, x, target, lr, decay=1e-4):
        p, a, k = self.forward(x)
        g = [v - (i == target) for i, v in enumerate(p)]
        if self.h:
            back = [sum(g[i] * self.W[i][j] for i in range(len(g))) * (1 - a[j] ** 2) * k for j in range(self.h)]
            for i, gi in enumerate(g):
                row = self.W[i]
                for j in range(self.h):
                    row[j] -= lr * (gi * a[j] + decay * row[j])
        else:
            back = [v * k for v in g]
        for i, gi in enumerate(g):
            self.b[i] -= lr * gi
        for f in x:
            row = self.E[f]
            for j, v in enumerate(back):
                row[j] -= lr * (v + decay * row[j])

    def widen(self, extra, seed=1):
        """Ajoute des neurones sans changer une seule réponse : leurs sorties partent de zéro."""
        r = random.Random(seed)
        new = Net(self.labels, self.h + extra)
        new.E = [row + [r.uniform(-0.3, 0.3) for _ in range(extra)] for row in self.E]
        new.W = [row + [0.0] * extra for row in self.W]
        new.b, new.links = list(self.b), list(self.links)
        return new

    def dump(self):
        r = lambda m: [[round(v, 5) for v in row] for row in m]
        return {"labels": self.labels, "h": self.h, "E": r(self.E), "W": r(self.W) if self.W else None, "b": self.b, "links": self.links}

    @classmethod
    def load(cls, d):
        n = cls.__new__(cls)
        n.labels, n.h, n.E, n.W, n.b = d["labels"], d["h"], d["E"], d["W"], d["b"]
        n.links = [(str(t), int(v)) for t, v in d.get("links", []) if t in TASKS]
        return n


def train(net, rows, epochs=25, seed=0, stop=lambda: False):
    r, index = random.Random(seed), {c: i for i, c in enumerate(net.labels)}
    rows = [(x["x"], index[x["y"]]) for x in rows if x["y"] in index]
    for e in range(epochs):
        r.shuffle(rows)
        lr = 0.5 * (1 - e / epochs) + 0.02
        for i, (x, y) in enumerate(rows):
            net.step(x, y, lr)
            if i % 50 == 0:
                if stop():
                    raise InterruptedError()
                time.sleep(0.001)               # laisse vivre l'interface
    return net


def score(net, rows):
    return sum(net.predict(r["x"])[0] == r["y"] for r in rows) / len(rows) if rows else 0.0


def surely_better(wins, losses):
    """Chance d'obtenir autant de victoires par hasard : au plus une sur dix."""
    n = wins + losses
    return n > 0 and sum(math.comb(n, k) for k in range(wins, n + 1)) / 2 ** n <= 0.1


class Reflexes:
    def __init__(self, path, notify=lambda *a, **k: None, journal=lambda *a: None):
        self.seen = {}
        self.dir = Path(path) / "reflexes"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.notify, self.journal = notify, journal
        self.lock, self.busy, self.stop = threading.RLock(), "", threading.Event()
        try:
            self.state = json.loads((self.dir / "etat.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.state = {}
        self.state = {"salt": secrets.token_hex(16), "learn": True, "auto": False, "tasks": {}, **self.state}
        self.nets, self.data = {}, {}
        for t in TASKS:
            s = self.state["tasks"].setdefault(t, {})
            for k, v in (("trained", 0), ("active", 0), ("trial", 0), ("version", 0), ("ready", False), ("watch", []), ("probe", []), ("history", []), ("previous", [])):
                s.setdefault(k, v)
            self.data[t] = self._read(t)
        self.save()

    # ------------------------------------------------------------------ fichiers
    def save(self):
        secure_write(self.dir / "etat.json", json.dumps(self.state, ensure_ascii=False).encode())

    def _read(self, task):
        out = []
        try:
            for line in (self.dir / f"{task}.jsonl").read_text(encoding="utf-8").splitlines():
                try:
                    r = json.loads(line)
                    if r["y"] and all(0 <= int(f) < BUCKETS for f in r["x"]):
                        out.append(r)
                except (ValueError, KeyError, TypeError):
                    continue
        except OSError:
            pass
        return out

    def net(self, task, version):
        if not version:
            return None
        key = (task, version)
        if key not in self.nets:
            try:
                self.nets[key] = Net.load(json.loads((self.dir / f"{task}-{version}.json").read_text(encoding="utf-8")))
            except (OSError, ValueError, KeyError):
                return None
        return self.nets[key]

    def heard(self, links, x):
        """v0.83.0 : l'entrée ``x``, plus la réponse de chaque réseau relié. Un réseau n'écoute que des versions plus anciennes que lui : jamais de boucle."""
        extra = []
        for task, version in links:
            source = self.net(task, version)
            if source:
                extra += self.features("", [f"lien:{task}:{source.predict(self.heard(source.links, x))[0]}"])
        return sorted({*x, *extra}) if extra else x

    def ask(self, net, x):
        return net.predict(self.heard(net.links, x))

    def features(self, text, extra=()):
        """Numéros de mots, brouillés avec la clé de ce PC : la phrase ne peut pas être relue depuis le fichier."""
        got = {w[:20] for w in words(str(text)[:4000])} | {"=" + str(e) for e in extra}
        key = self.state["salt"].encode()
        return sorted({int.from_bytes(hashlib.blake2b(w.encode(), key=key, digest_size=2).digest(), "big") % BUCKETS for w in got})[:60]

    # ------------------------------------------------------------------ récolte
    def add(self, task, x, truth, usual, group=""):
        """Un exemple vérifié : ``truth`` vient de la personne, ``usual`` est la réponse de la méthode habituelle."""
        if not self.state["learn"] or not x or not truth or self.state["tasks"][task].get("off"):
            return
        with self.lock:
            s, row = self.state["tasks"][task], {"x": x, "y": str(truth), "u": str(usual), "g": str(group)}
            for slot, watch in (("trial", "probe"), ("active", "watch")):
                net = self.net(task, s[slot])
                if net:
                    s[watch] = (s[watch] + [[self.ask(net, x)[0] == row["y"], row["u"] == row["y"]]])[-WATCH:]
            self.data[task].append(row)
            with open(self.dir / f"{task}.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            if len(self.data[task]) > KEEP_ROWS + 500:
                cut = len(self.data[task]) - KEEP_ROWS
                self.data[task] = self.data[task][cut:]
                s["trained"] = max(0, s["trained"] - cut)
                secure_write(self.dir / f"{task}.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in self.data[task]).encode())
            self._judge_trial(task)
            self._watch(task)
            self.save()

    def _judge_trial(self, task):
        s = self.state["tasks"][task]
        if not s["trial"] or s["ready"] or len(s["probe"]) < ESSAI:
            return
        mine, usual = sum(a for a, _ in s["probe"]), sum(b for _, b in s["probe"])
        rival = s["watch"][-len(s["probe"]):] if s["active"] else []
        if mine <= usual or (rival and mine <= sum(a for a, _ in rival)):
            self._note(task, "abandonné", f"Pendant l'essai : {mine} bonnes réponses sur {len(s['probe'])}, contre {usual} pour {TASKS[task][1]}.")
            s["trial"], s["probe"] = 0, []
            return
        s["ready"] = True
        self._note(task, "prêt", f"Pendant l'essai : {mine} bonnes réponses sur {len(s['probe'])}, contre {usual} pour {TASKS[task][1]}.")
        if self.state["auto"] or task in OWN:
            self.adopt(task)
        else:
            self.notify("Un réseau créé par Atlas est prêt", f"« {TASKS[task][0]} » : il attend ton accord.", kind="reflexe")

    def _watch(self, task):
        s = self.state["tasks"][task]
        if s["active"] and len(s["watch"]) >= WATCH and sum(a for a, _ in s["watch"]) < sum(b for _, b in s["watch"]):
            self._note(task, "retiré", f"Il était devenu moins bon que {TASKS[task][1]} sur les {WATCH} derniers exemples.")
            self._back(task)

    def _note(self, task, event, text):
        s = self.state["tasks"][task]
        s["history"] = (s["history"] + [{"at": time.time(), "event": event, "text": text}])[-30:]
        self.journal(TASKS[task][0], event, text)

    # ------------------------------------------------------------------ création
    def due(self):
        for t in TASKS:
            s, rows = self.state["tasks"][t], self.data[t]
            if not s.get("off") and not s["trial"] and len(rows) >= MIN_ROWS and len(rows) - s["trained"] >= (len(rows) // 4 if not s["trained"] else MIN_SEALED) and len({r["y"] for r in rows}) > 1:
                return t
        return None

    def improve(self, task):
        """Une génération. Renvoie True si un réseau passe à l'essai."""
        with self.lock:
            s, rows = self.state["tasks"][task], list(self.data[task])
            active = self.net(task, s["active"])
        cut = s["trained"] or len(rows) - max(MIN_SEALED, len(rows) // 4)
        while 0 < cut < len(rows) and rows[cut]["g"] and rows[cut]["g"] == rows[cut - 1]["g"]:
            cut += 1                                # un même travail n'est jamais à cheval entre l'étude et l'examen
        study, sealed = rows[:cut], rows[cut:]
        labels = sorted({r["y"] for r in study})
        if len(sealed) < MIN_SEALED or len(labels) < 2:
            return False
        self.busy = TASKS[task][0]
        try:
            valid = [r for i, r in enumerate(study) if i % 5 == 4]
            learn = [r for i, r in enumerate(study) if i % 5 != 4]
            candidates = [("simple", Net(labels, 0)), ("8 neurones", Net(labels, 8)), ("16 neurones", Net(labels, 16))]
            if active and active.labels == labels and active.h:
                candidates.append((f"agrandi à {active.h + 8} neurones", active.widen(8)))
            with self.lock:
                family = next(f for f in FAMILIES if task in f)
                others = [(t, self.state["tasks"][t]["active"]) for t in TASKS if t in family and t != task and self.state["tasks"][t]["active"] and not self.state["tasks"][t].get("off")]
            for t, version in others:                    # une liaison est un candidat comme un autre : gardée seulement si elle fait mieux
                linked = Net(labels, 8)
                linked.links = [(t, version)]
                candidates.append((f"8 neurones, relié à « {TASKS[t][0]} »", linked))
            best = None
            hear = lambda net, rows: [{**r, "x": self.heard(net.links, r["x"])} for r in rows] if net.links else rows
            for name, net in candidates:
                train(net, hear(net, learn), stop=self.stop.is_set)
                got = (score(net, hear(net, valid)), -net.size - len(net.links))
                if best is None or got > best[0]:
                    best = (got, name, net)
        finally:
            self.busy = ""
        _, name, net = best
        with self.lock:
            s["trained"] = len(rows)
            mine = [self.ask(net, r["x"])[0] == r["y"] for r in sealed]
            rivals = [([r["u"] == r["y"] for r in sealed], TASKS[task][1])]
            if active:
                rivals.append(([self.ask(active, r["x"])[0] == r["y"] for r in sealed], "le réseau actuel"))
            ok = all(sum(mine) / len(sealed) >= sum(o) / len(sealed) + (GAIN if i == 0 else 0) and surely_better(sum(a and not b for a, b in zip(mine, o)), sum(b and not a for a, b in zip(mine, o)))
                     for i, (o, _) in enumerate(rivals))
            facts = f"{len(candidates)} réseaux entraînés sur {len(learn)} exemples ; retenu : {name}, {net.size} poids. Examen sur {len(sealed)} exemples jamais vus : {sum(mine) / len(sealed):.0%}, contre " \
                + " et ".join(f"{sum(o) / len(sealed):.0%} pour {n}" for o, n in rivals) + "."
            if ok:
                s["version"] += 1
                secure_write(self.dir / f"{task}-{s['version']}.json", json.dumps(net.dump()).encode())
                s.update(trial=s["version"], probe=[], ready=False)
            self._note(task, "à l'essai" if ok else "refusé", facts)
            self.save()
        return ok

    # ------------------------------------------------------------------ décisions de la personne
    def adopt(self, task):
        with self.lock:
            s = self._task(task)
            if not s["trial"] or not s["ready"]:
                raise ValueError("Aucun réseau prêt pour cette question.")
            if s["active"]:
                s["previous"] = (s["previous"] + [s["active"]])[-3:]
            s.update(active=s["trial"], trial=0, ready=False, watch=s["probe"], probe=[])
            self._note(task, "adopté", "Atlas s'en sert maintenant.")
            self.save()
        return self.status()

    def refuse(self, task):
        with self.lock:
            s = self._task(task)
            s.update(trial=0, ready=False, probe=[])
            self._note(task, "écarté", "Tu ne l'as pas gardé.")
            self.save()
        return self.status()

    def _back(self, task):
        s = self.state["tasks"][task]
        s["active"], s["watch"] = (s["previous"].pop() if s["previous"] else 0), []

    def revert(self, task):
        with self.lock:
            s = self._task(task)
            if not s["active"]:
                raise ValueError("Aucun réseau à retirer.")
            self._back(task)
            self._note(task, "retiré", "Retour au réseau précédent." if s["active"] else "Retour à la méthode habituelle.")
            self.save()
        return self.status()

    def switch(self, task, value=None):
        """v0.63.0 : interrupteur de « Créations d'Atlas ». ``value`` : éteint, corbeille, effacé, ou None pour rallumer."""
        with self.lock:
            s = self._task(task)
            if value == "effacé":
                self.forget(task)
                s = self.state["tasks"][task]
            s["off"] = value or ""
            self._note(task, value or "rallumé", "Demandé dans « Créations d'Atlas ».")
            self.save()

    def forget(self, task):
        """Efface les exemples et les réseaux de cette question."""
        with self.lock:
            self._task(task)
            for f in (self.dir / f"{task}.jsonl", *self.dir.glob(f"{task}-*.json")):
                f.unlink(missing_ok=True)
            self.data[task] = []
            self.nets = {k: v for k, v in self.nets.items() if k[0] != task}
            self.state["tasks"][task] = {"trained": 0, "active": 0, "trial": 0, "version": 0, "ready": False, "watch": [], "probe": [], "history": [], "previous": []}
            self.save()
        return self.status()

    def configure(self, data):
        with self.lock:
            for k in ("learn", "auto"):
                if k in data:
                    self.state[k] = data[k] is True
            self.save()
        return self.status()

    def _task(self, task):
        if task not in TASKS:
            raise ValueError("Question inconnue.")
        return self.state["tasks"][task]

    # ------------------------------------------------------------------ usage
    def predict(self, task, x, sure=0.6):
        """Réponse du réseau adopté, ou None s'il n'y en a pas ou s'il hésite."""
        with self.lock:
            s = self.state["tasks"][task]
            net = None if s.get("off") else self.net(task, s["active"])
        if not net or not x:
            return None
        out, hidden, _ = net.forward(self.heard(net.links, x))
        for t, _ in net.links:
            paquets.emit("CALC", "reflexe:" + t, "reflexe:" + task, f"Le réseau « {TASKS[t][0]} » donne sa réponse au réseau « {TASKS[task][0]} »")
        i = max(range(len(out)), key=out.__getitem__)
        self.seen[task] = (time.time(), [round(abs(v), 3) for v in hidden] if net.h else [], [round(v, 3) for v in out])    # v0.59.0 : activations de ce calcul, pour Atlas Neural Live
        paquets.emit("CALC", "reflexe:" + task, "s:reflexes", f"Réseau « {TASKS[task][0]} » : {net.labels[i]} ({out[i]:.0%})")
        return net.labels[i] if out[i] >= sure else None

    def learn_run(self, data):
        """Un travail approuvé montre quelle action suit quelle autre."""
        done = [x["tool"] for x in data["steps"] if x["state"] == "faite" and x["tool"] != "question"]
        with self.lock:
            habits = self.state.setdefault("habits", {})
            for before, tool in zip(["(début)"] + done, done):
                seen = habits.setdefault(before, {})
                usual = max(seen, key=seen.get) if seen else ""
                self.add("outil", self.features(data["goal"], [before]), tool, usual, data["id"])
                seen[tool] = seen.get(tool, 0) + 1
            self.save()

    def learn_verdict(self, data, good):
        rows = Counter(r["y"] for r in self.data["risque"])
        self.add("risque", self.features(data["goal"], data["rights"]), "bien" if good else "à revoir", rows.most_common(1)[0][0] if rows else "bien", data["id"])

    def status(self):
        rows = []
        for t, (name, usual, how) in TASKS.items():
            s, n = self.state["tasks"][t], len(self.data[t])
            net = self.net(t, s["active"])
            seen = s["probe"] if s["ready"] or not s["active"] else s["watch"]     # réseau proposé, sinon réseau en service
            state = "éteint" if s.get("off") else "actif" if s["active"] else "prêt" if s["ready"] else "à l'essai" if s["trial"] else "récolte"
            rows.append({"id": t, "name": name, "usual": usual, "how": how, "examples": n, "needed": max(0, (MIN_ROWS if not s["trained"] else s["trained"] + MIN_SEALED) - n), "state": state, "ready": s["ready"] and not s.get("off"),
                         "trial": len(s["probe"]) if s["trial"] else None, "trial_size": ESSAI, "weights": net.size if net else 0, "links": [TASKS[t][0] for t, _ in net.links] if net else [], "version": s["active"],
                         "score": [sum(a for a, _ in seen), sum(b for _, b in seen), len(seen)], "history": s["history"][::-1][:8]})
        return {"learn": self.state["learn"], "auto": self.state["auto"], "busy": self.busy, "tasks": rows}

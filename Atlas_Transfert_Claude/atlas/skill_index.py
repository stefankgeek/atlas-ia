"""Index des skills et agents, et choix appris (v0.70.0, AT-21).

Trois choses distinctes, toutes locales :
- ``Index`` : les vecteurs de sens de toutes les fiches, calculés en arrière-plan à la demande, par petits lots. Seul ce qui a changé est
  recalculé. Un vecteur décrit une fiche : ce n'est ni un neurone, ni une compétence apprise.
- ``Choices`` : les avis donnés par la personne (« bon choix », « mauvais choix »), gardés avec les seuls mots utiles de la demande.
- ``Net`` : un petit réseau de neurones qui apprend de ces avis à garder ou écarter une fiche. Il ne sert que s'il se trompe moins que le
  classement d'origine sur des avis mis de côté, jamais vus pendant l'entraînement.

Être choisie ou ajoutée à la consigne ne prouve rien : seul un avis explicite compte comme un résultat.
"""
import hashlib
import io
import json
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .worker import secure_write

MODEL = "paraphrase-multilingual"       # comprend le français et l'anglais, 563 Mo
BATCH = 16
MAX_CARDS = 20000
MAX_EXAMPLES = 400
MIN_EXAMPLES, MIN_RESERVED = 24, 6
SAME, NEAR = 0.75, 0.45                 # demande presque identique ; demande voisine
FEATURES = 8


def fingerprint(item):
    """Change dès qu'un mot de la fiche change, même à longueur égale."""
    return hashlib.sha256("\0".join((item["name"], item["description"], item.get("category", ""))).encode()).hexdigest()[:16]


def card_text(item):
    return f"{item['name'].replace('-', ' ')}: {item['description']}"[:1500]


# ---------------------------------------------------------------------- vecteurs de sens
class Index:
    def __init__(self, path, library, engine=None, model=lambda: ""):
        self.path = Path(path)
        self.library, self.engine, self.model = library, engine, model
        self.file, self.info_file = self.path / "skills_index.npz", self.path / "skills_index.json"
        self.lock = threading.RLock()
        self.rows = None                # {identifiant: (empreinte, vecteur)}
        self.of, self._tables, self.changes = "", {}, 0
        self.info = {"built": 0, "disabled": False, "model": ""}
        try:
            self.info.update(json.loads(self.info_file.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            pass
        self.running = self.paused = False
        self.done = self.total = self.errors = 0
        self.message, self.eta = "", None
        self.closed = threading.Event()
        self.cancel, self.busy, self.power, self.timer = threading.Event(), lambda: False, None, None

    # ----- fichier -----
    def load(self):
        with self.lock:
            model = self.model()
            if self.rows is not None and self.of == model:
                return self.rows
            self.rows, self.of, self._tables = {}, model, {}
            if model:
                try:
                    import numpy as np
                    with open(self.file, "rb") as f, np.load(f, allow_pickle=False) as z:
                        if str(z["model"]) == model:
                            self.rows = {str(i): (str(h), v) for i, h, v in zip(z["ids"], z["marks"], z["vectors"])}
                except (OSError, ValueError, KeyError, EOFError, ImportError):
                    self.rows = {}
                except Exception:           # fichier coupé en route : on recommence, rien d'autre n'en dépend
                    self.rows = {}
            return self.rows

    def save(self):
        import numpy as np
        with self.lock:
            rows = dict(self.load())
            if not rows:
                return
            out = io.BytesIO()
            np.savez(out, model=np.array(self.of), ids=np.array(list(rows)), marks=np.array([r[0] for r in rows.values()]), vectors=np.stack([r[1] for r in rows.values()]))
            secure_write(self.file, out.getvalue())

    def put(self, model, items, vectors):
        import numpy as np
        with self.lock:
            rows = self.load()
            if self.of != model:
                return
            size = len(next(iter(rows.values()))[1]) if rows else None
            for it, v in zip(items, vectors):
                v = np.asarray(v, dtype=np.float32)
                norm = float(np.linalg.norm(v))
                if v.ndim != 1 or not math.isfinite(norm) or norm == 0 or (size and len(v) != size):
                    self.errors += 1
                    continue
                size = len(v)
                rows[it["id"]] = (fingerprint(it), (v / norm).astype(np.float16))
            self.changes += 1

    def missing(self, items):
        rows = self.load()
        return [it for it in items if rows.get(it["id"], ("",))[0] != fingerprint(it)]

    def closeness(self, query, items):
        """{identifiant: proximité de sens} pour les fiches déjà indexées et inchangées."""
        import numpy as np
        with self.lock:
            rows = self.load()
            stamp = (self.of, self.changes, hash(tuple((i["id"], i["description"], i["name"]) for i in items)))
            if stamp not in self._tables:
                ids = [it["id"] for it in items if rows.get(it["id"], ("",))[0] == fingerprint(it)]
                if len(self._tables) >= 4:
                    self._tables.clear()
                self._tables[stamp] = (ids, np.stack([rows[i][1] for i in ids]).astype(np.float32) if ids else None)
            ids, matrix = self._tables[stamp]
        if matrix is None:
            return {}
        q = np.asarray(query, dtype=np.float32)
        norm = float(np.linalg.norm(q))
        if q.shape != (matrix.shape[1],) or not norm:
            return {}
        return dict(zip(ids, (matrix @ (q / norm)).tolist()))

    # ----- travail en arrière-plan -----
    def cards(self, disabled):
        rows = [i for i in self.library._all().values() if disabled or self.library.enabled(i)]
        return sorted(rows, key=lambda i: (not self.library.enabled(i), i["id"]))[:MAX_CARDS]        # les fiches allumées d'abord

    def start(self, rebuild=False, disabled=None):
        with self.lock:
            if self.running:
                raise ValueError("L'indexation est déjà en cours.")
            if disabled is not None:
                self.info["disabled"] = bool(disabled)
            model = self.model()
            if not model or not self.engine or not hasattr(self.engine, "embed"):
                raise ValueError("Il manque l'IA qui compare le sens des textes : télécharge-la d'abord.")
            self.cancel.clear()
            self.paused, self.running, self.done, self.total, self.errors, self.eta = False, True, 0, 0, 0, None
            self.message = "Lecture des fiches…"
            threading.Thread(target=self._run, args=(model, bool(rebuild)), daemon=True).start()
        return self.status()

    def _wait(self):
        """Le chat, « Tout arrêter » et la pause passent avant."""
        while not self.cancel.is_set():
            why = "En pause." if self.paused else "« Tout arrêter » est actif : reprise avec « Reprendre »." if self.power is not None and self.power.paused else "Le chat répond : l'indexation attend." if self.busy() else ""
            if not why:
                return True
            self.message = why
            self.cancel.wait(0.3)
        return False

    helpers = staticmethod(lambda kind, model: {})      # v0.82.0 : autres PC qui calculent aussi des vecteurs, branchés par le mini-datacenter

    def _vectors(self, model, texts, crew):
        """Une part pour ce PC, une pour chaque PC qui aide. Ce qu'un autre PC rate est refait ici."""
        mine, parts = texts[:BATCH], [texts[i:i + BATCH] for i in range(BATCH, len(texts), BATCH)]
        if not parts:
            return self.engine.embed(model, mine)

        def check():
            if self.cancel.is_set():
                raise ValueError("arrêt demandé")

        def far(ask, part):
            try:
                return ask(part, check)
            except Exception:
                return None
        with ThreadPoolExecutor(len(parts)) as pool:
            others = [pool.submit(far, ask, part) for ask, part in zip(crew, parts)]
            out = list(self.engine.embed(model, mine))
            for job, part in zip(others, parts):
                out += job.result() or self.engine.embed(model, part)
        return out

    def _run(self, model, rebuild):
        try:
            cards = self.cards(self.info["disabled"])
            with self.lock:
                rows = self.load()
                if rebuild:
                    rows.clear()
                    self.changes += 1
                known = self.library._all()
                for gone in [i for i in rows if i not in known]:
                    del rows[gone]
            todo = self.missing(cards)
            self.total, self.done = len(cards), len(cards) - len(todo)
            first, spent, unsaved = self.done, 0.0, 0
            k = 0
            while k < len(todo):
                if not self._wait():
                    break
                crew = list(self.helpers("skills", model).values())
                batch = todo[k:k + BATCH * (1 + len(crew))]
                self.message = "Indexation en cours…"
                t = time.monotonic()
                try:
                    vectors = self._vectors(model, [card_text(i) for i in batch], crew)
                    if len(vectors) != len(batch):
                        raise ValueError("réponse incomplète")
                except Exception as exc:
                    if k == 0:
                        raise ValueError(f"L'IA du sens ne répond pas : {exc}") from exc
                    self.errors += len(batch)
                    self.message = f"Un lot a échoué : {exc}"
                    if self.errors >= 5 * BATCH:
                        raise ValueError(f"Trop d'échecs, arrêt : {exc}") from exc
                    k += len(batch)
                    continue
                k += len(batch)
                self.put(model, batch, vectors)
                self.done += len(batch)
                took = time.monotonic() - t
                spent, unsaved = spent + took, unsaved + len(batch)
                if self.done - first >= 4 * BATCH:
                    self.eta = round(spent / (self.done - first) * (self.total - self.done))
                if unsaved >= 640:
                    self.save()
                    unsaved = 0
                if self.power is not None:
                    self.cancel.wait(self.power.rest(took))
            self.save()
            if self.cancel.is_set():
                self.message = "Indexation arrêtée. Ce qui est fait est gardé."
            else:
                self.info.update(built=int(time.time()), model=model)
                secure_write(self.info_file, json.dumps(self.info, ensure_ascii=False).encode())
                self.message = "Index à jour." if not self.errors else f"Index à jour, sauf {self.errors} fiche(s) en échec."
        except Exception as exc:
            self.message = str(exc)[:300]
        finally:
            self.running, self.paused, self.eta = False, False, None

    def halt(self):
        self.cancel.set()

    def changed(self):
        """Fiches ajoutées, modifiées ou allumées après une première indexation : la suite se fait seule, un peu plus tard."""
        if not self.info["built"] or self.info["model"] != self.model():
            return
        with self.lock:
            if self.timer:
                self.timer.cancel()
            self.timer = threading.Timer(20, self._again)
            self.timer.daemon = True
            self.timer.start()

    def _again(self):
        if self.running:
            return self.changed()
        try:
            if self.missing(self.cards(self.info["disabled"])):
                self.start()
        except ValueError:
            pass

    def close(self):
        if self.timer:
            self.timer.cancel()
        self.closed.set()
        self.cancel.set()

    def status(self):
        rows, cards = self.load(), self.cards(self.info["disabled"])
        fresh = len(cards) - len(self.missing(cards)) if rows else 0
        return {"running": self.running, "paused": self.paused, "done": self.done if self.running else fresh, "total": self.total if self.running and self.total else len(cards),
                "errors": self.errors, "eta": self.eta, "message": self.message, "built": self.info["built"], "disabled": self.info["disabled"], "model": self.model(), "suggested": MODEL}


# ---------------------------------------------------------------------- petit réseau
class Net:
    """8 entrées, 6 neurones, 1 sortie : « cette fiche convient-elle à cette demande ? »"""
    SIZE = 6

    def __init__(self, weights=None):
        self.w = weights

    def fit(self, X, y, steps=400):
        import numpy as np
        X, y, r = np.asarray(X, float), np.asarray(y, float), np.random.default_rng(7)
        w = [r.normal(0, .5, (FEATURES, self.SIZE)), np.zeros(self.SIZE), r.normal(0, .5, self.SIZE), np.zeros(1)]
        balance = np.where(y > .5, .5 / max(1, y.sum()), .5 / max(1, (1 - y).sum()))
        m, v = [np.zeros_like(a) for a in w], [np.zeros_like(a) for a in w]
        for t in range(1, steps + 1):
            h = np.tanh(X @ w[0] + w[1])
            p = 1 / (1 + np.exp(-np.clip(h @ w[2] + w[3], -30, 30)))
            e = (p - y) * balance
            back = np.outer(e, w[2]) * (1 - h * h)
            grads = [X.T @ back + 2e-3 * w[0], back.sum(0), h.T @ e + 2e-3 * w[2], np.array([e.sum()])]
            for i, g in enumerate(grads):
                m[i] = .9 * m[i] + .1 * g
                v[i] = .999 * v[i] + .001 * g * g
                w[i] = w[i] - .03 * (m[i] / (1 - .9 ** t)) / (np.sqrt(v[i] / (1 - .999 ** t)) + 1e-8)
        self.w = w
        return self

    def __call__(self, X):
        import numpy as np
        h = np.tanh(np.asarray(X, float) @ self.w[0] + self.w[1])
        return 1 / (1 + np.exp(-np.clip(h @ self.w[2] + self.w[3], -30, 30)))


# ---------------------------------------------------------------------- avis de la personne
class Choices:
    def __init__(self, path):
        self.file = Path(path) / "skills_choix.json"
        self.lock = threading.RLock()
        self.data = {"examples": [], "used": {}}
        try:
            data = json.loads(self.file.read_text(encoding="utf-8"))
            if isinstance(data.get("examples"), list) and isinstance(data.get("used"), dict):
                self.data = {"examples": [e for e in data["examples"] if isinstance(e, dict) and isinstance(e.get("words"), list) and isinstance(e.get("votes"), dict)][-MAX_EXAMPLES:],
                             "used": {str(k): int(v) for k, v in data["used"].items()}}
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        self.net, self.exam = None, {"active": False, "examples": 0, "reserved": 0}
        self.trained = False

    def _save(self):
        secure_write(self.file, json.dumps(self.data, ensure_ascii=False).encode())

    @staticmethod
    def alike(a, b):
        a, b = set(a), set(b)
        return len(a & b) / math.sqrt(len(a) * len(b)) if a and b else 0.0

    def used(self, idents):
        """Fiches ajoutées à la consigne. Leur part dans la réponse reste inconnue."""
        with self.lock:
            for i in idents:
                self.data["used"][i] = self.data["used"].get(i, 0) + 1
            if len(self.data["used"]) > 2000:
                self.data["used"] = dict(sorted(self.data["used"].items(), key=lambda r: -r[1])[:1500])
            try:
                self._save()
            except OSError:
                pass

    def vote(self, words, ident, value, facts):
        """``value`` : True, False, ou None pour retirer l'avis. Le dernier avis sur la même demande remplace le précédent."""
        words = sorted(set(words))[:40]
        if len(words) < 2:
            raise ValueError("Cette demande est trop courte pour en tirer une leçon. Donne ton avis sur une demande plus précise.")
        with self.lock:
            row = next((e for e in self.data["examples"] if e["words"] == words), None)
            if row is None:
                row = {"words": words, "votes": {}}
            else:
                self.data["examples"].remove(row)
            row["at"] = int(time.time())
            row["votes"].pop(ident, None)
            if value is not None:
                row["votes"][ident] = {"ok": bool(value), "x": [round(float(f), 4) for f in facts]}
            if row["votes"]:
                self.data["examples"] = (self.data["examples"] + [row])[-MAX_EXAMPLES:]
            self._save()
            self.train()
            return self.record(ident)

    def forget(self):
        with self.lock:
            self.data = {"examples": [], "used": {}}
            self._save()
            self.train()
            return self.status()

    def record(self, ident):
        votes = [e["votes"][ident]["ok"] for e in self.data["examples"] if ident in e["votes"]]
        return {"bons": sum(votes), "mauvais": len(votes) - sum(votes), "choisie": self.data["used"].get(ident, 0)}

    def opinions(self, words):
        """{identifiant: True ou False} d'après les demandes presque identiques. Des avis qui se contredisent s'annulent."""
        total = {}
        for e in self.data["examples"]:
            near = self.alike(words, e["words"])
            if near >= SAME:
                for ident, v in e["votes"].items():
                    total[ident] = total.get(ident, 0) + (near if v["ok"] else -near)
        return {i: s > 0 for i, s in total.items() if abs(s) > 0.3}

    def _inputs(self, words, ident, facts, examples):
        near, good, seen = 0.0, 0, 0
        for e in examples:
            v = e["votes"].get(ident)
            if v is None:
                continue
            seen, good = seen + 1, good + v["ok"]
            a = self.alike(words, e["words"])
            near += a * (1 if v["ok"] else -1) if a >= NEAR else 0
        # Sans avis, les deux valeurs restent neutres : une fiche nouvelle n'est pas pénalisée.
        return [*facts[:FEATURES - 2], math.tanh(near), (good + 1) / (seen + 2) - 0.5]

    def train(self):
        """Quelques centièmes de seconde, jamais pendant une réponse."""
        with self.lock:
            self.trained, self.net = True, None
            examples = [e for e in self.data["examples"] if all(len(v.get("x", [])) == FEATURES - 2 for v in e["votes"].values())]
            aside = {id(e) for e in examples if int(hashlib.sha256(" ".join(e["words"]).encode()).hexdigest(), 16) % 4 == 0}
            learn, reserved = [e for e in examples if id(e) not in aside], [e for e in examples if id(e) in aside]

            def table(rows, base):
                X, y = [], []
                for e in rows:
                    others = [o for o in base if o is not e]
                    for ident, v in e["votes"].items():
                        X.append(self._inputs(e["words"], ident, v["x"], others))
                        y.append(v["ok"])
                return X, y
            X, y = table(learn, learn)
            Xr, yr = table(reserved, learn)
            self.exam = {"active": False, "examples": len(y), "reserved": len(yr)}
            if len(y) + len(yr) < MIN_EXAMPLES or len(yr) < MIN_RESERVED or len(set(y)) < 2 or len(set(yr)) < 2:
                return
            try:
                net = Net().fit(X, y)
                keep = [bool(p >= 0.5) for p in net(Xr)]
            except ImportError:
                return
            before = [x[0] > 0 for x in Xr]                              # le classement d'origine aurait-il proposé cette fiche ?
            good = lambda guess: sum(a == b for a, b in zip(guess, yr))
            self.exam.update(before=good(before), after=good(keep))
            if good(keep) > good(before):
                self.net = net
                self.exam["active"] = True

    def judge(self, words, rows):
        """Probabilité qu'une fiche convienne, pour [(identifiant, faits)], ou None si le réseau n'a pas fait ses preuves."""
        if not self.trained:
            self.train()
        net = self.net
        if net is None or not rows:
            return None
        return [float(p) for p in net([self._inputs(words, i, f, self.data["examples"]) for i, f in rows])]

    def status(self):
        if not self.trained:
            self.train()
        return {**self.exam, "needed": MIN_EXAMPLES}

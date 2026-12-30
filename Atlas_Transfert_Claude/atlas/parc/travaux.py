"""Travaux confiés à un autre PC relié (v0.77.0).

- Un PC ne télécommande pas l'autre : il lui confie un but. C'est l'Atlas de là-bas qui travaille, avec ses logiciels permis, ses lieux ouverts,
  ses protections, sa touche Échap et son journal.
- Rien n'est accepté tant que la personne ne l'a pas permis sur le PC qui travaille. Le refuser arrête tout de suite les travaux reçus.
- Le PC qui aide appelle l'autre, comme pour le reste du mini-datacenter ; chacun montre sa liste, l'autre répond. Un message perdu est renvoyé.
- Lancer des commandes, Google et les connecteurs ne se confient jamais à distance.
"""
import http.client
import json
import re
import secrets
import threading
import time

from ..worker import secure_write
from . import appareil

QUICK, SLOW, KEEP = 3, 10, 60               # secondes entre deux passages, pendant un travail et sinon ; travaux gardés en liste
RIGHTS = ("dossier", "ecriture", "web", "code", "memoire", "navigateur", "pc")
OLD = "L'Atlas de l'autre PC est trop ancien pour recevoir un travail : mets-le à jour."
END = ("termine", "echec", "arrete", "refuse")


def text(value, size):
    return str(value or "")[:size]


def clean_state(data):
    """Ce que l'autre PC dit d'un travail, réduit à ce que l'écran affiche."""
    p = data.get("attend") if isinstance(data.get("attend"), dict) else None
    steps = data.get("etapes") if isinstance(data.get("etapes"), list) else []
    state = text(data.get("etat"), 20)
    return {"etat": state if state in (*END, "prevoit", "en_cours", "accord", "interrompu") else "en_cours", "resume": text(data.get("resume"), 4000), "erreur": text(data.get("erreur"), 500),
            "attend": {"id": text(p.get("id"), 20), "genre": "question" if p.get("genre") == "question" else "accord", "texte": text(p.get("texte"), 600), "detail": text(p.get("detail"), 1500)} if p else None,
            "etapes": [{"outil": text(s.get("outil"), 40), "cible": text(s.get("cible"), 120), "etat": text(s.get("etat"), 12)} for s in steps[-12:] if isinstance(s, dict)]}


class Travaux:
    def __init__(self, parc):
        self.parc, self.lock = parc, threading.RLock()
        self.file = parc.file.parent / "parc-travaux.json"
        self.links, self.next = {}, 0.0             # liaison -> {permis, lieux, logiciels, quand, texte}
        self.sent, self.got = {}, {}                # travaux confiés d'ici ; « liaison:id » -> {run, erreur, quand}
        try:
            data = json.loads(self.file.read_text(encoding="utf-8"))
            self.sent = {k: v for k, v in data["envoyes"].items() if isinstance(v, dict)}
            self.got = {k: v for k, v in data["recus"].items() if isinstance(v, dict)}
        except (OSError, ValueError, KeyError, AttributeError):
            pass

    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while not self.parc.closing.wait(1):
            try:
                self.tick()
            except Exception as exc:                # un passage raté ne doit jamais gêner le reste
                self.parc.say(f"Travail à distance : {text(exc, 200) or type(exc).__name__}")
                self.next = time.monotonic() + 60

    def tick(self):
        for link in {k.split(":")[0] for k in list(self.got)}:
            if not self.allowed(link):              # permission coupée, PC retiré ou mis en pause : ses travaux s'arrêtent dans la seconde
                self.drop(link)
        if time.monotonic() < self.next or self.parc.held and not self.live():
            return
        config = self.parc.lent()
        self.next = time.monotonic() + (QUICK if self.live() else SLOW)
        if config and config.get("actif") is not False and not config.get("fin"):
            self.visit(config)

    def save(self):
        with self.lock:
            secure_write(self.file, json.dumps({"envoyes": self.sent, "recus": self.got}, ensure_ascii=False).encode())

    @property
    def agent(self):
        plus = getattr(self.parc.state, "plus", None)
        return plus.agent if plus else None

    def live(self):
        return any(j["etat"] not in END for j in list(self.sent.values())) or any((r := self.run(v)) and r.data["state"] not in END for v in list(self.got.values()))

    # ------------------------------------------------------------------ permission, de ce côté
    def config(self, link):
        return (self.parc.lent() or {}) if link == "chez" else self.parc.device(link)

    def allowed(self, link):
        c = self.config(link)
        return c.get("travaux") is True and not c.get("fin") and c.get("actif") is not False

    def allow(self, link, on):
        if on and self.config(link).get("fin"):
            raise ValueError("Ce prêt est limité dans le temps : l'autre PC ne peut pas y confier de travail.")
        self.parc.set_link(link, "travaux", bool(on))
        if not on:
            self.drop(link)
        self.next = 0.0

    def drop(self, link):
        """Plus permis, ou « Tout arrêter » : ce qui vient de ce PC s'arrête."""
        for key, row in list(self.got.items()):
            run = self.run(row)
            if key.startswith(link + ":") and run and run.data["state"] not in END:
                self.agent.stop(run.id)

    # ------------------------------------------------------------------ travaux reçus
    def run(self, row):
        return self.agent.runs.get(row.get("run")) if self.agent and row.get("run") else None

    def take(self, link, job):
        """Un travail demandé par l'autre PC : le lancer une seule fois, l'arrêter, ou lui transmettre une réponse."""
        ident = str(job.get("id", ""))
        if not re.fullmatch(r"[0-9a-f]{24}", ident):
            return
        key = f"{link}:{ident}"
        row = self.got.get(key)
        if row is None:
            if job.get("arret") is True:
                row = {"erreur": "Arrêté avant de commencer.", "etat": "arrete"}
            elif job.get("commence") is True:
                row = {"erreur": "L'autre PC n'a plus trace de ce travail."}
            elif not self.allowed(link):
                return                              # pas encore permis : la demande attend, rien n'est gardé
            elif self.parc.held or not self.agent:
                return
            else:
                rights = [r for r in RIGHTS if isinstance(job.get("droits"), list) and r in job["droits"]]
                try:
                    view = self.agent.start(text(job.get("but"), 4000), text(job.get("dossier"), 400), rights, plan=False, source="pc", guarded=True)
                    row = {"run": view["id"]}
                    self.parc.say(f"Travail reçu de « {self.who(link)} » : {text(job.get('but'), 80)}")
                except ValueError as exc:
                    row = {"erreur": text(exc, 300)}
            self.got[key] = {**row, "quand": time.time()}
            while len(self.got) > 200:
                self.got.pop(min(self.got, key=lambda k: self.got[k].get("quand", 0)))
            self.save()
            return
        run = self.run(row)
        if not run or run.data["state"] in END:
            return
        if job.get("arret") is True or not self.allowed(link):
            self.agent.stop(run.id)
            return
        r, p = job.get("reponse"), run.data["pending"]
        if isinstance(r, dict) and p and r.get("id") == p["id"]:
            try:
                self.agent.reply(run.id, p["id"], r.get("ok") is True, text(r.get("texte"), 2000))
            except ValueError:
                pass                                # déjà répondu là-bas

    def state(self, row):
        run = self.run(row)
        if not run:
            return {"etat": row.get("etat") or "echec", "erreur": row.get("erreur") or "Ce travail a été effacé sur l'autre PC."}
        d = run.data
        p = d["pending"]
        wait = None
        if p and p["kind"] == "plan":
            wait = {"id": p["id"], "genre": "accord", "texte": "Valider son plan ?", "detail": "\n".join(p.get("plan") or [])[:1500]}
        elif p:
            detail = "\n".join(f"{k} : {v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}" for k, v in (p.get("arguments") or {}).items())
            wait = {"id": p["id"], "genre": "question" if p["kind"] == "question" else "accord", "texte": p.get("text") or p.get("label") or "", "detail": detail[:1500]}
        return {"etat": d["state"], "resume": d["summary"], "erreur": d["error"], "attend": wait,
                "etapes": [{"outil": s["tool"], "cible": s.get("target") or "", "etat": s["state"]} for s in list(d["steps"])[-12:]]}

    # ------------------------------------------------------------------ échange
    def message(self, link):
        ok = self.allowed(link)
        with self.lock:
            if self.parc.held:
                for j in self.sent.values():
                    if j["etat"] not in END:
                        j["arret"] = True
            jobs = [{k: j[k] for k in ("id", "but", "dossier", "droits")} | {"commence": j["etat"] != "attente", "arret": j.get("arret") is True, "reponse": j.get("reponse")} for j in self.sent.values() if j["liaison"] == link and j["etat"] not in END]
            asked = (self.links.get(link) or {}).get("suivis", [])
            states = {i: self.state(self.got[f"{link}:{i}"]) for i in asked if f"{link}:{i}" in self.got}
        out = {"permis": ok, "travaux": jobs, "etats": states}
        if ok and self.agent:
            access, apps = self.agent.access, getattr(self.parc.state.plus, "apps", None)
            out["lieux"] = [p["path"] for p in access.places][:40] if access and access.on else []
            out["logiciels"] = bool(apps and apps.on and (apps.all or apps.apps))
        return out

    def hear(self, link, data):
        jobs = [j for j in data.get("travaux", []) if isinstance(j, dict)][:20] if isinstance(data.get("travaux"), list) else []
        states = data.get("etats") if isinstance(data.get("etats"), dict) else {}
        with self.lock:
            places = data.get("lieux") if isinstance(data.get("lieux"), list) else []
            self.links[link] = {"permis": data.get("permis") is True, "lieux": [text(p, 400) for p in places[:40]], "logiciels": data.get("logiciels") is True, "quand": time.time(), "texte": "",
                                "suivis": [str(j.get("id", "")) for j in jobs]}
            for j in jobs:
                self.take(link, j)
            changed = False
            for i, s in states.items():
                job = self.sent.get(i)
                if job and job["liaison"] == link and job["etat"] not in END and isinstance(s, dict):
                    new = clean_state(s)
                    if new["etat"] == "interrompu" and job.get("arret"):
                        new["etat"] = "arrete"
                    if job.get("reponse") and (not new["attend"] or new["attend"]["id"] != job["reponse"]["id"]):
                        job["reponse"] = None
                    changed |= any(job.get(k) != v for k, v in new.items())
                    job.update(new)
                    if job["etat"] in END:
                        self.tell(job)
            if changed:
                self.save()

    def tell(self, job):
        plus = getattr(self.parc.state, "plus", None)
        if plus and hasattr(plus, "notices"):
            plus.notices.add("Travail terminé" if job["etat"] == "termine" else "Travail non terminé", f"{self.who(job['liaison'])} : {job['but'][:80]}", kind="fin")

    def answer(self, link, data):
        """Appelé par la porte : un PC relié passe."""
        self.hear(link, data)
        return self.message(link)

    def visit(self, config):
        link = appareil.Link(config["hosts"], config["port"], config["fingerprint"], config["id"], config["token"])
        try:
            self.hear("chez", link.call("/travaux", self.message("chez"), 20))
        except PermissionError:
            pass                                    # retiré par l'autre PC : Join.tick s'en occupe
        except ValueError as exc:
            old = "Action inconnue" in str(exc)
            self.links["chez"] = {"permis": False, "lieux": [], "logiciels": False, "quand": 0, "texte": OLD if old else text(exc, 200), "suivis": []}
            self.next = time.monotonic() + (600 if old else 60)
        except (OSError, http.client.HTTPException):
            self.next = time.monotonic() + 15       # l'autre PC est éteint

    # ------------------------------------------------------------------ travaux confiés d'ici
    def who(self, link):
        return ((self.parc.lent() or {}).get("chez") or "l'autre PC") if link == "chez" else self.parc.name(link)

    def send(self, link, goal, folder="", rights=None):
        goal, folder = str(goal or "").strip(), str(folder or "").strip()
        if self.parc.held:
            raise ValueError("Tout est arrêté : appuie d'abord sur « Reprendre ».")
        other = self.links.get(link) or {}
        if link not in {row[0] for row in self.parc.exchange.linked()}:
            raise ValueError("PC introuvable.")
        if not other.get("permis"):
            raise ValueError(f"Sur « {self.who(link)} », permets d'abord à ce PC de lui confier du travail, dans « Mes autres PC ».")
        if not 5 <= len(goal) <= 4000:
            raise ValueError("Décris le but en 5 à 4000 caractères.")
        if sum(j["etat"] not in END for j in self.sent.values()) >= 6:
            raise ValueError("Trop de travaux en même temps : attends la fin de l'un d'eux.")
        ident = secrets.token_hex(12)
        with self.lock:
            self.sent[ident] = {"id": ident, "liaison": link, "but": goal, "dossier": folder[:400], "droits": [r for r in RIGHTS if r in (rights or ())], "quand": time.time(), "etat": "attente", "resume": "", "erreur": "",
                                "attend": None, "etapes": [], "reponse": None, "arret": False}
            done = sorted((j for j in self.sent.values() if j["etat"] in END), key=lambda j: -j["quand"])[KEEP:]
            for j in done:
                del self.sent[j["id"]]
            self.save()
        self.next = 0.0

    def job(self, ident):
        if ident not in self.sent:
            raise ValueError("Travail inconnu.")
        return self.sent[ident]

    def reply(self, ident, pending, ok, words=""):
        job = self.job(ident)
        with self.lock:
            if not job["attend"] or job["attend"]["id"] != str(pending) or job.get("reponse"):
                raise ValueError("Cette demande a déjà reçu une réponse ou a expiré.")
            job["reponse"] = {"id": str(pending), "ok": ok is True, "texte": text(words, 2000)}
            self.save()
        self.next = 0.0

    def stop(self, ident):
        job = self.job(ident)
        with self.lock:
            job["arret"] = True
            self.save()
        self.next = 0.0

    def forget(self, ident):
        job = self.job(ident)
        if job["etat"] not in END and not job["arret"]:
            raise ValueError("Arrête d'abord ce travail.")
        with self.lock:
            del self.sent[ident]
            self.save()

    # ------------------------------------------------------------------ écran
    def view(self):
        out = []
        for i, name, on, seen, end in self.parc.exchange.linked():
            o = self.links.get(i) or {}
            out.append({"id": i, "nom": name, "active": on, "present": seen, "fin": end, "ici": self.allowed(i), "permis": o.get("permis") is True and on and not end, "lieux": o.get("lieux", []), "logiciels": o.get("logiciels") is True, "texte": o.get("texte", "")})
        jobs = [{**{k: j[k] for k in ("id", "but", "dossier", "quand", "etat", "resume", "erreur", "attend", "etapes")}, "pc": self.who(j["liaison"]), "repondu": bool(j.get("reponse")), "arret": j.get("arret") is True} for j in sorted(self.sent.values(), key=lambda j: -j["quand"])]
        return {"liens": out, "travaux": jobs}

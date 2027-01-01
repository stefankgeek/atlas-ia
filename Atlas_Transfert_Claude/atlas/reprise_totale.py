"""« Tout reprendre en entier » (v0.88.0) : un seul bouton refait tout l'apprentissage, étape par étape.

Documents du PC et leurs fiches, sites appris, apprentissage web, index, puis tri des doublons. Chaque étape est faite par le
travail de fond qui la connaît déjà (``apprendre_pc``, ``site_web``, ``veille``, ``explorer``, ``sens``) : ici, l'ordre, la pause,
la suite après une fermeture, et la liste de ce qui n'a pas pu être refait.

- Rien n'est vidé : un texte, une note ou une fiche sert jusqu'à son remplacement. Ce que la personne a corrigé n'est pas touché.
- Un doublon est éteint (``notes.off``), jamais supprimé : « Annuler le tri » rallume tout.
"""
import hashlib
import json
import re
import sys
import threading
import time
from pathlib import Path

from . import relecture_notes
from .explorer import online
from .site_web import KEPT, note_body
from .worker import secure_write

FILE = "reprise.json"
STEPS = {"documents": "Documents du PC et leurs fiches", "sites": "Sites appris", "web": "Apprentissage web", "index": "Index de la mémoire", "doublons": "Tri des doublons"}
GUESS = {"document": 3, "fiche": 60, "page": 45, "passage": .08}       # secondes, tant qu'Atlas n'a rien mesuré sur ce PC
RETRY, TRIES = 600, 3           # un site muet est réessayé toutes les 10 minutes, trois fois
IDLE = 15                       # tours sans travail avant de dire qu'une étape est finie malgré des restes
OLD_CUT = (348_000, 350_000)    # longueur d'un document coupé par une ancienne version


class Reprise:
    EVERY = 2

    def __init__(self, path, state):
        self.path, self.state, self.memory = Path(path) / FILE, state, state.memory
        self.told = lambda title, text: None
        self.lock, self.closing, self.idle, self.message = threading.RLock(), threading.Event(), 0, ""
        self.data = {"etat": "", "tout": True, "choix": [], "etapes": [], "lancee": False, "depart": 0.0, "fin": 0.0, "total": {}, "reste": {}, "essais": {}, "notes": [], "eteints": [], "annule": False, "entier": False}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            self.data.update({k: raw[k] for k in self.data if k in raw and type(raw[k]) in (type(self.data[k]), int, float)})
            self.data["etapes"] = [x for x in self.data["etapes"] if x in STEPS]
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def close(self):
        self.closing.set()
        if self.thread is not threading.current_thread():
            self.thread.join(timeout=10)

    def _save(self):
        secure_write(self.path, json.dumps(self.data, ensure_ascii=False).encode())

    @property
    def active(self):
        return self.data["etat"] in ("en_cours", "pause")

    def light(self):
        """Pour l'index : pendant la reprise, seuls les textes nouveaux ou changés, aussitôt. Les anciens passent à l'étape « index »."""
        return self.active and "index" in self.data["etapes"] and self.data["etapes"][0] != "index"

    # ------------------------------------------------------------------ aperçu
    def preview(self, everything=True):
        """Ce qui serait refait, partie par partie, avec une durée estimée. Rien ne démarre."""
        s, sense = self.state, self.state.sense
        pc, ready = s.pc_learner.again(everything), sense.on and bool(sense.model())
        sites, topics, notes = s.sites.redo_count(everything), s.topics.redo_count(everything), s.explorer.redo_count(everything)
        texts, pieces, total = sense.partial()
        count = total if everything else pieces
        sheet, text = s.pc_learner.pace(), sense.pace()
        with self.memory.connect() as c:
            on = c.execute("SELECT count(*) FROM notes WHERE off=0").fetchone()[0]
        rows = {
            "documents": {"documents": pc["documents"], "fiches": pc["fiches"], "secondes": pc["documents"] * GUESS["document"] + pc["fiches"] * (sheet or GUESS["fiche"])},
            "sites": {"pages": sites[0], "sites": sites[1], "secondes": sites[0] * (sites[2] or GUESS["page"])},
            "web": {"pages": topics[0] + notes, "sites": topics[1], "secondes": topics[0] * (topics[2] or GUESS["page"]) + notes * GUESS["page"]},
            "index": {"textes": (on if everything else texts) if ready else 0, "passages": count if ready else 0, "pret": ready, "secondes": ((on if everything else texts) * text if text else count * GUESS["passage"]) if ready else 0},
            "doublons": {"textes": on, "secondes": on * .02},
        }
        return {"parties": [{"id": k, "nom": STEPS[k], **{x: round(y) if x == "secondes" else y for x, y in v.items()}} for k, v in rows.items()], "etat": self.view()}

    # ------------------------------------------------------------------ boutons
    def _may(self):
        if self.state.share.halted:
            raise ValueError("Tout est arrêté : appuie d'abord sur « Reprendre ».")
        if not self.state.sites.allowed():
            raise ValueError("Mode indépendance stricte : cette fonction est coupée.")

    def start(self, everything=True, choice=None):
        self._may()
        steps = [x for x in STEPS if choice is None or x in choice]
        if not steps:
            raise ValueError("Coche au moins une partie à refaire.")
        with self.lock:
            if self.active:
                raise ValueError("Une reprise est déjà en cours.")
            self.data.update(etat="en_cours", tout=bool(everything), choix=steps, etapes=list(steps), lancee=False, depart=time.time(), fin=0.0, total={}, reste={}, essais={}, notes=[], eteints=[], annule=False, entier=self.state.sense.complete)
            self.idle, self.message = 0, ""
            sense = self.state.sense
            if "index" in steps and sense.on and sense.model():
                sense.complete = True               # chaque texte relu part à l'index en entier, aussitôt
                sense._save()
            self._save()
        return self.view()

    def pause(self, value):
        s = self.state
        if value:
            with self.lock:
                if self.data["etat"] != "en_cours":
                    return self.view()
                self.data["etat"], self.message = "pause", ""
                self._save()
            step = self._step()
            if step == "documents":
                s.pc_learner.pause(True)
            elif step == "index":
                s.sense.pause(True)
            elif step in ("sites", "web"):
                if step == "web":
                    s.explorer.halt_redo()
                for site in self._job(step).redoing():
                    if site["state"] in ("en_cours", "en_attente"):
                        self._job(step).pause(site["id"])
            return self.view()
        self._may()
        with self.lock:
            if self.data["etat"] != "pause":
                return self.view()
            step = self._step()
            if step == "documents" and s.pc_learner.paused:
                s.pc_learner.pause(False)
            elif step == "index" and s.sense.paused:
                s.sense.pause(False)
            elif step in ("sites", "web"):
                for site in self._job(step).redoing():
                    self._job(step).retry(site["id"])
            self.data.update(etat="en_cours", essais={})
            self.idle, self.message = 0, ""
            self._save()
        return self.view()

    def stop(self):
        """Abandonne la suite. Ce qui n'est pas encore relu garde sa version d'avant."""
        self.pause(True)
        with self.lock:
            if not self.active:
                return self.view()
            step = self._step()
            if step == "documents":
                self.state.pc_learner.give_up()
            elif step in ("sites", "web"):
                self._abandon(step)
            sense = self.state.sense
            sense.complete = sense.complete and self.data["entier"]
            sense._save()
            if step == "index" and sense.on and sense.model():
                sense.give_up()
            self.data.update(etat="arretee", etapes=[], fin=time.time())
            self._save()
        return self.view()

    def _abandon(self, step):
        job, end = self._job(step), time.monotonic() + 30
        while job.running and time.monotonic() < end:
            time.sleep(.1)
        for site in job.redoing():
            try:
                job.give_up(site["id"], "reprise arrêtée")
            except ValueError as exc:
                self._note(str(exc))
        if step == "web":
            self.state.explorer.give_up()

    def undo(self):
        """« Annuler le tri » : tout ce que le tri a éteint sert de nouveau."""
        with self.lock:
            ids = self.data["eteints"]
            self.state.reviewer.notes.put(ids, True)
            self.data.update(eteints=[], annule=bool(ids) or self.data["annule"])
            self._save()
        return {**self.view(), "rallumes": len(ids)}

    # ------------------------------------------------------------------ état
    def _step(self):
        return self.data["etapes"][0] if self.data["lancee"] and self.data["etapes"] else ""

    def _job(self, step):
        return self.state.sites if step == "sites" else self.state.topics

    def _note(self, text):
        if text not in self.data["notes"]:
            self.data["notes"] = [*self.data["notes"], text[:300]][-20:]

    def view(self):
        d = self.data
        step = d["etapes"][0] if d["etapes"] else ""
        rows = [{"id": x, "nom": STEPS[x], "etat": "fait" if x not in d["etapes"] and d["etat"] != "arretee" else "en_cours" if x == step else "a_faire" if x in d["etapes"] else "", "total": d["total"].get(x, 0), "reste": d["reste"].get(x, 0)} for x in d["choix"]]
        return {"etat": d["etat"], "tout": d["tout"], "message": self.message, "etapes": rows, "depart": d["depart"], "fin": d["fin"], "notes": d["notes"], "eteints": len(d["eteints"]), "annule": d["annule"]}

    def leftovers(self, limit=300):
        """Ce qui n'a pas pu être relu, avec la raison. L'ancienne version sert toujours."""
        out = []
        with self.memory.connect() as c:
            for r in c.execute("SELECT title,url,result FROM site_pages WHERE redo=2 UNION ALL SELECT n.title,l.url,l.why FROM learned l JOIN notes n ON n.id=l.note WHERE l.redo=2"):
                out.append({"genre": "page", "titre": r[0] or r[1], "lieu": r[1], "motif": r[2].removeprefix(KEPT)})
        known = set()
        with self.state.pc_learner._db() as c:
            for r in c.execute("SELECT path,note,motif FROM fichiers WHERE note IS NOT NULL"):
                known.add(r[1])
                if r[2].startswith(KEPT):
                    out.append({"genre": "document", "titre": Path(r[0]).name, "lieu": r[0], "motif": r[2].removeprefix(KEPT)})
        with self.memory.connect() as c:
            for r in c.execute("SELECT id,title FROM notes WHERE kind='document' AND length(text) BETWEEN ? AND ?", OLD_CUT):
                if r[0] not in known:
                    out.append({"genre": "document", "titre": r[1], "lieu": "", "motif": "importé à la main et coupé : importe de nouveau le fichier"})
        return {"total": len(out), "liste": out[:limit]}

    # ------------------------------------------------------------------ travail
    def _loop(self):
        while not self.closing.wait(self.EVERY):
            try:
                self.turn()
            except Exception as exc:
                print("Reprise :", repr(exc), file=sys.stderr)
                self.message = "Un souci passager : " + str(exc)[:200]

    def turn(self):
        """Un tour : lance l'étape suivante, ou regarde où en est celle en cours."""
        with self.lock:
            d = self.data
            if d["etat"] != "en_cours" or self.closing.is_set():
                return
            if self.state.share.halted:
                self.message = "« Tout arrêter » est actif : appuie sur « Reprendre »."
                return
            if not self.state.sites.allowed():
                self.message = "Mode indépendance stricte : la reprise attend un autre mode."
                return
            if not d["etapes"]:
                return self._finish()
            step = d["etapes"][0]
            if step == "doublons":
                d["lancee"] = True
            elif step == "index" and self.state.sense.on and not (self.state.sense.model() or self.state.sense.sure):
                self.message = "En attente du moteur local."
                return
            elif not d["lancee"]:
                self.message, self.idle = "Préparation : " + STEPS[step], 0
                d["total"][step] = getattr(self, "_start_" + step)()
                d["lancee"] = True
                self._save()
                return
        if step == "doublons":                      # long : les boutons répondent pendant ce temps
            left = self._sort_doubles()
        else:
            with self.lock:
                if d["etat"] != "en_cours":
                    return
                left = getattr(self, "_look_" + step)()
        with self.lock:
            if d["etat"] != "en_cours" or left is None:
                return
            changed = d["reste"].get(step) != left
            d["reste"][step] = left
            if not left or self.idle >= IDLE:
                d["etapes"], d["lancee"], self.idle = d["etapes"][1:], False, 0
                changed = True
            if changed:
                self._save()

    def _finish(self):
        self.data.update(etat="terminee", fin=time.time())
        self.message = ""
        self._save()
        n, off = self.leftovers(1)["total"], len(self.data["eteints"])
        self.told("Tout a été repris", " ".join(x for x in ("Atlas a relu ce que tu avais choisi.", f"{n} texte(s) gardent leur ancienne version : la liste est dans « Mémoire locale »." if n else "", f"{off} doublon(s) mis de côté." if off else "") if x))

    def _hold(self, why):
        """Un travail de fond est en pause : la reprise aussi, jusqu'au clic de la personne."""
        self.data["etat"], self.message = "pause", why
        self._save()

    # ----- documents
    def _start_documents(self):
        try:
            self.state.pc_learner.again(self.data["tout"], True)
        except ValueError as exc:
            self._note("Documents du PC non relus : " + str(exc))
            return 0
        return sum(self.state.pc_learner.redoing())

    def _look_documents(self):
        pc = self.state.pc_learner
        docs, sheets = pc.redoing()
        if docs + sheets and pc.paused:
            return self._hold(pc.note or "La lecture des documents est en pause.")
        self.idle = 0 if pc.running else self.idle + 1
        if docs + sheets and not pc.running and self.idle == IDLE // 2:
            pc.tick()
        self.message = pc.message if pc.running and (pc.resting or pc.pacing) else " : ".join(x for x in (pc.step or "Lecture des documents", pc.now) if x)
        if docs + sheets and self.idle >= IDLE:
            self._note(f"{docs + sheets} document(s) ou fiche(s) n'ont pas pu être refaits. Atlas réessaiera à son passage de chaque jour.")
        return docs + sheets

    # ----- sites et web
    def _start_sites(self):
        self.state.sites.redo(self.data["tout"])
        return self.state.sites.redo_left()

    def _start_web(self):
        self.state.topics.redo(self.data["tout"])
        return self.state.topics.redo_left() + self.state.explorer.redo_mark(self.data["tout"])

    def _look_sites(self, step="sites"):
        job = self._job(step)
        sites = job.redoing()
        for site in sites:
            if site["state"] == "pause":
                self._hold(f"La lecture de {site['host']} est en pause.")
                return None
            if site["state"] == "echec":
                key = f"{step}:{site['id']}"
                n, at = self.data["essais"].get(key, (0, 0))
                if (n >= TRIES or time.time() - at > RETRY) and not online():
                    self.message = "Internet ne répond pas : nouvel essai bientôt"
                    self.data["essais"][key] = (min(n, TRIES - 1), time.time())
                elif n >= TRIES:
                    job.give_up(site["id"], site["error"] or "le site ne répond pas")
                elif time.time() - at > RETRY:
                    self.data["essais"][key] = (n + 1, time.time())
                    if n:
                        job.retry(site["id"])
                    self._save()
            elif site["state"] == "terminee":            # rien à refaire dans ce site, ou relu entre-temps par un autre chemin
                job.give_up(site["id"], "page non relue")
        if job.running or not sites:
            self.message = job.message
        elif all(s["state"] == "echec" for s in sites):
            self.message = self.message if "Internet" in self.message else f"{sites[0]['host']} ne répond pas : nouvel essai bientôt"
        else:
            self.message = job.message or sites[0]["host"]
        if sites and not job.running and not job._open_hours():
            self.message = "En attente de l'heure choisie dans « Apprendre un site »."
        left = job.redo_left()
        return max(left, 1) if sites else left

    def _look_web(self):
        left, explorer = self._look_sites("web"), self.state.explorer
        if left is None:
            return None
        notes = explorer.redo_left()
        if not left and notes:
            if not explorer.running:
                self.idle += 1
                try:
                    explorer.redo()
                except ValueError as exc:
                    self.message = str(exc)
            else:
                self.idle, self.message = 0, explorer.message
        return left + notes

    # ----- index
    def _start_index(self):
        sense = self.state.sense
        if not (sense.on and sense.model()):
            self._note("L'index par le sens n'est pas en service : crée-le dans « Mémoire locale ».")
            return 0
        sense.whole(self.data["tout"], before=self.data["depart"] if self.data["tout"] else 0)
        return sense._count()[0]

    def _look_index(self):
        sense = self.state.sense
        if not sense.on or not sense.model():
            return 0
        left = sense._count()[0]
        if left and sense.paused:
            return self._hold(sense.note or "L'index est en pause.")
        self.idle = 0 if sense.running else self.idle + 1
        self.message = sense.message if sense.running and sense.resting else "Index : " + (sense.current or "préparation")
        return left

    # ----- doublons
    def _mine(self, ident, kind, text, traces):
        """Écrit ou corrigé par la personne, ou impossible à savoir : le tri n'y touche pas."""
        if relecture_notes.genre(kind) == "miennes":
            return True
        sha = lambda x: hashlib.sha256(x.encode()).hexdigest()
        with self.memory.connect() as c:
            row = c.execute("SELECT digest FROM learned WHERE note=?", (ident,)).fetchone()
            if row:
                return sha(text.split("\n\n", 1)[-1]) != row[0]
            row = c.execute("SELECT data FROM site_pages WHERE note=? AND data IS NOT NULL AND data<>''", (ident,)).fetchone()
            if row:
                return note_body(json.loads(row[0])) not in text
            row = c.execute("SELECT json_extract(data,'$.empreinte') FROM site_sheets WHERE note=?", (ident,)).fetchone()
            if row and row[0]:
                return sha(text) != row[0]
        if traces.get(ident):
            return self.state.pc_learner._trace(ident) != traces[ident]
        return self.memory.touched(ident)

    def _sort_doubles(self):
        """Textes presque identiques, comparés mot pour mot, sans IA. Le plus complet reste ; l'autre est éteint."""
        near, size, off = {}, {}, []
        with self.memory.connect() as c:
            rows = [tuple(r) for r in c.execute("SELECT id,kind,length(text) FROM notes WHERE off=0 ORDER BY length(text) DESC,id")]        # le plus complet d'abord : il reste
        with self.state.pc_learner._db() as c:
            traces = {r[0]: r[1] for r in c.execute("SELECT fiche,trace FROM fichiers WHERE fiche>0")}
        self.data["total"]["doublons"] = len(rows)
        words = lambda text: re.findall(r"\w+", relecture_notes.HEADER.sub("", text).lower())
        for i, (ident, kind, length) in enumerate(rows):
            if self.closing.is_set() or self.data["etat"] != "en_cours" or self.state.share.halted:
                return None
            if i % 20 == 0:
                self.message, self.data["reste"]["doublons"] = f"Comparaison des textes : {i} sur {len(rows)}", len(rows) - i
                time.sleep(.01)
            genre, note = relecture_notes.genre(kind), self.memory.get_note(ident)
            marks = relecture_notes.shingles(note["text"]) if note else set()
            keys = [(genre, k) for k in relecture_notes.bands(marks)]
            seen = {}
            for k in keys:
                for other in near.get(k, ()):
                    seen[other] = seen.get(other, 0) + 1
            twin = None
            for other in sorted(seen, key=lambda x: -seen[x])[:12]:
                if size[other] - length > .1 * size[other] + 200:
                    continue
                big = self.memory.get_note(other)
                if not big or big["off"]:
                    continue
                if words(big["text"]) == words(note["text"]) if genre == "documents" else self._same(marks, relecture_notes.shingles(big["text"]), words, note["text"], big["text"]):
                    twin = other
                    break
            if twin is not None and not self._mine(ident, kind, note["text"], traces):
                off.append(ident)
                continue
            size[ident] = length
            for k in keys:
                near.setdefault(k, []).append(ident)
        with self.lock:
            if self.data["etat"] != "en_cours":
                return None
            self.state.reviewer.notes.put(off, False)
            self.data["eteints"] = off
            self._save()
        return 0

    @staticmethod
    def _same(a, b, words, left, right):
        if len(a & b) < relecture_notes.SAME * len(a | b):
            return False
        # Les empreintes ne portent que sur le début d'un long texte : la fin est comparée aussi.
        n = relecture_notes.WORDS
        ends = words(left)[n:], words(right)[n:]
        return not any(ends) or ends[0] == ends[1]

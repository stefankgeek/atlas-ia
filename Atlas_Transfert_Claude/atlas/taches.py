"""Tâches programmées (v0.36.0) : Atlas lance un travail d'agent, ou un simple rappel, à l'heure voulue.

Les droits sont choisis à la création et ne changent plus tout seuls. Si le PC était éteint à l'heure prévue, la tâche part au retour, une seule fois.
L'avis donné sur un résultat (« bon » ou « à revoir », avec une remarque) est transmis à la fois suivante.
"""
import json
import re
import secrets
import statistics
import threading
import time
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

from .agent import DEFAULT_RIGHTS
from .agent_outils import GROUPS, check_folder
from .memory import words
from .worker import secure_write

KINDS = ("jour", "semaine", "heures", "fois")
DAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MAX_TASKS = 50
LATE = 15 * 60          # au-delà, c'est un rattrapage : le PC était éteint ou en veille
GIVE_UP = 3 * 86400     # un rattrapage plus vieux n'intéresse plus personne


def plain(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def next_time(task, after):
    """Prochaine heure prévue strictement après ``after``, à l'heure du PC. None quand c'est fini."""
    kind = task["kind"]
    if kind == "fois":
        return task["at"] if task["at"] > after else None
    if kind == "heures":
        step = task["every"] * 3600
        start = task["created"]
        return start + (int((after - start) // step) + 1) * step if after >= start else start + step
    hour, minute = map(int, task["time"].split(":"))
    day = datetime.fromtimestamp(after)
    for i in range(9):
        t = (day + timedelta(days=i)).replace(hour=hour, minute=minute, second=0, microsecond=0)
        if t.timestamp() > after and (kind == "jour" or t.weekday() in task["days"]):
            return t.timestamp()
    return None


def label(task):
    if task["kind"] == "fois":
        return "Une fois, le " + datetime.fromtimestamp(task["at"]).strftime("%d/%m/%Y à %H:%M")
    if task["kind"] == "heures":
        return "Toutes les heures" if task["every"] == 1 else f"Toutes les {task['every']} heures"
    if task["kind"] == "jour":
        return "Tous les jours à " + task["time"]
    if task["days"] == [0, 1, 2, 3, 4]:
        return "Du lundi au vendredi à " + task["time"]
    return "Le " + ", ".join(DAYS[d] for d in task["days"]) + " à " + task["time"]


class Tasks:
    def __init__(self, path, agent, notify=lambda *a, **k: None, clock=time.time):
        self.data_dir, self.agent, self.notify, self.clock = Path(path), agent, notify, clock
        self.file = self.data_dir / "agent" / "taches.json"
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.lock, self.stop, self.thread = threading.RLock(), threading.Event(), None
        self.halted = lambda: False            # v0.68.0 : « Tout arrêter », branché par plus.py
        try:
            self.rows = json.loads(self.file.read_text(encoding="utf-8"))
            assert isinstance(self.rows, list)
        except (OSError, ValueError, AssertionError):
            self.rows = []
        agent.on_end.append(self.on_run)

    def save(self):
        secure_write(self.file, json.dumps(self.rows, ensure_ascii=False).encode())

    # ------------------------------------------------------------------ réglages
    def clean(self, data):
        goal = str(data.get("goal") or "").strip()
        if not 5 <= len(goal) <= 4000:
            raise ValueError("Décris ce qu'Atlas doit faire, en 5 à 4000 caractères.")
        kind = data.get("kind")
        if kind not in KINDS:
            raise ValueError("Choisis quand la tâche doit partir.")
        out = {"goal": goal, "name": " ".join(str(data.get("name") or goal).split())[:80], "kind": kind, "remind": data.get("remind") is True, "catch_up": data.get("catch_up") is not False,
               "time": "", "days": [], "every": 0, "at": 0}
        if kind in ("jour", "semaine"):
            m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(data.get("time") or ""))
            if not m:
                raise ValueError("Heure attendue, par exemple 08:30.")
            out["time"] = f"{int(m[1]):02d}:{m[2]}"
        if kind == "semaine":
            out["days"] = sorted({int(d) for d in data.get("days") or [] if str(d) in "0123456"})
            if not out["days"]:
                raise ValueError("Choisis au moins un jour.")
        if kind == "heures":
            out["every"] = int(data.get("every") or 0)
            if not 1 <= out["every"] <= 168:
                raise ValueError("Choisis un nombre d'heures entre 1 et 168.")
        if kind == "fois":
            try:
                out["at"] = datetime.fromisoformat(str(data.get("at"))).timestamp()
            except ValueError:
                raise ValueError("Date et heure attendues.") from None
            if out["at"] <= self.clock():
                raise ValueError("Cette heure est déjà passée.")
        out["folder"] = "" if out["remind"] or not str(data.get("folder") or "").strip() else str(check_folder(data["folder"], self.data_dir))
        out["agent"] = "" if out["remind"] else str(data.get("agent") or "")
        if out["agent"]:
            self.agent.expert(out["agent"], goal)          # refuse un agent inconnu ou éteint dès l'enregistrement
        asked = data.get("rights")
        out["rights"] = [] if out["remind"] else [g for g in GROUPS if g in (DEFAULT_RIGHTS if asked is None else asked)]
        return out

    def save_task(self, data):
        clean = self.clean(data)
        with self.lock:
            tid = str(data.get("id") or "")
            row = next((t for t in self.rows if t["id"] == tid), None)
            if tid and not row:
                raise ValueError("Tâche inconnue.")
            if not row:
                if len(self.rows) >= MAX_TASKS:
                    raise ValueError(f"{MAX_TASKS} tâches au maximum.")
                row = {"id": secrets.token_hex(5), "created": self.clock(), "history": [], "remarks": [], "late": []}
                self.rows.append(row)
            row.update(clean, enabled=True, tries=0)
            row["next"] = next_time(row, self.clock())
            self.save()
        return self.status()

    def find(self, tid):
        row = next((t for t in self.rows if t["id"] == str(tid)), None)
        if not row:
            raise ValueError("Tâche inconnue.")
        return row

    def enable(self, tid, on):
        with self.lock:
            t = self.find(tid)
            t["next"] = next_time(t, self.clock())
            if on and t["next"] is None:
                raise ValueError("Cette date est passée : modifie la tâche.")
            t["enabled"], t["tries"] = bool(on), 0
            self.save()
        return self.status()

    def delete(self, tid):
        with self.lock:
            self.rows.remove(self.find(tid))
            self.save()
        return self.status()

    # ------------------------------------------------------------------ lecture
    def status(self):
        rows = []
        for t in sorted(self.rows, key=lambda t: (not t["enabled"], t["next"] or 9e18)):
            history = []
            for h in t["history"][-10:][::-1]:
                run = self.agent.runs.get(h.get("run"))
                history.append({**h, **({"state": run.data["state"], "summary": run.data["summary"][:300], "verdict": run.data["verdict"]} if run else {"gone": bool(h.get("run"))})})
            rows.append({**{k: t[k] for k in ("id", "name", "goal", "kind", "time", "days", "every", "at", "folder", "rights", "remind", "catch_up", "enabled", "next", "remarks")}, "agent": t.get("agent", ""),
                         "label": label(t), "history": history, "advice": self.better_hour(t)})
        return {"tasks": rows, "suggestions": self.suggestions()}

    @staticmethod
    def better_hour(task):
        """Si le PC est presque toujours éteint à l'heure choisie, propose l'heure où la tâche part vraiment."""
        late = task["late"][-5:]
        if task["kind"] not in ("jour", "semaine") or len(late) < 5 or sum(x is not None for x in late) < 3:
            return ""
        minutes = int(statistics.median([x for x in late if x is not None])) // 5 * 5
        return f"{minutes // 60:02d}:{minutes % 60:02d}"

    def suggestions(self):
        """Buts lancés à la main plusieurs jours différents : Atlas propose de les programmer, sans le faire lui-même."""
        out, used = [], set()
        runs = [r.data for r in sorted(self.agent.runs.values(), key=lambda r: -r.data["created"]) if r.data["source"] == "toi"][:60]
        known = [set(words(t["goal"])) for t in self.rows]
        near = lambda a, b: len(a & b) >= 2 and len(a & b) / len(a | b) >= 0.6
        for d in runs:
            if d["id"] in used:
                continue
            w = set(words(d["goal"]))
            same = [x for x in runs if near(w, set(words(x["goal"])))]
            used |= {x["id"] for x in same}
            days = {datetime.fromtimestamp(x["created"]).date() for x in same}
            if len(days) >= 3 and not any(near(w, k) for k in known):
                minutes = int(statistics.median([(t := datetime.fromtimestamp(x["created"])).hour * 60 + t.minute for x in same])) // 5 * 5
                out.append({"goal": d["goal"], "folder": d["folder"], "times": len(same), "time": f"{minutes // 60:02d}:{minutes % 60:02d}"})
        return out[:3]

    # ------------------------------------------------------------------ travail
    def start(self):
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def close(self):
        self.stop.set()

    def _loop(self):
        while not self.stop.wait(20):
            try:
                self.tick()
            except Exception as exc:
                self.agent._log(None, f"tâches programmées : {exc}")

    def tick(self):
        now = self.clock()
        with self.lock:
            due = [t for t in self.rows if t["enabled"] and t["next"] is not None and t["next"] <= now]
            if self.halted():                   # « Tout arrêter » : un travail attend « Reprendre », un simple rappel sonne quand même
                due = [t for t in due if t["remind"]]
            for t in due:
                late = now - t["next"]
                if late > LATE and (not t["catch_up"] or late > GIVE_UP):
                    self._log(t, now, error="Le PC était éteint, ou Atlas était en pause, à l'heure prévue.")
                    self._advance(t, now)
                    continue
                if self.launch(t, late > LATE):
                    self._advance(t, now)
            if due:
                self.save()

    def _advance(self, t, now):
        t["next"], t["tries"] = next_time(t, now), 0
        if t["next"] is None:
            t["enabled"] = False

    def _log(self, t, now, **info):
        t["history"] = (t["history"] + [{"at": now, **info}])[-30:]

    def launch(self, t, late=False):
        now = self.clock()
        if t["remind"]:
            self.notify("Rappel", t["goal"], kind="rappel", task=t["id"])
            self._log(t, now, reminded=True)
            return True
        try:
            run = self.agent.start(t["goal"], t["folder"], t["rights"], plan=False, source="tache:" + t["id"], remarks="\n".join("- " + r for r in t["remarks"]), unattended=True, agent=t.get("agent", ""))
        except ValueError as exc:
            t["tries"] += 1
            if t["tries"] < 3:
                t["next"] = now + 300
                return False
            self._log(t, now, error=str(exc))
            self.notify("Tâche non lancée", f"{t['name']} : {exc}", kind="tache", task=t["id"])
            return True
        moment = datetime.fromtimestamp(now)
        t["late"] = (t["late"] + [moment.hour * 60 + moment.minute if late else None])[-10:]
        self._log(t, now, run=run["id"])
        return True

    def run_now(self, tid):
        with self.lock:
            t = self.find(tid)
            if t["remind"]:
                self.notify("Rappel", t["goal"], kind="rappel", task=t["id"])
                return self.status()
            run = self.agent.start(t["goal"], t["folder"], t["rights"], plan=False, source="tache:" + t["id"], remarks="\n".join("- " + r for r in t["remarks"]), unattended=True, agent=t.get("agent", ""))
            self._log(t, self.clock(), run=run["id"])
            self.save()
        return self.status()

    def on_run(self, data, event, first):
        """La remarque donnée sur un résultat sert à la fois suivante."""
        if event != "avis" or not str(data["source"]).startswith("tache:") or not data["note"]:
            return
        with self.lock:
            t = next((t for t in self.rows if t["id"] == data["source"][6:]), None)
            if t and data["note"] not in t["remarks"]:
                t["remarks"] = (t["remarks"] + [data["note"][:300]])[-6:]
                self.save()

    def forget_remark(self, tid, index):
        with self.lock:
            t = self.find(tid)
            if 0 <= int(index) < len(t["remarks"]):
                t["remarks"].pop(int(index))
                self.save()
        return self.status()


# ---------------------------------------------------------------------- phrase du chat
VERBS = ("resume|fais|fait|envoie|prepare|cherche|recherche|range|trie|verifie|rappelle|donne|ecris|redige|surveille|lis|classe|liste|compare|calcule|cree|genere|copie|sauvegarde|"
         "regarde|dis|previens|note|telecharge|mets|convertis|analyse|controle|trouve|affiche|montre|propose|traduis|organise|nettoie")
HOUR = r"(?:\s*(?:,\s*)?(?:a|vers)\s+(\d{1,2})\s*(?:h|:|heures?)\s*(\d{2})?|\s*(?:a\s+)?(midi|minuit))"
WHEN = re.compile(r"(?:(?P<jours>(?:chaque|tous les)\s+(?:jours?|matins?|midis?|soirs?|apres-midi)(?P<ouvres>\s+(?:de la semaine|ouvres|de semaine))?)|(?P<semaine>du lundi au vendredi|en semaine)"
                  r"|(?P<liste>(?:chaque|tous les|le)\s+(?:(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)s?(?:\s*,\s*|\s+et\s+(?:le\s+)?)?)+)"
                  r"|(?P<heures>toutes les\s+(?P<n>\d{1,3})?\s*(?:h|heures?)\b)|(?P<demain>demain(?:\s+(?:matin|soir|midi))?)|(?P<auj>aujourd'hui|ce soir|tout a l'heure))(?:" + HOUR + ")?")
POLITE = r"(?:atlas\s*,?\s*)?(?:(?:peux-tu|peux tu|pourrais-tu|tu peux|je veux que tu|je voudrais que tu|j'aimerais que tu|il faut que tu)\s+)?(?:me\s+|m')?"


def parse(text, now=None):
    """« Chaque matin à 8 h, résume mes mails » → tâche prête à confirmer. None quand la phrase n'est pas une demande programmée claire."""
    text = " ".join(str(text).replace("’", "'").split())
    low = plain(text)
    if len(low) != len(text) or len(text) > 600:
        return None
    m = WHEN.search(low)
    if not m:
        return None
    before, after = text[:m.start()], text[m.end():]
    goal = (before.rstrip(" ,;:") + " " + after.lstrip(" ,;:")).strip(" ,;:")
    g = plain(goal)
    order = re.match(POLITE + r"(?P<v>" + VERBS + r")(?:r|s|z)?(?:-moi|-les|-le|-la|-nous)?\b", g)
    if not order:
        return None
    goal = goal[order.start("v"):].rstrip(" ?")
    given = m.group(0)
    h = re.search(HOUR, given)
    if h:
        hour, minute = (12, 0) if h[3] == "midi" else (0, 0) if h[3] == "minuit" else (int(h[1]), int(h[2] or 0))
        if hour > 23 or minute > 59:
            return None
    else:
        hour, minute = (19, 0) if "soir" in given else (12, 0) if "midi" in given and "apres" not in given else (14, 0) if "apres-midi" in given else (8, 0)
    out = {"goal": goal[0].upper() + goal[1:], "time": f"{hour:02d}:{minute:02d}", "sure": bool(h), "days": [], "every": 0, "at": ""}
    now = now or datetime.now()
    if m["heures"]:
        out.update(kind="heures", every=int(m["n"] or 1), sure=True)
        if not 1 <= out["every"] <= 168:
            return None
    elif m["demain"] or m["auj"]:
        if not h and m["auj"] and "soir" not in given:
            return None
        day = now + timedelta(days=1 if m["demain"] else 0)
        at = day.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if at <= now:
            return None
        out.update(kind="fois", at=at.strftime("%Y-%m-%dT%H:%M"))
    elif m["semaine"] or m["ouvres"]:
        out.update(kind="semaine", days=[0, 1, 2, 3, 4])
    elif m["liste"]:
        if m["liste"].startswith("le ") and not h:
            return None
        out.update(kind="semaine", days=[i for i, d in enumerate(DAYS) if d in m["liste"]])
    else:
        out.update(kind="jour")
    r = re.match(r"rappelle(?:r|s|z)?(?:-moi|-nous)?\s+(?:de\s+|d'|que\s+)?", plain(out["goal"]))
    out["remind"] = bool(r)
    if r and len(out["goal"]) > r.end() + 2:
        rest = out["goal"][r.end():]
        out["goal"] = rest[0].upper() + rest[1:]
    if len(out["goal"]) < 5:
        return None
    probe = {**out, "at": datetime.fromisoformat(out["at"]).timestamp() if out["at"] else 0}
    out["label"] = label(probe)
    return out


def offer_text(task):
    what = "te le rappeler" if task["remind"] else "m'en occuper tout seul"
    return (f"Je peux {what} : **{task['label'].lower()}**.\n\n« {task['goal']} »\n\nClique sur **Programmer** pour vérifier et confirmer. Rien n'est programmé avant.")

"""Méthodes apprises (v0.34.0) : ce qui a marché, ou pas, dans les travaux de l'agent, d'après l'avis de la personne.

Une méthode est retrouvée quand un but ressemble à un ancien. Elle dit quels outils ont servi, dans quel ordre, et ce qu'il faut éviter.
Le contenu des mails, des fichiers et des pages n'y entre jamais ; les données sensibles reconnues du but sont masquées."""
import json
import threading
import time
from pathlib import Path

from .evolutive.privacy import redact
from .skill_select import fold
from .worker import secure_write

MAX = 300
MIN_ALIKE = 0.34
STOP = set("le la les un une des du de et ou a au aux en dans sur pour par avec moi mes mon ma me ce ces cette que qui fais fait faire puis tout tous toutes".split())
PLACES = {"nav_ouvrir": "adresse", "pc_ouvrir": "logiciel", "pc_fenetre": "logiciel"}        # seul argument gardé en clair : où aller
PRIVATE = ("mail_", "agenda_", "drive_")


def bag(text):
    import re
    return {w[:7] for w in re.findall(r"[a-z0-9]{3,}", fold(str(text))) if w not in STOP}


def alike(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a and b else 0.0


class Methods:
    def __init__(self, path):
        self.file, self.lock = Path(path) / "agent" / "methodes.json", threading.RLock()
        try:
            rows = json.loads(self.file.read_text(encoding="utf-8"))
            self.rows = [r for r in rows if isinstance(r, dict) and r.get("words")]
        except (OSError, ValueError, TypeError):
            self.rows = []
        self.on_good = []                # fonctions(travail) : par exemple, proposer un skill

    def _save(self):
        secure_write(self.file, json.dumps(self.rows, ensure_ascii=False).encode())

    @staticmethod
    def path_of(steps):
        """Suite des outils réussis, sans répétition. Le chemin suivi sur un site ou dans un logiciel garde le nom des boutons."""
        out = []
        for s in steps:
            if s["state"] != "faite" or s["tool"].startswith("("):
                continue
            name, args = s["tool"], s.get("arguments") or {}
            if name in PLACES:
                from urllib.parse import urlsplit
                place = str(args.get(PLACES[name], ""))
                name += " " + ((urlsplit(place).hostname or "") + urlsplit(place).path if "://" in place else place)[:80]
            elif s.get("target"):
                name += f" « {s['target'][:60]} »"
            if not out or out[-1] != name:
                out.append(name)
        return out[:40]

    def learn(self, run):
        goal, _, skip = redact(run["goal"][:600])
        note, _, skip2 = redact(run.get("note") or "")
        if skip or skip2:
            return None
        row = {"id": run["id"], "goal": goal, "words": sorted(bag(goal)), "good": bool(run["verdict"]), "note": note, "path": self.path_of(run["steps"]), "at": time.time(), "used": 0}
        if not row["words"]:
            return None
        with self.lock:
            self.rows = [r for r in self.rows if r["id"] != run["id"]] + [row]
            self.rows = self.rows[-MAX:]
            self._save()
        if row["good"]:
            for f in self.on_good:
                f(run, row)
        return row

    def similar(self, goal):
        words = bag(goal)
        found = sorted(((alike(words, r["words"]), r["at"], r) for r in self.rows), key=lambda x: (-x[0], -x[1]))
        return [r for score, _, r in found if score >= MIN_ALIKE]

    def advice(self, goal):
        rows = self.similar(goal)
        good, bad = next((r for r in rows if r["good"]), None), [r for r in rows if not r["good"] and r["note"]][:2]
        out = []
        if good:
            out.append(f"MÉTHODE QUI A DÉJÀ MARCHÉ pour « {good['goal'][:160]} » : " + " ; ".join(good["path"][:20]) + (f". Remarque de la personne : {good['note']}" if good["note"] else "")
                       + ". Adapte-la si quelque chose a changé.")
        out += [f"À ÉVITER, d'après la personne (« {r['goal'][:100]} ») : {r['note']}" for r in bad]
        return "\n".join(out)

    def list(self):
        return [{k: r[k] for k in ("id", "goal", "good", "note", "path", "at")} for r in reversed(self.rows)]

    def delete(self, rid):
        with self.lock:
            self.rows = [r for r in self.rows if r["id"] != rid]
            self._save()
        return self.list()

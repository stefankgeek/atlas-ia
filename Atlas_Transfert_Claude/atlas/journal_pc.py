"""Journal des actions (v0.76.0) : ce qu'Atlas a lu, écrit, déplacé ou demandé, dans l'ordre, tous travaux réunis.

Écrit après chaque action, dans ``agent/journal.jsonl``. Il ne contient jamais le texte d'un fichier, seulement son nom. « Annuler » renvoie au travail concerné.
"""
import json
import threading
import time
from pathlib import Path

KEEP = 5000
TARGETS = ("chemin", "source", "adresse", "requete", "commande", "logiciel", "touche", "texte", "destination")


def target(arguments):
    a = arguments or {}
    if a.get("liste"):
        return f"{len([x for x in str(a['liste']).splitlines() if x.strip()])} fichier(s)"
    said = next((str(a[k]) for k in TARGETS[:-2] if a.get(k)), "")
    return (said + (" vers " + str(a["destination"]) if a.get("destination") and said else ""))[:300]


class Journal:
    def __init__(self, path):
        self.file, self.lock, self.count = Path(path) / "agent" / "journal.jsonl", threading.Lock(), None

    def _lines(self):
        try:
            return self.file.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []

    def add(self, who, ident, action, what="", state="faite"):
        with self.lock:
            try:
                self.file.parent.mkdir(parents=True, exist_ok=True)
                if self.count is None:
                    self.count = len(self._lines())
                with open(self.file, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"at": round(time.time(), 1), "who": who, "id": ident, "action": action, "what": str(what)[:400], "state": state}, ensure_ascii=False) + "\n")
                self.count += 1
                if self.count > KEEP * 1.2:
                    rows = self._lines()[-KEEP:]
                    tmp = self.file.with_suffix(".tmp")
                    tmp.write_text("\n".join(rows) + "\n", encoding="utf-8")
                    tmp.replace(self.file)
                    self.count = len(rows)
            except OSError:
                pass                        # disque plein : le travail lui-même le dira

    def view(self, query="", limit=200):
        out, words = [], str(query).lower().split()
        with self.lock:
            lines = self._lines()
        for line in reversed(lines):
            if all(w in line.lower() for w in words):
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
                if len(out) >= limit:
                    break
        return {"rows": out, "total": len(lines)}

    def trim(self, before):
        """Enlève les lignes plus vieilles que ``before``."""
        with self.lock:
            lines, kept = self._lines(), []
            for line in lines:
                try:
                    if json.loads(line)["at"] >= before:
                        kept.append(line)
                except (ValueError, KeyError, TypeError):
                    continue
            if len(kept) != len(lines):
                try:
                    tmp = self.file.with_suffix(".tmp")
                    tmp.write_text("".join(x + "\n" for x in kept), encoding="utf-8")
                    tmp.replace(self.file)
                    self.count = len(kept)
                except OSError:
                    pass

    def clear(self):
        with self.lock:
            self.file.unlink(missing_ok=True)
            self.count = 0

"""Variantes d'une fiche de savoir-faire (v0.87.0) : Atlas garde ses essais, et repart de n'importe lequel.

Idée reprise de la Darwin Gödel Machine : ne garder que la dernière version enferme vite dans une impasse. Une variante
moyenne peut mener à une bien meilleure. Le prochain essai part donc d'une bonne variante encore peu explorée.
Un fichier par fiche, dans ``skills_variantes``. Seules les variantes notées avec les mêmes tests et la même IA se comparent.
"""
import hashlib
import json
import random
import time
from pathlib import Path

from .evolutive.familles import worth
from .worker import secure_write

KEEP = 12           # variantes gardées par fiche
ENOUGH = 4          # tests à partir desquels une partie est mise de côté


def split(tests):
    """(tests de travail, tests mis de côté) : un sur quatre, toujours les mêmes tant que les tests ne changent pas."""
    if len(tests) < ENOUGH:
        return tests, []
    order = sorted(tests, key=lambda t: hashlib.sha256(t["question"].encode()).hexdigest())
    aside = [t["question"] for t in order[:len(tests) // 4]]
    return [t for t in tests if t["question"] not in aside], [t for t in tests if t["question"] in aside]


def mark(tests, model):
    return hashlib.sha256(json.dumps([tests, model], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def name_of(description, body):
    return hashlib.sha256(f"{description.strip()}\n{body.strip()}".encode()).hexdigest()[:12]


class Archive:
    def __init__(self, folder, rng=None):
        self.dir, self.rng = Path(folder), rng or random.Random()

    def rows(self, name):
        try:
            data = json.loads((self.dir / f"{name}.json").read_text(encoding="utf-8"))
            return [r for r in data if isinstance(r, dict) and {"id", "description", "body", "score", "mark", "at"} <= r.keys()]
        except (OSError, ValueError, TypeError):
            return []

    def _save(self, name, rows):
        self.dir.mkdir(parents=True, exist_ok=True)
        secure_write(self.dir / f"{name}.json", json.dumps(rows, ensure_ascii=False).encode())

    def get(self, name, ident):
        row = next((r for r in self.rows(name) if r["id"] == ident), None)
        if not row:
            raise ValueError("Cette variante n'existe plus.")
        return row

    def add(self, name, description, body, evaluation, mark, parent=""):
        rows, ident = self.rows(name), name_of(description, body)
        old = next((r for r in rows if r["id"] == ident), None)
        row = {"id": ident, "description": description, "body": body, "parent": parent, "at": time.time(), "children": 0, "exam": None, **(old or {}),
               "score": evaluation["score"], "details": evaluation["details"]}
        if old and old["mark"] != mark:         # tests ou IA changés : sa note repart de zéro
            row.update(children=0, exam=None)
        row["mark"] = mark
        rows = [r for r in rows if r["id"] != ident] + [row]
        while len(rows) > KEEP:                 # d'abord celles d'anciens tests, puis les moins bien notées ; jamais celle qui vient d'arriver
            rows.remove(min(rows[:-1], key=lambda r: (r["mark"] == mark, r["score"] or 0, r["at"])))
        self._save(name, rows)
        return row

    def _change(self, name, edit):
        rows = self.rows(name)
        for r in rows:
            edit(r)
        self._save(name, rows)

    def tried(self, name, ident):
        self._change(name, lambda r: r.update(children=r.get("children", 0) + (r["id"] == ident)))

    def graded(self, name, scores):
        self._change(name, lambda r: r.update(exam=scores.get(r["id"], r.get("exam"))))

    def parent(self, name, mark):
        """La variante dont partira le prochain essai. Une variante parfaite n'a plus rien à corriger : elle n'est pas choisie."""
        rows = [r for r in self.rows(name) if r["mark"] == mark and (r["score"] or 0) < 1]
        top = max(r["score"] or 0 for r in rows)
        return self.rng.choices(rows, [worth(r["score"] or 0, top, r.get("children", 0)) for r in rows])[0]

    def view(self, name, description, body):
        here = name_of(description, body)
        rows = self.rows(name)
        last = max(rows, key=lambda r: r["at"])["mark"] if rows else ""
        return [{k: r.get(k) for k in ("id", "parent", "at", "score", "exam", "children", "description", "body")} | {"used": r["id"] == here, "old": r["mark"] != last} for r in sorted(rows, key=lambda r: -r["at"])]

    def summary(self):
        """{fiche: [variantes, essais]}, pour la 3D."""
        out = {}
        for p in sorted(self.dir.glob("*.json")) if self.dir.is_dir() else []:
            rows = self.rows(p.stem)
            if rows:
                out[p.stem] = [len(rows), sum(r.get("children", 0) for r in rows)]
        return out

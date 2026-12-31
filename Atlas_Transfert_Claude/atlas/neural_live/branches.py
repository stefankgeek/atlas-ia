"""Branches ajoutées à Atlas Neural Live en 0.78.0 : le lexique, l'état des travaux, et la carte résumée qu'un PC relié envoie à un autre.

La carte d'un autre PC ne contient que des nombres et des noms de thèmes connus d'avance. Aucun titre, aucun mot du lexique, aucun texte.
Un type de contenu que ce PC ne partage pas n'y figure pas, même en nombre.
"""
import contextlib
import hashlib
import json
import sqlite3
import time
from urllib.parse import quote

from . import themes

WAIT, STOP = "o", "r"                         # halo orange : attend ; halo rouge : bloqué
FULL, NEARLY = 97, 92                         # disque : pour cent occupés
MOST = 10 ** 9


def opened(path):
    """Une base d'Atlas, seulement lue."""
    return contextlib.closing(sqlite3.connect(f"file:{quote(path.as_posix())}?mode=ro", uri=True, timeout=5))


def mark(word):
    """Identifiant d'un mot : le tableau des échanges ne montre pas le mot lui-même quand il n'est pas dessiné."""
    return "mot:" + hashlib.sha1(word.encode()).hexdigest()[:12]


# ---------------------------------------------------------------------- lexique
def lexicon(sense, limit):
    """{"total", "rows": [(mot, tête de groupe ou None, nombre de liens, lié à la main)], "links": [(a, b)]} : les mots les plus reliés, rangés autour du plus relié d'entre eux."""
    near, known = {}, 0
    if sense.db.is_file():
        with opened(sense.db) as c:
            for a, b, force in c.execute("SELECT a,b,force FROM lexique ORDER BY force DESC LIMIT 40000"):
                near.setdefault(a, {})[b] = near.setdefault(b, {})[a] = force
            known = c.execute("SELECT count(*) FROM (SELECT a FROM lexique UNION SELECT b FROM lexique)").fetchone()[0]
    unread = max(0, known - len(near))                  # au-delà des 40 000 liens lus : comptés, pas dessinés un par un
    fixes, mine = list(sense.fixes.items()), set()
    for (a, b), v in fixes:
        if v["lie"]:
            near.setdefault(a, {})[b] = near.setdefault(b, {})[a] = 2.0
            mine |= {a, b}
        else:
            near.get(a, {}).pop(b, None)
            near.get(b, {}).pop(a, None)
    near = {w: n for w, n in near.items() if n}
    order = sorted(near, key=lambda w: (w not in mine, -sum(near[w].values()), w))[:limit]
    head, links = {}, set()
    for w in sorted(order, key=lambda w: (-sum(near[w].values()), w)):
        hubs = [h for h in near[w] if head.get(h, w) is None]
        head[w] = max(hubs, key=lambda h: (near[w][h], h)) if hubs else None
    for w in order:
        for v in sorted((v for v in near[w] if v in head), key=lambda v: (-near[w][v], v))[:3]:
            links.add(tuple(sorted((w, v))))
        if head[w]:
            links.discard(tuple(sorted((w, head[w]))))             # déjà relié à sa tête de groupe
    return {"total": len(near) + unread, "rows": [(w, head[w], len(near[w]), w in mine) for w in sorted(order, key=lambda w: head[w] is not None)], "links": sorted(links)}


def indexed(sense, notes):
    """{note: date du texte indexé}, pour ces notes seulement."""
    if not notes or not sense.db.is_file():
        return {}
    with opened(sense.db) as c:
        return dict(c.execute(f"SELECT note,vu FROM textes WHERE modele<>'' AND note IN ({','.join('?' * len(notes))})", tuple(notes)).fetchall())


def beyond(sense, rows, drawn):
    """{catégorie: [fiches, dont indexées]} pour celles qui n'ont pas leur propre élément. ``rows`` : (note, catégorie, date, coupée). Une fiche coupée n'attend pas l'index."""
    done, out = None, {}
    if sense.on and sense.db.is_file():
        with opened(sense.db) as c:
            done = dict(c.execute("SELECT note,vu FROM textes WHERE modele<>''"))
    for nid, kind, at, off in rows:
        if nid not in drawn:
            row = out.setdefault(kind, [0, 0])
            row[0] += 1
            row[1] += done is None or bool(off) or done.get(nid) == at
    return out


# ---------------------------------------------------------------------- état des travaux
def states(state, drives, ram, evo, ready):
    """{élément: (halo, raison)} : ce qui attend, et ce qui est bloqué. La raison est celle qu'Atlas donne déjà ailleurs."""
    out, paused = {}, state.power.paused
    for ident, job, row in (("s:index", state.sense, state.sense.progress()), ("s:relecture", state.reviewer, state.reviewer.status())):
        if row["state"] in ("bloquee", "pause", "attente", "telechargement"):
            out[ident] = (STOP if row["state"] == "bloquee" else WAIT, row["message"] or "En attente.")
        elif row["state"] == "travail" and (job.resting or state.share.holder is not job and state.share.lock.locked()):
            out[ident] = (WAIT, row["message"] or "Laisse passer un autre travail.")
    if state.share.short:
        out["ram"] = (WAIT, "Mémoire vive presque pleine : le travail de fond attend.")
    elif ram is not None and ram >= 95:
        out["ram"] = (WAIT, "Mémoire vive presque pleine.")
    for d in drives:
        if d["percent"] >= NEARLY:
            out["vol:" + d["id"]] = (STOP, "Disque plein : libère de la place.") if d["percent"] >= FULL else (WAIT, "Disque presque plein.")
    if ready is False:
        out["s:moteur"] = (WAIT, "« Tout arrêter » est actif.") if paused else (STOP, "Le moteur des IA ne répond pas.")
    guard = (evo or {}).get("guardian") or {}
    if (evo or {}).get("active") and guard.get("fresh") and guard.get("state") not in (None, "", "actif"):
        out["s:evolutive"] = (WAIT, f"Guardian : {str(guard['state'])[:60]}.")
    return out


# ---------------------------------------------------------------------- carte d'un autre PC
def number(v, top=MOST):
    return None if type(v) not in (int, float) or not 0 <= v <= MOST else min(top, round(v))


class Card:
    """La carte résumée de ce PC. ``give`` : types que la liaison laisse partir, voir ``parc/echange.py``."""

    def __init__(self, state):
        self.state, self.kept, self.at, self.cores = state, {}, -999.0, None

    def _counts(self):
        """Nombres par type, relus une fois par minute au plus."""
        from ..evolutive.dnge import neurons
        from ..lessons import KIND as LESSON
        from ..parc.echange import KINDS, NOTES, OWN
        if time.monotonic() - self.at < 60:
            return self.kept
        s, out = self.state, {}
        with opened(s.memory.db) as c:
            for kind, n in c.execute("SELECT kind,count(*) FROM notes GROUP BY kind"):
                own = "lecons" if kind == LESSON else KINDS.get(NOTES.get(kind) or OWN.get(kind))
                if own:
                    out[own] = out.get(own, 0) + n
            out["souvenirs"] = c.execute("SELECT count(*) FROM personal_facts").fetchone()[0]
        nets = []
        for r in s.evolutive.store.rows("SELECT spec FROM networks WHERE state='actif' ORDER BY id DESC LIMIT 200"):
            with contextlib.suppress(ValueError, KeyError, TypeError):
                nets.append(neurons(json.loads(r["spec"])["couches"]))
        out["neurones"], topics = nets, {}
        for it in list(s.skills._all().values()):
            if s.skills.enabled(it):
                key = themes.theme(it["name"], it.get("category") or "")
                topics[key] = topics.get(key, 0) + 1
        out["skills"] = topics
        with contextlib.suppress(sqlite3.Error):
            with opened(s.sense.db) as c:
                out["lexique"] = c.execute("SELECT count(DISTINCT a) FROM lexique").fetchone()[0]
        self.kept, self.at = out, time.monotonic()
        return out

    def make(self, give):
        from . import systeme
        load, counts = self.state.load.read(), self._counts()
        used, self.cores = systeme.cores(self.cores)
        gpu = load["gpus"][0] if load["gpus"] else {}
        out = {"cpu": load["cpu"]["percent"], "ram": load["ram"]["percent"], "gpu": gpu.get("percent"), "vram": gpu.get("vram_percent"), "coeurs": [None if v is None else round(100 * v) for v in used][:256],
               "travaille": self.state.chat_lock.locked() or self.state.sense.running or self.state.reviewer.running, "nombres": {k: v for k, v in counts.items() if k in give}}
        if self.state.sense.on and give & {"fiches", "notes", "documents", "lecons"}:
            row = self.state.sense.progress()
            out["index"] = [row["done"], row["total"]]
        return clean(out)


NUMBERS = {"fiches": "Fiches et pages", "lecons": "Leçons", "souvenirs": "Souvenirs", "notes": "Notes et projets", "documents": "Documents"}


def clean(data):
    """Une carte reçue, réduite à ce qui est attendu : des nombres, et des thèmes connus. Le reste est jeté."""
    if not isinstance(data, dict):
        return {}
    n = data.get("nombres") if isinstance(data.get("nombres"), dict) else {}
    row = {k: number(data.get(k), 100) for k in ("cpu", "ram", "gpu", "vram")}
    row["coeurs"] = [number(v, 100) for v in data["coeurs"][:256]] if isinstance(data.get("coeurs"), list) else []
    row["travaille"] = data.get("travaille") is True
    row["nombres"] = {k: v for k in (*NUMBERS, "lexique") if (v := number(n.get(k))) is not None}
    if isinstance(n.get("neurones"), list):
        row["nombres"]["neurones"] = [v for x in n["neurones"][:200] if (v := number(x)) is not None]
    if isinstance(n.get("skills"), dict):
        row["nombres"]["skills"] = {k: v for k in themes.NAMES if (v := number(n["skills"].get(k)))}
    index = data.get("index")
    if isinstance(index, list) and len(index) == 2 and None not in (pair := [number(x) for x in index]):
        row["index"] = [min(pair), pair[1]]
    return row

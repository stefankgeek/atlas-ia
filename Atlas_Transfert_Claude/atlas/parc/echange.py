"""Ce qu'un PC a appris profite aux autres (v0.64.0) : les Atlas reliés comparent ce qu'ils savent, puis s'envoient ce qui manque.

Le PC qui prête sa puissance appelle l'autre toutes les minutes, par la même liaison chiffrée que le reste du mini-datacenter. Chacun
envoie une liste d'empreintes ; seul ce qui diffère voyage, un élément à la fois. Une coupure ne perd donc rien : la suite repart de là.

- v0.75.0 : chaque PC choisit, par type, ce qu'il donne et ce qu'il reçoit de chaque autre PC. Rien ne part sans les deux accords.
- Les discussions ne partent jamais, ni ce qui en est tiré : corrections, leçons, réponses gardées, skills écrits d'après une discussion.
- Souvenirs, notes et documents sont privés : le PC qui les reçoit ne les retransmet que si celui qui les donne l'a permis.
- Un réseau reçu repasse l'examen scellé sur ce PC. Il n'est activé que s'il fait mieux que celui en service.
- Changé des deux côtés, le plus récent gagne, et la version remplacée reste récupérable. Une page ou une fiche modifiée ici n'est jamais remplacée.
- Ce qui est supprimé ici ne revient pas. Pour les souvenirs, corrections et leçons, la suppression passe aussi aux autres PC.
- Ce qui est éteint dans « Créations d'Atlas » n'est ni envoyé, ni remplacé.

La table ``echange`` est le carnet de ce PC : une ligne par élément connu, gardée après une suppression pour s'en souvenir.
"""
import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
from contextlib import nullcontext
from pathlib import Path

from .. import briques
from ..evolutive import eteint, inventer, tasks_data, usine
from ..experience import digest_question, valid_pair
from ..lessons import KIND as LESSON, MARK
from ..memory import chunks
from ..personal import SECRET, clean, norm
from ..skills import parse, validate
from ..worker import secure_write
from . import appareil

# Type -> (nom affiché, explication, genres d'éléments, privé ?). Un type privé n'est jamais coché d'avance.
TYPES = {
    "neurones": ("Réseaux de neurones", "Les petits réseaux et exercices créés par Atlas. Un réseau reçu repasse l'examen ici.", ("reseau", "exercice"), False),
    "fiches": ("Fiches et pages apprises", "Les fiches et les pages tirées des sites lus.", ("fiche", "page"), False),
    "lecons": ("Leçons", "Ce qu'Atlas a appris avec le Professeur et le Labo. Rien qui vienne de tes discussions.", ("lecon", "correction"), False),
    "skills": ("Skills et agents créés", "Tes créations. Elles arrivent éteintes sur l'autre PC.", ("skill",), False),
    "lexique": ("Lexique", "Les mots que tu as reliés ou séparés à la main.", ("lexique",), False),
    "souvenirs": ("Souvenirs", "Ce qu'Atlas a retenu de toi.", ("souvenir",), True),
    "notes": ("Notes et projets", "Tes notes, et le résumé des projets du Studio.", ("note", "methode"), True),
    "documents": ("Documents importés", "Le texte de tes documents, pas les fichiers d'origine.", ("document",), True),
}
KINDS = {g: t for t, row in TYPES.items() for g in row[2]}
PRIVATE = {t for t, row in TYPES.items() if row[3]}
NOTHING, NETS, KNOWLEDGE, ALL = range(4)            # réglage d'avant la 0.75.0, encore parlé avec un Atlas plus ancien
LEVELS = {NOTHING: frozenset(), NETS: frozenset({"neurones"}), KNOWLEDGE: frozenset({"neurones", "fiches", "lecons"}), ALL: frozenset({"neurones", "fiches", "lecons", "souvenirs"})}
FOLLOW = {"lecon", "correction", "souvenir"}        # leur suppression passe aux autres PC
LATEST = FOLLOW | {"note", "document", "lexique"}   # changé des deux côtés, le plus récent gagne
NOTES = {"web automatique": "page", "experience projet": "methode", "savoir-faire": "fiche"}
OWN = {"note": "note", "image": "note", "source web": "note", "document": "document"}      # « response » et « erreur corrigée » viennent d'une discussion : absentes
SAFE_LESSONS = ("professeur", "labo")               # les autres reprennent une question posée par la personne
KEY = re.compile(r"sk-[\w-]{16,}|ghp_\w{20,}|github_pat_\w{20,}|AKIA[A-Z0-9]{12,}|-----BEGIN [A-Z ]*PRIVATE KEY")
MAP, MAP_IDLE, MAP_SAVED = 5, 60, 600                # v0.78.0, carte en 3D : secondes entre deux envois si quelqu'un regarde, sinon, et entre deux enregistrements
EVERY, BATCH, BIGGEST, AGAIN = 60, 4 << 20, 20 << 20, 3600     # secondes entre deux passages ; octets par envoi ; octets par élément ; oubli d'un refus
KEPT, KEPT_DAYS = 500, 60                           # versions remplacées : nombre et jours gardés
RECEIVED = "autre PC"                               # origine d'une correction reçue
VECTORS = 400                                       # textes par envoi d'index


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()[:32]


def skill_fields(kind, name, meta, body):
    """Ce qui voyage d'un skill ou d'un agent, écrit comme ``Library.save`` le range : la même fiche a la même empreinte partout."""
    from ..agent_outils import GROUPS
    from ..skills import Library
    line = lambda v: " ".join(str(", ".join(map(str, v)) if isinstance(v, list) else v or "").split())[:200]
    name, description, body = validate(kind, name, meta.get("description", ""), body)
    out = {"kind": kind, "name": name, "description": description, "body": body, "category": line(meta.get("category")), "tools": line(meta.get("tools"))}
    if kind == "agent":
        out.update(skills=Library.words(meta.get("skills", ""))[:6], ia=line(meta.get("ia")), droits=[g for g in GROUPS if g in Library.words(meta["droits"])] if meta.get("droits") is not None else None)
    return out


def clean_choice(data):
    """Un choix de partage, écrit par la page ou reçu d'un autre PC. Seuls les types connus sont gardés."""
    pick = lambda k: [t for t in TYPES if isinstance(data.get(k), list) and t in data[k]]
    return {"donne": pick("donne"), "recoit": pick("recoit"), "partout": [t for t in pick("partout") if t in PRIVATE], "repondu": data.get("repondu") is True}


SAVE = ("INSERT INTO echange(uid,genre,local,digest,base,updated,de,mort,lien,vu,oubli) VALUES(:uid,:genre,:local,:digest,:base,:updated,:de,:mort,:lien,:vu,:oubli) ON CONFLICT(uid) DO UPDATE SET "
        "local=excluded.local,digest=excluded.digest,base=excluded.base,updated=excluded.updated,de=excluded.de,mort=excluded.mort,lien=excluded.lien,vu=excluded.vu,oubli=excluded.oubli")


class Later(Exception):
    """Ce PC se sert de l'élément en ce moment : il sera repris au prochain passage."""


class Exchange:
    def __init__(self, parc):
        self.parc, self.lock = parc, threading.RLock()
        self.file = parc.file.parent / "parc-savoir.json"
        self.links, self.nets, self.refused, self.cache = {}, [], {}, (None, {})
        self.done, self.next, self.searched, self.twins, self.files = None, 0.0, -300.0, {}, {}
        try:
            self.links = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        # v0.78.0 : la 3D résumée de chaque PC relié, {liaison: (date, carte)}, et la date où l'autre PC a dit que quelqu'un la regardait.
        from ..neural_live import branches
        self.card, self.maps, self.asked, self.drawn = branches.Card(parc.state), {}, 0.0, 0.0
        for link, row in self.links.items():
            if isinstance(row, dict) and isinstance(row.get("carte"), dict) and isinstance(row["carte"].get("quand"), (int, float)):
                self.maps[link] = row["carte"]["quand"], branches.clean(row["carte"])
        self.memory = getattr(parc.state, "memory", None)
        if self.memory:
            with self.memory.connect() as c:
                c.executescript("""
                    CREATE TABLE IF NOT EXISTS echange(uid TEXT PRIMARY KEY, genre TEXT NOT NULL, local INTEGER, digest TEXT NOT NULL, base TEXT NOT NULL DEFAULT '',
                        updated REAL NOT NULL, de TEXT NOT NULL DEFAULT '', mort REAL NOT NULL DEFAULT 0);
                    CREATE INDEX IF NOT EXISTS echange_local ON echange(genre, local);
                    CREATE TABLE IF NOT EXISTS echange_avant(id INTEGER PRIMARY KEY, uid TEXT NOT NULL, genre TEXT NOT NULL, titre TEXT NOT NULL, de TEXT NOT NULL, quand REAL NOT NULL, contenu TEXT NOT NULL);
                    CREATE TRIGGER IF NOT EXISTS echange_souvenir AFTER DELETE ON personal_facts BEGIN
                        UPDATE echange SET mort=(julianday('now')-2440587.5)*86400, local=NULL WHERE genre='souvenir' AND local=old.id; END;
                    CREATE TRIGGER IF NOT EXISTS echange_note AFTER DELETE ON notes BEGIN
                        UPDATE echange SET mort=(julianday('now')-2440587.5)*86400, local=NULL WHERE genre IN ('note','document') AND local=old.id; END;
                    DROP TRIGGER IF EXISTS echange_chat;
                    DELETE FROM echange WHERE genre='chat';
                """)
                have = {r[1] for r in c.execute("PRAGMA table_info(echange)")}
                for name, kind in (("lien", "TEXT NOT NULL DEFAULT ''"), ("vu", "REAL NOT NULL DEFAULT 0"), ("oubli", "INTEGER NOT NULL DEFAULT 0")):
                    if name not in have:
                        c.execute(f"ALTER TABLE echange ADD COLUMN {name} {kind}")

    @property
    def store(self):
        return getattr(getattr(self.parc.state, "evolutive", None), "store", None)

    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()
        threading.Thread(target=self._maps, daemon=True, name="cartes-3d").start()

    def _loop(self):
        while not self.parc.closing.wait(5):
            try:
                self.tick()
            except Exception as exc:                    # l'échange ne doit jamais gêner le reste
                self.note("chez", texte=f"Échange interrompu : {str(exc)[:200] or type(exc).__name__}")

    def tick(self):
        self.study()
        config = self.parc.lent()
        self.parc.relay.follow(config)
        if config and time.monotonic() >= self.next and not self.parc.state.chat_lock.locked():
            self.next = time.monotonic() + EVERY
            self.visit(config)

    # ------------------------------------------------------------------ carte en 3D des PC reliés (v0.78.0)
    def _maps(self):
        """À part de l'échange, qui peut durer : la 3D de l'autre PC doit rester à jour pendant ce temps."""
        while not self.parc.closing.wait(1):
            if time.monotonic() < self.drawn:
                continue
            config = self.parc.lent()
            self.drawn = time.monotonic() + MAP
            if not config:
                continue
            try:
                self.show(config)
                self.drawn = time.monotonic() + (MAP if self.watched() or time.monotonic() - self.asked < 30 else MAP_IDLE)
            except ValueError:                          # Atlas plus ancien : il ne connaît pas cette demande
                self.drawn = time.monotonic() + 600
            except Exception:                           # éteint, retiré ou occupé : l'échange le dit déjà
                self.drawn = time.monotonic() + MAP_IDLE

    def watched(self):
        """Quelqu'un regarde Atlas Neural Live sur ce PC."""
        at = getattr(getattr(self.parc.state, "neural_live", None), "looked", None)
        return at is not None and time.monotonic() - at < 30

    def own_map(self, give):
        """La carte de ce PC, limitée aux types que cette liaison laisse partir. Rien n'est partagé : rien n'est dit."""
        return self.card.make(give) if give else {}

    def got_map(self, link, data):
        from ..neural_live import branches
        card, now = branches.clean(data), time.time()
        if not data:                                    # l'autre PC ne partage plus rien : son ancienne carte s'efface
            self.maps.pop(link, None)
            if self.links.get(link, {}).get("carte"):
                self.note(link, carte=None)
            return
        self.maps[link] = now, card
        if now - ((self.links.get(link, {}).get("carte") or {}).get("quand") or 0) > MAP_SAVED:        # gardée pour montrer un PC éteint, en gris
            self.note(link, carte={**card, "quand": now})

    def why_empty(self, link):
        """Pourquoi la 3D de ce PC est vide, et quoi faire (v0.79.2)."""
        mine, theirs = self.choice(link), self.links.get(link, {}).get("choix")
        if isinstance(theirs, dict) and self.flow(link, theirs)[1]:
            return "Elle arrive en une minute environ. Sinon, mets Atlas à jour sur ce PC : il faut la 0.78 ou plus."
        if not mine["repondu"]:
            return "Réponds d'abord ici : « Mes appareils », puis « Choisir ce qui est partagé »."
        if not isinstance(theirs, dict):
            return "Ce PC n'a pas encore donné son choix : ouvre Atlas dessus, pas seulement le programme de calcul."
        if not theirs.get("repondu"):
            return "Réponds aussi sur ce PC : « Mes appareils », puis « Choisir ce qui est partagé »."
        return "Rien n'est partagé dans ce sens : coche « Donner » sur ce PC et « Recevoir » ici, pour les mêmes types."

    def show(self, config):
        """Échange des cartes avec le PC que celui-ci aide."""
        link, choice = appareil.Link(config["hosts"], config["port"], config["fingerprint"], config["id"], config["token"]), self.choice("chez")
        known = self.links.get("chez", {}).get("choix")
        give = self.flow("chez", known)[0] if isinstance(known, dict) else set()         # le choix de l'autre PC arrive au premier passage
        d = link.call("/savoir", {"action": "carte", "niveau": self.level("chez")[0], "choix": choice, "carte": self.own_map(give), "regarde": self.watched()}, 20)
        self.got_map("chez", d.get("carte"))
        if d.get("regarde") is True:
            self.asked = time.monotonic()

    # ------------------------------------------------------------------ liaisons
    def config(self, link):
        return (self.parc.lent() or {}) if link == "chez" else self.parc.device(link)

    def choice(self, link):
        """Ce que la personne a choisi pour ce PC. Sans réponse, une liaison d'avant la 0.75.0 garde son ancien réglage, sans les discussions."""
        c = self.config(link)
        top = LEVELS[NETS] if c.get("fin") else set(TYPES)          # un prêt pour un temps ne partage que des réseaux
        kept = c.get("partage")
        if isinstance(kept, dict):
            kept = {**clean_choice(kept), "repondu": True}
        else:
            old = c.get("savoir", NETS)
            types = [t for t in TYPES if t in LEVELS.get(old, ())]
            kept = {"donne": types, "recoit": list(types), "partout": [], "repondu": False}
        return {**kept, **{k: [t for t in kept[k] if t in top] for k in ("donne", "recoit", "partout")}}

    @staticmethod
    def as_level(give, take):
        both = set(give) & set(take)
        return max(n for n, types in LEVELS.items() if types <= both)

    def level(self, link):
        """(ancien réglage le plus proche, plus haut possible) : sert avec un Atlas plus ancien, et à la relève des entraînements."""
        c = self.choice(link)
        return self.as_level(c["donne"], c["recoit"]), NETS if self.config(link).get("fin") else ALL

    @staticmethod
    def theirs(data):
        """Le choix annoncé par l'autre PC. Un Atlas plus ancien n'a qu'un niveau, le même dans les deux sens."""
        if isinstance(data.get("choix"), dict):
            return clean_choice(data["choix"])
        types = sorted(LEVELS.get(data.get("niveau"), ()) if isinstance(data.get("niveau"), int) else ())
        return {"donne": types, "recoit": types, "partout": [], "repondu": True}

    def flow(self, link, theirs):
        """(types que ce PC donne, types qu'il reçoit) : il faut les deux accords."""
        mine = self.choice(link)
        return set(mine["donne"]) & set(theirs["recoit"]), set(mine["recoit"]) & set(theirs["donne"])

    def configure(self, link, value):
        """``value`` : le choix par type, ou un ancien niveau de 0 à 3."""
        if isinstance(value, dict):
            value = clean_choice(value)
        elif type(value) is int and value in LEVELS:
            value = {"donne": sorted(LEVELS[value]), "recoit": sorted(LEVELS[value]), "partout": []}
        else:
            raise ValueError("Choix inconnu.")
        before = self.choice(link)
        self.parc.set_link(link, "partage", {k: value[k] for k in ("donne", "recoit", "partout")})
        new = [g for t in set(value["recoit"]) - set(before["recoit"]) for g in TYPES[t][2]]
        if new and self.memory:                         # retiré de ce PC puis demandé de nouveau : il peut revenir
            with self.lock, self.memory.connect() as c:
                c.execute(f"DELETE FROM echange WHERE oubli=1 AND lien=? AND genre IN ({','.join('?' * len(new))})", (self.origin(link), *new))
                self.cache = (None, {})
        self.done, self.next = None, 0.0

    def origin(self, link):
        """Marque durable d'une liaison : « chez » désigne un autre PC après une nouvelle invitation."""
        return "chez:" + str(self.config(link).get("id", "")) if link == "chez" else link

    def relayed(self, origin):
        """Types privés que le PC d'où ils viennent laisse retransmettre. Inconnu ou retiré : aucun."""
        link = "chez" if origin.startswith("chez:") else origin
        if link == "chez" and origin != self.origin(link):
            return ()
        return (self.links.get(link, {}).get("choix") or {}).get("partout", ())

    def note(self, link, got=None, given=None, recu_zero=False, **more):
        with self.lock:
            row = self.links.setdefault(link, {"recu": {}, "donne": {}})
            if recu_zero:
                row["recu"] = {}
            for key, add in (("recu", got), ("donne", given)):
                for k, n in (add or {}).items():
                    row[key][k] = row[key].get(k, 0) + n
            row.update(more)
            secure_write(self.file, json.dumps(self.links, ensure_ascii=False).encode())

    def linked(self):
        """Les PC reliés, éteints compris : [(liaison, nom, activé, présent, fin du prêt)]. « chez » : le PC que celui-ci aide."""
        lent, rows = self.parc.lent(), []
        if lent:
            on = lent.get("actif") is not False
            rows.append(("chez", lent.get("chez") or lent["hosts"][0], on, time.time() - self.links.get("chez", {}).get("quand", 0) < 3 * EVERY, lent.get("fin") or 0))
        return rows + [(d["id"], d["name"], d.get("actif") is not False, self.parc.seen(d["id"]), d.get("fin") or 0)
                       for d in self.parc.config["devices"] if d.get("pin") or d["id"] in self.links]

    def rows(self):
        out = []
        for i, name, on, here, end in self.linked():
            out.append({"id": i, "nom": name, "active": on, "present": here, "fin": end, "choix": self.choice(i), "types": ["neurones"] if end else list(TYPES),
                        **{("autre" if k == "choix" else k): v for k, v in self.links.get(i, {}).items() if k in ("recu", "donne", "quand", "texte", "choix", "reste")}})
        return out

    @staticmethod
    def types():
        return [{"id": t, "nom": name, "aide": text, "prive": private} for t, (name, text, _, private) in TYPES.items()]

    def pending(self):
        """PC reliés pour lesquels la personne n'a pas encore répondu à la question du partage."""
        return [r for r in self.rows() if not r["choix"]["repondu"] and r["active"]]

    def view(self):
        rows, count = self.rows(), {}
        if rows and self.memory:
            with self.memory.connect() as c:
                count = dict(c.execute("SELECT lien,count(*) FROM echange WHERE de<>'' AND mort=0 GROUP BY lien").fetchall())
                old = c.execute("SELECT count(*) FROM echange_avant").fetchone()[0]
            for r in rows:
                r["ici"] = count.get(self.origin(r["id"]), 0)
        return {"liens": rows, "types": self.types(), "remplacees": old if rows and self.memory else 0, "pytorch": bool(self.torch())}

    def origins(self):
        """{numéro de note: PC d'où elle vient}, pour « Mémoire locale »."""
        if not self.memory or not self.linked():
            return {}
        return {i: r["de"] for r in self.scan().values() if r["de"] and not r["mort"] and r["genre"] not in ("skill", "souvenir", "lexique") for i in r.get("ids") or ()}

    # ------------------------------------------------------------------ ce que ce PC sait
    def _notes(self, c):
        """({uid: (genre, [notes], empreinte, date, éteinte ou à la corbeille)}, {uid tirés d'une discussion : ni donnés, ni vus comme supprimés})"""
        out, sheets, hidden = {}, {}, set()
        lessons = {r["note"]: (r["key"], r["source"]) for r in c.execute("SELECT note,key,source FROM lessons WHERE trainable=1")}
        for r in c.execute("SELECT id,title,text,kind,updated,off FROM notes WHERE kind IN ('web automatique','experience projet','savoir-faire',?)", (LESSON,)):
            r = dict(r)
            if r["kind"] == LESSON:
                if r["id"] not in lessons:              # une réponse qui dépend d'une discussion ou d'un fichier ne se comprend pas seule
                    continue
                key = ("lecon", lessons[r["id"]][0])
                if lessons[r["id"]][1] not in SAFE_LESSONS:
                    hidden.add(digest(*key))
                    continue
            elif r["kind"] == "savoir-faire":
                sheets.setdefault(briques.group(r["title"], r["text"], r["kind"])[0], []).append(r)
                continue
            else:
                key = (NOTES[r["kind"]], self._about(r["title"], r["text"]))
            old = out.get(digest(*key))
            out[digest(*key)] = (key[0], (old[1] if old else []) + [r["id"]], digest(r["title"], r["text"]), r["updated"], r["off"])
        for host, rows in sheets.items():
            out[digest("fiche", host)] = ("fiche", [r["id"] for r in rows], digest(sorted([r["title"], r["text"]] for r in rows)), max(r["updated"] for r in rows), max(r["off"] for r in rows))
        asked = {digest_question(r[0]) for r in c.execute("SELECT question FROM teacher_items")} if c.execute("SELECT 1 FROM sqlite_master WHERE name='teacher_items'").fetchone() else set()
        for r in c.execute("SELECT key,question,answer,updated,note,origin FROM experience"):
            if r["key"] in asked or r["origin"] == RECEIVED:
                out[digest("correction", r["key"])] = ("correction", [r["note"]], digest(r["question"], r["answer"]), r["updated"], 0)
            else:
                hidden.add(digest("correction", r["key"]))
        return out, hidden

    def _mine(self, c, known):
        """Notes et documents : {uid: …}, comme ``_notes``. Leur identité est leur contenu à la première rencontre : le même texte sur deux PC
        n'est donc pas copié. Le texte n'est relu que s'il a changé depuis le dernier passage."""
        out, names, twins = {}, {}, {}
        for u, r in known.items():
            if r["genre"] in ("note", "document") and r["local"] is not None and not r["mort"]:
                names[r["local"]] = u
        for i, kind, updated, off in c.execute(f"SELECT id,kind,updated,off FROM notes WHERE kind IN ({','.join('?' * len(OWN))}) ORDER BY id", tuple(OWN)).fetchall():
            u, genre = names.get(i), OWN[kind]
            if u and known[u]["vu"] == updated:
                out[u] = (genre, [i], known[u]["digest"], known[u]["updated"], off)
                continue
            if self.twins.get(i) == updated:
                twins[i] = updated
                continue
            n = c.execute("SELECT title,text FROM notes WHERE id=?", (i,)).fetchone()
            mark = digest(kind, n["title"], n["text"])
            if not u:
                name = u = self._name(genre, kind, n["title"], n["text"])
                while True:
                    at = out[u][1][0] if u in out else known[u]["local"] if u in known and known[u]["local"] in names else None
                    if at in (None, i):
                        break
                    there = c.execute("SELECT kind,title,text FROM notes WHERE id=?", (at,)).fetchone()
                    if there and self._name(genre, *there) == name:         # le même texte est déjà là
                        u = ""
                        break
                    u = digest(u, "bis")                # l'autre a changé depuis : celui-ci est un texte à part
                if not u:
                    twins[i] = updated
                    continue
            out[u] = (genre, [i], mark, updated, off)
        self.twins = twins
        return out

    @staticmethod
    def _name(genre, kind, title, text):
        return digest("document", text) if genre == "document" else digest("note", kind, title, text)

    @property
    def library(self):
        return getattr(self.parc.state, "skills", None)

    def _skills(self):
        """{uid: …} des skills et agents créés ici. Ceux tirés d'une discussion, ou qui contiennent une clé, restent sur ce PC."""
        if not self.library:
            return {}
        out, files, talk = {}, {}, self._from_talk()
        for i, it in list(self.library._all().items()):
            if it["origin"] != "user":
                continue
            kind, name = it["kind"], i.rsplit(":", 1)[-1]
            try:
                at = Path(it["file"]).stat().st_mtime
                known = self.files.get(i)
                if not known or known[0] != at:
                    meta, body = parse(Path(it["file"]).read_text(encoding="utf-8", errors="replace"))
                    fields = skill_fields(kind, name, meta, body)
                    known = (at, digest(fields) if fields["name"] == name and not KEY.search(body + fields["description"]) else "")
            except (OSError, ValueError, TypeError):
                continue
            files[i] = known
            if known[1] and (kind, name) not in talk:
                out[digest("skill", kind, name)] = ("skill", [i], known[1], at, 0)
        self.files = files
        return out

    def _from_talk(self):
        """{(genre, nom)} des skills écrits d'après une discussion : le journal de la bibliothèque le dit."""
        path = Path(self.parc.state.path) / "skills_journal.jsonl"
        try:
            stamp = path.stat().st_mtime_ns, path.stat().st_size
            if stamp != getattr(self, "_talk", (0,))[0]:
                found = set()
                for line in path.read_text(encoding="utf-8").splitlines():
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    if r.get("action") == "brouillon" and str(r.get("detail", "")).startswith("conversation") or r.get("action") == "création":
                        found.add((r.get("kind"), r.get("name")))
                self._talk = stamp, found
            return self._talk[1]
        except (OSError, AttributeError):
            return set()

    @property
    def sense(self):
        return getattr(self.parc.state, "sense", None)

    def _words(self):
        """Liens du lexique corrigés à la main, ici ou sur un autre PC."""
        return {digest("lexique", a, b): ("lexique", [a + " " + b], digest(v["lie"]), v["date"], 0) for (a, b), v in list(self.sense.fixes.items())} if self.sense else {}

    @staticmethod
    def _about(title, text):
        """La même page lue par deux PC a la même identité : son adresse. Sans adresse, son titre."""
        m = re.match(r"Source : (\S+)", text)
        return m[1] if m else title

    def scan(self):
        """Met le carnet à jour, puis rend {uid: ligne}. Ne relit la mémoire que si elle a changé."""
        if not self.memory:
            return {}
        with self.lock:
            stamp = [(p.stat().st_mtime_ns, p.stat().st_size) if p.exists() else None for p in (self.memory.db, Path(str(self.memory.db) + "-wal"))]
            extra = {**self._skills(), **self._words()}
            stamp.append(hash(tuple((u, v[2]) for u, v in extra.items())))
            if stamp == self.cache[0]:
                return self.cache[1]
            now, drop = time.time(), []
            with self.memory.connect() as c:
                known = {r["uid"]: dict(r) for r in c.execute("SELECT * FROM echange")}
                before = {u: dict(r) for u, r in known.items()}
                here, hidden = self._notes(c)
                here.update(self._mine(c, known))
                here.update(extra)
                names = {r["local"]: u for u, r in known.items() if r["genre"] == "souvenir" and r["local"] is not None}
                for r in c.execute("SELECT id,text,updated,off FROM personal_facts").fetchall():
                    here[names.get(r["id"]) or secrets.token_hex(16)] = ("souvenir", [r["id"]], digest(r["text"]), r["updated"], r["off"])
                for u, (genre, ids, mark, updated, off) in here.items():
                    row = known.get(u)
                    if row and row["de"] and genre == "page" and len(ids) > 1:         # ce PC vient de lire lui-même cette page : la copie reçue s'efface
                        drop += [i for i in ids if i != max(ids)]
                    if off >= 2 and genre in FOLLOW:                # à la corbeille : supprimé pour les autres PC, et repris s'il en sort
                        if row and not row["mort"]:
                            row["mort"] = now
                        continue
                    if not row:
                        known[u] = {"uid": u, "genre": genre, "local": ids[0], "digest": mark, "base": "", "updated": updated, "de": "", "mort": 0, "lien": "", "vu": updated, "oubli": 0, "off": off, "ids": ids}
                        continue
                    if row["mort"]:
                        row.update(mort=0, updated=now, de="", lien="", oubli=0)
                    elif row["digest"] != mark:
                        row.update(digest=mark, updated=max(updated, row["updated"] + 0.001), de="")
                    row.update(digest=mark, local=ids[0], off=off, ids=ids)
                    if genre in ("note", "document"):
                        row["vu"] = c.execute("SELECT updated FROM notes WHERE id=?", (ids[0],)).fetchone()[0] if row["vu"] != updated else updated
                for u, row in known.items():
                    if u not in here and u not in hidden and not row["mort"]:
                        row["mort"] = now
                for u in hidden:
                    known.pop(u, None)
                rows = [r for u, r in known.items() if {k: v for k, v in r.items() if k not in ("off", "ids")} != before.get(u)]
                c.executemany(SAVE, rows)
                c.executemany("DELETE FROM notes WHERE id=?", ((i,) for i in drop))
            self.cache = (stamp if not rows and not drop else None, known)
            return known

    def _networks(self):
        """{matière: ligne du réseau en service, avec son fichier d'échange}. Les réseaux des machines ne servent qu'au PC mesuré."""
        if not self.store or not self.torch():
            return {}
        names, out = set(tasks_data.names(self.store)), {}
        for r in self.store.rows("SELECT id,domain,params,metrics,origin,path FROM networks WHERE state='actif' ORDER BY id"):
            if r["domain"] in names:
                out[r["domain"]] = {**r, "metrics": json.loads(r["metrics"] or "{}")}
        todo = [r for r in out.values() if not (Path(r["path"]) / usine.PACK).is_file() and r["id"] not in self.refused]
        if todo:
            usine.pack(self.store, self.store.path.parent, [r["id"] for r in todo])
        for name, r in list(out.items()):
            r["fichier"] = Path(r["path"]) / usine.PACK
            if not r["fichier"].is_file() or r["fichier"].stat().st_size > BIGGEST * 3 // 4:
                self.refused[r["id"]] = time.time()
                out.pop(name)
        return out

    def torch(self):
        found, at = getattr(self, "_torch", ("", 0))
        if time.monotonic() - at > 300 or not at:
            found = usine.version()
            self._torch = found, time.monotonic()
        return found

    def catalogue(self, link, types):
        """Ce que ce PC donne à cette liaison : {uid: [genre, empreinte, date ou note, suppression ou nombre de paramètres]}."""
        out = {}
        if "neurones" in types and self.store:
            for r in inventer.known(self.store):
                if r["name"] in tasks_data.names(self.store):
                    out["exercice:" + r["name"]] = ["exercice", r["name"], 0, 0]
            for name, r in self._networks().items():
                out["reseau:" + name] = ["reseau", usine.mark(r["fichier"]), r["metrics"].get("test_scellé") or 0, r["params"]]
        if not types - {"neurones"}:
            return out
        origin, passing = self.origin(link), {}
        for u, r in self.scan().items():
            kind = KINDS[r["genre"]]
            if kind not in types or r["oubli"] or not (r["genre"] in FOLLOW if r["mort"] else not r.get("off")):
                continue
            if kind in PRIVATE and r["lien"] != origin and (r["lien"] or r["de"]):       # privé et venu d'un autre PC : seulement s'il l'a permis
                if r["lien"] not in passing:
                    passing[r["lien"]] = self.relayed(r["lien"]) if r["lien"] else ()
                if kind not in passing[r["lien"]]:
                    continue
            out[u] = [r["genre"], r["digest"], r["updated"], r["mort"]]
        return out

    # ------------------------------------------------------------------ comparer
    def wanted(self, theirs, types):
        """Ce que ce PC veut recevoir de cette liste. Applique au passage les suppressions faites sur l'autre PC."""
        mine, want, dead, same, marks = self.scan(), [], [], [], eteint.marks(self.store) if self.store else {}
        now = time.time()
        self.refused = {k: at for k, at in self.refused.items() if now - at < AGAIN}
        known, nets, seen = set(), None, set()
        if self.store:
            known, seen = {r["name"] for r in inventer.known(self.store)}, set(self.store.get_meta("échange_vus", []))
        for u, item in theirs.items():
            if not isinstance(item, list) or len(item) != 4 or KINDS.get(item[0]) not in types or not all(isinstance(x, (int, float)) for x in item[2:]):
                continue
            genre, mark, updated, gone = item
            if (u, mark) in self.refused:
                continue
            if genre == "exercice":
                if self.store and u == "exercice:" + str(mark) and mark not in known and u not in marks:
                    want.append(u)
                continue
            if genre == "reseau":
                name = u.partition(":")[2]
                if not self.torch() or "réseau:" + name in marks or "exercice:" + name in marks or mark in seen or any(n["uid"] == u for n in self.nets):
                    continue
                nets = self._networks() if nets is None else nets
                now_on = nets.get(name)
                if not now_on or (updated, -gone) > (now_on["metrics"].get("test_scellé") or 0, -now_on["params"]):
                    want.append(u)
                continue
            row = mine.get(u)
            if row and row["oubli"]:                    # la personne a retiré d'ici ce qui venait de ce PC
                continue
            if gone:
                if genre in FOLLOW and (not row or not row["mort"] and not row.get("off") and (row["updated"] <= gone or row["digest"] == row["base"])):
                    dead.append((u, genre, mark, updated, gone, row))
            elif not row:
                want.append(u)
            elif row["mort"]:
                if genre in FOLLOW and updated > row["mort"]:       # continué ailleurs après la suppression : c'est le plus récent
                    want.append(u)
            elif row["digest"] == mark:
                if row["base"] != mark:
                    same.append((mark, u))
            elif not row.get("off") and updated > row["updated"] and (genre in LATEST or row["de"] or genre == "skill" and row["base"]):       # une page que ce PC a lue lui-même reste la sienne, un skill du même nom aussi
                want.append(u)
        if dead or same:
            with self.lock:
                for u, genre, mark, updated, gone, row in dead:
                    if row:
                        self._remove(genre, row["local"])
                with self.memory.connect() as c:
                    c.executemany("UPDATE echange SET base=? WHERE uid=?", same)
                    c.executemany("INSERT INTO echange(uid,genre,digest,updated,mort) VALUES(?,?,?,?,?) ON CONFLICT(uid) DO UPDATE SET mort=excluded.mort,local=NULL", [(u, genre, mark, updated, gone) for u, genre, mark, updated, gone, _ in dead])
                self.cache = (None, {})
        return want

    def _remove(self, genre, local):
        with self.memory.connect() as c:
            if genre == "souvenir":
                c.execute("DELETE FROM personal_facts WHERE id=?", (local,))
            else:
                if genre == "correction":
                    c.execute("DELETE FROM experience WHERE note=?", (local,))
                c.execute("DELETE FROM notes WHERE id=?", (local,))

    # ------------------------------------------------------------------ donner
    def items(self, wanted, link, types):
        """Les éléments demandés, jusqu'à ``BATCH`` octets. Ceux qui manquent seront redemandés."""
        allowed = self.catalogue(link, types)
        out, size, mine = [], 0, self.scan()
        for u in wanted:
            if u not in allowed:
                continue
            data = self._pack(u, allowed[u], mine.get(u))
            weight = len(json.dumps(data, ensure_ascii=False).encode()) if data else 0
            if not data or weight > BIGGEST:
                continue
            if out and size + weight > BATCH:
                break
            out.append({"uid": u, "genre": allowed[u][0], "empreinte": allowed[u][1], "date": allowed[u][2], **data})
            size += weight
        return out

    def _pack(self, u, entry, row):
        genre, name = entry[0], u.partition(":")[2]
        if genre == "exercice":
            return next(({"exercice": {k: r[k] for k in ("matière", "niveau", "pourquoi")}} for r in inventer.known(self.store) if r["name"] == name), None)
        if genre == "reseau":
            r = self._networks().get(name)
            return r and {"fichier": base64.b64encode(r["fichier"].read_bytes()).decode(), "mesures": r["metrics"], "origine": r["origin"]}
        if genre == "skill":
            it = self.library.get(row["local"])
            return {"fiche": skill_fields(it["kind"], row["local"].rsplit(":", 1)[-1], parse(it["text"])[0], it["body"])}
        if genre == "lexique":
            a, b = row["local"].split(" ")
            return {"mots": [a, b], "lie": self.sense.fixes[(a, b)]["lie"]}
        with self.memory.connect() as c:
            one = lambda sql: dict(c.execute(sql, (row["local"],)).fetchone() or {})
            if genre == "souvenir":
                return one("SELECT text,source,created FROM personal_facts WHERE id=?")
            if genre == "correction":
                return one("SELECT question,answer FROM experience WHERE note=?")
            if genre == "fiche":
                host = briques.group(*one("SELECT title,text,kind FROM notes WHERE id=?").values())[0]
                rows = [dict(r) for r in c.execute("SELECT title,text,kind FROM notes WHERE kind='savoir-faire' AND off=0")]
                return {"site": host, "notes": [{"title": r["title"], "text": r["text"]} for r in rows if briques.group(r["title"], r["text"], r["kind"])[0] == host]}
            if genre in ("note", "document"):
                return one("SELECT title,text,kind FROM notes WHERE id=?")
            return {**one("SELECT title,text FROM notes WHERE id=?"), **(one("SELECT question,source,provider,model,verified,key FROM lessons WHERE note=?") if genre == "lecon" else {})}

    # ------------------------------------------------------------------ recevoir
    def take(self, item, who, link="", known=None):
        """Range un élément reçu. Tout est vérifié ici : l'autre PC ne fait pas foi. Vrai si quelque chose a changé."""
        u, genre, mark = str(item.get("uid", "")), item.get("genre"), str(item.get("empreinte", ""))
        try:
            if genre == "exercice":
                return self._exercise(item)
            if genre == "reseau":
                raw, name = base64.b64decode(item["fichier"], validate=True), u.partition(":")[2]
                if u != "reseau:" + name or usine.mark(raw) != mark:
                    raise ValueError("Réseau abîmé en route.")
                with self.lock:
                    self.nets.append({"uid": u, "nom": name, "brut": raw, "mesures": item.get("mesures") or {}, "origine": str(item.get("origine", ""))[:60], "de": who, "lien": link or "chez", "empreinte": mark})
                return False                            # compté après l'examen, voir study()
            updated = min(float(item["date"]), time.time())
            with self.lock:
                known = self.scan() if known is None else known
                row = known.get(u)
                if row and (row.get("off") or row["oubli"]):
                    raise ValueError("Éteint sur ce PC.")
                if row and not row["mort"] and row["digest"] != mark:
                    self._keep_old(row, who)
                first = u
                local, u = getattr(self, "_" + genre)(item, u, row, updated, who)
                new = {"uid": u, "genre": genre, "local": local, "digest": mark, "base": mark, "updated": updated, "de": who, "mort": 0, "lien": self.origin(link) if link else "", "vu": updated, "oubli": 0}
                with self.memory.connect() as c:
                    c.execute(SAVE, new)
                known[first] = known[u] = {**new, "off": 0}
                self.cache = (None, {})
            return True
        except Later:
            return False
        except (ValueError, KeyError, TypeError, AttributeError):
            self.refused[(u, mark)] = time.time()       # pas redemandé avant une heure
            return False

    def _exercise(self, item):
        e = item["exercice"]
        matter, level = e["matière"], e["niveau"]
        name = f"inv-{matter}-{level}"
        if not inventer.valid_matter(matter) or type(level) is not int or not 1 <= level <= 40 or item["uid"] != "exercice:" + name:
            raise ValueError("Exercice inconnu.")
        return inventer.register(self.store, matter, level, e["pourquoi"])

    def _put(self, c, old, title, text, kind, updated):
        """Écrit une note reçue, à la place de l'ancienne s'il y en a une."""
        title, text = str(title).strip()[:180], str(text).strip()[:200_000]
        if not title or not text or self.memory.muted(title, text, kind):
            raise ValueError("Note vide, ou éteinte sur ce PC.")
        if old and c.execute("UPDATE notes SET title=?,text=?,updated=? WHERE id=?", (title, text, updated, old)).rowcount:
            c.execute("DELETE FROM pieces WHERE note=?", (old,))
        else:
            old = c.execute("INSERT INTO notes(title,text,kind,updated) VALUES(?,?,?,?)", (title, text, kind, updated)).lastrowid
        c.executemany("INSERT INTO pieces(note,text) VALUES(?,?)", ((old, p) for p in chunks(text)))
        return old

    def _page(self, item, u, row, updated, who):
        genre = item["genre"]
        if u != digest(genre, self._about(item["title"], item["text"])) or digest(item["title"], item["text"]) != item["empreinte"]:
            raise ValueError("Note différente de son empreinte.")
        with self.memory.connect() as c:
            return self._put(c, row and row["local"], item["title"], item["text"], next(k for k, g in NOTES.items() if g == genre), updated), u

    _methode = _page

    def _fiche(self, item, u, row, updated, who):
        rows = item["notes"]
        if u != digest("fiche", item["site"]) or not 1 <= len(rows) <= 500 or any(briques.group(n["title"], n["text"], "savoir-faire")[0] != item["site"] for n in rows) or digest(sorted([n["title"], n["text"]] for n in rows)) != item["empreinte"]:
            raise ValueError("Fiches différentes de leur empreinte.")
        with self.memory.connect() as c:
            # Ne pas effacer les fiches intermédiaires d'un site que ce PC apprend.
            # Le groupe distant sera réessayé après consolidation, sans le refuser.
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sites'").fetchone():
                active = c.execute("SELECT json_extract(data,'$.host') FROM sites WHERE state IN ('en_attente','en_cours','pause')")
                if any(str(r[0]).lower().removeprefix("www.") == item["site"].rstrip(".") for r in active):
                    raise Later()
            for old in c.execute("SELECT id,title,text,kind FROM notes WHERE kind='savoir-faire'").fetchall():
                if briques.group(old["title"], old["text"], old["kind"])[0] == item["site"]:
                    c.execute("DELETE FROM notes WHERE id=?", (old["id"],))
            return [self._put(c, None, n["title"], n["text"], "savoir-faire", updated) for n in rows][0], u

    def _lecon(self, item, u, row, updated, who):
        question, key = str(item["question"])[:4000], digest_question(item["question"])
        if u != digest("lecon", key) or MARK not in item["text"] or digest(item["title"], item["text"]) != item["empreinte"]:
            raise ValueError("Leçon différente de son empreinte.")
        with self.memory.connect() as c:
            c.execute("DELETE FROM notes WHERE id IN (SELECT note FROM lessons WHERE key=?)", (key,))
            nid = self._put(c, None, item["title"], item["text"], LESSON, updated)
            c.execute("INSERT INTO lessons(note,key,question,source,provider,model,verified,trainable,created) VALUES(?,?,?,?,?,?,?,1,?)",
                      (nid, key, question, *(str(item[k])[:200] for k in ("source", "provider", "model")), int(bool(item["verified"])), updated))
            return nid, u

    def _correction(self, item, u, row, updated, who):
        q, a = valid_pair(item["question"], item["answer"])
        key = digest_question(q)
        if u != digest("correction", key) or digest(q, a) != item["empreinte"]:
            raise ValueError("Correction différente de son empreinte.")
        self.parc.state.evolution.experience.add(q, a, RECEIVED)
        with self.memory.connect() as c:
            c.execute("UPDATE experience SET updated=? WHERE key=?", (updated, key))
            return c.execute("SELECT note FROM experience WHERE key=?", (key,)).fetchone()[0], u

    def _souvenir(self, item, u, row, updated, who):
        text = str(item["text"])
        if text != clean(text) or len(text) < 3 or SECRET.search(text) or digest(text) != item["empreinte"] or not re.fullmatch(r"[0-9a-f]{32}", u):
            raise ValueError("Souvenir refusé.")
        with self.memory.connect() as c:
            twin = next((r["id"] for r in c.execute("SELECT id,text FROM personal_facts") if norm(r["text"]) == norm(text) and r["id"] != (row or {}).get("local")), None)
            if twin:                                    # retenu des deux côtés : les deux PC gardent le même numéro, le plus petit
                other = c.execute("SELECT uid FROM echange WHERE genre='souvenir' AND local=?", (twin,)).fetchone()
                if other and other["uid"] < u:
                    raise ValueError("Déjà connu sous un autre numéro.")
                c.execute("DELETE FROM echange WHERE genre='souvenir' AND local=?", (twin,))
                c.execute("UPDATE personal_facts SET text=?,updated=? WHERE id=?", (text, updated, twin))
                return twin, u
            if row and not row["mort"]:
                c.execute("UPDATE personal_facts SET text=?,updated=? WHERE id=?", (text, updated, row["local"]))
                return row["local"], u
        fid = self.parc.state.personal.add(text, str(item["source"])[:20])       # mémoire pleine, ou souvenir déjà écarté ici : refusé
        with self.memory.connect() as c:
            c.execute("UPDATE personal_facts SET updated=?,created=? WHERE id=?", (updated, float(item["created"]), fid))
        return fid, u

    def _note(self, item, u, row, updated, who):
        genre, kind = item["genre"], str(item["kind"])
        if OWN.get(kind) != genre or not re.fullmatch(r"[0-9a-f]{32}", u) or digest(kind, item["title"], item["text"]) != item["empreinte"]:
            raise ValueError("Note différente de son empreinte.")
        with self.memory.connect() as c:
            return self._put(c, row and not row["mort"] and row["local"], item["title"], item["text"], kind, updated), u

    _document = _note

    def _skill(self, item, u, row, updated, who):
        f = item["fiche"]
        f = skill_fields(f["kind"], f["name"], f, f["body"])
        ident = f"user:{f['kind']}:{f['name']}"
        if not self.library or u != digest("skill", f["kind"], f["name"]) or digest(f) != item["empreinte"] or KEY.search(f["body"] + f["description"]):
            raise ValueError("Skill différent de son empreinte.")
        old = self.library._all().get(ident)
        if old and not (row and (row["de"] or row["base"])):
            raise ValueError("Un autre skill porte déjà ce nom ici.")
        # Reçu : éteint. Mis à jour : il garde son état, sauf un agent dont les droits changent.
        on = bool(old) and self.library.enabled(old) and (f["kind"] == "skill" or old.get("droits") == f["droits"])
        self.library.save(f, overwrite=True)
        self.library.received(ident, who)
        self.library.set_enabled(ident, on)
        os.utime(self.library._all()[ident]["file"], (updated, updated))
        return ident, u

    def _lexique(self, item, u, row, updated, who):
        a, b = item["mots"]
        if not self.sense or u != digest("lexique", a, b) or digest(item["lie"]) != item["empreinte"] or type(item["lie"]) is not bool or not self.sense.receive(a, b, item["lie"], updated, who):
            raise ValueError("Lien refusé, ou corrigé ici à la main.")
        return a + " " + b, u

    # ------------------------------------------------------------------ versions remplacées, et retour en arrière
    def _keep_old(self, row, who):
        try:
            data = self._pack(row["uid"], [row["genre"]], row)
        except (OSError, ValueError, KeyError):
            data = None
        if not data:
            return
        title = data.get("title") or data.get("titre") or data.get("site") or data.get("question") or data.get("text") or (data.get("fiche") or {}).get("name") or " + ".join(data.get("mots") or [])
        item = {"uid": row["uid"], "genre": row["genre"], "empreinte": row["digest"], **data}
        with self.memory.connect() as c:
            c.execute("INSERT INTO echange_avant(uid,genre,titre,de,quand,contenu) VALUES(?,?,?,?,?,?)", (row["uid"], row["genre"], " ".join(str(title).split())[:180], who, time.time(), json.dumps(item, ensure_ascii=False)))
            c.execute("DELETE FROM echange_avant WHERE quand<? OR id NOT IN (SELECT id FROM echange_avant ORDER BY id DESC LIMIT ?)", (time.time() - KEPT_DAYS * 86400, KEPT))

    def versions(self):
        if not self.memory:
            return {"versions": []}
        with self.memory.connect() as c:
            return {"versions": [{**dict(r), "type": TYPES[KINDS[r["genre"]]][0]} for r in c.execute("SELECT id,genre,titre,de,quand,length(contenu) AS taille FROM echange_avant ORDER BY id DESC LIMIT 100") if r["genre"] in KINDS]}

    def restore(self, ident):
        """Reprend une version remplacée. Elle devient la plus récente, et celle qu'elle remplace est gardée à son tour."""
        with self.lock:
            with self.memory.connect() as c:
                r = c.execute("SELECT contenu FROM echange_avant WHERE id=?", (int(ident),)).fetchone()
            if not r:
                raise ValueError("Cette version n'est plus gardée.")
            item = {**json.loads(r["contenu"]), "date": time.time()}
            if not self.take(item, "ce PC"):
                raise ValueError("Cette version n'a pas pu être reprise.")
            with self.memory.connect() as c:
                c.execute("UPDATE echange SET de='',base='' WHERE uid=?", (item["uid"],))
                c.execute("DELETE FROM echange_avant WHERE id=?", (int(ident),))
            self.cache, self.done, self.next = (None, {}), None, 0.0
        return self.versions()

    def forget(self, link):
        """Retire de ce PC ce qui vient de celui-là, et n'en reçoit plus. Rien n'est supprimé sur les autres PC. Ce qui a été modifié ici reste."""
        origin, who = self.origin(link), next((n for i, n, *_ in self.linked() if i == link), "")
        self.configure(link, {**self.choice(link), "recoit": []})
        with self.lock:
            rows = [r for r in self.scan().values() if not r["mort"] and r["de"] and (r["lien"] == origin or not r["lien"] and r["de"] == who)]
            for r in rows:
                if r["genre"] == "skill":
                    self.library.delete(r["local"])
                elif r["genre"] == "lexique":
                    self.sense.unlink(*r["local"].split(" "))
            with self.memory.connect() as c:
                notes = [(i,) for r in rows if r["genre"] not in ("skill", "lexique", "souvenir") for i in r.get("ids") or ()]
                c.executemany("DELETE FROM experience WHERE note=?", notes)
                c.executemany("DELETE FROM notes WHERE id=?", notes)
                c.executemany("DELETE FROM personal_facts WHERE id=?", [(r["local"],) for r in rows if r["genre"] == "souvenir"])
                c.executemany("UPDATE echange SET mort=?,oubli=1,local=NULL,lien=? WHERE uid=?", [(time.time(), origin, r["uid"]) for r in rows])
            self.cache = (None, {})
            self.nets = [n for n in self.nets if n["lien"] != link]
        count = len(rows) + self._forget_nets(who)
        self.note(link, recu_zero=True)
        self.parc.say(f"{count} élément(s) venus de {who} retirés de ce PC.")
        return count

    def _forget_nets(self, who):
        """Un réseau venu de ce PC laisse sa place au dernier réseau appris ici, s'il y en a un."""
        if not self.store or not who:
            return 0
        n = 0
        for r in self.store.rows("SELECT id,domain,metrics FROM networks WHERE state='actif' AND origin='autre PC'"):
            if json.loads(r["metrics"] or "{}").get("machines") != [who]:
                continue
            others = [x for x in self.store.rows("SELECT id,path,origin,metrics FROM networks WHERE domain=? AND state='archivé' ORDER BY id DESC", (r["domain"],))
                      if not (x["origin"] == "autre PC" and json.loads(x["metrics"] or "{}").get("machines") == [who]) and (Path(x["path"]) / "model.pt").is_file()]
            self.store.execute("UPDATE networks SET state='archivé' WHERE id=?", (r["id"],))
            if others:
                self.store.execute("UPDATE networks SET state='actif' WHERE id=?", (others[0]["id"],))
            n += 1
        return n

    def study(self):
        """Fait passer l'examen à un réseau reçu, quand personne n'attend de réponse."""
        while self.nets and not self.parc.state.chat_lock.locked() and not self.parc.closing.is_set():
            n = self.nets[0]
            try:
                verdict, kept = usine.receive(self.store, self.store.path.parent, n["nom"], n["brut"], n["mesures"], n["origine"], n["de"])
                self.store.set_meta("échange_vus", (self.store.get_meta("échange_vus", []) + [n["empreinte"]])[-500:])
                self.parc.say(f"Réseau « {n['nom']} » reçu de {n['de']} : {verdict}")
                if kept:
                    self.note(n["lien"], got={"reseau": 1})
            finally:
                with self.lock:
                    self.nets.pop(0)

    def keep(self, items, link, who):
        got, items = {}, [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []
        # Une seule lecture de la mémoire pour tout l'envoi. La liaison gardée ouverte évite à SQLite de ranger son journal à chaque élément.
        with self.lock, self.memory.connect() if self.memory else nullcontext():
            known = self.scan() if any(KINDS.get(i.get("genre")) not in (None, "neurones") for i in items) else {}
            for item in items:
                if self.take(item, who, link, known):
                    got[item["genre"]] = got.get(item["genre"], 0) + 1
        if got:
            self.note(link, got=got)
            self._ball(link, "dev:" + link, "s:memoire", f"Reçu de l'autre PC : {sum(got.values())} élément(s)")
        return got

    # ------------------------------------------------------------------ les deux bouts de la liaison
    def answer(self, device, data):
        """Appelé par la porte : l'Atlas d'un PC relié compare, demande ou donne."""
        theirs, action, who = self.theirs(data), data.get("action"), self.parc.name(device)
        give, take = self.flow(device, theirs)
        if action == "carte":
            self.got_map(device, data.get("carte") if take else None)
            return {"carte": self.own_map(give), "regarde": self.watched()}
        level = self.as_level(give, take)
        if action == "comparer":
            self.note(device, choix=theirs, quand=time.time(), texte="")
            mine = self.catalogue(device, give)
            out = {"niveau": level, "choix": self.choice(device), "empreinte": digest(mine), "releve": self.parc.relay.mark() if level else "", "index": self._index_mark()}
            if isinstance(data.get("catalogue"), dict):
                want = self.wanted(data["catalogue"], take)
                self.note(device, reste=len(want))
                out.update(catalogue=self.catalogue(device, give), veut=want)
            return out
        if action == "prendre" and isinstance(data.get("ids"), list):
            items = self.items(data["ids"], device, give)
            self.count(device, items)
            return {"elements": items}
        if action == "donner":
            rows = [i for i in data.get("elements") or [] if isinstance(i, dict) and KINDS.get(i.get("genre")) in take]
            got = self.keep(rows, device, who)
            self.note(device, reste=max(0, self.links.get(device, {}).get("reste", 0) - len(rows)))
            return {"recu": got}
        if action == "index":
            return self._index_answer(device, give, take, data)
        if action == "releve":
            return self.parc.relay.answer(device, data, level)
        raise ValueError("Demande inconnue.")

    def count(self, link, items):
        given = {}
        for i in items:
            given[i["genre"]] = given.get(i["genre"], 0) + 1
        if given:
            self.note(link, given=given)
            self._ball(link, "s:memoire", "dev:" + link, f"Donné à l'autre PC : {len(items)} élément(s)")

    @staticmethod
    def _ball(link, source, target, label):
        """Côté PC qui aide, rien d'autre ne signale l'échange. Côté PC principal, la porte le fait déjà."""
        from ..neural_live import paquets
        if link == "chez":
            paquets.emit("PKT", source, target, label)

    def _busy(self, choice):
        """Il faut s'arrêter là : Atlas se ferme, le chat répond, ou la personne vient de changer son choix. La suite partira au prochain passage."""
        return self.parc.closing.is_set() or self.parc.state.chat_lock.locked() or not self.parc.lent() or self.choice("chez") != choice

    def visit(self, config):
        """Un passage chez l'autre PC : compare, prend, donne."""
        link = appareil.Link(config["hosts"], config["port"], config["fingerprint"], config["id"], config["token"])
        choice, level, who = self.choice("chez"), self.level("chez")[0], config.get("chez") or "l'autre PC"
        say = lambda action, **more: link.call("/savoir", {"action": action, "niveau": level, "choix": choice, **more}, 120)
        try:
            d = say("comparer")
            theirs = self.theirs(d)
            self.note("chez", quand=time.time(), texte="", choix=theirs)
            give, take = self.flow("chez", theirs)
            if self.as_level(give, take):
                self.parc.relay.sync(say, d.get("releve"))      # avant le reste : le PC de retour ne refait pas ce qui a été fini ici
            mine = self.catalogue("chez", give)
            state = (choice, theirs, digest(mine), d["empreinte"])
            if not give and not take:
                self.note("chez", reste=0)
                return
            if state != self.done:
                d = say("comparer", catalogue=mine)
                want, given = self.wanted(d["catalogue"], take), [u for u in d["veut"] if u in mine]
                quiet = not want and not given
                while want and not self._busy(choice):
                    self.note("chez", reste=len(want) + len(given))
                    items = say("prendre", ids=want[:2000])["elements"]
                    if not items:
                        break
                    asked = set(want)
                    self.keep([i for i in items if i.get("uid") in asked and KINDS.get(i.get("genre")) in take], "chez", who)
                    sent = {i.get("uid") for i in items}
                    want = [u for u in want if u not in sent]
                while given and not self._busy(choice):
                    self.note("chez", reste=len(want) + len(given))
                    items = self.items(given, "chez", give)
                    if not items:
                        break
                    say("donner", elements=items)
                    self.count("chez", items)
                    sent = {i["uid"] for i in items}
                    given = [u for u in given if u not in sent]
                self.done = state if quiet else None
                self.note("chez", quand=time.time(), reste=len(want) + len(given))
            if d.get("index"):
                self._index_visit(say, give, take, d["index"], choice)
        except PermissionError:
            pass                                        # retiré par l'autre PC : Join.tick s'en occupe
        except ValueError as exc:
            self.next = time.monotonic() + 600
            self.note("chez", texte="L'Atlas de l'autre PC est trop ancien pour partager ce qu'il apprend : mets-le à jour." if "Action inconnue" in str(exc) else str(exc)[:200])
        except OSError:
            if time.monotonic() - self.searched > 300:
                self.searched = time.monotonic()
                if self.parc.find_lender():
                    self.next = 0.0
                    return
            self.note("chez", texte="L'autre PC ne répond pas en ce moment. L'échange reprendra tout seul.")

    # ------------------------------------------------------------------ index (v0.75.0) : les vecteurs d'un texte partagé, pour ne pas les recalculer
    def _index_mark(self):
        """Réglages exacts de l'index d'ici. Deux index ne s'échangent que s'ils sont identiques."""
        try:
            return self.sense.settings() if self.sense else ""
        except Exception:                               # l'index se recalcule : il ne doit jamais bloquer le partage
            return ""

    def _shared(self, link, types):
        """{empreinte: note} des textes partagés avec cette liaison."""
        kept = getattr(self, "_shares", None)
        allowed, rows = self.catalogue(link, types - {"neurones", "skills", "lexique", "souvenirs"}), self.scan()
        mark = (link, digest(allowed))
        if not kept or kept[0] != mark:
            self._shares = kept = mark, self.sense.prints([i for u in allowed for i in rows.get(u, {}).get("ids") or ()])
        return kept[1]

    def _index_wants(self, types):
        ids = {i for r in self.scan().values() if not r["mort"] and KINDS[r["genre"]] in types for i in r.get("ids") or ()}
        return list(self.sense.prints(self.sense.missing(ids, VECTORS)))

    def _index_answer(self, device, give, take, data):
        if not self._index_mark() or data.get("reglages") != self._index_mark():
            return {"vecteurs": {}, "veut": []}
        got = self.sense.adopt(data.get("vecteurs")) if take else 0
        asked = [k for k in data.get("veut") or [] if isinstance(k, str)][:VECTORS] if give else []
        shared = self._shared(device, give) if asked else {}
        return {"vecteurs": self.sense.export({k: shared[k] for k in asked if k in shared}), "veut": self._index_wants(take) if take else [], "recu": got}

    def _index_visit(self, say, give, take, settings, choice):
        if not settings or settings != self._index_mark():
            return
        send = {}
        while not self._busy(choice):
            wants = self._index_wants(take) if take else []
            if not wants and not send and not give:
                return
            d = say("index", reglages=settings, veut=wants, vecteurs=send)
            got = self.sense.adopt(d.get("vecteurs")) if wants else 0
            shared = self._shared("chez", give) if give and d.get("veut") else {}
            sent, send = send, self.sense.export({k: shared[k] for k in d.get("veut") or [] if k in shared})
            if not got and (not send or send.keys() == sent.keys()):
                return

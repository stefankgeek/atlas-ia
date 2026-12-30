"""Ce qu'un PC a appris profite aux autres (v0.64.0) : deux Atlas reliés comparent ce qu'ils savent, puis s'envoient ce qui manque.

Le PC qui prête sa puissance appelle l'autre toutes les minutes, par la même liaison chiffrée que le reste du mini-datacenter. Chacun
envoie une liste d'empreintes ; seul ce qui diffère voyage, un élément à la fois. Une coupure ne perd donc rien : la suite repart de là.

- Un réseau reçu repasse l'examen scellé sur ce PC. Il n'est activé que s'il fait mieux que celui en service.
- Une note, une correction, une discussion ou un souvenir changé des deux côtés : le plus récent gagne. Une discussion continuée sur les
  deux PC n'est jamais écrasée, la plus ancienne devient une discussion à part.
- Ce qui est supprimé ici ne revient pas. Pour les discussions, souvenirs, corrections et leçons, la suppression passe aussi aux autres PC.
- Ce qui est éteint dans « Créations d'Atlas » n'est ni envoyé, ni remplacé.

La table ``echange`` est le carnet de ce PC : une ligne par élément connu, gardée après une suppression pour s'en souvenir.
"""
import base64
import hashlib
import json
import re
import secrets
import threading
import time
from pathlib import Path

from .. import briques
from ..evolutive import eteint, inventer, tasks_data, usine
from ..experience import valid_pair
from ..lessons import KIND as LESSON, MARK
from ..memory import chunks
from ..personal import SECRET, clean, norm
from ..worker import secure_write
from . import appareil

NOTHING, NETS, KNOWLEDGE, ALL = range(4)
LEVELS = {NOTHING: "Rien", NETS: "Réseaux de neurones et exercices", KNOWLEDGE: "Aussi les fiches, sites lus, leçons et corrections", ALL: "Tout, avec mes discussions et mes souvenirs"}
KINDS = {"reseau": NETS, "exercice": NETS, "page": KNOWLEDGE, "fiche": KNOWLEDGE, "methode": KNOWLEDGE, "lecon": KNOWLEDGE, "correction": KNOWLEDGE, "chat": ALL, "souvenir": ALL}
FOLLOW = {"lecon", "correction", "chat", "souvenir"}        # leur suppression passe aux autres PC
NOTES = {"web automatique": "page", "experience projet": "methode", "savoir-faire": "fiche"}
EVERY, BATCH, BIGGEST, AGAIN = 60, 4 << 20, 20 << 20, 3600     # secondes entre deux passages ; octets par envoi ; octets par élément ; oubli d'un refus
SHOWN = ("model", "sources", "metrics", "thinking", "online", "uncensored", "level", "warnings", "image", "ailleurs")   # le reste d'un message désigne des objets de l'autre PC


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()[:32]


def talk(title, messages):
    return digest(title, [[m["role"], m["content"]] for m in messages])


def light(metadata):
    """Ce qu'un message garde sur un autre PC. Les fichiers joints restent où ils sont : seul leur nom suit."""
    out = {k: metadata[k] for k in SHOWN if k in metadata}
    names = [str(f.get("name", ""))[:120] for f in metadata.get("files") or [] if isinstance(f, dict)]
    return {**out, "ailleurs": names} if names else out


class Later(Exception):
    """Ce PC écrit dans une discussion : l'élément sera repris au prochain passage."""


class Exchange:
    def __init__(self, parc):
        self.parc, self.lock = parc, threading.RLock()
        self.file = parc.file.parent / "parc-savoir.json"
        self.links, self.nets, self.refused, self.cache = {}, [], {}, (None, {})
        self.changed, self.done, self.next, self.searched = 0, None, 0.0, -300.0           # changed : compte les discussions reçues, lu par l'interface
        try:
            self.links = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        self.memory = getattr(parc.state, "memory", None)
        if self.memory:
            with self.memory.connect() as c:
                c.executescript("""
                    CREATE TABLE IF NOT EXISTS echange(uid TEXT PRIMARY KEY, genre TEXT NOT NULL, local INTEGER, digest TEXT NOT NULL, base TEXT NOT NULL DEFAULT '',
                        updated REAL NOT NULL, de TEXT NOT NULL DEFAULT '', mort REAL NOT NULL DEFAULT 0);
                    CREATE INDEX IF NOT EXISTS echange_local ON echange(genre, local);
                    CREATE TRIGGER IF NOT EXISTS echange_chat AFTER DELETE ON chats BEGIN
                        UPDATE echange SET mort=(julianday('now')-2440587.5)*86400, local=NULL WHERE genre='chat' AND local=old.id; END;
                    CREATE TRIGGER IF NOT EXISTS echange_souvenir AFTER DELETE ON personal_facts BEGIN
                        UPDATE echange SET mort=(julianday('now')-2440587.5)*86400, local=NULL WHERE genre='souvenir' AND local=old.id; END;
                """)

    @property
    def store(self):
        return getattr(getattr(self.parc.state, "evolutive", None), "store", None)

    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()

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

    # ------------------------------------------------------------------ liaisons
    def level(self, link):
        """(choisi, plus haut possible). Un prêt pour un temps ne reçoit que des réseaux et des exercices : rien n'y vient de la personne."""
        c = (self.parc.lent() or {}) if link == "chez" else self.parc.device(link)
        top = NETS if c.get("fin") else ALL
        # Une ancienne liaison n'implique pas l'accord de partager des données personnelles.
        return min(top, c.get("savoir", NETS)), top

    def configure(self, link, value):
        if value not in LEVELS:
            raise ValueError("Choix inconnu.")
        self.parc.set_sharing(link, value)
        self.done, self.next = None, 0.0

    def note(self, link, got=None, given=None, **more):
        with self.lock:
            row = self.links.setdefault(link, {"recu": {}, "donne": {}})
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

    def view(self):
        rows = []
        for i, name, on, here, end in self.linked():
            value, top = self.level(i)
            rows.append({"id": i, "nom": name, "active": on, "present": here, "fin": end, "niveau": value, "max": top, **{k: v for k, v in self.links.get(i, {}).items() if k in ("recu", "donne", "quand", "texte", "autre")}})
        return {"liens": rows, "niveaux": LEVELS, "discussions": self.changed, "pytorch": bool(self.torch())}

    # ------------------------------------------------------------------ ce que ce PC sait
    def _notes(self, c):
        """{uid: (genre, [notes], empreinte, date, éteinte ou à la corbeille)}"""
        out, sheets = {}, {}
        lessons = {r["note"]: r["key"] for r in c.execute("SELECT note,key FROM lessons WHERE trainable=1")}
        for r in c.execute("SELECT id,title,text,kind,updated,off FROM notes WHERE kind IN ('web automatique','experience projet','savoir-faire',?)", (LESSON,)):
            r = dict(r)
            if r["kind"] == LESSON:
                if r["id"] not in lessons:              # une réponse qui dépend d'une discussion ou d'un fichier ne se comprend pas seule
                    continue
                key = ("lecon", lessons[r["id"]])
            elif r["kind"] == "savoir-faire":
                sheets.setdefault(briques.group(r["title"], r["text"], r["kind"])[0], []).append(r)
                continue
            else:
                key = (NOTES[r["kind"]], self._about(r["title"], r["text"]))
            old = out.get(digest(*key))
            out[digest(*key)] = (key[0], (old[1] if old else []) + [r["id"]], digest(r["title"], r["text"]), r["updated"], r["off"])
        for host, rows in sheets.items():
            out[digest("fiche", host)] = ("fiche", [r["id"] for r in rows], digest(sorted([r["title"], r["text"]] for r in rows)), max(r["updated"] for r in rows), max(r["off"] for r in rows))
        for r in c.execute("SELECT key,question,answer,updated,note FROM experience"):
            out[digest("correction", r["key"])] = ("correction", [r["note"]], digest(r["question"], r["answer"]), r["updated"], 0)
        return out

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
            if stamp == self.cache[0]:
                return self.cache[1]
            now, drop = time.time(), []
            with self.memory.connect() as c:
                known = {r["uid"]: dict(r) for r in c.execute("SELECT * FROM echange")}
                before = {u: dict(r) for u, r in known.items()}
                here = self._notes(c)
                for genre, sql in (("chat", "SELECT id,title,updated,0 AS off FROM chats"), ("souvenir", "SELECT id,text,updated,off FROM personal_facts")):
                    names = {r["local"]: u for u, r in known.items() if r["genre"] == genre and r["local"] is not None}
                    for r in c.execute(sql).fetchall():
                        if genre == "chat":
                            said = [dict(m) for m in c.execute("SELECT role,content FROM messages WHERE chat=? ORDER BY id", (r["id"],))]
                            if not said:
                                continue
                            mark = talk(r["title"], said)
                        else:
                            mark = digest(r["text"])
                        here[names.get(r["id"]) or secrets.token_hex(16)] = (genre, [r["id"]], mark, r["updated"], r["off"])
                for u, (genre, ids, mark, updated, off) in here.items():
                    row = known.get(u)
                    if row and row["de"] and genre == "page" and len(ids) > 1:         # ce PC vient de lire lui-même cette page : la copie reçue s'efface
                        drop += [i for i in ids if i != max(ids)]
                    if off >= 2 and genre in FOLLOW:                # à la corbeille : supprimé pour les autres PC, et repris s'il en sort
                        if row and not row["mort"]:
                            row["mort"] = now
                        continue
                    if not row:
                        known[u] = {"uid": u, "genre": genre, "local": ids[0], "digest": mark, "base": "", "updated": updated, "de": "", "mort": 0, "off": off}
                        continue
                    if row["mort"]:
                        row.update(mort=0, updated=now, de="")
                    if row["digest"] != mark:
                        row.update(digest=mark, updated=max(updated, row["updated"] + 0.001), de="")
                    row.update(local=ids[0], off=off)
                for u, row in known.items():
                    if u not in here and not row["mort"]:
                        row["mort"] = now
                rows = [r for u, r in known.items() if {k: v for k, v in r.items() if k != "off"} != before.get(u)]
                c.executemany("INSERT INTO echange(uid,genre,local,digest,base,updated,de,mort) VALUES(:uid,:genre,:local,:digest,:base,:updated,:de,:mort) ON CONFLICT(uid) DO UPDATE SET "
                              "local=excluded.local,digest=excluded.digest,base=excluded.base,updated=excluded.updated,de=excluded.de,mort=excluded.mort", rows)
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

    def catalogue(self, level):
        """Ce que ce PC peut donner : {uid: [genre, empreinte, date ou note, suppression ou nombre de paramètres]}."""
        out = {}
        if level >= NETS and self.store:
            for r in inventer.known(self.store):
                if r["name"] in tasks_data.names(self.store):
                    out["exercice:" + r["name"]] = ["exercice", r["name"], 0, 0]
            for name, r in self._networks().items():
                out["reseau:" + name] = ["reseau", usine.mark(r["fichier"]), r["metrics"].get("test_scellé") or 0, r["params"]]
        for u, r in self.scan().items():
            if KINDS[r["genre"]] <= level and (r["mort"] and r["genre"] in FOLLOW or not r["mort"] and not r.get("off")):
                out[u] = [r["genre"], r["digest"], r["updated"], r["mort"]]
        return out

    # ------------------------------------------------------------------ comparer
    def wanted(self, theirs, level):
        """Ce que ce PC veut recevoir de cette liste. Applique au passage les suppressions faites sur l'autre PC."""
        mine, want, dead, same, marks = self.scan(), [], [], [], eteint.marks(self.store) if self.store else {}
        now = time.time()
        self.refused = {k: at for k, at in self.refused.items() if now - at < AGAIN}
        known, nets, seen = set(), None, set()
        if self.store:
            known, seen = {r["name"] for r in inventer.known(self.store)}, set(self.store.get_meta("échange_vus", []))
        for u, item in theirs.items():
            if not isinstance(item, list) or len(item) != 4 or KINDS.get(item[0], 9) > level or not all(isinstance(x, (int, float)) for x in item[2:]):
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
            elif not row.get("off") and updated > row["updated"] and (genre in FOLLOW or row["de"]):       # une page que ce PC a lue lui-même reste la sienne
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
                self.changed += any(d[1] == "chat" and d[5] for d in dead)
        return want

    def _remove(self, genre, local):
        if genre == "chat":
            self.memory.delete_chat(local)
            return
        with self.memory.connect() as c:
            if genre == "souvenir":
                c.execute("DELETE FROM personal_facts WHERE id=?", (local,))
            else:
                if genre == "correction":
                    c.execute("DELETE FROM experience WHERE note=?", (local,))
                c.execute("DELETE FROM notes WHERE id=?", (local,))

    # ------------------------------------------------------------------ donner
    def items(self, wanted, level):
        """Les éléments demandés, jusqu'à ``BATCH`` octets. Ceux qui manquent seront redemandés."""
        out, size, mine, allowed = [], 0, self.scan(), self.catalogue(level)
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
        with self.memory.connect() as c:
            one = lambda sql: dict(c.execute(sql, (row["local"],)).fetchone() or {})
            if genre == "chat":
                said = [{"role": m["role"], "content": m["content"], "metadata": light(json.loads(m["metadata"]))} for m in c.execute("SELECT role,content,metadata FROM messages WHERE chat=? ORDER BY id", (row["local"],))]
                return said and {"titre": one("SELECT title FROM chats WHERE id=?").get("title", ""), "messages": said}
            if genre == "souvenir":
                return one("SELECT text,source,created FROM personal_facts WHERE id=?")
            if genre == "correction":
                return one("SELECT question,answer FROM experience WHERE note=?")
            if genre == "fiche":
                host = briques.group(*one("SELECT title,text,kind FROM notes WHERE id=?").values())[0]
                rows = [dict(r) for r in c.execute("SELECT title,text,kind FROM notes WHERE kind='savoir-faire' AND off=0")]
                return {"site": host, "notes": [{"title": r["title"], "text": r["text"]} for r in rows if briques.group(r["title"], r["text"], r["kind"])[0] == host]}
            return {**one("SELECT title,text FROM notes WHERE id=?"), **(one("SELECT question,source,provider,model,verified,key FROM lessons WHERE note=?") if genre == "lecon" else {})}

    # ------------------------------------------------------------------ recevoir
    def take(self, item, who):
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
                    self.nets.append({"uid": u, "nom": name, "brut": raw, "mesures": item.get("mesures") or {}, "origine": str(item.get("origine", ""))[:60], "de": who, "empreinte": mark})
                return False                            # compté après l'examen, voir study()
            updated = min(float(item["date"]), time.time())
            with self.lock:
                row = self.scan().get(u)
                if row and row.get("off"):
                    raise ValueError("Éteint sur ce PC.")
                local, u = getattr(self, "_" + genre)(item, u, row, updated, who)
                with self.memory.connect() as c:
                    c.execute("INSERT INTO echange(uid,genre,local,digest,base,updated,de) VALUES(?,?,?,?,?,?,?) ON CONFLICT(uid) DO UPDATE SET local=excluded.local,digest=excluded.digest,base=excluded.base,updated=excluded.updated,de=excluded.de,mort=0",
                              (u, genre, local, mark, mark, updated, who))
                self.cache = (None, {})
                self.changed += genre == "chat"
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
        from ..experience import digest_question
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
        from ..experience import digest_question
        q, a = valid_pair(item["question"], item["answer"])
        key = digest_question(q)
        if u != digest("correction", key) or digest(q, a) != item["empreinte"]:
            raise ValueError("Correction différente de son empreinte.")
        self.parc.state.evolution.experience.add(q, a)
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

    def _chat(self, item, u, row, updated, who):
        said, title = item["messages"], str(item["titre"])[:200]
        if not said or not re.fullmatch(r"[0-9a-f]{32}", u) or any(m["role"] not in ("user", "assistant") or not isinstance(m["content"], str) for m in said) or talk(title, said) != item["empreinte"]:
            raise ValueError("Discussion différente de son empreinte.")
        if self.parc.state.chat_lock.locked():
            raise Later()
        with self.memory.connect() as c:
            cid = row["local"] if row and not row["mort"] else None
            old = [dict(m) for m in c.execute("SELECT id,role,content FROM messages WHERE chat=? ORDER BY id", (cid,))] if cid else []
            same = next((k for k, (a, b) in enumerate(zip(old, said)) if (a["role"], a["content"]) != (b["role"], b["content"])), min(len(old), len(said)))
            if cid and same < len(old) and row["digest"] != row["base"]:            # continuée sur les deux PC : la version d'ici devient une discussion à part
                c.execute("UPDATE chats SET title=substr(title,1,150)||' (suite sur ce PC)' WHERE id=?", (cid,))
                c.execute("UPDATE echange SET local=NULL WHERE uid=?", (u,))
                cid, old, same = None, [], 0
            if cid:
                c.execute("UPDATE chats SET title=?,updated=? WHERE id=?", (title, updated, cid))
                c.executemany("DELETE FROM messages WHERE id=?", ((m["id"],) for m in old[same:]))
            else:
                cid = c.execute("INSERT INTO chats(title,updated) VALUES(?,?)", (title, updated)).lastrowid
            c.executemany("INSERT INTO messages(chat,role,content,metadata) VALUES(?,?,?,?)", ((cid, m["role"], m["content"], json.dumps({**light(m.get("metadata") or {}), **({"chez": who} if (m.get("metadata") or {}).get("ailleurs") else {})}, ensure_ascii=False)) for m in said[same:]))
        return cid, u

    def study(self):
        """Fait passer l'examen à un réseau reçu, quand personne n'attend de réponse."""
        while self.nets and not self.parc.state.chat_lock.locked() and not self.parc.closing.is_set():
            n = self.nets[0]
            try:
                verdict, kept = usine.receive(self.store, self.store.path.parent, n["nom"], n["brut"], n["mesures"], n["origine"], n["de"])
                self.store.set_meta("échange_vus", (self.store.get_meta("échange_vus", []) + [n["empreinte"]])[-500:])
                self.parc.say(f"Réseau « {n['nom']} » reçu de {n['de']} : {verdict}")
                if kept:
                    self.note(n.get("lien") or self._link(n["de"]), got={"reseau": 1})
            finally:
                with self.lock:
                    self.nets.pop(0)

    def _link(self, name):
        return next((d["id"] for d in self.parc.config["devices"] if d["name"] == name), "chez")

    def keep(self, items, link, who):
        got = {}
        for item in items if isinstance(items, list) else []:
            if isinstance(item, dict) and self.take(item, who):
                got[item["genre"]] = got.get(item["genre"], 0) + 1
        if got:
            self.note(link, got=got)
        return got

    # ------------------------------------------------------------------ les deux bouts de la liaison
    def answer(self, device, data):
        """Appelé par la porte : l'Atlas d'un PC relié compare, demande ou donne."""
        level = min(self.level(device)[0], data.get("niveau") if data.get("niveau") in LEVELS else NOTHING)
        action, who = data.get("action"), self.parc.name(device)
        if action == "comparer":
            self.note(device, autre=data["niveau"] if data.get("niveau") in LEVELS else NOTHING, quand=time.time(), texte="")
            mine = self.catalogue(level)
            out = {"niveau": level, "empreinte": digest(mine), "releve": self.parc.relay.mark() if level else ""}
            if isinstance(data.get("catalogue"), dict):
                want = self.wanted(data["catalogue"], level)
                out.update(catalogue=self.catalogue(level), veut=want)
            return out
        if action == "prendre" and isinstance(data.get("ids"), list):
            items = self.items(data["ids"], level)
            self.count(device, items)
            return {"elements": items}
        if action == "donner":
            rows = [i for i in data.get("elements") or [] if isinstance(i, dict) and KINDS.get(i.get("genre"), 9) <= level]
            return {"recu": self.keep(rows, device, who)}
        if action == "releve":
            return self.parc.relay.answer(device, data, level)
        raise ValueError("Demande inconnue.")

    def count(self, link, items):
        given = {}
        for i in items:
            given[i["genre"]] = given.get(i["genre"], 0) + 1
        if given:
            self.note(link, given=given)

    def visit(self, config):
        """Un passage chez l'autre PC : compare, prend, donne."""
        link = appareil.Link(config["hosts"], config["port"], config["fingerprint"], config["id"], config["token"])
        level, who = self.level("chez")[0], config.get("chez") or "l'autre PC"
        say = lambda action, **more: link.call("/savoir", {"action": action, "niveau": level, **more}, 60)
        if not level:
            return
        try:
            d = say("comparer")
            level, other = min(level, int(d["niveau"])), int(d["niveau"])
            if level:
                self.parc.relay.sync(say, d.get("releve"))      # avant le reste : le PC de retour ne refait pas ce qui a été fini ici
            mine = self.catalogue(level)
            state = (level, digest(mine), d["empreinte"])
            if state == self.done or not level:
                self.note("chez", quand=time.time(), texte="", autre=other)
                return
            d = say("comparer", catalogue=mine)
            want, give = self.wanted(d["catalogue"], level), [u for u in d["veut"] if u in mine]
            quiet = not want and not give
            while want and not self.parc.closing.is_set():
                items = say("prendre", ids=want[:2000])["elements"]
                if not items:
                    break
                self.keep([i for i in items if i.get("uid") in want], "chez", who)
                sent = {i.get("uid") for i in items}
                want = [u for u in want if u not in sent]
            while give and not self.parc.closing.is_set():
                items = self.items(give, level)
                if not items:
                    break
                say("donner", elements=items)
                self.count("chez", items)
                sent = {i["uid"] for i in items}
                give = [u for u in give if u not in sent]
            self.done = state if quiet else None
            self.note("chez", quand=time.time(), texte="", autre=other)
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

"""Projets, à la manière des projets de Claude.

Un projet regroupe des conversations et leur donne un contexte commun :
- des instructions (ajoutées à chaque conversation du projet) ;
- des connaissances (fichiers lus une fois, dont les passages utiles sont donnés au modèle) ;
- une mémoire (résumé des décisions, mis à jour par le modèle local sur demande ou automatiquement) ;
- des réglages par défaut (modèle, mode, Internet, agent) ;
- un dossier dans l'espace de travail (Documents/Atlas/<projet>).

Les données vivent dans la même base SQLite que les conversations (tables ``projects``,
``project_files``, ``project_pieces`` et colonne ``chats.project``). Supprimer un projet en garde
d'abord une sauvegarde .zip ; ses conversations ne sont supprimées que si on le demande.
"""
import io
import json
import re
import time
import zipfile
from pathlib import Path

from .files import safe_name, workspace
from .memory import words, chunks
from .vision import about_image

SETTINGS = {"model": str, "persona": ("general", "code"), "web_mode": ("auto", "on", "deep", "off"), "agent": str}
MAX_PROJECT_FILES = 200
MEMORY_PROMPT = """Tu tiens la mémoire d'un projet. À partir de la mémoire actuelle et des derniers échanges,
écris une mémoire à jour, en français, en 15 lignes maximum : objectif du projet, décisions prises,
préférences exprimées, éléments importants (noms, chiffres, fichiers), questions encore ouvertes.
Écris uniquement des faits présents dans les échanges, sans rien inventer. Pas d'introduction."""


class Projects:
    def __init__(self, memory, data_dir, work=None):
        self.memory = memory
        self.data = Path(data_dir)
        self.work = Path(work) if work else workspace()
        with memory.connect() as c:
            c.executescript("""
                CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
                    instructions TEXT NOT NULL DEFAULT '', settings TEXT NOT NULL DEFAULT '{}', memory TEXT NOT NULL DEFAULT '',
                    memory_at REAL NOT NULL DEFAULT 0, pinned INTEGER NOT NULL DEFAULT 0, archived INTEGER NOT NULL DEFAULT 0,
                    created REAL NOT NULL, updated REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS project_files(id INTEGER PRIMARY KEY, project INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                    name TEXT NOT NULL, kind TEXT NOT NULL, chars INTEGER NOT NULL, text TEXT NOT NULL, added REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS project_pieces(id INTEGER PRIMARY KEY, file INTEGER NOT NULL REFERENCES project_files(id) ON DELETE CASCADE,
                    project INTEGER NOT NULL, text TEXT NOT NULL);
            """)
            cols = {r["name"] for r in c.execute("PRAGMA table_info(chats)")}
            if "project" not in cols:
                # Migration douce : les conversations existantes restent hors projet.
                c.execute("ALTER TABLE chats ADD COLUMN project INTEGER")

    # ------------------------------------------------------------ projets
    def _row(self, r):
        d = dict(r)
        d["settings"] = json.loads(d.get("settings") or "{}")
        return d

    def _clean(self, data, partial=False):
        out = {}
        if "name" in data or not partial:
            name = " ".join(str(data.get("name", "")).split())[:120]
            if not name:
                raise ValueError("Donne un nom au projet.")
            out["name"] = name
        if "description" in data:
            out["description"] = str(data["description"]).strip()[:2000]
        if "instructions" in data:
            out["instructions"] = str(data["instructions"]).strip()[:12000]
        if "memory" in data:
            out["memory"] = str(data["memory"]).strip()[:6000]
        if "settings" in data:
            s = data["settings"] if isinstance(data["settings"], dict) else {}
            clean = {}
            for k, rule in SETTINGS.items():
                v = s.get(k)
                if v in (None, ""):
                    continue
                v = str(v)[:120]
                if isinstance(rule, tuple) and v not in rule:
                    raise ValueError(f"Réglage {k} invalide.")
                clean[k] = v
            out["settings"] = json.dumps(clean, ensure_ascii=False)
        for k in ("pinned", "archived"):
            if k in data:
                out[k] = 1 if data[k] is True else 0
        return out

    def create(self, data):
        v = self._clean(data)
        now = time.time()
        with self.memory.connect() as c:
            pid = c.execute("INSERT INTO projects(name,description,instructions,settings,created,updated) VALUES(?,?,?,?,?,?)",
                            (v["name"], v.get("description", ""), v.get("instructions", ""), v.get("settings", "{}"), now, now)).lastrowid
        return self.get(pid)

    def update(self, pid, data):
        v = self._clean(data, partial=True)
        if not v:
            return self.get(pid)
        if "memory" in v:
            v["memory_at"] = time.time()
        sets = ", ".join(f"{k}=?" for k in v)
        with self.memory.connect() as c:
            if not c.execute("UPDATE projects SET " + sets + ", updated=? WHERE id=?", (*v.values(), time.time(), int(pid))).rowcount:
                raise ValueError("Projet introuvable.")
        return self.get(pid)

    def get(self, pid):
        with self.memory.connect() as c:
            r = c.execute("SELECT * FROM projects WHERE id=?", (int(pid),)).fetchone()
            if not r:
                raise ValueError("Projet introuvable.")
            d = self._row(r)
            d["files"] = [dict(x) for x in c.execute("SELECT id,name,kind,chars,added FROM project_files WHERE project=? ORDER BY name", (d["id"],))]
            d["chats"] = [dict(x) for x in c.execute("SELECT id,title,updated FROM chats WHERE project=? ORDER BY updated DESC", (d["id"],))]
        d["folder"] = str(self.folder(d))
        return d

    def list(self, archived=False):
        with self.memory.connect() as c:
            rows = c.execute("""SELECT p.*, (SELECT COUNT(*) FROM chats WHERE project=p.id) AS chat_count,
                                (SELECT COUNT(*) FROM project_files WHERE project=p.id) AS file_count
                                FROM projects p WHERE archived=? ORDER BY pinned DESC, updated DESC""", (1 if archived else 0,))
            return [self._row(r) for r in rows]

    def delete(self, pid, with_chats=False):
        backup = self.backup(pid)
        with self.memory.connect() as c:
            if with_chats:
                c.execute("DELETE FROM chats WHERE project=?", (int(pid),))
            else:
                c.execute("UPDATE chats SET project=NULL WHERE project=?", (int(pid),))
            c.execute("DELETE FROM project_pieces WHERE project=?", (int(pid),))
            c.execute("DELETE FROM projects WHERE id=?", (int(pid),))
        return {"ok": True, "backup": str(backup)}

    def folder(self, project):
        name = safe_name(project["name"], f"projet-{project['id']}").replace(".", "_")
        return self.work / name

    # ------------------------------------------------------------ conversations
    def new_chat(self, pid=None):
        cid = self.memory.new_chat()
        if pid:
            self.move_chat(cid, pid)
        return cid

    def move_chat(self, cid, pid):
        with self.memory.connect() as c:
            if pid and not c.execute("SELECT 1 FROM projects WHERE id=?", (int(pid),)).fetchone():
                raise ValueError("Projet introuvable.")
            if not c.execute("UPDATE chats SET project=? WHERE id=?", (int(pid) if pid else None, int(cid))).rowcount:
                raise ValueError("Conversation introuvable.")
            if pid:
                c.execute("UPDATE projects SET updated=? WHERE id=?", (time.time(), int(pid)))
        return {"ok": True}

    def project_of(self, cid):
        with self.memory.connect() as c:
            r = c.execute("SELECT project FROM chats WHERE id=?", (int(cid),)).fetchone()
        return r["project"] if r and r["project"] else None

    def search(self, pid, query):
        q = " ".join(str(query).split())[:200]
        if len(q) < 2:
            return []
        like = "%" + q.replace("%", "").replace("_", "") + "%"
        with self.memory.connect() as c:
            rows = c.execute("""SELECT m.chat, c.title, m.role, m.content FROM messages m JOIN chats c ON c.id=m.chat
                                WHERE c.project=? AND m.content LIKE ? ORDER BY m.id DESC LIMIT 40""", (int(pid), like))
            out = []
            for r in rows:
                text = r["content"]
                i = text.lower().find(q.lower())
                out.append({"chat": r["chat"], "title": r["title"], "role": r["role"],
                            "excerpt": ("…" if i > 60 else "") + text[max(0, i - 60):i + 140].replace("\n", " ")})
        return out

    # ------------------------------------------------------------ connaissances
    def add_file(self, pid, meta):
        """meta : sortie de Files.get (nom, type, texte extrait)."""
        self.get(pid)
        text = meta["text"]
        with self.memory.connect() as c:
            if c.execute("SELECT COUNT(*) FROM project_files WHERE project=?", (int(pid),)).fetchone()[0] >= MAX_PROJECT_FILES:
                raise ValueError(f"{MAX_PROJECT_FILES} fichiers maximum par projet.")
            fid = c.execute("INSERT INTO project_files(project,name,kind,chars,text,added) VALUES(?,?,?,?,?,?)",
                            (int(pid), meta["name"], meta["kind"], len(text), text, time.time())).lastrowid
            c.executemany("INSERT INTO project_pieces(file,project,text) VALUES(?,?,?)", ((fid, int(pid), p) for p in chunks(text)))
            c.execute("UPDATE projects SET updated=? WHERE id=?", (time.time(), int(pid)))
        return {"id": fid, "name": meta["name"], "kind": meta["kind"], "chars": len(text)}

    def remove_file(self, pid, fid):
        with self.memory.connect() as c:
            c.execute("DELETE FROM project_files WHERE id=? AND project=?", (int(fid), int(pid)))
        return {"ok": True}

    def relevant(self, pid, query, budget=6000):
        """Passages des connaissances du projet les plus proches de la demande (mots en commun)."""
        terms = set(words(query))
        with self.memory.connect() as c:
            rows = [dict(r) for r in c.execute("""SELECT pp.text, pf.name, pf.kind FROM project_pieces pp
                                                  JOIN project_files pf ON pf.id=pp.file WHERE pp.project=?""", (int(pid),))]
        if not rows:
            return []
        scored = []
        for r in rows:
            score = len(terms & set(words(r["text"]))) if terms else 0
            scored.append((score, r))
        scored.sort(key=lambda x: -x[0])
        # Peu de connaissances : tout donner ; sinon les passages qui partagent le plus de mots.
        total = sum(len(r["text"]) for r in rows)
        picked = [r for _, r in scored] if total <= budget else [r for s, r in scored if s > 0] or [scored[0][1]]
        out, used = {}, 0
        for r in picked:
            if used + len(r["text"]) > budget:
                break
            out.setdefault(r["name"], {"name": r["name"], "kind": "connaissance du projet · " + r["kind"], "parts": []})["parts"].append(r["text"])
            used += len(r["text"])
        return [{"id": "projet", "name": v["name"], "kind": v["kind"], "text": "\n[…]\n".join(v["parts"]),
                 "chars": sum(map(len, v["parts"]))} for v in out.values()]

    def context(self, pid, query, budget=6000):
        """(bloc système, connaissances pertinentes, réglages) pour une conversation du projet."""
        p = self.get(pid)
        block = [f"PROJET « {p['name']} »"]
        if p["description"]:
            block.append("Description : " + p["description"])
        if p["instructions"]:
            block.append("Instructions du projet (à suivre dans toute la conversation) :\n" + p["instructions"])
        if p["memory"]:
            block.append("Mémoire du projet (résumé des échanges précédents, peut être incomplet) :\n" + p["memory"])
        block.append(f"Les fichiers créés pour ce projet sont enregistrés dans le dossier du projet ({self.folder(p).name}).")
        return "\n\n".join(block), self.relevant(pid, query, budget), p["settings"]

    # ------------------------------------------------------------ mémoire du projet
    def recent_exchanges(self, pid, limit=24):
        with self.memory.connect() as c:
            rows = c.execute("""SELECT m.role, m.content, m.metadata, c.title FROM messages m JOIN chats c ON c.id=m.chat
                                WHERE c.project=? ORDER BY m.id DESC LIMIT ?""", (int(pid), limit))
            return [dict(r) for r in rows if not about_image(r["role"], r["metadata"])][::-1]

    def refresh_memory(self, pid, engine, model):
        p = self.get(pid)
        ex = self.recent_exchanges(pid)
        if not ex:
            raise ValueError("Aucun échange dans ce projet pour l'instant.")
        talk = "\n".join(f"[{e['title'][:40]}] {'Utilisateur' if e['role'] == 'user' else 'Atlas'} : {e['content'][:700]}" for e in ex)
        text = engine.chat(model, [{"role": "system", "content": MEMORY_PROMPT},
                                   {"role": "user", "content": f"Mémoire actuelle :\n{p['memory'] or '(vide)'}\n\nDerniers échanges :\n{talk[:14000]}"}],
                           num_ctx=8192, num_predict=700)
        if (getattr(engine, "last_metrics", None) or {}).get("cancelled"):
            raise ValueError("Relecture coupée par une question : elle sera refaite.")      # v0.72.0 : jamais une mémoire à moitié écrite
        return self.update(pid, {"memory": text.strip()})

    def memory_due(self, pid):
        with self.memory.connect() as c:
            p = c.execute("SELECT memory_at FROM projects WHERE id=?", (int(pid),)).fetchone()
            if not p:
                return False
            n = c.execute("""SELECT COUNT(*) FROM messages m JOIN chats c ON c.id=m.chat
                             WHERE c.project=? AND c.updated>?""", (int(pid), p["memory_at"])).fetchone()[0]
        return n >= 6

    # ------------------------------------------------------------ export / import
    def export(self, pid):
        p = self.get(pid)
        with self.memory.connect() as c:
            files = [dict(r) for r in c.execute("SELECT name,kind,chars,text,added FROM project_files WHERE project=?", (p["id"],))]
            chats = []
            for ch in p["chats"]:
                msgs = [dict(r) for r in c.execute("SELECT role,content,metadata FROM messages WHERE chat=? ORDER BY id", (ch["id"],))]
                chats.append({"title": ch["title"], "updated": ch["updated"], "messages": msgs})
        meta = {k: p[k] for k in ("name", "description", "instructions", "settings", "memory", "pinned")}
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("projet.json", json.dumps({"format": "atlas-projet-1", "project": meta}, ensure_ascii=False, indent=2))
            z.writestr("connaissances.json", json.dumps(files, ensure_ascii=False))
            z.writestr("conversations.json", json.dumps(chats, ensure_ascii=False))
        return safe_name(p["name"], "projet") + ".atlas-projet.zip", buf.getvalue()

    def backup(self, pid):
        name, data = self.export(pid)
        folder = self.data / "_backups" / "projets"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{time.strftime('%Y%m%d-%H%M%S')}-{name}"
        path.write_bytes(data)
        return path

    def import_zip(self, raw):
        try:
            z = zipfile.ZipFile(io.BytesIO(raw))
            head = json.loads(z.read("projet.json"))
            files = json.loads(z.read("connaissances.json"))
            chats = json.loads(z.read("conversations.json"))
        except (zipfile.BadZipFile, KeyError, ValueError) as exc:
            raise ValueError("Ce fichier n'est pas un export de projet Atlas.") from exc
        if head.get("format") != "atlas-projet-1":
            raise ValueError("Format de projet inconnu.")
        meta = head["project"]
        p = self.create({"name": meta.get("name", "Projet importé"), "description": meta.get("description", ""),
                         "instructions": meta.get("instructions", ""), "settings": meta.get("settings", {})})
        if meta.get("memory"):
            self.update(p["id"], {"memory": meta["memory"]})
        for f in files[:MAX_PROJECT_FILES]:
            self.add_file(p["id"], {"name": safe_name(f.get("name"), "document"), "kind": str(f.get("kind", "Texte"))[:40],
                                    "text": str(f.get("text", ""))})
        with self.memory.connect() as c:
            for ch in chats[:500]:
                cid = c.execute("INSERT INTO chats(title,updated,project) VALUES(?,?,?)",
                                (str(ch.get("title", "Conversation"))[:200], float(ch.get("updated", time.time())), p["id"])).lastrowid
                for m in ch.get("messages", [])[:5000]:
                    if m.get("role") in ("user", "assistant"):
                        md = m.get("metadata", "{}")
                        try:
                            md = json.dumps(json.loads(md) if isinstance(md, str) else md, ensure_ascii=False)
                        except (ValueError, TypeError):
                            md = "{}"
                        c.execute("INSERT INTO messages(chat,role,content,metadata) VALUES(?,?,?,?)",
                                  (cid, m["role"], str(m.get("content", "")), md))
        return self.get(p["id"])

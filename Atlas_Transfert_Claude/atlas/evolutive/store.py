"""Base persistante des moteurs évolutifs (SQLite, mode WAL).

Partagée par le serveur ATLAS et le processus de travail des moteurs. Contient la file de
tâches persistante, le journal, la mémoire cognitive, les réseaux, les expériences et la
généalogie des architectures. Rien n'est plafonné en nombre : seule la place disque compte.
"""
import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL DEFAULT '{}',
  priority INTEGER NOT NULL DEFAULT 50, state TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
  lease_until REAL NOT NULL DEFAULT 0, created REAL NOT NULL, updated REAL NOT NULL, result TEXT, error TEXT);
CREATE INDEX IF NOT EXISTS tasks_queue ON tasks(state, priority DESC, id);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts REAL NOT NULL, engine TEXT NOT NULL, level TEXT NOT NULL,
  message TEXT NOT NULL, data TEXT);
CREATE INDEX IF NOT EXISTS events_engine_message ON events(engine,message,id);
CREATE TABLE IF NOT EXISTS observations(id INTEGER PRIMARY KEY, ts REAL NOT NULL, chat INTEGER, question TEXT NOT NULL,
  answer TEXT NOT NULL, redacted INTEGER NOT NULL DEFAULT 0, state TEXT NOT NULL DEFAULT 'en attente', analysis TEXT);
CREATE TABLE IF NOT EXISTS concepts(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, created REAL NOT NULL,
  source TEXT NOT NULL, uses INTEGER NOT NULL DEFAULT 1, last_used REAL NOT NULL);
CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY, subject TEXT NOT NULL, relation TEXT NOT NULL, object TEXT NOT NULL,
  confidence REAL NOT NULL, source TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL,
  validations INTEGER NOT NULL DEFAULT 0, refutations INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'actif',
  UNIQUE(subject, relation, object));
CREATE TABLE IF NOT EXISTS fact_history(id INTEGER PRIMARY KEY, fact INTEGER NOT NULL, ts REAL NOT NULL, action TEXT NOT NULL, detail TEXT);
CREATE TABLE IF NOT EXISTS rules(id INTEGER PRIMARY KEY, acl TEXT UNIQUE NOT NULL, confidence REAL NOT NULL, source TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY, ts REAL NOT NULL, domain TEXT NOT NULL, difficulty INTEGER NOT NULL,
  split TEXT NOT NULL, correct INTEGER NOT NULL, confidence REAL NOT NULL, route TEXT NOT NULL, teacher INTEGER NOT NULL DEFAULT 0,
  duration REAL NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS attempts_domain ON attempts(domain, split, id);
CREATE TABLE IF NOT EXISTS competences(domain TEXT PRIMARY KEY, state TEXT NOT NULL, level INTEGER NOT NULL DEFAULT 1,
  updated REAL NOT NULL, history TEXT NOT NULL DEFAULT '[]');
CREATE TABLE IF NOT EXISTS networks(id INTEGER PRIMARY KEY, name TEXT NOT NULL, domain TEXT NOT NULL, hash TEXT NOT NULL,
  version INTEGER NOT NULL, spec TEXT NOT NULL, params INTEGER NOT NULL, state TEXT NOT NULL, metrics TEXT NOT NULL DEFAULT '{}',
  path TEXT NOT NULL, parent INTEGER, origin TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS expert_publications(network INTEGER PRIMARY KEY REFERENCES networks(id) ON DELETE CASCADE,
  fingerprint TEXT NOT NULL, tested INTEGER NOT NULL, correct INTEGER NOT NULL, seconds REAL NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS expert_answers(network INTEGER NOT NULL REFERENCES networks(id) ON DELETE CASCADE,
  input BLOB NOT NULL, digits TEXT NOT NULL, PRIMARY KEY(network,input));
CREATE TABLE IF NOT EXISTS expert_layer_samples(network INTEGER NOT NULL REFERENCES networks(id) ON DELETE CASCADE,
  layer INTEGER NOT NULL, seen INTEGER NOT NULL, total INTEGER NOT NULL, examples INTEGER NOT NULL,
  PRIMARY KEY(network,layer));
CREATE TABLE IF NOT EXISTS expert_usage(network INTEGER PRIMARY KEY REFERENCES networks(id) ON DELETE CASCADE,
  consulted INTEGER NOT NULL DEFAULT 0, used INTEGER NOT NULL DEFAULT 0, last_used REAL);
CREATE TABLE IF NOT EXISTS experiments(id INTEGER PRIMARY KEY, ts REAL NOT NULL, engine TEXT NOT NULL, title TEXT NOT NULL,
  hypothesis TEXT NOT NULL, change TEXT NOT NULL, result TEXT NOT NULL, verdict TEXT NOT NULL, cost TEXT NOT NULL, explanation TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS archs(hash TEXT PRIMARY KEY, spec TEXT NOT NULL, parent TEXT, generation INTEGER NOT NULL, run INTEGER NOT NULL,
  mutation TEXT, fitness TEXT, status TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS proposals(id INTEGER PRIMARY KEY, ts REAL NOT NULL, engine TEXT NOT NULL, title TEXT NOT NULL,
  explanation TEXT NOT NULL, cost TEXT NOT NULL, risk TEXT NOT NULL, criterion TEXT NOT NULL, task TEXT NOT NULL,
  category TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'en attente', answered REAL);
CREATE TABLE IF NOT EXISTS ops(name TEXT PRIMARY KEY, formula TEXT NOT NULL, created REAL NOT NULL, explanation TEXT NOT NULL, score REAL);
CREATE TABLE IF NOT EXISTS machine_runs(id INTEGER PRIMARY KEY, ts REAL NOT NULL, device TEXT NOT NULL, kind TEXT NOT NULL,
  effort INTEGER NOT NULL, seconds REAL NOT NULL);
CREATE TABLE IF NOT EXISTS vocab(word TEXT PRIMARY KEY, first_seen REAL NOT NULL, count INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS llm_calls(id INTEGER PRIMARY KEY, ts REAL NOT NULL, mode TEXT NOT NULL, allowed INTEGER NOT NULL, target TEXT NOT NULL);
"""


def dumps(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        c.row_factory = sqlite3.Row
        try:
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA busy_timeout=30000")
            c.execute("PRAGMA foreign_keys=ON")
            yield c
        finally:
            c.close()

    def rows(self, sql, args=()):
        with self.connect() as c:
            return [dict(r) for r in c.execute(sql, args)]

    def one(self, sql, args=()):
        with self.connect() as c:
            r = c.execute(sql, args).fetchone()
            return dict(r) if r else None

    def execute(self, sql, args=()):
        with self.connect() as c:
            cur = c.execute(sql, args)
            return cur.lastrowid

    # --- méta
    def get_meta(self, key, default=None):
        r = self.one("SELECT value FROM meta WHERE key=?", (key,))
        return json.loads(r["value"]) if r else default

    def set_meta(self, key, value):
        self.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, dumps(value)))

    # --- journal
    def log(self, engine, message, level="info", **data):
        self.execute("INSERT INTO events(ts,engine,level,message,data) VALUES(?,?,?,?,?)",
                     (time.time(), engine, level, str(message)[:2000], dumps(data) if data else None))

    def events(self, limit=100, engine=None):
        if engine:
            return self.rows("SELECT * FROM events WHERE engine=? ORDER BY id DESC LIMIT ?", (engine, int(limit)))
        return self.rows("SELECT * FROM events ORDER BY id DESC LIMIT ?", (int(limit),))

    # --- file de tâches persistante (bail : une tâche abandonnée par un processus tué est reprise)
    def enqueue(self, kind, payload=None, priority=50, unique=False):
        now = time.time()
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if unique:
                row = c.execute("SELECT id FROM tasks WHERE kind=? AND state IN ('queued','running')", (kind,)).fetchone()
                if row:
                    c.execute("COMMIT")
                    return row["id"]
            tid = c.execute("INSERT INTO tasks(kind,payload,priority,created,updated) VALUES(?,?,?,?,?)",
                            (kind, dumps(payload or {}), int(priority), now, now)).lastrowid
            c.execute("COMMIT")
            return tid

    def lease(self, kinds=None, seconds=600):
        now = time.time()
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            # Reprise après redémarrage ou processus interrompu.
            c.execute("UPDATE tasks SET state='queued', updated=? WHERE state='running' AND lease_until<?", (now, now))
            sql = "SELECT * FROM tasks WHERE state='queued'"
            args = []
            if kinds is not None:
                if not kinds:
                    c.execute("COMMIT")
                    return None
                sql += " AND kind IN (%s)" % ",".join("?" * len(kinds))
                args += list(kinds)
            row = c.execute(sql + " ORDER BY priority DESC, id LIMIT 1", args).fetchone()
            if not row:
                c.execute("COMMIT")
                return None
            c.execute("UPDATE tasks SET state='running', attempts=attempts+1, lease_until=?, updated=? WHERE id=?",
                      (now + seconds, now, row["id"]))
            c.execute("COMMIT")
            task = dict(row)
            task["payload"] = json.loads(task["payload"])
            task["attempts"] += 1
            return task

    def finish(self, tid, result=None, error=None):
        state = "failed" if error else "done"
        self.execute("UPDATE tasks SET state=?, result=?, error=?, updated=?, lease_until=0 WHERE id=?",
                     (state, dumps(result) if result is not None else None, (str(error)[:2000] if error else None), time.time(), tid))

    def requeue_running(self):
        """Appelé au démarrage : les tâches interrompues retournent dans la file."""
        self.execute("UPDATE tasks SET state='queued', lease_until=0, updated=? WHERE state='running'", (time.time(),))

    def cancel_queued(self):
        self.execute("UPDATE tasks SET state='cancelled', updated=? WHERE state IN ('queued','running')", (time.time(),))

    def queue_stats(self):
        out = {r["state"]: r["n"] for r in self.rows("SELECT state, COUNT(*) n FROM tasks GROUP BY state")}
        return {k: out.get(k, 0) for k in ("queued", "running", "done", "failed", "cancelled")}

    # --- fiches d'expérience
    def experiment(self, engine, title, hypothesis, change, result, verdict, cost, explanation):
        return self.execute("INSERT INTO experiments(ts,engine,title,hypothesis,change,result,verdict,cost,explanation) VALUES(?,?,?,?,?,?,?,?,?)",
                            (time.time(), engine, title, hypothesis, change, dumps(result), verdict, dumps(cost), explanation))

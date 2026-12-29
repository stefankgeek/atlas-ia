"""Memory Engine + Knowledge Graph d'ACEE : mémoire cognitive permanente.

Chaque fait a une provenance, une date d'acquisition, une confiance, un historique de
validation et de correction. Déduplication par clé (relation, sujet, objet), détection des
contradictions, oubli contrôlé et réversible. Représentation vectorielle des concepts par
n-grammes d'octets hachés (mémoire associative sans modèle préentraîné).
"""
import hashlib
import math
import time

from . import acl
from .store import dumps

FUNCTIONAL = {"vaut", "capitale", "résultat", "couleur-de"}
BASE_RULES = ["(règle (si (est-un ?x ?y) (est-un ?y ?z)) (alors (est-un ?x ?z)))",
              "(règle (si (est-un ?x ?y) (a ?y ?z)) (alors (a ?x ?z)))"]
VDIM = 64


def vector(word):
    v = [0.0] * VDIM
    b = ("<" + str(word) + ">").encode("utf-8")
    for n in (2, 3, 4):
        for i in range(len(b) - n + 1):
            h = hashlib.blake2b(b[i:i + n], digest_size=4).digest()
            v[int.from_bytes(h[:2], "little") % VDIM] += 1.0 if h[2] & 1 else -1.0
    norm = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / norm for x in v]


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b))


class CognitiveMemory:
    def __init__(self, store):
        self.store = store
        self.working = []   # mémoire de travail du processus (éléments de la tâche en cours)
        for r in BASE_RULES:
            self.add_rule(r, "règle de départ ATLAS", 0.99)

    # ---------------------------------------------------------------- concepts et vocabulaire
    def touch_concepts(self, words, source):
        now = time.time()
        with self.store.connect() as c:
            for w in set(words):
                w = str(w)[:200]
                c.execute("""INSERT INTO concepts(name,created,source,uses,last_used) VALUES(?,?,?,1,?)
                             ON CONFLICT(name) DO UPDATE SET uses=uses+1,last_used=excluded.last_used""", (w, now, source, now))
                c.execute("INSERT INTO vocab(word,first_seen,count) VALUES(?,?,1) ON CONFLICT(word) DO UPDATE SET count=count+1", (w, now))

    # ---------------------------------------------------------------- faits
    def add_fact(self, rel, subj, obj, confidence, source):
        rel, subj, obj = str(rel), str(subj), str(obj)
        now = time.time()
        self.touch_concepts([rel, subj, obj], source)
        with self.store.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT * FROM facts WHERE subject=? AND relation=? AND object=?", (subj, rel, obj)).fetchone()
            if row:
                repeated = row["source"] == source or c.execute("SELECT 1 FROM fact_history WHERE fact=? AND action IN ('acquisition','confirmation') AND detail=?", (row["id"],source)).fetchone()
                if not repeated:
                    conf = 1 - (1 - row["confidence"]) * (1 - 0.5 * confidence)
                    c.execute("UPDATE facts SET confidence=?, validations=validations+1, updated=?, status=CASE WHEN status='oublié' THEN 'actif' ELSE status END WHERE id=?",
                              (min(conf, 0.999), now, row["id"]))
                    c.execute("INSERT INTO fact_history(fact,ts,action,detail) VALUES(?,?,?,?)", (row["id"], now, "confirmation", source))
                # Une répétition n'améliore ni la confiance ni la validation, et ne restaure pas l'oubli.

                fid, created = row["id"], False
            else:
                fid = c.execute("INSERT INTO facts(subject,relation,object,confidence,source,created,updated) VALUES(?,?,?,?,?,?,?)",
                                (subj, rel, obj, float(confidence), source, now, now)).lastrowid
                c.execute("INSERT INTO fact_history(fact,ts,action,detail) VALUES(?,?,?,?)", (fid, now, "acquisition", source))
                created = True
            # Contradictions : négation explicite ou relation fonctionnelle à valeur différente
            neg = rel[4:] if rel.startswith("non-") else "non-" + rel
            clash = c.execute("SELECT id FROM facts WHERE subject=? AND relation=? AND object=? AND status!='oublié'", (subj, neg, obj)).fetchall()
            if rel in FUNCTIONAL:
                clash += c.execute("SELECT id FROM facts WHERE subject=? AND relation=? AND object!=? AND status!='oublié'", (subj, rel, obj)).fetchall()
            for x in clash:
                for i in (x["id"], fid):
                    c.execute("UPDATE facts SET status='contesté' WHERE id=?", (i,))
                    c.execute("INSERT INTO fact_history(fact,ts,action,detail) VALUES(?,?,?,?)", (i, now, "contradiction", f"conflit avec le fait {x['id'] if i == fid else fid}"))
            c.execute("COMMIT")
        return {"id": fid, "created": created, "contradictions": len(clash)}

    def correct(self, fid, confidence=None, status=None, by="propriétaire"):
        now = time.time()
        with self.store.connect() as c:
            if confidence is not None:
                c.execute("UPDATE facts SET confidence=?, updated=? WHERE id=?", (float(confidence), now, int(fid)))
            if status is not None:
                if status not in ("actif", "contesté", "oublié", "réfuté"):
                    raise ValueError("Statut invalide.")
                c.execute("UPDATE facts SET status=?, updated=?, refutations=refutations+? WHERE id=?", (status, now, int(status == "réfuté"), int(fid)))
            c.execute("INSERT INTO fact_history(fact,ts,action,detail) VALUES(?,?,?,?)",
                      (int(fid), now, "correction", dumps({"confidence": confidence, "status": status, "by": by})))

    def forget(self, older_than_days=90, below=0.2):
        """Oubli contrôlé : les faits peu fiables jamais confirmés passent à « oublié » (réversible)."""
        limit = time.time() - older_than_days * 86400
        rows = self.store.rows("SELECT id FROM facts WHERE status='actif' AND confidence<? AND validations=0 AND updated<?", (below, limit))
        for r in rows:
            self.correct(r["id"], status="oublié", by="oubli contrôlé")
        return len(rows)

    def add_rule(self, text, source, confidence=0.7):
        form = acl.parse(text) if isinstance(text, str) else text
        acl.parse_rule(form)
        txt = acl.dumps(form)
        self.store.execute("INSERT OR IGNORE INTO rules(acl,confidence,source,created) VALUES(?,?,?,?)", (txt, confidence, source, time.time()))
        self.touch_concepts(list(acl.words(form)), source)
        return txt

    def active_facts(self, min_conf=0.3):
        return [(r["relation"], r["subject"], r["object"]) for r in
                self.store.rows("SELECT relation,subject,object FROM facts WHERE status='actif' AND confidence>=?", (min_conf,))]

    def rules(self):
        return [acl.parse_rule(acl.parse(r["acl"])) for r in self.store.rows("SELECT acl FROM rules ORDER BY id")]

    # ---------------------------------------------------------------- mémoire associative
    def associate(self, word, k=8):
        target = vector(word)
        names = [r["name"] for r in self.store.rows("SELECT name FROM concepts")]
        scored = sorted(((cosine(target, vector(n)), n) for n in names if n != word), reverse=True)[:k]
        linked = self.store.rows("SELECT relation,subject,object,confidence FROM facts WHERE (subject=? OR object=?) AND status!='oublié' LIMIT 50", (word, word))
        return {"proches_par_forme": [{"concept": n, "similarité": round(s, 3)} for s, n in scored], "relations": linked}

    def graph(self, limit=300):
        facts = self.store.rows("SELECT id,relation,subject,object,confidence,status,source,created,validations FROM facts WHERE status!='oublié' ORDER BY updated DESC LIMIT ?", (int(limit),))
        nodes = sorted({f["subject"] for f in facts} | {f["object"] for f in facts})
        return {"nodes": nodes, "edges": facts}

    def stats(self):
        q = lambda sql, a=(): (self.store.one(sql, a) or {}).get("n", 0)
        day = time.time() - 86400
        return {
            "mémoire de travail": len(self.working),
            "mémoire à court terme (observations 24 h)": q("SELECT COUNT(*) n FROM observations WHERE ts>?", (day,)),
            "mémoire sémantique (faits actifs)": q("SELECT COUNT(*) n FROM facts WHERE status='actif'"),
            "faits contestés": q("SELECT COUNT(*) n FROM facts WHERE status='contesté'"),
            "faits oubliés (réversibles)": q("SELECT COUNT(*) n FROM facts WHERE status='oublié'"),
            "concepts": q("SELECT COUNT(*) n FROM concepts"),
            "mémoire procédurale (règles)": q("SELECT COUNT(*) n FROM rules"),
            "mémoire épisodique (observations)": q("SELECT COUNT(*) n FROM observations"),
            "mémoire des expériences (essais)": q("SELECT COUNT(*) n FROM attempts"),
            "mémoire des erreurs": q("SELECT COUNT(*) n FROM attempts WHERE correct=0"),
            "stratégies réussies": q("SELECT COUNT(*) n FROM attempts WHERE correct=1"),
            "compétences": q("SELECT COUNT(*) n FROM competences"),
            "réseaux neuronaux": q("SELECT COUNT(*) n FROM networks"),
        }

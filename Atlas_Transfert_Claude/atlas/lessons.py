"""v0.11.0 : réponses des IA en ligne gardées comme leçons, avec leur origine.

Une leçon est une note de la mémoire locale (retrouvée tout de suite par la recherche) plus une ligne qui dit
quelle IA l'a produite, à quelle occasion, si elle a été vérifiée par des tests et si elle peut servir à
l'entraînement. Supprimer la note supprime la leçon, et inversement.

``trainable`` est faux quand la question ne se comprend pas seule (suite de conversation, fichier joint) ou quand
la réponse s'appuie sur des pages web (droits non vérifiés) : la leçon reste alors en mémoire seulement.
"""
import time

from .experience import digest_question
from .memory import chunks

KIND = "leçon en ligne"
MARK = "\nRéponse :\n"


class Lessons:
    def __init__(self, memory):
        self.memory = memory
        with memory.connect() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS lessons(note INTEGER PRIMARY KEY REFERENCES notes(id) ON DELETE CASCADE,
                key TEXT NOT NULL UNIQUE, question TEXT NOT NULL, source TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL,
                verified INTEGER NOT NULL, trainable INTEGER NOT NULL, created REAL NOT NULL)""")

    def add(self, question, answer, *, source, provider, model, verified=False, trainable=True):
        question, answer = str(question).strip()[:4000], str(answer).strip()[:40000]
        if len(question) < 3 or not answer:
            return None
        # Même question posée hors contexte : la nouvelle réponse remplace l'ancienne. Une suite reste distincte.
        now = time.time()
        key = digest_question(question) if trainable else f"{digest_question(question)}:{now}"
        title = ("Leçon : " + question.splitlines()[0])[:180]
        text = (f"Origine : {model} via {provider} ({source}), le {time.strftime('%Y-%m-%d %H:%M', time.localtime(now))}\n"
                f"État : {'tests réussis' if verified else 'non vérifiée'}\nQuestion : {question}{MARK}{answer}")
        with self.memory.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("DELETE FROM notes WHERE id IN (SELECT note FROM lessons WHERE key=?)", (key,))
            nid = c.execute("INSERT INTO notes(title,text,kind,updated,off) VALUES(?,?,?,?,?)", (title, text, KIND, now, int(self.memory.muted(title, text, KIND)))).lastrowid
            c.executemany("INSERT INTO pieces(note,text) VALUES(?,?)", ((nid, p) for p in chunks(text)))
            c.execute("INSERT INTO lessons(note,key,question,source,provider,model,verified,trainable,created) VALUES(?,?,?,?,?,?,?,?,?)",
                      (nid, key, question, source, provider, model, int(verified), int(trainable), now))
        return nid

    def list(self, limit=300):
        with self.memory.connect() as c:
            total = c.execute("SELECT COUNT(*) FROM lessons l JOIN notes n ON n.id=l.note WHERE n.off<2").fetchone()[0]
            rows = [dict(r) for r in c.execute("SELECT note AS id,question,source,provider,model,verified,trainable,created FROM lessons l JOIN notes n ON n.id=l.note WHERE n.off<2 "
                                               "ORDER BY created DESC LIMIT ?", (limit,))]
        return {"total": total, "items": rows}

    def delete(self, note=None, everything=False):
        with self.memory.connect() as c:
            if everything:
                return c.execute("DELETE FROM notes WHERE id IN (SELECT note FROM lessons)").rowcount
            return c.execute("DELETE FROM notes WHERE id=(SELECT note FROM lessons WHERE note=?)", (int(note),)).rowcount


def training_rows(connection):
    """Paires question/réponse utilisables, lues dans la note : une correction faite dans la mémoire est prise en compte."""
    for r in connection.execute("SELECT l.note,l.question,n.text FROM lessons l JOIN notes n ON n.id=l.note WHERE l.trainable=1 AND n.off=0 "
                                "ORDER BY l.verified DESC, l.created DESC"):
        if MARK in r["text"]:
            answer = r["text"].split(MARK, 1)[1].strip()
            if 0 < len(answer) <= 6000:   # une réponse coupée serait un mauvais exemple
                yield r["note"], r["question"], answer

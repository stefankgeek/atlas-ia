"""Exemples explicitement validés; séparation stable apprentissage/validation."""
import hashlib
import json
import re
import time
import unicodedata
from .memory import chunks

MIN_TRAIN=20
MIN_VALID=5

# Tests pré-définis volontairement courts, distincts des corrections utilisateur.
BENCH=[
 ("Calcule 17 × 23. Réponds uniquement par le nombre.","391"),
 ("Calcule 93 - 47. Réponds uniquement par le nombre.","46"),
 ("En Python, que donne len([4, 8, 12]) ? Réponds uniquement par le nombre.","3"),
 ("Quelle est la valeur de 2 ** 5 en Python ? Réponds uniquement par le nombre.","32"),
 ("Complète la suite 2, 4, 8, 16, ... Réponds uniquement par le nombre.","32"),
 ("Un produit coûte 100 euros et bénéficie de 20 % de réduction. Quel est le prix final en euros ? Réponds uniquement par le nombre.","80"),
 ("En JavaScript, quel est le résultat de 10 % 3 ? Réponds uniquement par le nombre.","1"),
 ("Une heure équivaut à combien de minutes ? Réponds uniquement par le nombre.","60"),
]

def normalize_question(s):
    return " ".join(unicodedata.normalize("NFKC",s).strip().lower().split())
def digest_question(s):
    return hashlib.sha256(normalize_question(s).encode()).hexdigest()
BENCH_HASHES={digest_question(q) for q,_ in BENCH}
def split_for(q):
    return "valid" if int(digest_question(q)[:8],16)%5==0 else "train"
def valid_pair(question,answer):
    question=str(question).strip();answer=str(answer).strip()
    if not 3<=len(question)<=4000 or not 1<=len(answer)<=6000:raise ValueError("Question 3–4 000 caractères, réponse 1–6 000 caractères.")
    if digest_question(question) in BENCH_HASHES:raise ValueError("Cette question appartient au jeu de régression réservé.")
    return question,answer

def exam_keys(memory):
    """Empreintes des questions réservées à l'examen (table créée par atlas/exam.py), au Laboratoire neuronal et au « Tableau de notes »."""
    from .neurolab_tests import keys as lab   # v0.33.0 : épreuves du Laboratoire neuronal
    from .tableau_questions import keys as board   # v0.69.0 : questions du « Tableau de notes »
    fixed=lab()|board()
    with memory.connect() as c:
        if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='exam_questions'").fetchone():return fixed
        return fixed|{r[0] for r in c.execute("SELECT key FROM exam_questions")}

class Experience:
    def __init__(self,memory):
        self.memory=memory
        with memory.connect() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS experience(
                key TEXT PRIMARY KEY,question TEXT NOT NULL,answer TEXT NOT NULL,split TEXT NOT NULL,
                updated REAL NOT NULL,origin TEXT NOT NULL,note INTEGER REFERENCES notes(id) ON DELETE SET NULL)""")
            if "note" not in {x[1] for x in c.execute("PRAGMA table_info(experience)")}:
                c.execute("ALTER TABLE experience ADD COLUMN note INTEGER REFERENCES notes(id) ON DELETE SET NULL")
    def add(self,q,a,origin="correction utilisateur"):
        q,a=valid_pair(q,a);key=digest_question(q);split=split_for(q)
        with self.memory.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT note FROM experience WHERE key=?",(key,)).fetchone()
            text="Correction approuvée par l'utilisateur (à vérifier si contexte différent).\nQuestion : "+q+"\nRéponse : "+a
            title=("Correction : "+q)[:180]
            if row and row["note"]:
                nid=row["note"]
                c.execute("UPDATE notes SET title=?,text=?,updated=? WHERE id=?",(title,text,time.time(),nid))
                c.execute("DELETE FROM pieces WHERE note=?",(nid,))
            else:
                nid=c.execute("INSERT INTO notes(title,text,kind,updated) VALUES(?,?,?,?)",(title,text,"correction approuvée",time.time())).lastrowid
            c.executemany("INSERT INTO pieces(note,text) VALUES(?,?)",((nid,p) for p in chunks(text)))
            c.execute("""INSERT INTO experience(key,question,answer,split,updated,origin,note) VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(key) DO UPDATE SET question=excluded.question,answer=excluded.answer,split=excluded.split,
                updated=excluded.updated,origin=excluded.origin,note=excluded.note""",(key,q,a,split,time.time(),origin,nid))
        return {"key":key,"split":split}
    def delete(self,key):
        with self.memory.connect() as c:
            row=c.execute("SELECT note FROM experience WHERE key=?",(str(key),)).fetchone()
            c.execute("DELETE FROM experience WHERE key=?",(str(key),))
            if row and row["note"]:c.execute("DELETE FROM notes WHERE id=?",(row["note"],))
    def rows(self):
        with self.memory.connect() as c:return [dict(r) for r in c.execute("SELECT * FROM experience ORDER BY key")]
    def snapshot(self):
        # v0.16.0 : une question d'examen ne sert jamais à l'entraînement, même si elle a été corrigée ensuite.
        reserved=exam_keys(self.memory)
        rows=[r for r in self.rows() if r["key"] not in reserved]
        data={"train":[r for r in rows if r["split"]=="train"],"valid":[r for r in rows if r["split"]=="valid"]}
        serial=json.dumps([(r["key"],r["answer"]) for r in rows],ensure_ascii=False,separators=(",",":"))
        data["digest"]=hashlib.sha256(serial.encode()).hexdigest()
        return data
    def stats(self):
        s=self.snapshot()
        return {"train":len(s["train"]),"valid":len(s["valid"]),"total":len(s["train"])+len(s["valid"]),
                "ready":len(s["train"])>=MIN_TRAIN and len(s["valid"])>=MIN_VALID,"digest":s["digest"]}

def normalized_answer(s):
    return " ".join(str(s).strip().strip("`.,;:!? ").casefold().split())

MIN_GAIN=2
def decision(base,candidate,min_gain=MIN_GAIN):
    """Promotion seulement sur une mesure vérifiable. Petite suite, pas de garantie générale."""
    import math
    reasons=[]
    before=float(base.get("loss",float("nan")));after=float(candidate.get("loss",float("nan")))
    if not all(math.isfinite(x) and x>=0 for x in (before,after)) or before<=0:
        reasons.append("Pertes de validation invalides.")
        gain=None
    else:
        gain=(before-after)/before*100
        if gain<=0 or gain<min_gain:reasons.append("Amélioration de perte de validation inférieure à "+f"{min_gain:g}".replace(".",",")+" %.")
    b=base.get("regression",[]);c=candidate.get("regression",[])
    if len(b)!=len(BENCH) or len(c)!=len(BENCH):reasons.append("Suite de régression incomplète.")
    elif any(x and not y for x,y in zip(b,c)):reasons.append("Au moins un test réussi auparavant est devenu incorrect.")
    if any(x and not y for x,y in zip(base.get("culture",[]),candidate.get("culture",[]))):reasons.append("Elle a oublié une connaissance générale qu'elle avait avant.")
    # v0.63.0 : réponses des deux IA comparées à celles attendues, sur ce PC.
    if "proche" in base and candidate.get("proche",0)<base["proche"]-0.02:reasons.append("Ses réponses ressemblent moins à celles attendues qu'avant.")
    if int(candidate.get("validation_count",0))<MIN_VALID:reasons.append("Pas assez d'exemples de validation utilisables.")
    if int(base.get("validation_count",0))!=int(candidate.get("validation_count",0)):reasons.append("Jeux de validation non comparables.")
    return {"accepted":not reasons,"gain_pct":round(gain,3) if gain is not None else None,"reasons":reasons,
            "baseline_tests":sum(bool(x) for x in b),"candidate_tests":sum(bool(x) for x in c),"total_tests":len(BENCH)}

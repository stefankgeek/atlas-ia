"""Conversations et mémoire documentaire dans SQLite, sans service distant."""
import base64
import collections
from contextlib import contextmanager, nullcontext
import json
import hashlib
import math
import re
import sqlite3
import time
import unicodedata
import zipfile
from pathlib import Path

from .neural_live import paquets


# v0.80.0 : fiches de savoir-faire de la personne (fiches.py), validées ou encore à vérifier.
MINE, PENDING = "ma fiche", "ma fiche à vérifier"
SHEET_LABELS = {"quand": "Quand s'en servir", "etapes": "Étapes", "eviter": "À éviter", "verifier": "Comment vérifier"}
SHEET_FORM = re.compile(r"(?m)^(?:(?:Fiche (?:écrite par la personne|préparée par une IA|venue d'une autre IA).*|(?:Étapes|À éviter|Comment vérifier) :)$|(?:Savoir-faire|Quand s'en servir) : )")
MAX_DOCUMENT_TEXT = 200_000_000      # v0.88.0 : un document est gardé en entier ; seule limite, celle de SQLite pour un texte
OLD_CUT = 350_000                    # longueur gardée avant la 0.88.0 : un texte de cette taille a été coupé
STOP = set("avec alors dans pour plus vous nous sont être cette leur aussi tout tous des les une que qui sur est mon mes ma pas par aux ses son lui peut the and from this that have will what which".split())


def words(text):
    return [w for w in re.findall(r"[^\W\d_]+", text.lower(), re.UNICODE) if len(w) > 2 and w not in STOP]


# v0.58.0 : mots d'une demande qui ne disent pas son sujet. Une note qui n'a qu'eux en commun avec la question n'y répond pas.
ASKING = set("""atlas bonjour bonsoir salut merci stp svp voir vois voit voyez sais sait savoir peux peut pouvez pourrais veux veut voudrais dois doit faut fais fait faire faites dis dit dire donne donner montre montrer explique expliquer
cherche chercher trouve trouver aide aider parle parler comment combien pourquoi quand quel quelle quels quelles quoi lequel laquelle est sont etre etait avoir avez avons ont ait suis moi toi lui elle elles ils nous vous mon mes ton tes son ses
notre nos votre vos leur leurs cet cette ces ceci cela une des les aux par pas plus moins tres trop bien mal tout tous toute toutes rien encore deja alors donc mais car sans avec dans sur sous chez vers entre depuis pour que qui dont
liste besoin chose choses exemple question reponse utilise utiliser utilisation marche marcher fonctionne fonctionner maintenant aujourd hui jour fois petit petite grand grande bon bonne meilleur meilleure nouveau nouvelle
ecris ecrire cree creer font resume resumer traduis the and for how what are you can does this that with from""".split())

# Mots trop courants pour prouver, seuls, qu'une note répond à la question.
VAGUE = set("document fichier photo image internet explication original source devrai serai fourni page site reel detaille".split())


# v0.72.0 : mots de la demande de recherche elle-même (« cherche dans la mémoire locale, je viens d'importer… »). Ils pèsent peu dès qu'un autre mot dit le sujet.
LIGHT = set("""memoire local locale locaux connaissance importe importer import vien viens vient venir regarde regarder fichier document dossier agent seul voici oui non apprentissage souvenir information info
original deja disponible contenu contient enregistre retenu appris stocke hier demain matin soir premier premiere""".split())


# v0.72.0 : dans un dossier importé, ce qui explique le projet et ce qui n'en est que du remplissage.
GUIDE = re.compile(r"(?:^|/)(?:readme|index|agents|scripting|guide|functions|events|api|template|architecture|installation)\b[^/]*$")
API = re.compile(r"(?:^|/)(?:scripting|functions|events|api|agents|template)\b[^/]*$")
# Titres des fiches et pages d'un site : ce qui sert à écrire du code, et ce qui ne parle que de pannes.
BUILD = re.compile(r"script|developpement|migration|adapt|compatib|premiere? ressource|first resource|structure|manifest|generat|\bapi\b|framework|architecture")
NOTICE = re.compile(r"\[(?:free|paid|release|standalone|esx|qb\w*)\]|\breleases\b", re.I)          # annonce d'une ressource sur un forum
CRASH = re.compile(r"panne|crash|depannage|instabil|troubleshoot")
NOISE = re.compile(r"(?:locales?|lang|i18n|translations?)/|(?:words|lang|translation)\w*\.\w+$|-list\.|\.lock$|\.min\.|\.(?:po|json|csv|svg|css)$|(?:^|/)(?:tests?|ci-)[^/]*")


def subject(text):
    """Mots qui portent le sujet, sans accents ni pluriel. « téléphones » et « telephone » se rejoignent, « esp32 » reste entier."""
    plain = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    found = [w for w in re.findall(r"[a-z0-9]+", plain) if (len(w) > 2 or re.search(r"[a-z]\d|\d[a-z]", w)) and w not in ASKING and w not in STOP]
    return {w[:-1] if len(w) > 4 and w[-1] in "sx" else w for w in found}


def cited(title, query):
    """La demande nomme-t-elle ce fichier exactement, extension comprise (« fxmanifest.lua ») ?"""
    name = re.split(r"[\\/]", title)[-1].lower()
    return "." in name and re.search(r"(?<![\w.-])" + re.escape(name) + r"(?![\w-])", query.lower()) is not None


def chunks(text):
    text = text[:MAX_DOCUMENT_TEXT]
    for i in range(0, len(text), 1400):
        part = text[max(0, i-150):i+1400].strip()
        if part:
            yield part


def decode_file(data, raw=None):
    """(nom, texte). ``raw`` : octets déjà reçus, pour un gros fichier arrivé en morceaux."""
    name = str(data.get("name", "document"))[:180]
    from .tailles import SIZES
    if raw is None:
        raw = base64.b64decode(data["data"], validate=True)
    SIZES.check(len(raw), "memoire", name)
    # v0.34.0 : mêmes documents que dans le chat. Import tardif : files n'est pas utile à la mémoire seule.
    from .files import PasswordNeeded, extract_all
    try:
        kind, text, note = extract_all(name, raw, str(data.get("password") or "") or None)
    except PasswordNeeded:
        raise
    except ImportError as exc:
        raise ValueError(f"Module manquant ({exc.name}). Ouvre Vérifier & réparer.") from exc
    except (zipfile.BadZipFile, KeyError, OSError) as exc:
        raise ValueError("Fichier endommagé ou protégé.") from exc
    if kind == "Image":
        from .vision import OCR_MARK
        if OCR_MARK not in text:
            raise ValueError("Aucun texte lisible dans cette image. Pose plutôt ta question dans le chat, puis « Retenir cette image ».")
        text = text[text.index(OCR_MARK):].partition("\n")[2].rpartition("\n")[0]
    from .formats import FOUND
    if note and (kind in ("Vide", "Son", "Vidéo") and "Paroles écrites" not in text or FOUND not in text and "Aucun texte lisible à l'intérieur" in text):
        raise ValueError(note)
    if not re.sub(r"\[Page \d+\]|\(PDF sans texte.*", "", text).strip():
        raise ValueError("Aucun texte lisible dans ce fichier.")
    return name, text[:MAX_DOCUMENT_TEXT]


# Sources web conservées sans coffre NAS (environ 12 Ko de texte chacune).
LOCAL_SOURCES=50_000

class Memory:
    def __init__(self, db):
        self.db = Path(db)
        self.max_sources=LOCAL_SOURCES;self.fts=False
        self.sense=None   # v0.74.0 : index du contenu (sens.py), branché par le serveur
        self.brief={}      # v0.36.0 : conversations éphémères, numérotées en négatif, jamais écrites sur le disque
        self.forget_files=lambda ids:None
        self.muted=lambda title,text,kind:False      # v0.63.0 : cette source est-elle éteinte dans « Créations d'Atlas » ? Branché par le serveur
        self.db.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS chats(id INTEGER PRIMARY KEY, title TEXT NOT NULL, updated REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, chat INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
                    role TEXT NOT NULL, content TEXT NOT NULL, metadata TEXT NOT NULL DEFAULT '{}');
                CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, title TEXT NOT NULL, text TEXT NOT NULL,
                    kind TEXT NOT NULL, updated REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS pieces(id INTEGER PRIMARY KEY, note INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE, text TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS learned(url TEXT PRIMARY KEY, note INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
                    digest TEXT NOT NULL, retrieved REAL NOT NULL);
                CREATE INDEX IF NOT EXISTS notes_updated ON notes(updated);
                CREATE INDEX IF NOT EXISTS pieces_note ON pieces(note);
                CREATE INDEX IF NOT EXISTS notes_debut ON notes(kind, substr(text,1,120));
            """)
            if "off" not in [r[1] for r in c.execute("PRAGMA table_info(notes)")]:
                c.execute("ALTER TABLE notes ADD COLUMN off INTEGER NOT NULL DEFAULT 0")        # v0.63.0 : 0 sert aux réponses, 1 éteinte, 2 et 3 dans la corbeille
            try:
                c.executescript("""
                    CREATE VIRTUAL TABLE IF NOT EXISTS pieces_fts USING fts5(text, content='pieces', content_rowid='id');
                    CREATE TRIGGER IF NOT EXISTS pieces_fts_ai AFTER INSERT ON pieces BEGIN INSERT INTO pieces_fts(rowid,text) VALUES (new.id,new.text); END;
                    CREATE TRIGGER IF NOT EXISTS pieces_fts_ad AFTER DELETE ON pieces BEGIN INSERT INTO pieces_fts(pieces_fts,rowid,text) VALUES ('delete',old.id,old.text); END;
                    CREATE TRIGGER IF NOT EXISTS pieces_fts_au AFTER UPDATE ON pieces BEGIN INSERT INTO pieces_fts(pieces_fts,rowid,text) VALUES ('delete',old.id,old.text); INSERT INTO pieces_fts(rowid,text) VALUES (new.id,new.text); END;
                    CREATE TABLE IF NOT EXISTS local_index_meta(key TEXT PRIMARY KEY);
                """)
                if not c.execute("SELECT 1 FROM local_index_meta WHERE key='fts5-v1'").fetchone():
                    c.execute("INSERT INTO pieces_fts(pieces_fts) VALUES('rebuild')")
                    c.execute("INSERT INTO local_index_meta VALUES('fts5-v1')")
                self.fts=True
            except sqlite3.OperationalError:pass

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db, timeout=20)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            with conn:
                yield conn
            if conn.total_changes:
                paquets.emit("MEM", "s:memoire", "db:atlas", f"{conn.total_changes} ligne{'s' if conn.total_changes > 1 else ''} écrite{'s' if conn.total_changes > 1 else ''}")
        finally:
            conn.close()

    def list_chats(self):
        with self.connect() as c:
            return [dict(r) for r in c.execute("SELECT * FROM chats ORDER BY updated DESC")]

    def new_brief(self):
        """Conversation éphémère : elle disparaît à la fermeture d'Atlas, ou dès qu'une autre la remplace."""
        for old in list(self.brief):self.delete_chat(old)
        cid=-int(time.time()*1000)
        self.brief[cid]=[]
        return cid

    def has_chat(self,chat):
        if chat<0:return chat in self.brief
        with self.connect() as c:return c.execute("SELECT 1 FROM chats WHERE id=?",(chat,)).fetchone() is not None

    def new_chat(self):
        with self.connect() as c:
            return c.execute("INSERT INTO chats(title,updated) VALUES(?,?)", ("Nouvelle conversation", time.time())).lastrowid

    def messages(self, chat):
        if chat<0:return [json.loads(json.dumps(m)) for m in self.brief.get(chat,[])]
        with self.connect() as c:
            out = []
            for row in c.execute("SELECT * FROM messages WHERE chat=? ORDER BY id", (chat,)):
                d = dict(row); d["metadata"] = json.loads(d["metadata"]); out.append(d)
            return out

    def add_exchange(self, chat, user, answer, metadata, files=()):
        """`files` : fichiers joints à la question, pour réafficher leurs miniatures."""
        if chat<0:
            if chat not in self.brief:raise ValueError("Conversation supprimée ou inexistante.")
            rows=self.brief[chat];n=len(rows)+1
            rows+=[{"id":n,"chat":chat,"role":"user","content":user,"metadata":{"files":list(files)} if files else {}},
                   {"id":n+1,"chat":chat,"role":"assistant","content":answer,"metadata":json.loads(json.dumps(metadata))}]
            return
        with self.connect() as c:
            found = c.execute("SELECT title FROM chats WHERE id=?", (chat,)).fetchone()
            if not found:
                raise ValueError("Conversation supprimée ou inexistante.")
            c.execute("INSERT INTO messages(chat,role,content,metadata) VALUES(?,?,?,?)",
                      (chat,"user",user,json.dumps({"files": list(files)} if files else {}, ensure_ascii=False)))
            c.execute("INSERT INTO messages(chat,role,content,metadata) VALUES(?,?,?,?)",
                      (chat,"assistant",answer,json.dumps({**metadata, "at": round(time.time())}, ensure_ascii=False)))
            title = user.splitlines()[0][:64] if found["title"] == "Nouvelle conversation" else found["title"]
            c.execute("UPDATE chats SET title=?,updated=? WHERE id=?", (title,time.time(),chat))

    def title(self, chat):
        with self.connect() as c:
            row = c.execute("SELECT title FROM chats WHERE id=?", (chat,)).fetchone()
        return row["title"] if row else ""

    def retitle(self, chat, old, new):
        """v0.56.0 : remplace le titre de départ, sauf si la personne l'a changé entre-temps."""
        with self.connect() as c:
            c.execute("UPDATE chats SET title=? WHERE id=? AND title=?", (new, chat, old))

    def set_metadata(self, chat, message_id, metadata):
        """v0.39.0 : garde l'état d'une carte de la conversation, par exemple une fiche ajoutée à Atlas."""
        if chat<0:
            for m in self.brief.get(chat,[]):
                if m["id"]==message_id:m["metadata"]=json.loads(json.dumps(metadata))
            return
        with self.connect() as c:
            c.execute("UPDATE messages SET metadata=? WHERE chat=? AND id=?",(json.dumps(metadata,ensure_ascii=False),chat,message_id))

    def rewrite(self, chat, message_id, answer):
        """v0.51.0 : la réponse d'un travail long est complétée quand il finit. Sans effet si le message a été supprimé."""
        with self.connect() as c:
            c.execute("UPDATE messages SET content=? WHERE chat=? AND id=? AND role='assistant'",(answer,chat,message_id))

    def truncate(self, chat, message_id):
        """Régénérer / Modifier : supprime le message `message_id` et tout ce qui le suit dans la conversation."""
        if chat<0:
            rows=self.brief.get(chat,[])
            if not any(r["id"]==message_id and r["role"]=="user" for r in rows):raise ValueError("Message introuvable dans cette conversation.")
            self.brief[chat]=[r for r in rows if r["id"]<message_id]
            return len(rows)-len(self.brief[chat])
        with self.connect() as c:
            row = c.execute("SELECT role FROM messages WHERE id=? AND chat=?", (message_id, chat)).fetchone()
            if not row:
                raise ValueError("Message introuvable dans cette conversation.")
            if row["role"] != "user":
                raise ValueError("Seule une question peut être modifiée ou régénérée.")
            n = c.execute("DELETE FROM messages WHERE chat=? AND id>=?", (chat, message_id)).rowcount
            c.execute("UPDATE chats SET updated=? WHERE id=?", (time.time(), chat))
            return n

    def search_messages(self, query, limit=40):
        """Recherche plein texte simple dans toutes les conversations (titres et messages)."""
        query = " ".join(str(query).split())[:200]
        if len(query) < 2:
            return []
        like = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        out, seen = [], {}
        with self.connect() as c:
            rows = c.execute(
                "SELECT m.id AS message, m.chat, m.role, m.content, c.title, c.updated FROM messages m "
                "JOIN chats c ON c.id=m.chat WHERE m.content LIKE ? ESCAPE '\\' OR c.title LIKE ? ESCAPE '\\' "
                "ORDER BY c.updated DESC, m.id LIMIT 400", (like, like)).fetchall()
        low = query.lower()
        for r in rows:
            if seen.get(r["chat"], 0) >= 3 or len(out) >= limit:
                continue
            text = r["content"]; i = text.lower().find(low)
            if i < 0:
                if r["chat"] in seen:
                    continue
                i = 0
            start = max(0, i - 60)
            snippet = ("…" if start else "") + " ".join(text[start:i + len(query) + 100].split()) + ("…" if i + len(query) + 100 < len(text) else "")
            seen[r["chat"]] = seen.get(r["chat"], 0) + 1
            out.append({"chat": r["chat"], "message": r["message"], "role": r["role"], "title": r["title"], "snippet": snippet})
        return out

    def delete_chat(self, chat):
        if chat<0:
            rows=self.brief.pop(chat,[])
            self.forget_files([f["id"] for m in rows for f in m["metadata"].get("files",[]) if f.get("id")]);return
        with self.connect() as c:
            c.execute("DELETE FROM chats WHERE id=?", (chat,))

    def add_note(self, title, text, kind="note", connection=None):
        title, text = title.strip()[:180], text.strip()[:MAX_DOCUMENT_TEXT]
        if not title or not text:
            raise ValueError("Le titre et le contenu sont nécessaires.")
        off = int(self.muted(title, text, kind))
        with (self.connect() if connection is None else nullcontext(connection)) as c:
            nid = c.execute("INSERT INTO notes(title,text,kind,updated,off) VALUES(?,?,?,?,?)",
                            (title,text,kind,time.time(),off)).lastrowid
            c.executemany("INSERT INTO pieces(note,text) VALUES(?,?)", ((nid,p) for p in chunks(text)))
            return nid

    def import_document(self, path, text):
        """v0.47.0 : document venu d'un dossier, nommé par son chemin. Rien n'est remplacé : un texte déjà en mémoire
        n'est pas ajouté deux fois, un fichier modifié donne une deuxième connaissance, datée."""
        parts = [p for p in re.sub(r"[\x00-\x1f]", " ", path).replace("\\", "/").split("/") if p.strip()]
        title = "/".join(parts)
        if len(title) > 160:                    # la fin du chemin porte le nom du fichier
            title = "…" + title[-159:]
        text = text.strip()[:MAX_DOCUMENT_TEXT]
        with self.connect() as c:
            same = c.execute("SELECT id FROM notes WHERE kind='document' AND substr(text,1,120)=substr(?,1,120) AND text=?", (text, text)).fetchone()
            if same:
                return same["id"], "connu"
            changed = c.execute("SELECT id,length(text) AS size,text FROM notes WHERE kind='document' AND title=? ORDER BY id DESC LIMIT 1", (title,)).fetchone()
        if changed and OLD_CUT - 2000 < changed["size"] <= OLD_CUT and text.startswith(changed["text"]):       # coupé par une ancienne version : complété sur place
            self.update_note(changed["id"], title, text)
            return changed["id"], "modifie"
        if changed:
            title += time.strftime(" (%d/%m/%Y)")
        return self.add_note(title, text, "document"), "modifie" if changed else "ajoute"

    def learn_source(self,source,max_sources=None):
        max_sources=self.max_sources if max_sources is None else max_sources
        import shutil
        if shutil.disk_usage(self.db.parent).free<64*1024**2:return "full"
        url=str(source["url"])[:2000]
        excerpt=str(source["text"])[:MAX_DOCUMENT_TEXT].strip()
        if not url or not excerpt:raise ValueError("Source vide.")
        digest=hashlib.sha256(excerpt.encode()).hexdigest()
        title=("Web : "+str(source["title"]))[:180]
        date=time.strftime("%Y-%m-%d %H:%M",time.localtime())
        text=f"Source : {url}\nCollecté le : {date}\nType : extrait non vérifié de page publique\n\n{excerpt}"
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT note,digest FROM learned WHERE url=?",(url,)).fetchone()
            if row and row["digest"]==digest:return "duplicate"
            if row:
                nid=row["note"]
                c.execute("UPDATE notes SET title=?,text=?,updated=? WHERE id=?",(title,text,time.time(),nid))
                c.execute("DELETE FROM pieces WHERE note=?",(nid,))
                c.execute("UPDATE learned SET digest=?,retrieved=? WHERE url=?",(digest,time.time(),url))
                result="updated"
            else:
                if c.execute("SELECT count(*) FROM learned").fetchone()[0]>=max_sources:return "full"
                nid=c.execute("INSERT INTO notes(title,text,kind,updated,off) VALUES(?,?,?,?,?)",(title,text,"web automatique",time.time(),int(self.muted(title,text,"web automatique")))).lastrowid
                c.execute("INSERT INTO learned(url,note,digest,retrieved) VALUES(?,?,?,?)",(url,nid,digest,time.time()))
                result="added"
            c.executemany("INSERT INTO pieces(note,text) VALUES(?,?)",((nid,p) for p in chunks(text)))
            return result

    def collected_web(self, topic, limit=3):
        """Extraits locaux réellement collectés, jamais une synthèse ou une preuve. Aucun accès réseau."""
        wanted = subject(topic)
        if not wanted:
            return []
        rows = self.relevant(topic, limit=30)
        out, seen = [], set()
        with self.connect() as c:
            for row in rows:
                if row["kind"] != "web automatique" or row["id"] in seen:
                    continue
                source = c.execute("SELECT l.url,n.title,n.text FROM learned l JOIN notes n ON n.id=l.note WHERE n.id=? AND n.off=0 AND n.kind='web automatique'", (row["id"],)).fetchone()
                if not source or not source["url"].startswith(("https://", "http://")):
                    continue
                excerpt = row["text"].split("\n\n", 1)[-1].strip()
                # Vérifier la correspondance avec le texte encore actif, et pas les en-têtes ou le domaine.
                body = source["text"].split("\n\n", 1)[-1]
                if not excerpt or excerpt not in body or len(wanted & subject(excerpt)) < min(2, len(wanted)):
                    continue
                seen.add(row["id"])
                out.append({"id": f"S{len(out)+1}", "url": source["url"], "title": source["title"], "kind": "page", "excerpt": excerpt[:600]})
                if len(out) >= max(1,min(3,limit)):
                    break
        return out

    def learned_stats(self):
        with self.connect() as c:
            return c.execute("SELECT count(*) FROM learned").fetchone()[0]

    def list_notes(self):
        with self.connect() as c:
            return [dict(r) for r in c.execute("SELECT id,title,kind,updated,length(text) AS chars,off FROM notes WHERE off<2 ORDER BY updated DESC")]

    def get_note(self, nid):
        with self.connect() as c:
            r = c.execute("SELECT * FROM notes WHERE id=?", (nid,)).fetchone()
            return dict(r) if r else None

    def touched(self, nid):
        """Ce texte a-t-il été changé après sa création ? Une note créée après lui porte alors une date plus ancienne que la sienne. Le dernier texte créé : on ne peut pas savoir, donc oui."""
        with self.connect() as c:
            return nid == c.execute("SELECT max(id) FROM notes").fetchone()[0] or c.execute("SELECT 1 FROM notes n JOIN notes m ON m.id>n.id AND m.updated<n.updated WHERE n.id=? LIMIT 1", (nid,)).fetchone() is not None

    def update_note(self, nid, title, text, kind=None):
        title, text = title.strip()[:180], text.strip()[:MAX_DOCUMENT_TEXT]
        if not title or not text:
            raise ValueError("Le titre et le contenu sont nécessaires.")
        with self.connect() as c:
            if not c.execute("UPDATE notes SET title=?,text=?,updated=?,kind=coalesce(?,kind) WHERE id=?",
                             (title,text,time.time(),kind,nid)).rowcount:
                raise ValueError("Note introuvable.")
            c.execute("DELETE FROM pieces WHERE note=?", (nid,))
            c.executemany("INSERT INTO pieces(note,text) VALUES(?,?)", ((nid,p) for p in chunks(text)))

    def delete_note(self, nid):
        with self.connect() as c:
            c.execute("DELETE FROM notes WHERE id=?", (nid,))

    def relevant(self, query, limit=4):
        """v0.58.0 : souvenirs à joindre à une réponse. Un seul mot en commun ne suffit pas : mieux vaut rien qu'une note hors sujet.
        Une page lue sur le web doit partager plus de mots avec la question qu'une note écrite ou importée par la personne."""
        asked = subject(query)
        if not asked:
            return []
        # v0.72.0 : les mots de la demande pèsent selon leur rareté. Une fiche écrite par Atlas passe un peu plus facilement qu'une page lue.
        strong = asked - LIGHT or asked
        value = {w: v if w in strong else v / 5 for w, v in self.weights(asked).items()}
        n, total = len(strong), sum(v for w, v in value.items() if w in strong)
        mine = 1 if n < 4 else 2 if n < 9 else 3
        from .fidelite import compact, references
        # Une référence demandée (« esp32 ») doit être dans le texte : « circuit minimum » seul ramenait une notice d'automate.
        exact = [compact(x.split("-")[0]) for x in references(query)]
        pool = self.retrieve(" ".join([w for w in words(query) if subject(w) & strong] + sorted(strong) + [w + "s" for w in sorted(strong)[:16]]), limit=60)
        known = {(r["id"], r["text"]) for r in pool}
        for word in sorted(strong, key=lambda w: -value[w])[:3]:        # le nom d'un document compte autant que son texte
            pool += [r for r in self._pieces([t["id"] for t in self.titled(word, 40)], 200) if (r["id"], r["text"]) not in known and not known.add((r["id"], r["text"]))]
        out = []
        for r in pool:
            sheet = r["kind"] == "savoir-faire"
            read = sheet or r["kind"] == "web automatique"
            own = r["kind"] in (MINE, PENDING)
            text = r["title"] + "\n" + r["text"]
            if read:                                                # ce qu'Atlas écrit lui-même en tête d'une page ne compte pas
                text = re.sub(r"(?m)^(Web : |Site \S+ : |Exploration : |(Source|Site appris|Collecté le|Type) : .*$)", "", text)
            if own:                                                 # les titres des cases sont dans toutes ses fiches : ils ne disent rien du sujet
                text = SHEET_FORM.sub("", text)
            common = asked & subject(text)
            if r["kind"] == "document" and not cited(r["title"], query):
                # v0.73.0 : c'est le contenu qui répond. Un mot du seul nom de fichier (« Complete ») ne prouve rien, sauf une référence (« 974 », « esp32 »).
                common &= subject(r["text"]) | {w for w in common if re.search(r"\d", w)}
            if exact and not any(x in compact(text) for x in exact) or common <= VAGUE and not asked <= VAGUE:
                continue
            part = sum(value[w] for w in common & strong) / total
            if read:                                                # « esp32 » demandé : la page doit en parler
                fits = len(common & strong) >= min(2, n) and part >= (.4 if sheet else .5) and {w for w in strong if re.search(r"\d", w)} <= common
            else:
                fits = len(common & strong) >= mine and part >= (.4 if n < 3 else .3)
            if fits:
                out.append((sum(value[w] for w in common) * (1.15 if sheet or own else .7 if read and NOTICE.search(r["title"]) else 1), sum(value[w] for w in asked & subject(r["title"])), r))
        ranked, count = [], collections.Counter()
        for *_, r in sorted(out, key=lambda item: (-item[0], -item[1])):
            count[r["id"]] += 1
            if count[r["id"]] <= 2:                                 # un seul document ne prend pas toutes les places
                ranked.append(r)
        ranked = ranked[:limit]
        for r in ranked:
            paquets.emit("MEM", f"note:{r['id']}", "s:memoire", "Souvenir retrouvé pour une réponse", size=len(r["text"].encode()))
        return ranked

    def weights(self, asked):
        """v0.72.0 : rareté de chaque mot dans la mémoire. Un mot présent partout ne dit rien, un nom de projet dit tout. Sans index : tous égaux."""
        if not self.fts:
            return dict.fromkeys(asked, 1.0)
        with self.connect() as c:
            total = c.execute("SELECT count(*) FROM pieces").fetchone()[0]
            seen = {w: c.execute("SELECT count(*) FROM pieces_fts WHERE pieces_fts MATCH ?", (f'"{w}" OR "{w}s"',)).fetchone()[0] for w in asked}
        found = {w: math.log(2 + total / (1 + k)) for w, k in seen.items() if k}
        usual = sum(found.values()) / len(found) if found else 1.0      # un mot absent de la mémoire compte comme un autre, sans tout écraser
        return {w: found.get(w, usual) for w in asked}

    def titled(self, word, limit=3000):
        """Documents actifs dont le nom contient ce mot entier."""
        with self.connect() as c:
            rows = c.execute("SELECT id,title,kind FROM notes WHERE off=0 AND title LIKE ? LIMIT ?", (f"%{word}%", limit * 3)).fetchall()
        return [dict(r) for r in rows if word in subject(r["title"].replace("_", " "))][:limit]

    def of_site(self, name, pages=80):
        """v0.73.0 : fiches de savoir-faire tirées de ce site, et ses pages s'il en a peu. Un forum de 2 000 pages se lit par ses fiches."""
        with self.connect() as c:
            rows = [dict(r) for r in c.execute("SELECT id,title,kind FROM notes WHERE off=0 AND kind IN ('savoir-faire','web automatique') AND (title LIKE ? OR title LIKE ?)", (f"Savoir-faire {name} :%", f"Site {name} :%"))]
        sheets = [r for r in rows if r["kind"] == "savoir-faire"]
        return rows if len(rows) - len(sheets) <= pages or not sheets else sheets

    def owns(self, notes, word):
        """v0.73.0 : ce mot est-il propre à ces documents ? Les textes le disent, pas le nom du dossier : « zorg » n'est écrit que dans Zorg,
        « complète » ou « recette » se lisent partout."""
        if not self.fts:
            return True
        with self.connect() as c:
            seen = [r[0] for r in c.execute("SELECT p.note FROM pieces_fts f JOIN pieces p ON p.id=f.rowid WHERE pieces_fts MATCH ? LIMIT 20000", (f'"{word}"',))]
        mine = set(notes)
        return sum(n not in mine for n in seen) <= max(3, len(seen) * 2 // 3)

    def _pieces(self, notes, limit):
        out = []
        with self.connect() as c:
            for i in range(0, len(notes), 500):
                some = notes[i:i + 500]
                out += [dict(r) for r in c.execute(f"SELECT p.text,n.id,n.title,n.kind FROM pieces p JOIN notes n ON n.id=p.note WHERE n.off=0 AND n.id IN ({','.join('?' * len(some))}) ORDER BY p.id LIMIT ?", (*some, limit))]
        return out[:limit]

    def inside(self, notes, asked, limit=4, code=False):
        """v0.72.0 : meilleurs passages d'un groupe de documents, deux par document au plus. Les guides passent devant ; traductions, listes et tests, derrière.
        ``code`` : la personne veut du code, les pages qui décrivent les fonctions passent en premier."""
        value, scored = self.weights(asked), []
        total = 1.8 * sum(value.values()) or 1
        mixed = {w for w in asked if re.search(r"[a-z]\d", w)}           # « gta6 » se lit aussi « GTA 6 »
        for place, r in enumerate(self._pieces(notes, 8000)):
            path = r["title"].lower()
            name, text = subject(path.replace("_", " ")), subject(r["text"])
            glued = re.sub(r"[^a-z0-9]", "", (path + r["text"].lower())) if mixed else ""
            part = sum(v * ((w in text or w in mixed and w in glued) + .8 * (w in name)) for w, v in value.items()) / total
            noise = bool(NOISE.search(path))
            score = part * (.4 if noise else 1) - .1 * noise + .2 * bool(GUIDE.search(path)) + .1 * bool(re.search(r"\.(?:md|pdf|txt|docx)$", path)) + .15 * bool(code and API.search(path))
            if code and r["kind"] in ("savoir-faire", "web automatique"):
                topic = unicodedata.normalize("NFKD", path.partition(" : ")[2]).encode("ascii", "ignore").decode()       # sans le nom du site : « exemple.com »
                score += .2 * bool(BUILD.search(topic)) - .2 * bool(CRASH.search(topic))
            scored.append((score, -path.count("/"), -place, r))
        out, count = [], collections.Counter()
        for *_, r in sorted(scored, key=lambda s: s[:3], reverse=True):
            if count[r["id"]] < 2:
                count[r["id"]] += 1
                out.append(r)
            if len(out) >= limit:
                break
        return out

    def wider(self, hit, size):
        """Le passage trouvé et ce qui le suit dans son document, jusqu'à ``size`` caractères."""
        if size <= len(hit["text"]):
            return hit["text"][:size]
        note = self.get_note(hit["id"])
        at = note["text"].find(hit["text"][:300]) if note else -1
        return note["text"][at:at + size] if at >= 0 else hit["text"]

    def retrieve(self, query, limit=4):
        terms = set(words(query))
        if not terms:
            return []
        hits = []
        with self.connect() as c:
            if self.fts and c.execute("SELECT count(*) FROM notes").fetchone()[0]>250:
                match=" OR ".join('"'+w.replace('"','""')+'"' for w in sorted(terms|subject(query))[:64])
                try:
                    ask="SELECT -bm25(pieces_fts) AS score,p.text,n.id,n.title,n.kind FROM pieces_fts f JOIN pieces p ON p.id=f.rowid JOIN notes n ON n.id=p.note WHERE pieces_fts MATCH ? AND n.off=0 AND n.kind {} ('savoir-faire','ma fiche','ma fiche à vérifier') ORDER BY bm25(pieces_fts) LIMIT ?"
                    rows=[r for sign in ("IN","NOT IN") for r in c.execute(ask.format(sign),(match,max(1,min(100,limit))))]
                    return self._best([(r["score"],{k:r[k] for k in ("text","id","title","kind")}) for r in rows],limit)
                except sqlite3.OperationalError:pass
            for r in c.execute("SELECT p.text,n.id,n.title,n.kind FROM pieces p JOIN notes n ON n.id=p.note WHERE n.off=0"):
                tokens = collections.Counter(words(r["text"]))
                title = set(words(r["title"]))
                score = sum(min(tokens[w],3) + (2 if w in title else 0) for w in terms)
                if score:
                    hits.append((score, dict(r)))
        return self._best(hits,limit)

    @staticmethod
    def _best(hits, limit):
        """Les plus proches de la question. v0.37.0 : deux fiches de savoir-faire au plus passent devant les extraits de pages, si elles en parlent vraiment."""
        hits.sort(key=lambda x: x[0], reverse=True)
        first=[h for h in hits if h[1]["kind"] in ("savoir-faire",MINE,PENDING) and h[0]>=hits[0][0]/3][:min(2,max(1,limit//2))]
        return [r for _,r in (first+[h for h in hits if h not in first])[:limit]]

"""Atlas apprend de ses erreurs (v0.70.0) : une correction écrite dans la discussion devient une fiche et un exercice.

- **Repérer** : « non, c'est 3,3 V, pas 5 V » est lu par des règles fixes, sans IA. Une phrase sûre est retenue tout de suite,
  une phrase douteuse est seulement proposée. La réponse de l'IA n'est jamais prise pour la vérité : seuls comptent les mots de la personne.
- **La fiche** est une note de la mémoire. Elle est jointe quand la même question revient, avant les autres souvenirs.
- **Surveiller** : si la réponse redit l'erreur, Atlas l'écrit dessous. Cette comparaison ne juge que des nombres et des mots.
- **L'exercice** : la même question est reposée à l'IA, d'abord sans la fiche, puis avec. Il revient de plus en plus tard tant qu'il est réussi.

Rien n'entraîne les poids avant « C'est vérifié » : la paire rejoint alors les corrections approuvées (``experience.py``).
Rien n'est envoyé à une IA en ligne, et une conversation éphémère, exclue ou sans mémoire n'apprend rien.
"""
import re
import time

from . import comprehension, conversation
from .background import Job, Stopped, number
from .experience import digest_question, valid_pair
from .fidelite import references
from .memory import subject

KIND = "erreur corrigée"
MARK = "\nBonne réponse : "
DAYS = (1, 3, 7, 21, 60, 120)          # attente après 1, 2, 3… réussites de suite
SESSION = 5                            # exercices par séance automatique
MAX_BLOCK = 3                          # fiches jointes à une réponse
DEFAULT = {"enabled": True, "learn": True, "every_hours": 1, "start_hour": 0, "end_hour": 0}
TASK = ('Tu es Atlas, une IA locale. Réponds UNIQUEMENT par un objet JSON : {"answer": "réponse exacte et courte en français"}. '
        "Si tu n'es pas sûr, dis-le dans la réponse.")
OTHER = ("pcb", "pcb_offer", "pcb_ask", "creation", "task_offer", "ajout_offer", "vision_offer")      # une carte d'Atlas, pas une réponse

# ---------------------------------------------------------------- lire une correction
_Q = "['’ ]?"
SURE = re.compile(rf"(?i)^(?:c{_Q}est (?:totalement |complètement |completement )?(?:faux|incorrect|inexact|une erreur|pas (?:vrai|exact|juste|correct))\b|faux\b|erreur\b(?! \d)|mauvaise réponse\b|mauvaise reponse\b"
                  rf"|tu (?:te |t{_Q})trompes?\b|(?:tu (?:as |a |t{_Q}es |t{_Q}est )|t{_Q}(?:as|es) )(?:encore )?(?:tort|faux|tromp\w+|fait (?:une )?erreur)\b|(?:ta|la|cette) r[ée]ponse est (?:fausse|incorrecte|inexacte|mauvaise)\b"
                  rf"|(?:la )?(?:bonne|vraie) r[ée]ponse(?: est|,? c{_Q}est| *:)|je (?:te )?corrige\b)")
SOFT = re.compile(rf"(?i)^(?:non\b|nan\b|mais\b|ben\b|euh\b|ah\b|atlas\b|d[ée]sol[ée]\w*|en fait\b|en r[ée]alit[ée]\b|car\b|parce que\b|puisque\b|je te l{_Q}ai (?:d[ée]j[àa] )?dit\b)")
GAP = re.compile(r"^[\s,.;:!–—-]+")
ASKS = re.compile(r"\b(?:je (?:ne )?(?:veu\w*|voulai\w*|voudrai\w*|parl\w+|demand\w*|cherch\w*|prefer\w*|comprend\w*|pens\w*|croi\w*|sais)|j (?:ai (?:pas )?(?:demand\w*|dit|parl\w*|besoin)|aimerai\w*)|peu[xt]?s? tu"
                  r"|tu (?:peu\w*|doi\w*|devrai\w*|pourrai\w*|n as|as (?:pas|oublie)|a (?:pas|oublie)|ne|comprend\w*|repond\w*)|ca (?:ne )?(?:marche|fonctionne))\b")
ORDER = re.compile(r"^(?:fai[s]?|refai[st]?|met[s]?|change|enleve|retire|ajoute|donne|dis|ecri[st]|montre|cherche|recommence|explique|repren\w*|corrige|regarde|verifie|essaie|arrete|garde|continue|utilise|oublie|traduis|laisse|supprime)\b")
EMPTY = set("""faux fausse incorrect incorrecte nul nulle mauvais mauvaise pareil incomplet incomplete bizarre moche correct correcte correctement exact exacte juste vrai vraie cela ceci comprendre compris
repondu reponse question demande demandee rien vraiment totalement completement grave detaille detaillee original plutot serieux""".split())
CLAIM = re.compile(r"^(?:c est|ce sont|il|elle|ils|elles|le|la|les|l|un|une|on|au|aux|en|a)\b")
NOT_THIS = re.compile(rf"(?is)^(?:ce n{_Q}(?:est|était|sont) |c{_Q}(?:est|était) |n{_Q}est )?pas (?P<bad>[^,;:.!?\n]+?|\d[\d ]*[.,]\d+[^,;:!?\n]*?)(?:(?:\s*[,;:]\s*|\s+)(?:mais (?:c{_Q}est )?|c{_Q}(?:est|était) |ce sont |il s{_Q}agit d[eu] )|\s*[,;:]\s+)(?P<good>.+)$")
THIS_NOT = re.compile(r"(?is)^(?P<good>.+?)\s*[,;]?\s+(?:et |mais )?(?:pas|non(?: pas)?|au lieu d[eu]|plutôt qu[e'’]) ?(?P<bad>[^;\n]+)$")
DENIES = re.compile(r"(?i)\b(?:ne|n['’]\w+)\b")
NUMBER = re.compile(r"(?<![\w.,])\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:[.,]\d+)?(?!\d)|(?<![\w.,])\d+(?:[.,]\d+)?(?!\d)")
DENIED = re.compile(r"(?i)\b(?:pas|non|au lieu d[eu]|jamais|plutôt que)\s+(?:(?:de|du|des|la|le|les|un|une|à|a)\s+|l['’])?\S+")


def stated(text):
    """Texte de la personne, sans la ligne des fichiers joints ajoutée par Atlas."""
    return re.sub(r"\n\n📎 [^\n]*$", "", str(text)).strip()


def contrast(text):
    """« 3,3 V, pas 5 V » → (bon, mauvais). Sans opposition claire : (texte, "")."""
    m = NOT_THIS.match(text)
    if m:
        return m["good"].strip(" .!"), m["bad"].strip(" .!")
    m = THIS_NOT.match(text)
    if m and not DENIES.search(m["good"][-25:]):
        return m["good"].strip(" ,.!"), m["bad"].strip(" .!")
    return text, ""


def numbers(text):
    return {round(float(re.sub(r"[ \u00a0\u202f]", "", m).replace(",", ".")), 9) for m in NUMBER.findall(str(text))}


def content(text):
    return subject(text) - EMPTY


def read(text, wrong=""):
    """(« retenue » ou « proposée », la bonne réponse avec les mots de la personne), ou None si la phrase n'affirme rien."""
    rest = str(text).strip()
    if not 3 <= len(rest) <= 600 or rest.startswith("=") or "```" in rest:
        return None
    sure = opened = False
    while True:
        m = SURE.match(rest) or SOFT.match(rest)
        if not m or not m[0]:
            break
        sure, opened = sure or bool(SURE.match(rest)), True
        rest = GAP.sub("", rest[m.end():])
    if not rest or "?" in rest or ASKS.search(comprehension.plain(rest)) or any(ORDER.match(comprehension.plain(x)) for x in re.split(r"[,.;!]\s", rest)):
        return None
    good, bad = contrast(rest)
    if not bad and re.match(rf"(?i)^(?:ce n{_Q}est |c{_Q}est )?pas\b", rest):
        return None                                                     # ce que ce n'est pas ne dit pas ce que c'est
    if not (numbers(good) or content(good)):
        return None
    repeated = bool(bad) and bool(numbers(bad) & numbers(wrong) or content(bad) & content(wrong))
    if not opened and not repeated:
        return None                                                     # « le rouge, pas le bleu » : une préférence, pas une correction
    if sure or repeated:
        return "retenue", rest
    return ("proposée", rest) if bad or CLAIM.match(comprehension.plain(rest)) or len(rest.split()) <= 6 else None


def marks(question, right):
    """Ce qu'une bonne réponse doit contenir et ce qu'elle ne doit plus dire : (nombres, mots, nombres interdits, mots interdits)."""
    good, bad = contrast(right)
    if len(good) > 300:
        return set(), set(), set(), set()
    known = content(question)
    n, w = numbers(good), content(good) - known
    return n, w, numbers(bad) - n - numbers(question), content(bad) - content(good) - known


def grade(question, right, answer):
    """(juste ou None si Atlas ne sait pas trancher sans IA, l'erreur est-elle redite)."""
    n, w, bad_n, bad_w = marks(question, right)
    said = DENIED.sub(" ", str(answer))
    seen, words = numbers(said), content(said)
    wrong = bool(bad_n & seen or bad_w and len(bad_w & words) >= max(1, len(bad_w) * .6))
    if not n and not w:
        return None, False
    ok = n <= seen if n else len(w & words) >= max(1, len(w) * .6)
    if ok:
        return (None if wrong else True), False
    return (False if wrong or n else None), wrong


def original(history):
    """(question de départ, se comprend-elle seule). Remonte au-dessus des « non, c'est faux » successifs."""
    for i in range(len(history) - 1, -1, -1):
        if history[i]["role"] != "user":
            continue
        raw, asked = str(history[i]["content"]), stated(history[i]["content"])
        if not asked or read(asked) or comprehension.missed(asked):
            continue
        full = conversation.contextual_query(asked, history[:i])
        alone = raw.strip() == asked and (full != asked or not conversation.follows(asked, history[:i]))
        if full != asked:
            asked = full[len(asked) + 1:].strip() + "\n" + asked
        return asked, alone
    return "", False


def same(question, asked, wide=""):
    """0 : autre question. 1 : proche, la fiche peut aider. 2 : la même. ``wide`` : la demande avec le sujet de la discussion."""
    theirs, best = subject(question), 0
    if not theirs:
        return 0
    first = re.match(r"\W*\w+", question)
    named = subject(" ".join(re.findall(r"\b[A-ZÀ-Ý][\w'’-]+", question[first.end() if first else 0:]))) | {w for w in theirs if re.search(r"\d", w)}
    for text, top in ((asked, 2), (wide, 1)):
        mine = subject(text) if text else set()
        common = theirs & mine
        if not common or not named <= mine or numbers(question) != numbers(text) or set(references(question)) != set(references(text)):
            continue
        a, b = len(common) / len(theirs), len(common) / len(mine)
        if a >= .8 and b >= .8:
            best = max(best, top)
        elif a >= .75 and b >= (.4 if top == 2 else .25):
            best = max(best, 1)
    return best


def clean(data):
    return {"enabled": data.get("enabled", True) is True, "learn": data.get("learn", True) is True, "every_hours": 1,
            "start_hour": number(data, "start_hour", 0, 23, "Heure de début", 0), "end_hour": number(data, "end_hour", 0, 23, "Heure de fin", 0)}


class Erreurs(Job):
    FILE, DEFAULT = "erreurs.json", DEFAULT
    clean = staticmethod(clean)

    def __init__(self, path, memory, share, experience):
        super().__init__(path, share)
        self.memory, self.experience, self.problem = memory, experience, ""
        with memory.connect() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS mistakes(key TEXT PRIMARY KEY, note INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
                question TEXT NOT NULL, wrong TEXT NOT NULL DEFAULT '', solo INTEGER NOT NULL DEFAULT 1, validated INTEGER NOT NULL DEFAULT 0,
                created REAL NOT NULL, step INTEGER NOT NULL DEFAULT 0, due REAL NOT NULL, tries INTEGER NOT NULL DEFAULT 0, result TEXT NOT NULL DEFAULT '',
                answer TEXT NOT NULL DEFAULT '', tried REAL NOT NULL DEFAULT 0, used INTEGER NOT NULL DEFAULT 0, relapses INTEGER NOT NULL DEFAULT 0)""")
        self.thread.start()

    # ------------------------------------------------------------------ fiches
    def rows(self, active=False):
        """Fiches et leur bonne réponse, lue dans la note : une modification faite dans « Mémoire locale » compte."""
        out = []
        with self.memory.connect() as c:
            for r in c.execute("SELECT m.*,n.text,n.off,e.answer AS approved FROM mistakes m JOIN notes n ON n.id=m.note LEFT JOIN experience e ON e.key=m.key AND e.note=m.note "
                               "WHERE n.off<2 ORDER BY m.created DESC,m.key"):
                d = dict(r)
                text = d.pop("text")
                d["right"] = (d.pop("approved") or text.partition(MARK)[2] or text.partition("\nRéponse : ")[2]).strip()
                if d["right"] and not (active and d["off"]):
                    out.append(d)
        return out

    def row(self, key):
        found = next((r for r in self.rows() if r["key"] == str(key)), None)
        if not found:
            raise ValueError("Cette correction n'existe plus.")
        return found

    def learn(self, question, right, wrong="", solo=True):
        """Crée la fiche et l'exercice. La même question corrigée une deuxième fois remplace la première correction."""
        question, right = valid_pair(stated(question), right)
        key, now = digest_question(question), time.time()
        self.forget(key)
        with self.memory.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            note = self.memory.add_note("Erreur corrigée : " + question.splitlines()[0], f"Tu as corrigé Atlas le {time.strftime('%d/%m/%Y')}.\nQuestion : {question}{MARK}{right}", KIND, c)
            c.execute("INSERT INTO mistakes(key,note,question,wrong,solo,created,due) VALUES(?,?,?,?,?,?,?)", (key, note, question, str(wrong)[:600], int(solo), now, now))
        return key

    def forget(self, key):
        """Retire la fiche, son exercice et, si elle était vérifiée, l'exemple d'entraînement."""
        self.experience.delete(key)
        with self.memory.connect() as c:
            c.execute("DELETE FROM notes WHERE id=(SELECT note FROM mistakes WHERE key=?)", (str(key),))

    def approve(self, key, right=None):
        """« C'est vérifié » : la paire rejoint les corrections approuvées, qui servent aussi à l'entraînement."""
        r = self.row(key)
        self.experience.add(r["question"], r["right"] if right is None else right)
        self.adopt()
        if right is not None and right.strip() != r["right"]:
            self._again(key)
        return self.row(key)

    def edit(self, key, right):
        r = self.row(key)
        if r["validated"]:
            return self.approve(key, right)
        self.learn(r["question"], right, r["wrong"], bool(r["solo"]))
        return self.row(key)

    def _again(self, key):
        with self.memory.connect() as c:
            c.execute("UPDATE mistakes SET step=0,due=?,result='',answer='' WHERE key=?", (time.time(), key))

    def adopt(self):
        """Les corrections approuvées, d'où qu'elles viennent (autre écran, autre PC), deviennent aussi des exercices."""
        now = time.time()
        with self.memory.connect() as c:
            for r in c.execute("SELECT e.key,e.question,e.note,m.note AS old FROM experience e JOIN notes n ON n.id=e.note LEFT JOIN mistakes m ON m.key=e.key WHERE m.key IS NULL OR m.note<>e.note").fetchall():
                if r["old"] is None:
                    c.execute("INSERT INTO mistakes(key,note,question,validated,created,due) VALUES(?,?,?,1,?,?)", (r["key"], r["note"], r["question"], now, now))
                else:
                    c.execute("UPDATE mistakes SET note=?,validated=1 WHERE key=?", (r["note"], r["key"]))
                    c.execute("DELETE FROM notes WHERE id=?", (r["old"],))

    # ------------------------------------------------------------------ discussion
    def from_chat(self, user, history):
        """Appelé après la réponse. ``history`` : la discussion avant ce message. Rend ce que l'interface montre, ou None."""
        if not self.config["learn"] or len(history) < 2 or history[-1]["role"] != "assistant":
            return None
        meta = history[-1].get("metadata") or {}
        if meta.get("model") == "Calculatrice locale" or any(meta.get(k) for k in OTHER):
            return None
        wrong = str(history[-1]["content"])
        found = read(user, wrong)
        question, solo = original(history[:-1]) if found or comprehension.missed(user) else ("", False)
        if not question:
            return None
        if not found:                                                   # « c'est faux » : l'interface demande la bonne réponse
            return {"key": "", "etat": "question", "question": question, "right": "", "solo": solo}
        state, right = found
        try:
            valid_pair(question, right)
            key = self.learn(question, right, wrong, solo) if state == "retenue" else ""
        except ValueError:                                              # trop long, ou question réservée aux tests
            return None
        return {"key": key, "etat": state, "question": question, "right": right, "solo": solo}

    def find(self, user, wide=""):
        """[(fiche, 1 ou 2)] : corrections qui concernent cette demande, la plus proche d'abord."""
        found = [(same(r["question"], user, wide), r) for r in self.rows(active=True)]
        return [(r, n) for n, r in sorted((x for x in found if x[0]), key=lambda x: -x[0])[:MAX_BLOCK]]

    @staticmethod
    def block(found, short=False):
        lines = []
        for r, _ in found[:1 if short else MAX_BLOCK]:
            good, bad = contrast(r["right"])
            lines.append(f"- Question : {r['question'][:300]}\n  Bonne réponse : {(good if bad else r['right'])[:300 if short else 800]}" + (f"\n  À ne plus dire : {bad[:200]}" if bad else ""))
        return ("ERREURS DÉJÀ CORRIGÉES PAR LA PERSONNE : tu t'étais trompé sur ces questions. Si la demande est la même, donne la bonne réponse avec tes mots et ne redis pas l'erreur. "
                "Si la demande est différente, n'en parle pas. Un danger passe avant tout.\n" + "\n".join(lines)) if lines else ""

    def watch(self, found, answer):
        """Compte les fiches jointes. Si la même question reçoit encore l'erreur, rend la correction à écrire sous la réponse."""
        note = ""
        with self.memory.connect() as c:
            for r, near in found:
                again = near == 2 and grade(r["question"], r["right"], answer)[1]
                c.execute("UPDATE mistakes SET used=used+1" + (",relapses=relapses+1,step=0,due=?" if again else "") + " WHERE key=?", ((time.time(), r["key"]) if again else (r["key"],)))
                if again and not note:
                    note = f"\n\n**Correction d'Atlas.** Cette réponse redit une erreur que tu avais corrigée. Tu m'avais dit : « {' '.join(r['right'].split())[:400]} »"
        return note

    # ------------------------------------------------------------------ exercices
    def due(self, now=None):
        now = now or time.time()
        return sorted((r for r in self.rows(active=True) if r["solo"] and r["due"] <= now), key=lambda r: r["due"])

    def begin(self):
        self.adopt()
        rows = self.due()[:SESSION]
        if not rows:
            return False
        self._launch(rows)
        return True

    def _launch(self, rows):
        with self.lock:
            self.ready()
            self.problem = ""
            self.launch("Préparation des exercices", self._session, [r["key"] for r in rows])

    def start(self, key=""):
        """À la demande : un exercice choisi, ou tous ceux qui attendent. S'il n'y en a pas, tous sont refaits."""
        self.adopt()
        rows = [self.row(key)] if key else self.due() or [r for r in self.rows(active=True) if r["solo"]]
        if not rows:
            raise ValueError("Aucun exercice pour l'instant. Corrige Atlas dans la discussion et il en créera un.")
        if key and not rows[0]["solo"]:
            raise ValueError("Cette question ne se comprend pas sans sa discussion ou son fichier : Atlas garde la fiche, sans exercice.")
        self._launch(rows)
        return self.status()

    def _session(self, keys):
        try:
            for i, key in enumerate(keys, 1):
                self.check()
                r = next((x for x in self.rows(active=True) if x["key"] == key), None)
                if r:
                    self.message = f"Exercice {i} sur {len(keys)}"
                    self._try(r)
        except Stopped:
            pass
        except Exception as exc:
            self.problem = str(exc)[:300]

    def _ask(self, r, system):
        data = self.share.ask(self, system, r["question"], 700)
        answer = (data or {}).get("answer")
        answer = str(answer).strip()[:3000] if isinstance(answer, (str, int, float)) else ""
        if not answer:
            return None, ""
        ok, _ = grade(r["question"], r["right"], answer)
        if ok is None:                                                  # une phrase : l'IA locale compare, c'est une estimation
            from .teacher import JUDGE
            verdict = self.share.ask(self, JUDGE, f"Question : {r['question'][:1500]}\n\nRéponse A :\n<<<\n{r['right'][:3000]}\n>>>\n\nRéponse B :\n<<<\n{answer}\n>>>", 200)
            ok = (verdict or {}).get("same")
            ok = ok if isinstance(ok, bool) else None
        return ok, answer

    def _try(self, r):
        ok, answer = self._ask(r, TASK)
        result = "seule" if ok else ""
        if not ok:
            ok, answer = self._ask(r, TASK + "\n\n" + self.block([(r, 2)]))
            result = "fiche" if ok else "incertain" if ok is None else "echec"
        step = r["step"] + 1 if ok else r["step"] if ok is None else 0
        wait = DAYS[min(max(step, 1), len(DAYS)) - 1]
        with self.memory.connect() as c:
            c.execute("UPDATE mistakes SET step=?,due=?,tries=tries+1,result=?,answer=?,tried=? WHERE key=? AND note=?",
                      (step, time.time() + wait * 86400, result, answer, time.time(), r["key"], r["note"]))

    # ------------------------------------------------------------------ écran
    def status(self):
        self.adopt()
        rows, now = self.rows(), time.time()
        live = [r for r in rows if not r["off"]]
        return {"config": self.config, "running": self.running, "message": self.message, "problem": self.problem, "total": len(rows),
                "seule": sum(r["result"] == "seule" for r in live), "fiche": sum(r["result"] == "fiche" for r in live), "echec": sum(r["result"] == "echec" for r in live),
                "due": sum(bool(r["solo"]) and r["due"] <= now for r in live), "used": sum(r["used"] for r in rows), "relapses": sum(r["relapses"] for r in rows),
                "items": [{k: r[k] for k in ("key", "question", "wrong", "right", "solo", "validated", "created", "due", "tries", "result", "answer", "tried", "used", "relapses", "off")} for r in rows[:300]]}

    def post(self, action, data):
        if action == "learn":
            out = {"key": self.learn(str(data["question"]), str(data["right"]), str(data.get("wrong", "")), data.get("solo") is not False), "etat": "retenue"}
        elif action == "edit":
            out = {"key": self.edit(str(data["key"]), str(data["right"]))["key"], "etat": "retenue"}
        elif action == "approve":
            out = {"key": self.approve(str(data["key"]))["key"], "etat": "vérifiée"}
        elif action == "forget":
            self.forget(str(data["key"]))
            out = {"key": "", "etat": "oubliée"}
        elif action == "start":
            return self.start(str(data.get("key", "")))
        elif action == "stop":
            self.halt()
            return self.status()
        elif action == "config":
            return self.configure({k: data[k] is True for k in ("enabled", "learn") if k in data})
        else:
            return None
        self._card(data, out)
        return out

    def _card(self, data, out):
        """Garde l'état de la carte sous la réponse, pour qu'elle reste juste après un rechargement."""
        if not data.get("chat") or not data.get("message"):
            return
        chat, message = int(data["chat"]), int(data["message"])
        meta = next((m["metadata"] for m in self.memory.messages(chat) if m["id"] == message and m["role"] == "assistant"), None)
        if meta is not None:
            meta["erreur"] = {**(meta.get("erreur") or {}), **out, **{k: str(data[k]) for k in ("question", "right") if k in data}}
            self.memory.set_metadata(chat, message, meta)

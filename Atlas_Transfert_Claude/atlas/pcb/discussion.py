"""Un circuit fait dans la discussion (v0.51.0) : comprendre la demande, puis enchaîner description, simulation et carte.

La personne n'ouvre rien : la réponse du chat porte l'identifiant du circuit, et l'écran affiche son avancement au même endroit.
La chaîne s'arrête quand une personne est nécessaire : circuit à corriger, image à comparer, KiCad à installer. Les règles de l'atelier restent les mêmes.
"""
import re
import time

from ..background import Stopped
from .circuit import CircuitError, check
from .pieces import PIECES
from .redaction import ASKS, THING, VERB, WANTS, from_image, from_text, tidy
from .redaction import change as rewrite

STARTED = "Je crée ton circuit ici même : description, simulation, puis carte. Tu peux continuer à discuter pendant ce temps."
CHANGING = "Je modifie ton circuit, puis je refais la simulation et la carte."
RESUMED = "Je continue ton circuit ici même."
WHAT = ("Que doit faire ton circuit ? Dis à quoi il sert, comment il est alimenté et ce qui s'y branche.\n\n"
        "Exemples : « une LED qui clignote, avec une pile 9 V », « un détecteur de nuit en 5 V », « un relais commandé par un ESP32 ».")
BRIEF = ("Une conversation éphémère ne garde rien, alors qu'un circuit est un projet gardé sur ton PC. "
         "Appuie sur le bouton pour le créer dans l'**Atelier PCB**, ou refais ta demande dans une conversation normale.")
WAITS = {"corriger": "Ton circuit est à corriger. Écris ici ce qu'il faut changer, ou corrige-le dans l'atelier.",
         "comparer": "J'ai lu ton image. C'est un brouillon : compare chaque composant et chaque fil avec l'original avant de continuer.",
         "kicad": "Le circuit est décrit et vérifié. Il manque KiCad pour le simuler et faire la carte.",
         "reprendre": "Le travail s'est arrêté avant la fin."}

POLITE = r"(?:(?:et|puis|maintenant|ok|oui|non|alors|mais|en fait|finalement|stp|svp|s'il te pla[iî]t|peux[- ]tu|tu peux|pourrais[- ]tu|il faut(?: que tu)?|(?:je veux|j'aimerais?|je voudrais)(?: que tu)?|me|m'|le|la|les|l'|y|lui)[ ,:]*)*"
CHANGE = re.compile(rf"(?i)^\W*{POLITE}(?:r?ajout|chang|remplac|enl[eè]v|retir|supprim|mets?\b|mettre|modifi|augment|diminu|r[ée]dui|baiss|pass(?:e|er)\b|utilis|corrig|branch|reli|refai|ralenti|acc[ée]l[eè]r|plut[ôo]t|sans\b|avec\b)")
ELSEWHERE = re.compile(r"(?i)\b(?:pdf|e-?mails?|mails?|courriel|textes?|r[ée]ponses?|agenda|rappels?|pages?|sites?|tableaux?|excel|word|m[ée]moire|souvenirs?|phrases?|lettres?|images?|t[âa]ches?)\b")
ABOUT = re.compile(r"(?i)\b(?:le|la|du|au|mon|ma|ce|cette|sur|son)\s+(?:circuit|pcb|carte|sch[ée]ma|montage|programme|sketch|croquis)\b|\b[RCDQUJK]\d{1,2}\b")
PART = re.compile(r"(?i)\b(?:leds?|diodes?|r[ée]sistances?|condensateurs?|transistors?|mosfets?|relais|moteurs?|boutons?|interrupteurs?|potentiom[èe]tres?|buzzers?|connecteurs?|borniers?|r[ée]gulateurs?|fusibles?|capteurs?|"
                  r"arduino|esp\w*|raspberry|pico|usb|alimentation|piles?|batteries?|trous?|broches?|\d+(?:[,.]\d+)?\s?(?:v|volts?|ohms?|[kµnp][fω]?|ma))\b")
PROGRAM = re.compile(r"(?i)\b(?:programmes?|code|sketch|croquis|firmware)\b")
AGAIN = re.compile(rf"(?i)^\W*{POLITE}(?:simul|fabriqu|relanc|continu|termin|fini)\w*")
EMPTY = set("moi me m un une le la les l de des du d ce cet cette ces mon ma mes ton ta en et a à au aux avec pour je tu il veux veut voudrais aimerais besoin faut que qu peux peut peut-être pourrais vas va "
            "stp svp s te t plait plaît maintenant alors puis fichier fichiers fabricant partir image photo ici ça ca cela sur dans atlas ia nouveau nouvelle simple petit petite bonjour salut merci directement "
            "électronique electronique imprimé imprime carte circuit schéma schema pcb gerber gerbers".split())


def _bare(text):
    """La demande nomme un PCB sans dire ce qu'il doit faire."""
    left = re.sub(rf"(?i)\b{VERB}\b", " ", re.sub(rf"(?i)\b{THING}\b", " ", text))
    return not [w for w in re.findall(r"\w+", left.lower()) if w not in EMPTY]


def intent(text, last="", known=False, picture=False, near=False):
    """Ce que la personne veut : « nouveau », « changer », « continuer », « preciser », ou "" si le message ne concerne pas un circuit.

    ``last`` : ce que portait la réponse juste avant, « circuit » ou « question ». ``known`` : la conversation contient déjà un circuit. ``near`` : il est à quelques réponses d'ici."""
    text = text.strip()
    if ASKS.search(text):
        return ""
    if WANTS.search(text):
        if picture or not _bare(text):
            return "nouveau"
        return "continuer" if known else "preciser"
    if text.endswith("?") and not re.search(r"(?i)\b(?:peux|pourrais)\b", text):
        return ""
    if last == "question":
        return "nouveau" if picture or len(text) >= 8 else ""
    if not known or ELSEWHERE.search(text):
        return ""
    if CHANGE.search(text) and (last == "circuit" or ABOUT.search(text) or near and PART.search(text)):
        return "changer"
    return "continuer" if AGAIN.search(text) and (len(text.split()) <= 3 and last == "circuit" or ABOUT.search(text) and len(text.split()) <= 8) else ""


def words(p, waits=""):
    """Texte de la réponse, une fois le travail fini : il reste dans la conversation, et l'IA le relit si on lui pose une question."""
    raw, done, follow = p["brut"], p.get("resultat"), p.get("suite") or {}
    if follow.get("vide"):
        return follow.get("message") or WAITS["reprendre"]
    lines = ["**" + raw["nom"] + "**" + (" : " + raw["description"] if raw["description"] else "")]
    lines += [follow["message"]] if follow.get("message") else []
    lines += [p["note"]] if p.get("note") else []
    if p.get("manque"):
        lines.append("Atlas n'a pas ce composant dans sa bibliothèque : " + p["manque"])
    if waits:
        lines.append(WAITS[waits])
    elif done:
        size = done["carte"]
        lines.append(f"La carte mesure {size['largeur']} × {size['hauteur']} mm. " + (f"KiCad y trouve {done['erreurs']} erreur(s), donc il n'y a pas de fichier Gerber." if done["erreurs"] else "KiCad n'y trouve aucune erreur."))
        lines.append("Pour changer quelque chose, écris-le ici, par exemple « ajoute un interrupteur ». Relis le circuit avant de commander la carte.")
    return "\n\n".join(lines)


def sheet(p):
    """Le circuit en texte, donné à l'IA du chat pour qu'elle réponde sur ce circuit-là et pas sur un autre."""
    raw = p["brut"]
    rows = [f"{c['ref']} : {PIECES[c['type']]['label'] if c['type'] in PIECES else c['type']} {c['valeur']}".strip() for c in raw["composants"]]
    nets = [f"{n} relie {', '.join(ends)}" for n, ends in raw["liaisons"].items()]
    sim = p.get("simulation") or {}
    return "\n".join(["Circuit de cette conversation : " + raw["nom"], raw["description"], "Composants :", *rows, "Fils :", *nets,
                      *(["Simulation :"] + sim.get("resume", []) + [c["ref"] + " : " + c["texte"] for c in sim.get("composants", [])] + sim.get("alertes", []) if sim else [])])[:6000]


class ChatSide:
    """Partie de l'atelier qui travaille pour une réponse du chat."""

    def chat_circuit(self, messages):
        """(ce que portait la dernière réponse, circuit de la conversation, longueur du chemin jusqu'à lui)."""
        answers = [m["metadata"] or {} for m in messages if m["role"] == "assistant"]
        last = "question" if answers and answers[-1].get("pcb_ask") else "circuit" if answers and answers[-1].get("pcb") else ""
        for back, meta in enumerate(reversed(answers)):
            ident = (meta.get("pcb") or {}).get("id", "")
            if ident and (self.folder(ident) / "circuit.json").is_file():
                return last, ident, back
        return last if last == "question" else "", "", 0

    def chat_reply(self, chat, user, shown, attached, cards, online):
        """(texte, métadonnées) quand le message concerne un circuit : la réponse est écrite dans la conversation, puis le travail continue sans la bloquer.

        None : la demande est pour l'IA du chat. ``online`` : une IA en ligne est choisie ; le circuit se fait quand même sur ce PC, sans rien envoyer."""
        memory = self.state.memory
        last, known, back = self.chat_circuit(memory.messages(chat))
        image = next((f["id"] for f in attached if f.get("kind") == "Image"), "")
        want = intent(user, last, bool(known), bool(image), back <= 4)
        if not want or online and not self.state.engine.tags():
            return None
        meta = {"sources": [], "memory": [], "query": "", "warnings": [], "model": "", "files": [{"id": f["id"], "name": f["name"], "kind": f["kind"]} for f in attached]}
        if want == "preciser":
            answer, meta["pcb_ask"] = WHAT, True
        elif chat < 0:
            answer, meta["pcb_offer"] = BRIEF, {"texte": user[:3000], "image": image}
        else:
            if want == "nouveau":
                known = self.chat_open("\n\n".join([user] + [f["name"] + " :\n" + str(f.get("text") or "")[:1500] for f in attached if f.get("kind") != "Image"]), image)
            else:
                self._free()
            answer = {"nouveau": STARTED, "changer": CHANGING}.get(want, RESUMED)
            meta["pcb"] = {"id": known, "quoi": want}
        memory.add_exchange(chat, shown, answer, meta, cards)
        if meta.get("pcb"):
            self.chat_go(known, chat, memory.messages(chat)[-1]["id"], user if want == "changer" else "")
        return answer, meta

    def chat_sheet(self, chat, user):
        """Le circuit de la conversation, joint comme un fichier à une question qui en parle."""
        last, known, back = self.chat_circuit(self.state.memory.messages(chat)) if chat > 0 else ("", "", 0)
        if not known or not (last == "circuit" or back <= 6 and (ABOUT.search(user) or PART.search(user))):
            return None
        p = self._load(known)
        text = sheet(p)
        return None if (p.get("suite") or {}).get("vide") else {"id": "", "name": "Circuit « " + p["brut"]["nom"] + " »", "kind": "Circuit", "chars": len(text), "text": text}

    def chat_open(self, text, image):
        """Réserve un circuit vide pour cette demande. Le travail commence avec ``chat_go``, une fois la réponse écrite dans la conversation."""
        self._free()
        picture = read = None
        if image:
            picture = self.state.files.image(image)
            if not picture:
                raise ValueError("Ce fichier n'est pas une image lisible.")
            self._eyes()                                       # dit tout de suite s'il manque une IA qui voit
            read = str(self.state.files.get(image).get("text") or "")
        elif not self.state.engine.tags():
            raise ValueError("Installe d'abord une IA dans « Catalogue IA », ou pars d'un circuit modèle dans l'Atelier PCB.")
        p = self._new(tidy({"nom": "Circuit en préparation"}), origine="photo" if image else "texte", suite={"texte": text[:3000], "lu": (read or "")[:4000], "vide": True, "message": ""},
                      **({"photo": True, "relu": False} if image else {}))
        if image:
            self._keep_photo(p["id"], picture)
        return p["id"]

    def chat_go(self, ident, chat=0, message=0, ask=""):
        """Lance ou reprend la chaîne. ``ask`` : changement demandé dans la discussion."""
        with self.lock:
            self._free()
            p = self._load(ident)
            follow = {"texte": "", "lu": "", "vide": False, **(p.get("suite") or {}), "message": ""}
            if ask and follow["vide"]:                         # rien n'est encore dessiné : la précision s'ajoute à la demande
                follow["texte"], ask = (follow["texte"] + "\n" + ask)[:3000], ""
            if message:
                follow.update(chat=chat, reponse=message)
            p["suite"] = follow
            self._save(p)
            return self._launch(self._chain, ident, ask, project=ident, first="Atlas lit ta demande…")

    def resume(self, ident):
        return self.chat_go(ident)

    def undo(self, ident):
        """Reprend le circuit d'avant le dernier changement. L'autre version est gardée : le même bouton la rend."""
        with self.lock:
            self._free()
            p = self._load(ident)
            if not p.get("precedent"):
                raise ValueError("Il n'y a pas de version précédente.")
            p["brut"], p["precedent"] = p["precedent"], p["brut"]
            p.update(note="", manque="")
            self._save(p)
        return self.chat_go(ident)

    def waits(self, p):
        """Ce qui attend la personne, ou "" quand la chaîne est finie."""
        from . import print_of
        if (p.get("suite") or {}).get("vide"):
            return "reprendre"
        try:
            check(p["brut"])
        except CircuitError:
            return "corriger"
        if p.get("photo") and not p.get("relu"):
            return "comparer"
        done = p.get("resultat")
        if done and done["empreinte"] == print_of(p["brut"]):
            return ""
        return "reprendre" if self.kicad() else "kicad"

    # ------------------------------------------------------------------ la chaîne
    def _chain(self, ident, ask=""):
        failed = ""
        try:
            self._describe(ident, ask)
            if self.waits(self._load(ident)) in ("", "reprendre"):
                failed = self._make(ident)
        except Stopped:
            failed = "Tu as arrêté le travail."
            raise
        except ValueError as exc:
            failed = str(exc)
        except Exception as exc:
            failed = f"L'étape a échoué : {type(exc).__name__} : {exc}"[:500]
        finally:
            text = self._close_chain(ident, failed)
        return text, ident

    def _describe(self, ident, ask):
        p = self._load(ident)
        follow = p["suite"]
        if follow["vide"]:
            self._stage("circuit")
            if p.get("photo"):
                raw, left = self._read_photo(ident, follow["texte"], follow["lu"])
                more = {}
            else:
                raw, left, lack, note = from_text(self._ask, follow["texte"], self._say, self._known(follow["texte"]))
                more = {"manque": lack, "note": note}
            p = self._load(ident)
            p.update(brut=raw, problemes=left, **more)
            p["suite"]["vide"] = False
            self._save(p)
        elif ask and PROGRAM.search(ask) and self._programmable(p):
            self._stage("simulation")
            left = self._program(ident, ask)
            p = self._load(ident)
            p["note"] = "J'ai changé le programme. Ouvre « Programme de la carte », puis essaie-le." + (" Il reste à corriger : " + " ".join(left[:3]) if left else "")
            self._save(p)
        elif ask:
            self._stage("circuit")
            raw, left, lack = rewrite(self._ask, p["brut"], ask, self._say, self._known(ask))
            if left:
                raise ValueError("Je n'ai pas réussi ce changement, ton circuit est resté tel quel. Il restait : " + " ".join(left[:2]) + " Demande un seul changement à la fois, ou fais-le dans l'atelier.")
            p.update(precedent=p["brut"], brut=raw, problemes=[], manque=lack, note="" if raw != p["brut"] else "L'IA n'a rien changé au circuit. Reformule ta demande en nommant le composant.")
            self._save(p)

    def _make(self, ident):
        """Simulation puis carte. Une simulation impossible n'empêche pas la carte : elle est signalée."""
        from . import print_of
        found, p, circuit = self._ready(ident)
        note = ""
        if (p.get("simulation") or {}).get("empreinte") != print_of(p["brut"]) or p["simulation"].get("version") != 2:
            self._stage("simulation")
            try:
                self._simulate(ident, found, circuit, print_of(p["brut"]), p.get("essai"))
            except (ValueError, OSError) as exc:
                note = "La simulation n'a pas abouti : " + str(exc)
        if self._programmable(p) and self._tools_ready(p) and not p.get("programmes") and p["suite"]["texte"] and self.state.engine.tags():
            self._stage("simulation")
            try:
                self._program(ident, p["suite"]["texte"])
            except (ValueError, OSError):
                pass                                            # le programme de départ d'Atlas reste proposé
        done = p.get("resultat")
        if not done or done["empreinte"] != print_of(p["brut"]) or done["erreurs"]:
            self._stage("carte")
            self._build(ident, found, circuit, print_of(p["brut"]), True)
        return note

    def _stage(self, name):
        self.check()
        self.job = {**self.job, "etape": name, "progress": 0}

    def _close_chain(self, ident, failed):
        try:
            p = self._load(ident)
        except ValueError:
            return failed or "Ce circuit n'existe plus."
        p["suite"]["message"] = failed
        self._save(p)
        waits = self.waits(p)
        if p["suite"].get("reponse"):
            self.state.memory.rewrite(p["suite"]["chat"], p["suite"]["reponse"], words(p, waits))
        return failed or WAITS.get(waits) or "Carte terminée."

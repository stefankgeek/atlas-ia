"""Comprendre la demande (v0.63.0) : ce que l'IA locale reçoit pour répondre à la bonne question.

Une petite IA dérive surtout quand on lui donne trop, ou pas ce qu'il faut. Ce module décide donc, sans aucun modèle :

- ce qu'elle relit de la discussion, selon la place qu'offre ce PC (avant : 900 caractères par message, même un code de 200 lignes) ;
- si la question parle d'Atlas, auquel cas elle reçoit les vraies fiches du manuel au lieu de deviner ;
- si la demande mérite une réflexion avant de répondre ;
- si la personne dit que la réponse d'avant était à côté.

Tout se passe sur ce PC, avec des règles lisibles. Le carnet ne garde que des nombres par jour, jamais un texte.
"""
import json
import re
import threading
import time
from pathlib import Path

from .manual import fold, manual
from .worker import secure_write

METHOD = """MÉTHODE DE RÉPONSE (à suivre en silence, sans la décrire) :
1. Cherche ce que la personne veut obtenir. Elle écrit vite, avec des fautes ou en phonétique : lis le sens, ne commente jamais l'orthographe.
2. « Il », « ça », « le code », « continue » renvoient à la discussion : relis-la avant de répondre. Garde ses choix déjà faits.
3. La première phrase donne la réponse ou le résultat. Ensuite seulement, ce qui aide à s'en servir.
4. Fais exactement ce qui est demandé, en entier : ni un autre sujet, ni un morceau laissé « à compléter ».
5. Si deux sens très différents sont possibles, prends le plus probable et dis-le en une phrase. Pose une seule question, et seulement si te tromper ferait perdre du temps à la personne.
6. Avant d'envoyer, relis la demande : chaque point a-t-il sa réponse ? Ce que tu affirmes est-il sûr ? Sinon, corrige ou dis que tu n'es pas sûr."""

FILE_NOTE = """FICHIERS : Atlas fabrique de vrais fichiers (PDF, Word, Excel, code, images SVG, pages web, graphiques) dès que la personne en demande un. Ne dis jamais que c'est impossible.
Pour un fichier, écris son contenu complet dans un bloc ```fichier:nom.ext. Sinon, réponds normalement, sans créer de fichier."""

# v0.71.0 : consignes d'une toute petite IA (« ollama.TINY »). Mesuré avec gemma3:1b et les 40 questions du « Tableau de notes » : les longues la font échouer.
SHORT = "Tu es Atlas, un assistant IA local. Réponds en français."

MISREAD = """LA PERSONNE DIT QUE TA RÉPONSE PRÉCÉDENTE N'ALLAIT PAS. Ne te justifie pas et ne répète pas cette réponse. Relis sa demande de départ et ce qu'elle vient d'ajouter, trouve ce qui a été mal compris, puis donne directement la bonne réponse."""

ABOUT = re.compile(
    r"\batlas\b(?! (?:geographique|routier|du monde|mountain))|\b(?:ton|ta|tes|cette|votre|vos) (?:interface|appli\w*|logiciel|onglets?|menus?|reglages?|options?|parametres?|manuel|skills?|agents?|capacites?|fonctions?|fonctionnalites?|competences?|memoire)\b"
    r"|\b(?:t|te|toi|vous)\b.{0,20}\b(?:donn|autoris|connect|laiss|ouvr)\w*.{0,30}\b(?:acces|autoris\w*|permission\w*|repertoire|dossier|fichiers|camera|micro|ecran|internet)\b"
    r"|\b(?:donn|autoris|laiss)\w* (?:toi|t)\b|\b(?:donn\w*|ajout\w*) (?:les |des |une |l )?autoris\w*|\b(?:es tu|tu es|est ce que tu es|t es) (?:une? )?(?:ia|local\w*|connecte\w*|en ligne|intelligen\w*)\b"
    r"|\b(?:que|quoi|qu est ce que|ce que) (?:tu )?(?:sais|peux|peu) (?:tu )?faire\b|\b(?:tu|te) (?:evolu|appren|souvien|entrain|developp)\w*|\bvois tu (?:les|mes|mon|ma) (?:tel|pc|appareil|ordi|machine|tablette)\w*")
OVERVIEW = re.compile(r"\b(?:chaque|toutes?|tous|tout|differents?|ensemble)\b.{0,30}\b(?:onglets?|options?|menus?|fonction\w*|reglages?|outils?|methodes?|possibilites?)\b|\bfonctionnement (?:de |d |le |l |du )?(?:atlas|altas)\b"
                      r"|\b(?:que|quoi|ce que) (?:tu )?(?:sais|peux|peu) (?:tu )?faire\b|\btes (?:capacites?|fonctions?|fonctionnalites?|competences?)\b")
MISSED = re.compile(r"^(?:mais |ben |euh )?non\b(?! merci| c est bon| ca va| c est tout| rien)|\bpas (?:du tout )?(?:ce|ca) que (?:je|j)\b|\bc est pas (?:ca|ce que)\b|\b(?:tu|t) (?:n |ne |as |a |m )*(?:rien |pas |mal )(?:compris|comprend\w*|repondu)\b"
                    r"|\btu (?:ne |n )?comprend\w* (?:pas|rien|mal)\b|\ba cote de la plaque\b|\bhors sujet\b|\b(?:jamais|pas) demande (?:ca|cela)\b|\brien a voir\b|\b(?:c est|cest) (?:faux|incorrect)\b|\bne? (?:semble|parait|represente\w*|correspond\w*) pas\b|\b(?:represent\w*|correspond\w*) pas (?:a )?(?:l original|la realite|au vrai)|\btu te trompes?\b|\bmauvaise reponse\b")
HARD = re.compile(r"\b(?:pourquoi|compar\w+|analys\w+|demontr\w+|prouv\w+|raisonn\w+|enigme|logique|probleme|optimis\w+|conçoi\w*|concoi\w*|conception|architecture|strategie|diagnosti\w+|depann\w+|debug\w*|bugs?|erreurs?|corrig\w+|incomple\w*"
                  r"|ne (?:marche|fonctionne|demarre|compile) (?:pas|plus)|marche pas|marche plus|calcul\w*|equation\w*|combien .{12,}|planifi\w+|plan de|avantages?|inconvenients?|meilleure? (?:choix|solution|facon|methode))\b")
EASY = re.compile(r"^(?:bonjour|salut|coucou|merci|ok|oui|non|bonsoir|hello|test|traduis|corrige l orthographe)\b.{0,25}$")
FILES = re.compile(r"\b(?:fichiers?|documents?|pdf|word|docx|excel|xlsx|csv|tableaux?|tableurs?|feuille|powerpoint|pptx|diapo\w*|presentation|zip|archive|graphiques?|courbes?|diagrammes?|schemas?|organigramme|pages?|site|html|css|svg|mermaid|jeux?|scripts?|programmes?|code\w*"
                   r"|applis?|applications?|rapports?|lettres?|courriers?|cv|factures?|contrats?|devis|dessin\w*|logos?|animations?|export\w*|telecharg\w*|enregistr\w*|cree\w*|creer|crees|fabriqu\w*|gener\w*|convert\w*|transform\w*|refai\w*|refais|modifi\w*|ajout\w*|ecri\w*|redig\w*|led|leds|esp32|arduino|python|javascript)\b")

DATE = re.compile(r"\b(?:date|aujourd hui|demain|hier|quel jour|cette (?:semaine|annee)|ce mois|en quelle annee sommes)\b")
NAMED = re.compile(r"\b(?:fichiers?|pdf|word|docx|excel|xlsx|csv|tableurs?|powerpoint|pptx|diapo\w*|zip|graphiques?|courbes?|diagrammes?|organigramme|site|pages? web|html|svg|mermaid|cv|factures?)\b")


def plain(text):
    """Minuscules, sans accent ni ponctuation : « l'IA » devient « l ia »."""
    return " ".join(re.sub(r"[^a-z0-9+#]+", " ", fold(text)).split())


def about_atlas(text):
    return bool(ABOUT.search(plain(text)[:1500]))


def missed(text):
    """La personne dit que la réponse d'avant n'allait pas."""
    return bool(MISSED.search(plain(text)[:400]))


def hard(text, after_miss=False):
    """Une demande qui gagne à être réfléchie. Les autres restent rapides."""
    t = plain(text)
    if EASY.match(t):
        return False
    return after_miss or len(text) > 600 or text.count("?") > 2 or len(t) > 15 and bool(HARD.search(t))


def wants_files(text, history=()):
    """Le mode d'emploi complet des fichiers sert-il ? Oui aussi quand la réponse d'avant contenait un fichier ou du code."""
    last = next((h["content"] for h in reversed(history) if h["role"] == "assistant"), "")
    return bool(FILES.search(plain(text))) or "```" in last


def names_file(text):
    """La demande nomme-t-elle un vrai fichier ? Plus strict que ``wants_files``, pour une toute petite IA."""
    return bool(NAMED.search(plain(text)))


def atlas_context(text, limit=3600, history=()):
    """(bloc pour l'IA, identifiants des fiches) quand la question parle d'Atlas. Vide sinon."""
    from . import fidelite
    wanted = fidelite.wanted_sheets(text)
    own = fidelite.about_self(text, history)
    if not about_atlas(text) and not wanted and not own:
        return "", []
    m, t = manual(), plain(text)
    parts, used = [], []
    if own or OVERVIEW.search(t):
        parts.append("Sommaire du manuel (partie : sujets) :\n" + "\n".join(f"- {c['titre']} : " + ", ".join(m.sheets[s]["titre"] for s in c["fiches"][:7]) for c in m.chapters))
        limit += 3200
    hits = m.search(text, limit=3)
    if not hits and re.search(r"\b(?:autoris|permission|acces|dossier|repertoire)", t):
        hits = [{"id": "acces-atlas", "score": 1}]
    if own and not about_atlas(text):
        hits = []                                           # « à quoi tu sers ? » : l'état réel suffit, une fiche au hasard égare
    hits = [{"id": k, "score": 1} for k in wanted if k in m.sheets] + [h for h in hits if h["id"] not in wanted]
    for hit in hits[:4]:
        s = m.sheets[hit["id"]]
        if hit["score"] < 0.2:
            break
        used.append(s["id"])
        parts.append(f"Fiche « {s['titre']} » : {s['texte']}" + ("\nComment faire : " + " ".join(s["comment"]) if s["comment"] else "") + (f"\nÀ savoir : {s['conseil']}" if s["conseil"] else ""))
    if not parts:
        return "", []
    return ("LA QUESTION PARLE D'ATLAS, le programme où tu travailles : une IA locale, sur l'ordinateur de la personne, qui n'utilise un service en ligne que si elle en choisit un. Voici ce qu'en dit son manuel : c'est exact et à jour, réponds avec, en reprenant les noms des boutons. "
            "Ne nie jamais une fonction décrite ici. Si la réponse n'y est pas, dis-le et renvoie vers « Paramètres », puis « Manuel ».\n\n" + "\n\n".join(parts))[:limit], used


def clip(text, size):
    """Garde le début et la fin : un code coupé au milieu se reprend mieux qu'un code sans fin."""
    if len(text) <= size:
        return text
    head = int(size * .65)
    return text[:head] + "\n[… passage retiré, faute de place …]\n" + text[len(text) - (size - head):]


def first_sentence(text, size):
    text = " ".join(re.sub(r"```.*?(?:```|$)", " [code] ", text, flags=re.S).split())
    m = re.match(r".{20,}?[.!?](?= |$)", text)
    return (m[0] if m else text)[:size]


def recall(history, budget, query=""):
    """Messages récents et extrait structuré des demandes anciennes, bornés."""
    kept, left = [], max(0, budget)
    share = int(left * .82)                                 # le reste est pour le rappel
    for k, h in enumerate(reversed(history)):
        room = min(share, int(share * .75) if k < 2 else 2500)
        if room < 300 or k >= 2 and len(h["content"]) > 4 * room:
            break
        text = clip(h["content"], room)[:room]
        kept.append({"role": h["role"], "content": text})
        share -= len(text)
    kept.reverse()
    while kept and kept[0]["role"] != "user" and len(kept) < len(history):
        kept.pop(0)                                         # une réponse sans sa question ne s'explique pas
    old = history[:len(history) - len(kept)]
    from .conversation import digest
    size = max(0, budget - sum(len(x["content"]) for x in kept))
    return digest(old, query, size), kept



class Journal:
    """Des nombres par jour : réponses, réponses jugées à côté, réflexions automatiques, réponses tirées du manuel. Aucun texte."""
    KEYS = ("réponses", "à_côté", "réflexions", "manuel", "corrections", "rappels_contextuels", "relectures_coherence", "alertes_coherence", "examen_contexte_ok", "examen_contexte_total")

    def __init__(self, path):
        self.file, self.lock, self.days = Path(path) / "comprehension.json", threading.Lock(), {}
        try:
            self.days = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass

    def add(self, **what):
        with self.lock:
            day = self.days.setdefault(time.strftime("%Y-%m-%d"), dict.fromkeys(self.KEYS, 0))
            for k, n in what.items():
                day[k] = day.get(k, 0) + int(n)
            self.days = dict(sorted(self.days.items())[-400:])
            secure_write(self.file, json.dumps(self.days, ensure_ascii=False).encode())

    def context_exam(self):
        day = time.strftime("%Y-%m-%d")
        with self.lock:
            if self.days.get(day, {}).get("examen_contexte_total"):
                return
            from .conversation import context_exam
            ok, total = context_exam()
            row = self.days.setdefault(day, dict.fromkeys(self.KEYS, 0))
            row.update(examen_contexte_ok=ok, examen_contexte_total=total)
            self.days = dict(sorted(self.days.items())[-400:])
            secure_write(self.file, json.dumps(self.days, ensure_ascii=False).encode())

    def view(self):
        """Par semaine : combien de réponses, et combien étaient à côté selon la personne."""
        weeks = {}
        for day, row in self.days.items():
            t = time.strptime(day, "%Y-%m-%d")
            start = time.strftime("%Y-%m-%d", time.localtime(time.mktime((t.tm_year, t.tm_mon, t.tm_mday - t.tm_wday, 12, 0, 0, 0, 0, -1))))
            w = weeks.setdefault(start, dict.fromkeys(self.KEYS, 0))
            for k in self.KEYS:
                w[k] += row.get(k, 0)
        return [{"semaine": k, **v} for k, v in sorted(weeks.items())]

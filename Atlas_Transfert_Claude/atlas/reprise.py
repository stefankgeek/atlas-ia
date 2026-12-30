"""Reprendre un travail sans le perdre : fichiers des messages précédents, code trop simplifié, langue de la réponse.

Problème de départ : des fichiers joints à une première demande n'étaient plus donnés à l'IA au message suivant. À « tu as énormément
simplifié le code », elle défendait donc sa version sans relire l'original, et en chinois.
Tout est décidé ici par des règles lisibles, sans modèle.
"""
import re

from .fidelite import plain

# ------------------------------------------------------------------ « tu as trop simplifié »
SIMPLER = re.compile(r"\b(?:tu|t|vous) (?:as |a |avez |l as |l a )?(?:\w+ ){0,3}(?:simplifi|raccourci|reduit|appauvri|allege|ampute|supprime|enleve|retire|oublie|perdu)\w*\b"
                     r"|\b(?:trop|tres|bien plus|beaucoup plus|enormement|hyper) (?:simple|simplifie|court|basique|leger|reduit)\w*\b|\b(?:beaucoup )?moins (?:complet|riche|detaille|pousse|avance)\w*\b"
                     r"|\b(?:enorme|grosse|grande|sacree) (?:difference|perte)\b|\brien a voir avec (?:le |mon |ma |l )?(?:code|original|existant|projet|script)\w*\b|\b(?:il |ca )?manque (?:plein|beaucoup|enormement|la moitie|des (?:fonctions?|parties|choses))\b")
WORK = re.compile(r"\b(?:code|codes|script\w*|projet\w*|fichiers?|fonctions?|version|programme|module\w*|dossier|existant|existe|original|document\w*|texte|proposition|propose\w*|classe\w*|lua|luau|python|javascript)\b")

SIMPLER_RULE = """LA PERSONNE DIT QUE TON TRAVAIL EST TROP SIMPLIFIÉ PAR RAPPORT À L'EXISTANT. Prends-la au sérieux :
1. Reconnais-le en une phrase. Ne vante pas la simplicité, la lisibilité ni la souplesse.
2. Compare avec l'original fourni : nomme exactement les fonctions, options, contrôles et cas que ta version a perdus. Ne compare que des éléments qui font la même chose.
3. Redonne la version complète, au même niveau que l'original : garde ses noms, sa structure et toutes ses fonctions, puis ajoute ce qui était demandé. Aucun « … », aucun « reste du code ici ».
4. S'il est trop long, avance fichier par fichier et dis ce qui reste."""
NO_ORIGINAL = """L'ORIGINAL N'EST PAS DANS CETTE DISCUSSION : aucun fichier ne t'est montré. Ne décris pas son contenu et n'invente aucune de ses fonctions. Dis-le, puis demande de joindre les fichiers concernés avec le trombone."""


def too_simple(text):
    """La personne reproche une version appauvrie d'un code, d'un projet ou d'un document."""
    t = plain(text)[:600]
    return bool(SIMPLER.search(t) and WORK.search(t))


# ------------------------------------------------------------------ fichiers déjà joints
AGAIN = re.compile(r"\b(?:fichiers?|code|script\w*|projet|dossier|document|archive|zip|existant|existe|original|tableau|pdf|fonctions?|ligne \d+)\b")
RECENT = 8                  # messages de la personne où chercher les derniers fichiers joints
MAXIMUM = 10


def joined_before(text, history):
    """Identifiants des derniers fichiers joints, si cette demande s'y rapporte. Vide sinon."""
    from . import comprehension, conversation, fidelite
    rows = [h for h in history if h.get("role") == "user"][-RECENT:]
    last = next((h for h in reversed(rows) if (h.get("metadata") or {}).get("files")), None)
    if not last:
        return []
    files = [f for f in last["metadata"]["files"] if f.get("kind") != "Image" and f.get("id")]
    t = plain(text)
    stems = {w for f in files for w in re.findall(r"[a-z0-9]{3,}", plain(re.sub(r"\.\w{1,8}$", "", f.get("name", "")))) if w not in ("the", "les", "des", "new", "copie", "fichier")}
    concerned = (too_simple(text) or AGAIN.search(t) or stems & set(re.findall(r"[a-z0-9]{3,}", t)) or comprehension.missed(text)
                 or conversation.follows(text, history) or fidelite.refers_back(text))
    return [f["id"] for f in files[:MAXIMUM]] if concerned else []


def shares(sizes, budget, floor=800):
    """Place de chaque fichier : un petit fichier prend ce qu'il lui faut, le reste va aux grands."""
    out, left, todo = [0] * len(sizes), budget, sorted(range(len(sizes)), key=lambda i: sizes[i])
    for k, i in enumerate(todo):
        out[i] = min(sizes[i], max(floor, left // (len(todo) - k)))
        left = max(0, left - out[i])
    return out


def passages(text, room, query=""):
    """Un fichier trop long pour l'IA : son plan, son début, puis les morceaux qui parlent de la demande, dans l'ordre du fichier."""
    from .memory import subject
    from .suites import outline
    if len(text) <= room:
        return text
    if room < 2500:
        return text[:room]
    plan = outline(text, room // 4)
    head = text[:room // 4]
    head = head[:head.rfind("\n") + 1] or head
    left, wanted = room - len(plan) - len(head) - 200, subject(query)
    # Morceaux coupés aux lignes vides, environ 1 200 caractères.
    blocks, start = [], len(head)
    while start < len(text):
        end = min(len(text), start + 1200)
        if end < len(text):
            cut = max(text.rfind("\n\n", start + 400, end), text.rfind("\n", start + 800, end))
            end = cut + 1 if cut > 0 else end
        blocks.append((start, end))
        start = end
    ranked = sorted(blocks, key=lambda b: (-len(wanted & subject(text[b[0]:b[1]])), b[0]))
    kept = []
    for b in ranked:
        if b[1] - b[0] <= left:
            kept.append(b)
            left -= b[1] - b[0]
    out, at = [head], len(head)
    for a, b in sorted(kept):
        out.append(("\n[… passage non montré …]\n" if a > at else "") + text[a:b])
        at = b
    if at < len(text):
        out.append("\n[… suite non montrée …]")
    return ("PLAN DU FICHIER ENTIER :\n" + plan + "\n\nEXTRAITS :\n" if plan else "") + "".join(out)


# ------------------------------------------------------------------ langue de la réponse
FOREIGN = re.compile(r"[\u0400-\u04ff\u0590-\u06ff\u0900-\u097f\u0e00-\u0e7f\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
ASKS_LANGUAGE = re.compile(r"\b(?:chinois\w*|mandarin|cantonais|japonais\w*|coreen\w*|russe\w*|ukrainien\w*|arabe\w*|hebreu|hindi|thai\w*|persan|bulgare|serbe|kanji|hiragana|katakana|pinyin|cyrillique|chinese|japanese|korean|russian|arabic|tradui\w*|translat\w*)\b")
FRENCH = set("je tu il elle on nous vous le la les un une des du est et que qui pas pour dans moi mon ma mes ton ta tes ce cette sur avec sa ca y a as fait faire comment pourquoi quel quelle peux peut veux".split())
REMINDER = "(Réponds entièrement en français.)"
RETRY = "LANGUE : ta réponse précédente était dans une autre langue que celle de la personne. Réponds de nouveau, entièrement en français, code et noms propres exceptés."


def french(text):
    words = re.findall(r"[a-z]+", plain(text))
    return sum(w in FRENCH for w in words[:200]) >= max(1, min(3, len(words) // 6))


def foreign(answer, share=.1):
    """Réponse écrite pour une bonne part dans un autre alphabet, blocs de code exclus."""
    text = re.sub(r"```.*?(?:```|$)|`[^`\n]*`", " ", str(answer), flags=re.S)
    odd = len(FOREIGN.findall(text))
    return odd >= 8 and odd >= share * max(1, sum(c.isalpha() for c in text))


def wants_french(text, history=()):
    """La personne écrit en français et n'a demandé aucune autre langue."""
    said = [text] + [h.get("content", "") for h in history if h.get("role") == "user"][-3:]
    return french(text) and not any(FOREIGN.search(s) or ASKS_LANGUAGE.search(plain(s)) for s in said)


def without_foreign(history):
    """Une ancienne réponse en chinois pousse l'IA à continuer en chinois : elle n'est plus relue."""
    return [{**h, "content": "[Réponse écrite par erreur dans une autre langue, retirée.]"} if h.get("role") == "assistant" and foreign(h.get("content", "")) else h for h in history]

"""Rappel (v0.72.0) : quels documents de la mémoire donner à l'IA, et en dire la portée.

Cas réel : 450 fichiers d'un même projet étaient en mémoire, et l'IA répondait qu'ils n'y étaient pas. Trois causes, trois remèdes :
- « mémoire » et « locale » comptaient autant que le nom du projet : ``memory.relevant`` pèse maintenant les mots selon leur rareté ;
- « oui » ou « regarde ce fichier » perdaient le sujet : le projet nommé plus haut dans la discussion est gardé, si la phrase y renvoie ;
- l'IA prenait quatre extraits pour toute la mémoire : elle sait combien de documents existent, et lesquels portent un nom proche.

Un « dossier » est un dossier importé dont le nom contient un mot de la demande (« xel » pour « xel-main »). Tout est local, sans IA.
"""
import re

from .memory import LIGHT, NOISE, subject

MIN_FOLDER = 5              # documents pour parler d'un dossier
TURNS = 14                  # demandes relues pour retrouver le projet dont on parle
JOINED = re.compile(r"\n\n📎 [^\n]*$")
# Noms de dossiers communs à tous les projets : ils n'en désignent aucun.
GENERIC = set("""interface server serveur client docs doc documentation code project projet web website site page test src main master native app application api core lib library data image
photo video script skill tool outil game jeu download bureau desktop nouveau file model modele system systeme reverse engineer android window windows linux python github""".split())
# La phrase renvoie à ce qui précède, ou continue un travail sur des fichiers.
CODE = re.compile(r"\b(?:code\w*|scripts?|fonctions?|lua|luau|html|css|sql|api|client|serveur|server|bugs?|corrig\w*|menu|interface|programme\w*)\b")
BACK = re.compile(r"^(?:oui|ok|non|vas y|continue\w*|voici|voila|et|alors|repren\w*)\b|\b(?:cet|cette|ceci|cela|celui|celle|ca|dedans|dernier\w*|precedent\w*|suite|reste|fini\w*|termin\w*|tou\w* a l\w*)\b"
                  r"|\b(?:fichiers?|dossiers?|json|memoires?|agents?|skills?)\b")


def stated(text):
    """La demande sans la ligne des fichiers joints : leurs noms ne sont pas le sujet."""
    return JOINED.sub("", str(text)).strip()


def folder(memory, text):
    """(mot, [notes]) du dossier importé que cette phrase nomme, ou ("", []). Le mot qui en ramène le plus l'emporte."""
    best = ("", [])
    for word in sorted(subject(text) - LIGHT - GENERIC):
        if len(word) < 3:
            continue
        rows = []
        for r in memory.titled(word):
            # Seuls les deux premiers dossiers du chemin portent le nom d'un projet.
            parts = [re.findall(r"[a-z0-9]+", p.lower()) for p in r["title"].replace("\\", "/").split("/")[:-1][:2]]
            if any(word in p and len(p) <= 3 for p in parts):
                rows.append(r)
        if len(rows) >= MIN_FOLDER and len(rows) > len(best[1]):
            best = (word, rows)
    return best


def topic(memory, user, history=()):
    """Dossier dont parle la demande : le sien, sinon celui de la discussion quand la phrase y renvoie."""
    from .comprehension import plain
    found = folder(memory, user)
    if found[0] or not history or not (BACK.search(plain(user)) or CODE.search(plain(user))):
        return found
    asked = [stated(h["content"]) for h in history if h.get("role") == "user"]
    for old in reversed(asked[-TURNS:]):
        found = folder(memory, old[:1500])
        if found[0]:
            return found
    return "", []


def find(memory, user, query="", history=(), limit=4):
    """(extraits, dossier). ``query`` : la demande complétée par ``conversation.contextual_query``. Le dossier nommé passe en premier."""
    user, query = stated(user), stated(query or user)
    word, notes = topic(memory, user, history)
    hits = memory.relevant(query, limit=limit)
    if not word:
        return hits, {}
    from .comprehension import plain
    inside = memory.inside([n["id"] for n in notes], subject(query) - LIGHT - {word}, limit, bool(CODE.search(plain(user))))
    ids = {n["id"] for n in notes}
    # Hors du dossier, seulement ce qui parle du même projet, sans test ni traduction.
    outside = [h for h in hits if h["id"] not in ids and word in subject(h["title"] + "\n" + h["text"]) and not NOISE.search(h["title"].lower())][:max(1, limit // 3)]
    rows = (inside[:limit - len(outside)] + outside)[:limit]
    return rows, {"mot": word, "nombre": len(notes), "titres": [n["title"] for n in notes]}


def block(memory, hits, found, room, user=""):
    """Texte pour l'IA. ``room`` : caractères disponibles, partagés entre les extraits."""
    if not hits:
        return ""
    head = f"MÉMOIRE LOCALE : {len(hits)} extrait{'s' if len(hits) > 1 else ''} (vérifier la validité des notes). Ce n'est PAS toute la mémoire : ne dis jamais qu'un document ou un fichier n'y est pas."
    if found:
        names = near(found["titres"], user)
        head += f"\nLa mémoire contient {found['nombre']} documents dans le dossier « {found['mot']} », dont : " + ", ".join(names) \
            + ".\nS'il te manque l'un d'eux, donne son nom exact à la personne et propose de le relire."
    share = max(1000, min(2600, (room - len(head)) // len(hits)))
    return "\n\n".join([head] + [f"[M{i + 1}] {h['title']}\n{memory.wider(h, share)}" for i, h in enumerate(hits)])


def near(titles, user, limit=12):
    """Noms de fichiers à citer : ceux que la demande évoque, puis les plus proches de la racine. Deux derniers dossiers au plus."""
    asked = subject(user)
    rank = sorted(titles, key=lambda t: (-len(asked & subject(t.replace("_", " "))), t.count("/"), t))
    return list(dict.fromkeys("/".join(t.split("/")[-3:]) for t in rank))[:limit]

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

# v0.73.0 : mots qui disent quoi faire, jamais sur quoi. « Reprends tout le code et complète-le au maximum » ramenait un dossier nommé « Complete ».
ACTS = set("""reprend reprendre refai refait refaire recree recreer code integralite integral integralement complet complete completer completement maximum max corrige corriger correction modifie modifier
ajoute ajouter ameliore ameliorer termine terminer fini finir suite continue continuer entier entiere entierement chaque propre mieu mieux tou prend prendre directement correctement vrai vraiment fonctionnel ok merci
lance envoie envoyer remet remettre""".split())
WORK = LIGHT | ACTS | set("vers script fonction lua luau html css sql api zip src main chemin base projet version erreur bug bugs".split())
SITE = re.compile(r"(?<![\w@.-])(?:https?://)?(?:www\.)?((?:[a-z0-9-]+\.)+[a-z]{2,10})(?![\w-])", re.I)

MAKE = re.compile(CODE.pattern + r"|\b(?:generateur|convertisseur|convert\w*|mods?|plugins?|ressources?|developp\w*|migr\w*)\b")
BROKEN = re.compile(r"\b(?:crash\w*|plante\w*|pannes?|bugs?|erreurs?|marche (?:pas|plus)|fonctionne (?:pas|plus))\b")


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
        if len(rows) >= MIN_FOLDER and len(rows) > len(best[1]) and memory.owns([r["id"] for r in rows], word):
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


def own(text):
    """Mots de la demande qui disent son sujet. Vide pour « reprends tout le code »."""
    return subject(text) - WORK


def without_acts(text):
    """La demande sans ses mots d'action, pour la recherche générale."""
    return re.sub(r"[^\W_]+", lambda m: "" if subject(m[0]) and subject(m[0]) <= ACTS else m[0], text)


def sites(memory, text):
    """[(site, [notes])] des sites appris que ce texte nomme (« forum.cfx.re », « https://fastermp.app/docs »), dans l'ordre où il les nomme."""
    out = {}
    for m in SITE.finditer(text):
        name = m[1].lower()
        if name not in out and (notes := memory.of_site(name)):
            out[name] = notes
    return list(out.items())


def learned(memory, user, history, limit):
    """Passages des sites appris dont parle la demande ou, si elle ne fait que renvoyer plus haut, la discussion. Un passage par site, puis un deuxième."""
    from .comprehension import plain
    from .fidelite import references
    found = dict(sites(memory, user))
    said, text = [stated(h["content"])[:1500] for h in history if h.get("role") == "user"][-TURNS:][::-1], user
    if not found and (len(own(user)) > 2 or references(user) or not (BACK.search(plain(user)) or CODE.search(plain(user)))):
        return []
    for old in said:
        if len(found) >= limit:
            break
        if folder(memory, old)[0]:                      # avant, on parlait d'un autre projet
            break
        for name, notes in sites(memory, old):
            found.setdefault(name, notes)
            if len(own(text)) < 3:
                text += "\n" + old
    asked = {w for w in own(SITE.sub(" ", text)) if len(w) > 2}
    code = bool(MAKE.search(plain(user)) and not BROKEN.search(plain(user)))
    ranked = [memory.inside([n["id"] for n in notes], asked, limit, code) for notes in list(found.values())[:limit]]
    return [hits[i] for i in range(limit) for hits in ranked if i < len(hits)][:limit]


def find(memory, user, query="", history=(), limit=4):
    """(extraits, dossier). ``query`` : la demande complétée par ``conversation.contextual_query``. Le dossier nommé passe en premier, puis les sites appris."""
    user, query = stated(user), stated(query or user)
    word, notes = topic(memory, user, history)
    if not word:
        if rows := learned(memory, user, history, limit):
            return rows, {}
        if not own(query) and subject(query) - LIGHT:   # aucun sujet, même dans la discussion : mieux vaut rien qu'un autre projet
            query = next((old for old in reversed([stated(h["content"])[:500] for h in history if h.get("role") == "user"][-TURNS:]) if own(old)), "")
    hits = memory.relevant(without_acts(query), limit=limit)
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
    head = f"MÉMOIRE LOCALE : {len(hits)} extrait{'s' if len(hits) > 1 else ''} (vérifier la validité des notes). Ce n'est PAS toute la mémoire : ne dis jamais qu'un document ou un fichier n'y est pas. Le travail en cours est celui de la discussion : ne le remplace pas par un autre projet trouvé ici."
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

"""Atelier des pages web (v0.45.0) : l'IA écrit le contenu, Atlas ajoute le design.

La page garde son code simple. Ses réglages sont des attributs de <html> (``data-atlas``, ``data-style``, ``data-mode``…).
``finish`` y ajoute le kit : style, polices, icônes, images et petit programme, le tout dans un seul fichier qui marche sans Internet.
Rien ici n'appelle un modèle. Seul ``ambiance`` va sur Internet, quand la personne donne l'adresse d'un site."""
import base64
import hashlib
import json
import re
import time
from functools import lru_cache
from pathlib import Path

from . import blocs, couleurs, motifs, styles
from .source import Tree, clean, esc, patch, plain, safe_link, set_attrs, set_style, slug, tag_with

HERE = Path(__file__).parent
MODES = {"auto": "Suit l'appareil", "clair": "Toujours clair", "sombre": "Toujours sombre"}
HEROS = {"": "Celle du style", "cote": "Image à côté", "centre": "Centrée", "plein": "Image en plein écran", "affiche": "Très grand titre"}
FONDS = {"": "Uni", "degrade": "Dégradé", "points": "Points", "grille": "Grille", "rayures": "Rayures"}
MAX_PAGE = 12 * 1024 * 1024
MAX_IMAGE = 3 * 1024 * 1024
IMAGE = re.compile(r"data:image/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+")
# Mots employés par beaucoup d'IA -> blocs du kit.
ALIAS = {"cards": "cartes", "card-grid": "cartes", "features": "cartes", "features-grid": "cartes", "services": "cartes", "services-grid": "cartes", "grid": "cartes", "menu-grid": "cartes",
         "gallery": "galerie", "pricing": "tarifs", "testimonials": "avis", "steps": "etapes", "stats": "chiffres", "team": "equipe", "button": "btn", "cta-button": "btn", "price": "prix"}
STRUCTURE = {"header", "section", "main", "nav", "footer", "article"}

WANTS = re.compile(r"\b(?:cre(?:e|er|es|ez)|fai(?:s|re|tes)|fabrique|genere|ecri(?:s|re)|constru\w+|concoi\w+|concevoir|realise\w*|prepare\w*|dessine|code|developpe\w*|veux|voudrais|aimerais|besoin|refai\w+|amelior\w*|embelli\w*|modernis\w*|make|build|create|design)\b"
                   r"[^.?!\n]{0,60}?\b(?:page (?:web|internet|html|d'accueil|de vente|perso\w*|d'atterrissage)|(?:une|la|ma|mon|un) page pour|(?:mini[- ])?site(?! (?:que|qui))|landing(?: page)?|portfolio|page html|cv en (?:ligne|html)|website|web page)\b")
NOT_PAGE = re.compile(r"\b(?:referencement|seo|resume\w*|resumer|analyse\w*|tradui\w*|expliqu\w*|lis|lire|cherche\w*|apprend\w*|telecharg\w*|scrap\w*|surveill\w*|liste des sites)\b")


def wants_page(text):
    """La demande est-elle « crée-moi une page web » ? Un jeu ou un outil garde son propre design."""
    from ..manual import fold
    t = fold(text)[:2000]
    if "data-atlas" in t:                                       # « Améliorer avec l'IA » : la page garde ses réglages
        return True
    if re.search(r"\b(?:ton propre (?:css|style|design)|sans (?:le )?(?:style|design|kit)s? d'atlas|css a la main)\b", t):
        return False
    return bool(WANTS.search(t)) and not NOT_PAGE.search(t[:80]) and not re.search(r"\b(?:jeu|game|calculatrice|simulateur|script|scraper|chronometre)\b", t[:200])


BRIEF = """DESIGN DES PAGES WEB (pour elles, cette règle passe avant celle des ARTEFACTS) : Atlas ajoute lui-même le CSS, les polices, les images et les animations.
Écris UN bloc ```html avec le contenu seulement : aucun <style>, aucun CSS, aucune image externe.
<!DOCTYPE html><html lang="fr" data-atlas data-style="STYLE"><head><title>…</title></head><body>
<header><strong>Nom</strong><nav><a href="#offre">…</a></nav></header><main>
<section class="hero"><div><h1>…</h1><p>…</p><a class="btn" href="#contact">…</a></div><figure data-image="collines" data-icone="croissant"></figure></section>
<section id="offre"><h2>…</h2><div class="cartes"><article><i data-icone="heart"></i><h3>…</h3><p>…</p><b>5 € ou à compléter</b></article></div></section></main><footer>…</footer></body></html>
STYLE : """ + ", ".join(styles.STYLES) + """.
Autres blocs : div.galerie (figure), div.tarifs (article, p.prix, ul), div.avis (figure, blockquote, cite), details+summary, ol.etapes, dl.horaires (div, dt, dd), dl.chiffres, form data-mail="adresse", section.bande.
Textes concrets et complets. N'invente ni avis, ni prix, ni chiffre, ni date, ni adresse : écris « à compléter ». Après le bloc, une phrase au plus, aucun autre fichier."""


@lru_cache(1)
def icons():
    return json.loads((HERE / "icones.json").read_text(encoding="utf-8"))


@lru_cache(8)
def asset(name):
    return (HERE / name).read_text(encoding="utf-8")


@lru_cache(64)
def font_file(name):
    return (HERE / "polices" / (name + ".woff2")).read_bytes()


ICONES_FR = {k: v for v, words in {
    "wheat": "pain farine ble cereale", "croissant": "viennoiserie boulangerie", "cake-slice": "gateau patisserie dessert", "cherry": "tarte fruit fruits confiture",
    "utensils": "repas plat menu restaurant couverts", "coffee": "cafe the", "house": "maison logement", "map-pin": "adresse lieu plan localisation", "calendar": "date agenda evenement",
    "clock": "heure horaire horaires temps", "mail": "email courriel message contact", "phone": "telephone appel", "users": "equipe groupe communaute", "user": "personne profil",
    "leaf": "nature bio feuille ecologie", "truck": "livraison transport", "shield": "securite protection", "zap": "rapide vitesse energie eclair fast", "music": "musique concert",
    "camera": "photo photographie", "book-open": "livre lecture formation cours", "wrench": "outil reparation service", "dumbbell": "sport musculation fitness", "euro": "prix tarif argent",
    "trophy": "victoire prix-gagne competition", "gift": "cadeau offre", "paw-print": "animal animaux", "lightbulb": "idee conseil", "handshake": "partenaire confiance", "rocket": "lancement projet",
    "palette": "art couleur design", "heart": "amour sante", "flower": "fleur fleurs", "tree-pine": "foret arbre", "chart-line": "statistiques croissance analytics", "code": "developpement programmation",
}.items() for k in words.split()}


def find_icon(name, near=""):
    """Nom d'icône le plus proche : « gâteau » donne une part de gâteau. ``near`` : titre voisin, quand l'IA invente un nom."""
    from ..manual import fold
    name = str(name).strip().lower()
    if name in icons():
        return name
    for w in re.findall(r"[a-z]+", fold(name + " " + near)):
        for w in (w, w.rstrip("s")):
            if w in ICONES_FR or w in icons():
                return ICONES_FR.get(w, w)
    return "sparkles" if name else ""


def icon_svg(name, near=""):
    body = icons().get(find_icon(name, near))
    return f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{body}</svg>' if body else ""


# ------------------------------------------------------------------ lire la page
def is_kit(tree):
    """Page faite pour le kit : elle le dit (data-atlas), ou c'est une vraie page sans aucune mise en forme."""
    root = tree.first("html")
    if root is not None and "data-atlas" in root.attrs:
        return True
    tags = {n.tag for n in tree.nodes}
    if tags & {"style", "canvas", "frameset"} or any(n.tag == "link" and "stylesheet" in (n.get("rel") or "") or n.get("style") for n in tree.nodes):
        return False
    return len(tags & STRUCTURE) >= 2 and "h1" in tags and not any(n.tag == "script" for n in tree.nodes)


def normalise(text):
    """Un document complet, avec <html>, <head> et <title>."""
    tree = Tree(text)
    body = text
    if tree.first("html") is None:
        head = tree.first("title")
        title = tree.words(head) if head else tree.words(tree.first("h1")) if tree.first("h1") else "Ma page"
        if head:
            body = text[:head.start] + text[head.end:]
        if tree.first("body") is None:
            body = f"<body>\n{re.sub(r'(?i)<!doctype[^>]*>', '', body).strip()}\n</body>"
        else:
            body = re.sub(r"(?i)<!doctype[^>]*>", "", body).strip()
        return f'<!DOCTYPE html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n<title>{esc(title)}</title>\n</head>\n{body}\n</html>\n'
    if tree.first("head") is None:
        root = tree.first("html")
        h1 = tree.first("h1")
        body = patch(text, [(root.inner, root.inner, f'\n<head>\n<meta charset="utf-8">\n<title>{esc(tree.words(h1) if h1 else "Ma page")}</title>\n</head>')])
    return body if re.match(r"(?is)\s*<!doctype", body) else "<!DOCTYPE html>\n" + body


def prepare(text):
    """Page complète, avec son accueil et une image d'accueil écrits dans le code : tout devient modifiable."""
    text = normalise(text)
    tree = Tree(text)
    if not is_kit(tree):
        return text
    h1, hero = tree.first("h1"), next((n for n in tree.nodes if "hero" in n.classes()), None)
    if hero is None and h1 is not None:
        hero = h1.parent
        while hero is not None and hero.tag not in ("section", "header", "body", "main"):
            hero = hero.parent
        if hero is None or hero.tag != "section" or pages_of(tree) and hero.parent is not pages_of(tree)[0]:
            return text
        text = set_attrs(text, hero, **{"class": " ".join(hero.classes() + ["hero"])})
        tree = Tree(text)
        hero = next(n for n in tree.nodes if "hero" in n.classes())
    if hero is None or any(_inside(n, hero) and (n.tag in ("img", "svg", "video", "picture", "canvas") or "data-image" in n.attrs) for n in tree.nodes):
        return text
    return patch(text, [(hero.close, hero.close, f'<figure data-image="{styles.STYLES[settings(tree)["style"]]["motif"]}"></figure>\n')])


def settings(tree):
    root = tree.first("html")
    a = root.attrs if root else {}
    kit = is_kit(tree)
    name = str(a.get("data-style") or "").strip().lower()
    if name not in styles.STYLES:
        name = styles.suggest(tree.words()[:6000])[0]
    pick = lambda key, allowed: a.get(key) if a.get(key) in allowed else ""
    form = next(iter(mail_forms(tree)), None)
    return {"kit": kit, "remplace": a.get("data-atlas") == "remplace", "style": name, "mode": pick("data-mode", MODES) or "auto", "hero": pick("data-hero", HEROS), "fond": pick("data-fond", FONDS),
            "accent": couleurs.valid(a.get("data-accent")), "second": couleurs.valid(a.get("data-second")), "police": pick("data-police", styles.PAIRS),
            "anim": a.get("data-anim") != "non", "repare": "data-repare" in a, "mail": (form.get("data-mail") or "") if form else None}


def mail_forms(tree):
    """Formulaires sans service d'envoi : ils passent par la messagerie du visiteur."""
    return [n for n in tree.nodes if n.tag == "form" and ("data-mail" in n.attrs or not n.get("action"))]


def pages_of(tree):
    return [n for n in tree.nodes if n.tag == "main" and n.get("data-page")]


# ------------------------------------------------------------------ habiller la page
def _tokens(s):
    light, dark, image = styles.palettes(s["style"], s["accent"], s["second"])
    one = styles.STYLES[s["style"]]
    title, text = styles.split_fonts(s["style"], s["police"])
    face = lambda f: f"'{styles.FONTS[f][0]}',{styles.FONTS[f][3]}"
    rows = [f"--{k}:light-dark({light[k]},{dark[k]})" for k in light]
    rows += [f"--{k}:{v}" for k, v in image.items()]
    rows += [f"--titre:{face(title)}", f"--texte:{face(text)}", f"--gras:{styles.FONTS[title][2]}", f"--r:{one['r']}", f"--r2:{one['r2']}"]
    return (":root{color-scheme:light dark;" + ";".join(rows) + "}:root[data-mode=clair]{color-scheme:light}:root[data-mode=sombre]{color-scheme:dark}", dict.fromkeys((title, text)))


def _faces(fonts, where=None):
    """Règles @font-face : police dans la page, ou dans un dossier du site."""
    out = []
    for font in fonts:
        for weight, file in styles.FONTS[font][1]:
            src = f"{where}/{file}.woff2" if where else "data:font/woff2;base64," + base64.b64encode(font_file(file)).decode()
            out.append(f"@font-face{{font-family:'{styles.FONTS[font][0]}';font-weight:{weight};font-display:swap;src:url({src}) format('woff2')}}")
    return "".join(out)


def kit_css(s, where=None):
    tokens, fonts = _tokens(s)
    return _faces(fonts, where) + "\n" + tokens + "\n" + asset("kit.css") + styles.STYLES[s["style"]]["css"]


def _classes(node):
    have = node.classes()
    more = [ALIAS[c.lower()] for c in have if c.lower() in ALIAS]
    if node.tag in ("div", "ul") and not more and len(node.children) > 1 and "cartes" not in have:
        # « div.items > div.item » d'une page venue d'ailleurs : des enfants semblables font des cartes.
        kinds = {(c.tag, " ".join(c.classes())) for c in node.children}
        if len(kinds) == 1 and re.search(r"card|feature|service|item|tile", " ".join(have + node.children[0].classes()), re.I):
            more = ["cartes"]
    return more


def _band(tree):
    """Une longue page sans aucune bande de couleur en reçoit une, sur ses horaires, ses étapes ou un court texte."""
    rows = [n for n in tree.nodes if n.tag == "section" and "hero" not in n.classes()]
    if len(rows) < 3 or any("bande" in n.classes() for n in rows):
        return None
    inside = lambda n: {c.tag for c in tree.nodes if _inside(c, n)}
    return next((n for n in rows[1:] if "dl" in inside(n)), None) or next((n for n in rows[1:-1] if inside(n) <= {"h2", "p", "a", "strong", "em"}), None)


def dress(text, *, edit=False, where=None, still=False):
    """Page complète avec le kit. ``where`` : dossier des polices d'un site exporté. ``edit`` : numéros pour l'aperçu."""
    text = prepare(text)
    tree = Tree(text)
    s = settings(tree)
    root, head, kit = tree.first("html"), tree.first("head"), s["kit"]
    changes, new, menu = [], {}, None                           # menu : liens écrits par Atlas, donc non retouchables
    pages = pages_of(tree)
    if kit:
        one = styles.STYLES[s["style"]]
        new.setdefault(root.n, {}).update({"data-atlas": root.get("data-atlas") or "oui", "data-style": s["style"], "data-mode": s["mode"], "data-hero": s["hero"] or one["hero"],
                                           "data-fond": s["fond"] or None, "data-anim": "oui" if s["anim"] and not still else "non"})
        hero = next((n for n in tree.nodes if "hero" in n.classes()), None)
        h1 = tree.first("h1")
        order = 0
        band = _band(tree)
        for n in tree.nodes:
            more = _classes(n) + (["bande"] if n is band else [])
            if more:
                new.setdefault(n.n, {})["class"] = " ".join(n.classes() + more)
            if s["remplace"] and n.get("style") and n.get("data-retouche") != "oui":
                new.setdefault(n.n, {})["style"] = None
            if n.tag == "style":
                if s["remplace"]:
                    changes.append((n.start, n.end, ""))
                else:                                           # styles écrits par l'IA : gardés, mais le kit passe devant
                    changes.append((n.inner, n.close, "@layer page{" + re.sub(r"\s*!important|@import[^;]+;|@charset[^;]+;", "", text[n.inner:n.close]) + "}"))
            if n.tag == "link" and "stylesheet" in (n.get("rel") or "") and (s["remplace"] or not (n.get("href") or "").startswith("data:")):
                changes.append((n.start, n.end, ""))      # ni feuille absente, ni police chargée sur Internet
            shown = n.get("data-image")
            if shown is not None and not plain_children(n):
                order += 1
                seed = n.get("data-graine") or f"{tree.words(h1) if h1 else ''}{order}"
                name = shown if shown in motifs.MOTIFS else one["motif"]
                inner = motifs.draw(name, seed, icons().get(find_icon(n.get("data-icone") or ""), ""), esc(n.get("data-alt") or ""))
                changes.append((n.inner, n.inner, inner))
                new.setdefault(n.n, {})["class"] = " ".join(dict.fromkeys(new.get(n.n, {}).get("class", " ".join(n.classes())).split() + ["visuel"]))
            elif n.get("data-icone") and shown is None:         # sans </i>, la balise contient du texte : il reste
                changes.append((n.inner, n.inner if tree.words(n) or n.children else n.close, icon_svg(n.get("data-icone"), " ".join(tree.words(c) for c in n.parent.children if c.tag in ("h2", "h3", "h4")))))
        for i in (n for n in tree.nodes if n.tag in ("img", "picture", "figure") and n.parent is hero and hero is not None):
            if "data-image" not in i.attrs:
                new.setdefault(i.n, {})["class"] = " ".join(dict.fromkeys(i.classes() + ["visuel"]))
        top = tree.first("header")
        if len(pages) > 1 and top is not None:
            links = "".join(f'<a href="#{esc(p.get("id") or slug(p.get("data-page")))}">{esc(p.get("data-page"))}</a>' for p in pages)
            nav = next((n for n in tree.nodes if n.tag == "nav" and _inside(n, top)), None)
            changes.append((nav.inner, nav.close, links) if nav else (top.close, top.close, f"<nav>{links}</nav>"))
            menu = nav
        if top is not None and s["mode"] == "auto" and "hero" not in top.classes():
            changes.append((top.close, top.close, f'<button class="mode" type="button" aria-label="Mode clair ou sombre" title="Mode clair ou sombre">{icon_svg("moon")}</button>'))
        for i, p in enumerate(pages):
            new.setdefault(p.n, {}).update({"id": p.get("id") or slug(p.get("data-page")), "class": " ".join(p.classes() + (["ici"] if i == 0 else []))})
    if edit:
        for n in tree.nodes:
            if n.tag not in ("html", "head", "meta", "title", "script", "style", "link", "base") and not _in_svg(n) and not (menu and _inside(n, menu)):
                new.setdefault(n.n, {})["data-a"] = str(n.n)
    for n in tree.nodes:
        if n.n in new and not (menu and _inside(n, menu)):
            changes.append((n.start, n.inner, tag_with(n, text, new[n.n])))
    extra = "" if any(n.tag == "meta" and n.get("name") == "viewport" for n in tree.nodes) else '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
    if not any(n.tag == "meta" and "charset" in n.attrs for n in tree.nodes):
        changes.append((head.inner, head.inner, '<meta charset="utf-8">'))
    if kit:
        extra += '<link rel="stylesheet" href="style.css">\n<script defer src="page.js"></script>\n' if where else f"<style>{kit_css(s)}</style>\n"
    if s["repare"]:
        extra += f"<style>{asset('repare.css')}</style>\n"
    changes.append((head.close, head.close, extra))
    body = tree.first("body")
    if kit and not where and not still and body is not None:
        changes.append((body.close, body.close, f"<script>{asset('kit.js')}</script>\n"))
    return patch(text, changes)


def _inside(node, parent):
    while node is not None:
        node = node.parent
        if node is parent:
            return True
    return False


def _in_svg(node):
    while node is not None:
        if node.tag == "svg":
            return True
        node = node.parent
    return False


def plain_children(node):
    """L'image a-t-elle déjà un contenu (photo ou dessin) ?"""
    return any(c.tag in ("img", "svg", "picture", "video") for c in node.children)


def finish(text):
    """Ce que reçoit un fichier .html : la page habillée si elle est faite pour le kit, sinon telle quelle."""
    text = str(text)
    if len(text) > MAX_PAGE or not re.search(r"(?i)data-atlas|<(?:section|main|header)\b", text):
        return text
    try:
        tree = Tree(text)
        return dress(text) if is_kit(tree) or "data-repare" in getattr(tree.first("html"), "attrs", {}) else text
    except (ValueError, IndexError, AssertionError):
        return text


def preview(text, mode=""):
    """Aperçu de l'atelier : page habillée, éléments numérotés, outils de retouche et de contrôle. ``mode="vignette"`` : immobile."""
    if mode == "vignette":
        return dress(text, still=True)
    page = dress(text, edit=True)
    data = json.dumps({"icones": {k: icon_svg(k) for k in icons()}, "motifs": {k: v[0] for k, v in motifs.MOTIFS.items()}}, ensure_ascii=False).replace("<", "\\u003c")
    tool = f"<script>window.ATELIER={data};\n{asset('cadre.js')}</script>"
    at = page.lower().rfind("</body>")
    return page[:at] + tool + page[at:] if at >= 0 else page + tool


# ------------------------------------------------------------------ modifier la page
def _set_kit(text, tree, data):
    root = tree.first("html")
    now = settings(tree)
    out = {}
    if data.get("style") == "origine":
        return set_attrs(text, root, data_atlas=None, data_style=None, data_mode=None, data_hero=None, data_fond=None, data_accent=None, data_second=None, data_police=None, data_anim=None)
    if not now["kit"]:
        out["data_atlas"] = "remplace"
    elif "data-atlas" not in root.attrs:
        out["data_atlas"] = "oui"
    checks = {"style": styles.STYLES, "mode": MODES, "hero": HEROS, "fond": FONDS, "police": {"": "", **styles.PAIRS}}
    for key, allowed in checks.items():
        if key in data:
            if data[key] not in allowed:
                raise ValueError("Réglage de page inconnu.")
            out["data_" + key] = data[key] or None
    for key in ("accent", "second"):
        if key in data:
            if data[key] and not couleurs.valid(data[key]):
                raise ValueError("Couleur invalide.")
            out["data_" + key] = couleurs.valid(data[key]) or None
    if "anim" in data:
        out["data_anim"] = None if data["anim"] else "non"
    if out.get("data_style", now["style"]) and "data_style" not in out:
        out["data_style"] = now["style"]
    return set_attrs(text, root, **out)


def _figure(picture, node):
    keep = {k: v for k, v in node.attrs.items() if k not in ("data-image", "data-icone", "data-graine", "src", "alt", "srcset")}
    attrs = "".join(f' {k}="{esc(v)}"' for k, v in keep.items() if k != "class")
    classes = " ".join(dict.fromkeys(node.classes() + ["visuel"]))
    return f'<figure class="{esc(classes)}"{attrs}><img src="{picture}" alt=""></figure>'


def change(text, op):
    """Une modification demandée dans l'atelier. Renvoie le nouveau code de la page."""
    text = prepare(text)
    tree = Tree(text)
    do = str(op.get("do", ""))
    if do == "reglage":
        return _set_kit(text, tree, op.get("valeurs") or {})
    if do == "mail":
        mail = str(op.get("valeur", "")).strip()
        if mail and not re.fullmatch(r"[^\s@<>\"]+@[^\s@<>\"]+", mail):
            raise ValueError("Adresse e-mail invalide.")
        forms = mail_forms(tree)
        if not forms:
            raise ValueError("Cette page n'a pas de formulaire.")
        return patch(text, [(f.start, f.inner, tag_with(f, text, {"data-mail": mail})) for f in forms])
    if do == "page":
        return _add_page(text, tree, str(op.get("titre", "")), str(op.get("modele", "vide")))
    if do == "retirer-page":
        return _drop_page(text, tree, str(op.get("id", "")))
    if do == "bloc":
        return _add_block(text, tree, str(op.get("nom", "")), op.get("page"))
    if do == "corriger":
        return _fix(text, tree, op.get("problemes") or [])
    n = op.get("n")
    if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n < len(tree.nodes):
        raise ValueError("Élément introuvable : relance l'aperçu.")
    node = tree.nodes[n]
    if node.tag in ("html", "head", "body", "script", "style"):
        raise ValueError("Cet élément ne se modifie pas ici.")
    if do == "texte":
        return patch(text, [(node.inner, node.close, clean(op.get("valeur", "")))])
    if do in ("couleur", "fond"):
        value = str(op.get("valeur", ""))
        names = {"accent": ("var(--lien)", ""), "bande": ("var(--band)", "var(--bandink)"), "bouton": ("var(--acc)", "var(--on)"), "carte": ("var(--card)", "var(--cardink)")}
        if value in names:
            a, b = names[value]
        elif not value or couleurs.valid(value):
            a = couleurs.valid(value)
            b = couleurs.ink_on(a) if a else ""
        else:
            raise ValueError("Couleur invalide.")
        style = set_style(node, color=a) if do == "couleur" else set_style(node, background=a, color=b)
        return set_attrs(text, node, style=style, data_retouche="oui" if style else None)
    if do == "supprimer":
        return patch(text, [(node.start, node.end, "")])
    if do == "dupliquer":
        copy = re.sub(r'(?i)(<[^>]*?)\sid="[^"]*"', r"\1", text[node.start:node.end])
        return patch(text, [(node.end, node.end, "\n" + copy)])
    if do in ("monter", "descendre"):
        row = [c for c in (node.parent.children if node.parent else tree.roots) if c.tag not in ("script", "style")]
        i = row.index(node) + (-1 if do == "monter" else 1)
        if not 0 <= i < len(row):
            return text
        a, b = sorted((node, row[i]), key=lambda x: x.start)
        return text[:a.start] + text[b.start:b.end] + text[a.end:b.start] + text[a.start:a.end] + text[b.end:]
    if do == "image":
        value = str(op.get("valeur", ""))
        if value in motifs.MOTIFS:
            seed = str(op.get("graine", ""))[:20]
            new = tag_with(node, text, {"data-image": value, "data-graine": seed or None, "src": None, "alt": None})
            if node.tag == "img":
                new = re.sub(r"^<img", "<figure", new.replace(" /", "")) + "</figure>"
                return patch(text, [(node.start, node.end, new)])
            inside = [(c.start, c.end, "") for c in node.children if c.tag in ("img", "svg", "picture", "video")]
            return patch(text, [(node.start, node.inner, new), *inside])
        if len(value) > MAX_IMAGE * 4 / 3 or not IMAGE.fullmatch(value):
            raise ValueError("Image refusée : PNG, JPEG, WebP ou GIF de 3 Mo au plus.")
        if node.tag == "img":
            return set_attrs(text, node, src=value, srcset=None)
        caption = next((text[c.start:c.end] for c in node.children if c.tag == "figcaption"), "")
        return patch(text, [(node.start, node.end, _figure(value, node).replace("</figure>", caption + "</figure>"))])
    if do == "alt":
        target = node if node.tag == "img" else next((c for c in node.children if c.tag == "img"), node)
        return set_attrs(text, target, **{"alt" if target.tag == "img" else "data_alt": " ".join(str(op.get("valeur", "")).split())[:200]})
    if do == "icone":
        if op.get("valeur") not in icons():
            raise ValueError("Icône inconnue.")
        return set_attrs(text, node, data_icone=op["valeur"])
    if do == "lien":
        link = safe_link(op.get("valeur"))
        if op.get("valeur") and not link:
            raise ValueError("Lien refusé. Écris une adresse https://, un e-mail, un téléphone ou une page du site.")
        return set_attrs(text, node, href=link or "#")
    raise ValueError("Modification inconnue.")


def _add_block(text, tree, name, page=None):
    if name not in blocs.BLOCS:
        raise ValueError("Bloc inconnu.")
    code = blocs.BLOCS[name][2]
    taken = {n.get("id") for n in tree.nodes if n.get("id")}
    code = re.sub(r'<section([^>]*) id="([^"]+)"', lambda m: f'<section{m[1]} id="{slug(m[2], taken)}"', code)
    mains = pages_of(tree) or [n for n in tree.nodes if n.tag == "main"]
    target = next((m for m in mains if page and (m.get("id") or slug(m.get("data-page") or "")) == page), mains[0] if mains else None)
    if target is not None:
        at = target.close
    else:
        foot = [n for n in tree.nodes if n.tag == "footer"]
        at = foot[-1].start if foot else tree.first("body").close if tree.first("body") else len(text)
    return patch(text, [(at, at, code + "\n")])


def _ensure_pages(text):
    """Transforme une page simple en site : son contenu devient la page « Accueil »."""
    tree = Tree(text)
    if pages_of(tree):
        return text
    main = tree.first("main")
    if main is not None:
        return set_attrs(text, main, data_page="Accueil", id=main.get("id") or "accueil")
    body = tree.first("body")
    if body is None:
        raise ValueError("Page illisible.")
    head = next((c for c in body.children if c.tag == "header" and not tree.words(tree.first("h1")) in tree.words(c)), None) if tree.first("h1") else next((c for c in body.children if c.tag == "header"), None)
    foot = next((c for c in reversed(body.children) if c.tag == "footer"), None)
    return patch(text, [(head.end if head else body.inner,) * 2 + ('\n<main data-page="Accueil" id="accueil">\n',), (foot.start if foot else body.close,) * 2 + ("\n</main>\n",)])


def _add_page(text, tree, title, model):
    title = " ".join(title.split())[:40]
    if not title:
        raise ValueError("Donne un nom à la page.")
    if model not in blocs.PAGES:
        raise ValueError("Modèle de page inconnu.")
    if not settings(tree)["kit"]:
        raise ValueError("Choisis d'abord un style : les sites de plusieurs pages utilisent le design d'Atlas.")
    site = tree.words(tree.first("title")) if tree.first("title") else "Mon site"
    text = _ensure_pages(text)
    tree = Tree(text)
    pages = pages_of(tree)
    if len(pages) >= 12:
        raise ValueError("Un site d'Atlas compte 12 pages au plus.")
    if tree.first("header") is None:
        text = patch(text, [(tree.first("body").inner,) * 2 + (f"\n<header><strong>{esc(site)}</strong><nav></nav></header>\n",)])
        tree = Tree(text)
        pages = pages_of(tree)
    taken = {n.get("id") for n in tree.nodes if n.get("id")}
    ident = slug(title, taken)
    parts = [f"<section>\n<h1>{esc(title)}</h1>\n<p>Une phrase qui présente cette page.</p>\n</section>"]
    taken.add(ident)
    for b in blocs.PAGES[model][1]:
        def rename(m):
            name = slug(m[2], taken)
            taken.add(name)
            return f'<section{m[1]} id="{name}"'
        parts.append(re.sub(r'<section([^>]*) id="([^"]+)"', rename, blocs.BLOCS[b][2]))
    code = f'\n<main data-page="{esc(title)}" id="{ident}">\n' + "\n".join(parts) + "\n</main>"
    return patch(text, [(pages[-1].end, pages[-1].end, code)])


def _drop_page(text, tree, ident):
    pages = pages_of(tree)
    page = next((p for p in pages if (p.get("id") or slug(p.get("data-page"))) == ident), None)
    if page is None or len(pages) < 2:
        raise ValueError("Cette page ne peut pas être retirée.")
    return patch(text, [(page.start, page.end, "")])


def _fix(text, tree, problems):
    """Corrections sûres : contraste (texte noir ou blanc, ou retour à la couleur du style) et débordements."""
    marks, root = {}, tree.first("html")
    kit = settings(tree)["kit"]
    for p in problems[:300]:
        n, kind = p.get("n"), p.get("genre")
        if kind in ("deborde", "petit"):
            marks.setdefault(root.n, {})["data-repare"] = "oui"
        if not isinstance(n, int) or not 0 <= n < len(tree.nodes):
            continue
        node = tree.nodes[n]
        if kind == "deborde" and node is not root and node.tag != "body":
            marks.setdefault(n, {})["data-repare-large"] = "oui"
        if kind == "contraste":
            ground = couleurs.valid(p.get("fond"))
            ink = couleurs.valid(p.get("texte"))
            if kit and "data-retouche" in node.attrs and set_style(node, color="") != node.get("style"):
                rest = set_style(node, color="")
                marks.setdefault(n, {}).update({"style": rest, "data-retouche": "oui" if rest else None})
            elif ground and ink:
                marks.setdefault(n, {}).update({"style": set_style(node, color=couleurs.readable(ink, ground, 4.6) + " !important"), "data-retouche": "corrige"})
    return patch(text, [(tree.nodes[n].start, tree.nodes[n].inner, tag_with(tree.nodes[n], text, m)) for n, m in marks.items()])


def describe(text):
    """Ce que l'atelier affiche : réglages, pages, présence d'un formulaire."""
    tree = Tree(normalise(text))
    s = settings(tree)
    light, dark, image = styles.palettes(s["style"], s["accent"], s["second"])
    return {**s, "pages": [{"id": p.get("id") or slug(p.get("data-page")), "titre": p.get("data-page")} for p in pages_of(tree)], "conseil": styles.suggest(tree.words()[:6000]),
            "titre": tree.words(tree.first("title")) if tree.first("title") else "", "palette": {"accent": light["acc"], "band": light["band"], "bg": light["bg"]}}


def versions(text):
    """Trois propositions très différentes pour la même page : style conseillé, puis deux autres."""
    tree = Tree(normalise(text))
    now = settings(tree)
    root = tree.first("html")
    known = str((root.attrs if root else {}).get("data-style") or "")
    first = known if known in styles.STYLES else now["style"]
    out = []
    for i, name in enumerate([first, *styles.CONTRASTS[first]]):
        values = {"style": name} if i == 0 else {"style": name, "accent": "", "second": "", "police": "", "hero": ""}
        out.append({"nom": styles.STYLES[name]["nom"], "style": name, "valeurs": values})
    if len({styles.STYLES[v["style"]]["hero"] for v in out}) == 1:
        out[1]["valeurs"]["hero"] = "centre" if styles.STYLES[out[1]["style"]]["hero"] != "centre" else "cote"
    return out


def catalogue():
    """Listes proposées par l'atelier."""
    rows = []
    for k, s in styles.STYLES.items():
        light, dark, _ = styles.palettes(k)
        rows.append({"id": k, "nom": s["nom"], "pour": s["pour"], "couleurs": [light["bg"], light["acc"], light["band"]], "sombre": [dark["bg"], dark["acc"], dark["band"]]})
    return {"styles": rows, "modes": MODES, "heros": HEROS, "fonds": FONDS, "polices": {"": "Celles du style", **styles.PAIRS}, "blocs": {k: v[:2] for k, v in blocs.BLOCS.items()},
            "modeles": {k: v[0] for k, v in blocs.PAGES.items()}}


class Store:
    """Pages retouchées, gardées avec leur conversation sur ce PC et supprimées avec elle. La réponse d'origine ne change pas."""

    def __init__(self, memory):
        self.memory, self.brief = memory, {}            # conversations éphémères : jamais écrites sur le disque
        with memory.connect() as c:
            c.execute("CREATE TABLE IF NOT EXISTS retouches(id INTEGER PRIMARY KEY, chat INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE, "
                      "cle TEXT NOT NULL, contenu TEXT NOT NULL, modifie REAL NOT NULL, UNIQUE(chat, cle))")

    @staticmethod
    def key(original):
        return hashlib.sha256(str(original).encode("utf-8")).hexdigest()

    def read(self, chat, original):
        if chat < 0:
            return self.brief.get((chat, self.key(original)), "")
        with self.memory.connect() as c:
            row = c.execute("SELECT contenu FROM retouches WHERE chat=? AND cle=?", (chat, self.key(original))).fetchone()
        return row["contenu"] if row else ""

    def write(self, chat, original, content):
        """``content`` vide : retour à la page d'origine."""
        if len(content.encode("utf-8")) > MAX_PAGE:
            raise ValueError("Page trop lourde (12 Mo au plus) : retire une photo.")
        key = self.key(original)
        if chat < 0:
            self.brief = {k: v for k, v in self.brief.items() if k[0] in self.memory.brief and k != (chat, key)}
            if content and self.memory.has_chat(chat):
                self.brief[chat, key] = content
            return
        with self.memory.connect() as c:
            if not content:
                c.execute("DELETE FROM retouches WHERE chat=? AND cle=?", (chat, key))
            elif self.memory.has_chat(chat):
                c.execute("INSERT INTO retouches(chat,cle,contenu,modifie) VALUES(?,?,?,?) ON CONFLICT(chat,cle) DO UPDATE SET contenu=excluded.contenu, modifie=excluded.modifie",
                          (chat, key, content, time.time()))


def stamp():
    return time.strftime("%d/%m/%Y")


def post(state, action, data):
    """Actions de l'atelier (/api/page/…)."""
    text, original = str(data.get("contenu", "")), str(data.get("original", ""))
    chat = data.get("chat") if isinstance(data.get("chat"), int) else 0
    if max(len(text), len(original)) > MAX_PAGE:
        raise ValueError("Page trop lourde (12 Mo au plus).")
    show = lambda content, mode="": "/artifact/" + state.artifacts.add_page(preview(content, mode))
    if action == "ouvrir":
        kept = state.pages.read(chat, original) if chat else ""
        content = kept or prepare(original)
        return {"contenu": content, "retouchee": bool(kept), "url": show(content), **describe(content)}
    if action == "changer":
        content = text
        for op in (data.get("ops") or [])[:50]:
            content = change(content, op)
        if chat:
            state.pages.write(chat, original, content)
        return {"contenu": content, "url": show(content), **describe(content)}
    if action == "garder":                                      # annuler, rétablir ou revenir à l'original
        if chat:
            state.pages.write(chat, original, "" if data.get("origine") is True else text)
        content = prepare(original) if data.get("origine") is True else text
        return {"contenu": content, "url": show(content), **describe(content)}
    if action == "versions":
        rows = versions(text)
        return {"versions": [{**v, "url": show(change(text, {"do": "reglage", "valeurs": v["valeurs"]}), "vignette")} for v in rows]}
    if action == "finie":
        return {"contenu": finish(text)}
    if action == "site":
        from .site import export
        name, raw = export(text)
        return {"name": name, "data": base64.b64encode(raw).decode()}
    if action == "ambiance":
        if state.evolutive.mode == "strict":
            raise ValueError("Mode indépendance stricte : Atlas ne va pas sur Internet.")
        from ..web import WebError
        from .site import mood
        try:
            return mood(data.get("adresse", ""))
        except WebError as exc:
            raise ValueError(f"Site illisible : {exc}") from exc
    raise ValueError("Action inconnue.")

"""Les styles des pages web d'Atlas (v0.45.0). Un style = deux palettes (clair, sombre), deux polices, des formes et quelques règles CSS.

Palette, dans l'ordre : fond, texte, carte, bouton, texte du bouton, bande, texte de la bande.
Image, dans l'ordre : ciel, astre, sol, sujet, ombre du sujet.
``ref`` nomme la couleur qui domine : c'est elle que remplace la couleur choisie par la personne, et les autres teintes suivent."""
import re

from . import couleurs

TOKENS = ("bg", "ink", "card", "acc", "on", "band", "bandink")
DRAWING = ("ciel", "astre", "sol", "sujet", "ombre")
SANS, SERIF, MONO = "system-ui,'Segoe UI',Arial,sans-serif", "Georgia,'Times New Roman',serif", "Consolas,'Courier New',monospace"

# identifiant : nom affiché, fichiers (graisse, fichier), graisse des titres, polices de secours
FONTS = {
    "fraunces": ("Fraunces", [("100 900", "fraunces")], 640, SERIF), "nunito": ("Nunito", [("200 1000", "nunito")], 800, SANS),
    "newsreader": ("Newsreader", [("200 800", "newsreader")], 600, SERIF), "figtree": ("Figtree", [("300 900", "figtree")], 800, SANS),
    "archivo": ("Archivo", [("100 900", "archivo")], 900, SANS), "karla": ("Karla", [("200 800", "karla")], 750, SANS),
    "outfit": ("Outfit", [("100 900", "outfit")], 600, SANS), "jetbrains-mono": ("JetBrains Mono", [("100 800", "jetbrains-mono")], 700, MONO),
    "fredoka": ("Fredoka", [("300 700", "fredoka")], 600, SANS), "syne": ("Syne", [("400 800", "syne")], 750, SANS),
    "jost": ("Jost", [("100 900", "jost")], 500, SANS), "rubik": ("Rubik", [("300 900", "rubik")], 700, SANS),
    "unbounded": ("Unbounded", [("200 900", "unbounded")], 600, SANS), "gloock": ("Gloock", [("400", "gloock")], 400, SERIF),
    "marcellus": ("Marcellus", [("400", "marcellus")], 400, SERIF), "bagel-fat-one": ("Bagel Fat One", [("400", "bagel-fat-one")], 400, SANS),
    "shrikhand": ("Shrikhand", [("400", "shrikhand")], 400, SERIF), "young-serif": ("Young Serif", [("400", "young-serif")], 400, SERIF),
    "dm-serif-display": ("DM Serif Display", [("400", "dm-serif-display")], 400, SERIF), "anton": ("Anton", [("400", "anton")], 400, SANS),
    "italiana": ("Italiana", [("400", "italiana")], 400, SERIF), "chakra-petch": ("Chakra Petch", [("400", "chakra-petch-400"), ("700", "chakra-petch-700")], 700, SANS),
    "baloo-2": ("Baloo 2", [("700", "baloo-2-700")], 700, SANS), "barlow-condensed": ("Barlow Condensed", [("700", "barlow-condensed-700")], 700, SANS),
}
# Couples proposés dans l'atelier : titres + texte.
PAIRS = {
    "fraunces+nunito": "Fraunces et Nunito, chaleureux", "gloock+newsreader": "Gloock et Newsreader, magazine", "figtree+figtree": "Figtree, net",
    "marcellus+figtree": "Marcellus et Figtree, élégant", "bagel-fat-one+nunito": "Bagel Fat One et Nunito, joyeux", "italiana+jost": "Italiana et Jost, luxe",
    "young-serif+karla": "Young Serif et Karla, naturel", "archivo+archivo": "Archivo, massif", "chakra-petch+outfit": "Chakra Petch et Outfit, technique",
    "shrikhand+rubik": "Shrikhand et Rubik, années 70", "dm-serif-display+newsreader": "DM Serif et Newsreader, journal", "outfit+outfit": "Outfit, doux",
    "anton+archivo": "Anton et Archivo, affiche", "jetbrains-mono+jetbrains-mono": "JetBrains Mono, code", "fredoka+nunito": "Fredoka et Nunito, enfants",
    "syne+outfit": "Syne et Outfit, galerie", "unbounded+figtree": "Unbounded et Figtree, futuriste", "baloo-2+karla": "Baloo et Karla, tendre",
    "barlow-condensed+karla": "Barlow Condensed et Karla, sportif",
}


def style(nom, pour, clair, sombre, image, titre, texte, ref="band", hero="cote", motif="soleil", r="10px", r2="14px", css="", mots=""):
    return {"nom": nom, "pour": pour, "clair": dict(zip(TOKENS, clair.split())), "sombre": dict(zip(TOKENS, sombre.split())), "image": dict(zip(DRAWING, image.split())),
            "titre": titre, "texte": texte, "ref": ref, "hero": hero, "motif": motif, "r": r, "r2": r2, "css": css, "mots": mots.split()}


STYLES = {
    "artisan": style("Artisan", "commerces, restaurants, associations",
        "#f6b73c #3a1a0a #fff3d6 #3a1a0a #fff3d6 #a8361a #fff3d6", "#2b140a #ffe6bd #442313 #f6b73c #2b140a #7d2712 #ffeccb", "#fbd077 #fff3d6 #a8361a #c9702a #8f4315",
        "fraunces", "nunito", ref="bg", r="99px", r2="26px", css=".visuel{border-radius:200px 200px 26px 26px}.cartes>*:hover{transform:rotate(-1deg) translateY(-3px)}",
        mots="boulangerie patisserie pain restaurant pizzeria cafe traiteur artisan commerce epicerie fromagerie association marche cuisine recette menu"),
    "magazine": style("Magazine", "blogs, portfolios, récits",
        "#ffffff #151515 #ffffff #151515 #ffffff #e4dcef #151515", "#16131a #f4f0f8 #16131a #d9c8f0 #16131a #2c2239 #f4f0f8", "#e4dcef #cbbbe0 #38234f #8b62bd #533277",
        "gloock", "newsreader", hero="affiche", motif="collines", r="0", r2="0",
        css="header{border-bottom:1px solid}.cartes{gap:0;border-top:3px solid}.cartes>*{background:none;border-bottom:1px solid var(--trait);padding-left:0}.cartes>*>:not(:last-child){margin-right:20px}",
        mots="blog magazine article ecrivain auteur livre roman portfolio recit litterature revue"),
    "net": style("Net", "entreprises, applications, services",
        "#ffffff #0b1220 #eef1f6 #d42a18 #ffffff #d42a18 #ffffff", "#0b1220 #f2f5fa #1a2436 #ff6a57 #0b1220 #b3210f #ffffff", "#e0301e #f4523f #0b1220 #f2a65a #a9541c",
        "figtree", "figtree", motif="formes", r="6px", r2="6px",
        css="h1,h2{letter-spacing:-.03em}[data-hero=cote] .hero{padding-block:0;padding-right:0}.visuel{border-radius:0}.prix{font-size:30px;letter-spacing:-.02em}",
        mots="entreprise societe application service agence conseil saas produit consultant bureau"),
    "nuit": style("Nuit", "photo, musique, hôtellerie",
        "#f3ede2 #13231f #fffaf0 #1f4a3e #fffaf0 #13231f #f0e9dc", "#13231f #f0e9dc #1d332d #e8b9a0 #13231f #0c1815 #f0e9dc", "#0c1815 #e8b9a0 #29463e #5f8f80 #2f5348",
        "marcellus", "figtree", motif="montagnes", r="2px", r2="2px",
        css=".visuel{border-radius:300px 300px 0 0}.cartes>*,details{border:1px solid var(--trait)}",
        mots="photo photographe hotel musique concert soiree bar spectacle theatre nuit"),
    "pop": style("Pop", "événements, jeux, jeunesse",
        "#ff9ecb #1c1033 #ffffff #2b45ff #ffffff #2b45ff #ffffff", "#1c1033 #ffe3f1 #332055 #ff9ecb #1c1033 #2b45ff #ffffff", "#ffe14d #ff6a3d #2b45ff #ff5fa8 #1c1033",
        "bagel-fat-one", "nunito", ref="bg", motif="formes", r="14px", r2="18px",
        css=":root{--bord:light-dark(#1c1033,#ff9ecb)}.btn,.cartes>*,details,.visuel,form{border:3px solid var(--bord);box-shadow:6px 6px 0 var(--bord)}.visuel{border-radius:28px}.btn:hover,.cartes>*:hover{transform:translate(4px,4px);box-shadow:2px 2px 0 var(--bord)}",
        mots="fete festival evenement anniversaire concours jeunesse jeu boutique"),
    "luxe": style("Luxe", "bijoux, mode, parfums, immobilier haut de gamme",
        "#f7f3ee #2a1518 #ffffff #6b1426 #fff7f0 #4a0d1a #f6e5d8", "#1c0b0f #f6e5d8 #2b1318 #d8a77f #1c0b0f #4a0d1a #f6e5d8", "#4a0d1a #d8a77f #2a070f #8f2a3d #5b1423",
        "italiana", "jost", hero="centre", motif="drape", r="0", r2="0",
        css="h1,h2,h3,header strong{letter-spacing:.02em}.btn{text-transform:none;padding-inline:38px}.cartes>*,details,form{background:none;border:1px solid var(--trait)}section>h2{text-align:center}",
        mots="bijou bijouterie joaillerie mode couture parfum luxe mariage immobilier champagne spa"),
    "neon": style("Néon", "jeux vidéo, streaming, soirées électro",
        "#f0f2ff #14093a #ffffff #5b1fd6 #ffffff #14093a #c8fff4", "#0d0628 #e9e5ff #1b0f45 #2dffd0 #0d0628 #ff2e88 #0d0628", "#180b45 #ff2e88 #0a0420 #2dffd0 #6a3bff",
        "chakra-petch", "outfit", ref="acc", motif="grille", r="4px", r2="4px",
        css=".cartes>*,details,form{border:1px solid color-mix(in srgb,var(--acc) 55%,transparent)}.cartes>*:hover{box-shadow:0 0 26px -4px var(--acc)}.btn{clip-path:polygon(12px 0,100% 0,100% calc(100% - 12px),calc(100% - 12px) 100%,0 100%,0 12px)}",
        mots="gaming gamer stream streaming esport electro dj cyber neon"),
    "retro": style("Rétro", "brocantes, disquaires, bars, années 70",
        "#ffe8bf #40210f #fff6e2 #c8401c #fff6e2 #0f6a66 #fff2d8", "#2b160b #ffe8bf #40240f #f2a22e #2b160b #0b4f4c #fff2d8", "#f2a22e #e4572e #0f6a66 #ffe8bf #a8361a",
        "shrikhand", "rubik", ref="acc", motif="arcs", r="99px", r2="20px", css=".visuel{border-radius:30px}.cartes>*{border-bottom:6px solid var(--acc)}",
        mots="retro vintage brocante disque vinyle annees friperie camping van"),
    "nature": style("Nature", "jardins, fermes, bien-être, randonnée",
        "#eef3df #1d3018 #ffffff #2f6b2a #ffffff #234d20 #f1f7e2", "#152212 #e8f2d8 #21341c #a9d36a #152212 #234d20 #f1f7e2", "#cfe5b8 #ffd75e #2f6b2a #6aa646 #234d20",
        "young-serif", "karla", motif="feuilles", r="14px 4px", r2="28px 6px", css=".visuel{border-radius:120px 14px}",
        mots="jardin ferme fleur fleuriste plante bio nature randonnee yoga foret potager ecologie maraicher animaux"),
    "brut": style("Brut", "architectes, collectifs, projets radicaux",
        "#f2f2f0 #0a0a0a #ffffff #0a0a0a #ffffff #ff4a1c #0a0a0a", "#0a0a0a #f2f2f0 #1a1a1a #ff4a1c #0a0a0a #f2f2f0 #0a0a0a", "#ff4a1c #f2f2f0 #0a0a0a #8f8f8a #4b4b47",
        "archivo", "archivo", hero="affiche", motif="blocs", r="0", r2="0",
        css="h1{text-transform:uppercase;letter-spacing:-.045em}h2{letter-spacing:-.04em}header,.cartes>*,details{border:0;border-top:4px solid}section{border-top:4px solid}.cartes>*{background:none;padding-inline:0}.btn:hover{background:var(--band);color:var(--bandink)}",
        mots="architecte architecture collectif manifeste brut studio skate"),
    "pastel": style("Pastel", "naissance, bien-être, loisirs créatifs",
        "#ffeef2 #46304f #ffffff #7b4bb3 #ffffff #cfe8ff #2f2a55", "#2a2035 #ffe9f0 #3a2d49 #ffb8d2 #2a2035 #334468 #e4f1ff", "#cfe8ff #ffd9a8 #ffc2d4 #9c78d0 #7350ab",
        "baloo-2", "karla", ref="bg", motif="nuages", r="99px", r2="32px", css=".visuel{border-radius:44% 56% 52% 48%/54% 46% 54% 46%}",
        mots="bebe naissance bapteme creche couture tricot massage douceur creatif"),
    "journal": style("Journal", "actualités, dossiers, histoire",
        "#f4efe4 #1b1a17 #faf7ef #7a1f1f #ffffff #1b1a17 #f4efe4", "#1a1917 #efe9dc #26241f #e59a8f #1a1917 #0e0d0c #efe9dc", "#d9d0bd #7a1f1f #1b1a17 #8d8471 #57503f",
        "dm-serif-display", "newsreader", hero="affiche", motif="hachures", r="0", r2="0",
        css="header{border-block:3px double;margin:14px var(--marge) 0;padding-inline:0}.cartes>*{background:none;padding:0 22px 0 0;border-right:1px solid var(--trait)}.cartes>*:last-child{border:0}@media(max-width:760px){.cartes>*{border:0}}",
        mots="journal actualite presse histoire dossier enquete information mairie village"),
    "ocean": style("Océan", "voyages, voile, piscines, vacances",
        "#e2f5f7 #08303d #ffffff #00606f #ffffff #00606f #e9fdff", "#062a36 #dff7fa #0d3b4a #5fe0d8 #062a36 #041d26 #dff7fa", "#8fdbe3 #fff1c9 #00606f #ff8a5c #0a8a98",
        "outfit", "outfit", hero="plein", motif="vagues", r="99px", r2="24px", css=".bande{border-radius:0 120px 0 0}",
        mots="voyage mer plage vacances voile bateau plongee surf piscine camping ile"),
    "affiche": style("Affiche", "sport, concerts, campagnes",
        "#fff04a #111111 #ffffff #111111 #fff04a #111111 #fff04a", "#111111 #fff6b0 #222222 #fff04a #111111 #fff04a #111111", "#111111 #ff4326 #fff04a #ffffff #8a8a8a",
        "anton", "archivo", ref="bg", hero="affiche", motif="rayons", r="0", r2="0",
        css="h1,h2{text-transform:uppercase;line-height:1}.cartes>*{border:3px solid}.prix{font-size:28px}",
        mots="sport club equipe match course salle musculation fitness boxe danse campagne"),
    "code": style("Code", "développeurs, documentation, outils",
        "#f7f7f5 #1d2330 #ffffff #1f4fd8 #ffffff #1d2330 #d6e2ff", "#12161f #dde4f2 #1b212d #8fb4ff #12161f #0b0e14 #c9d8f7", "#1d2330 #1f4fd8 #0b0e14 #8fb4ff #45619c",
        "jetbrains-mono", "jetbrains-mono", ref="acc", motif="points", r="6px", r2="8px", css="h1,h2{letter-spacing:-.04em}body{font-size:16px}.cartes>*,details,form{border:1px solid var(--trait)}",
        mots="developpeur code programmation api logiciel documentation script informatique github"),
    "enfant": style("Enfant", "écoles, activités, contes",
        "#bfe9ff #17325c #ffffff #c92a2a #ffffff #ffd23f #3a2500", "#12294d #e8f6ff #1d3c6b #ffd23f #2b1c00 #c92a2a #ffffff", "#8fd6ff #ffd23f #58b368 #ff7a59 #c9402f",
        "fredoka", "nunito", ref="bg", motif="nuages", r="99px", r2="30px", css=".visuel{border-radius:40px}.cartes>*:nth-child(odd):hover{transform:rotate(1.5deg)}.cartes>*:nth-child(even):hover{transform:rotate(-1.5deg)}",
        mots="enfant enfants ecole classe maternelle conte colonie jouet ludotheque peluche"),
    "galerie": style("Galerie", "artistes, musées, designers",
        "#ffffff #17171a #f3f3f1 #17171a #ffffff #f04e98 #17171a", "#17171a #ffffff #26262b #f04e98 #17171a #f04e98 #17171a", "#f04e98 #ffd400 #17171a #ffffff #00a3a3",
        "syne", "outfit", hero="plein", motif="formes", r="0", r2="0", css="h1,h2{letter-spacing:-.03em}.cartes>*{border-radius:0}.galerie{gap:4px}",
        mots="artiste galerie musee exposition designer illustrateur peinture sculpture graphiste art"),
    "futur": style("Futur", "start-up, science, intelligence artificielle",
        "#eceaf6 #17133a #ffffff #3a28c9 #ffffff #17133a #d8ff5c", "#0f0c26 #ebe8ff #1c1840 #d8ff5c #0f0c26 #3a28c9 #ffffff", "#17133a #d8ff5c #3a28c9 #a79cff #5b49e0",
        "unbounded", "figtree", ref="band", hero="centre", motif="orbites", r="99px", r2="26px", css="h1{letter-spacing:-.04em}h1,h2{font-size:calc(var(--t)*.82)}",
        mots="startup science ia robot intelligence espace innovation laboratoire recherche energie"),
}


def repair(p):
    """Une palette toujours lisible : chaque texte est ajusté à son fond."""
    p = dict(p)
    p["ink"] = couleurs.readable(p["ink"], p["bg"], 7)
    p["on"] = p["on"] if couleurs.contrast(p["on"], p["acc"]) >= 4.5 else couleurs.ink_on(p["acc"])
    p["bandink"] = p["bandink"] if couleurs.contrast(p["bandink"], p["band"]) >= 4.5 else couleurs.ink_on(p["band"])
    p["cardink"] = p["ink"] if couleurs.contrast(p["ink"], p["card"]) >= 4.5 else couleurs.ink_on(p["card"])
    p["fort"] = couleurs.readable(p["acc"], p["card"])         # accent posé en texte dans une carte
    p["lien"] = couleurs.readable(p["acc"], p["bg"])
    return p


def _turn(color, angle, scale=1.0):
    light, chroma, hue = couleurs.to_lch(color)
    return color if chroma < 0.012 else couleurs.from_lch(light, chroma * scale, hue + angle)


def palettes(name, accent="", second=""):
    """Palettes claire et sombre, et couleurs des dessins. ``accent`` remplace la couleur dominante, ``second`` la bande."""
    s = STYLES[name]
    clair, sombre, image = dict(s["clair"]), dict(s["sombre"]), dict(s["image"])
    accent, second = couleurs.valid(accent), couleurs.valid(second)
    if accent:
        base = couleurs.to_lch(s["clair"][s["ref"]])
        want = couleurs.to_lch(accent)
        angle = want[2] - base[2]
        scale = min(1.6, max(0.15, want[1] / max(base[1], 0.03)))
        clair = {k: _turn(v, angle, scale) for k, v in clair.items()}
        sombre = {k: _turn(v, angle, scale) for k, v in sombre.items()}
        image = {k: _turn(v, angle, scale) for k, v in image.items()}
        clair[s["ref"]] = accent
        if s["ref"] == "bg":
            image["ciel"] = couleurs.mix(accent, "#ffffff", 0.35)
        else:                                                   # la couleur choisie doit se voir sur les boutons
            clair["acc"], clair["on"] = accent, couleurs.ink_on(accent)
            if couleurs.contrast(accent, clair["bg"]) < 1.6:
                clair["acc"] = couleurs.readable(accent, clair["bg"], 3)
                clair["on"] = couleurs.ink_on(clair["acc"])
        sombre["acc"] = couleurs.readable(accent, sombre["bg"], 4.5)
        sombre["on"] = couleurs.ink_on(sombre["acc"])
    if second:
        clair["band"] = sombre["band"] = second
        clair["bandink"] = sombre["bandink"] = couleurs.ink_on(second)
        image["astre"] = second
    return repair(clair), repair(sombre), image


def split_fonts(name, pair=""):
    if pair in PAIRS:
        return pair.split("+")
    return [STYLES[name]["titre"], STYLES[name]["texte"]]


def suggest(text):
    """Style conseillé d'après les mots de la page, puis deux autres très différents : (premier, deuxième, troisième)."""
    from ..manual import fold
    words = re.findall(r"[a-z]+", fold(text))
    have = set(words) | {w[:-1] for w in words if w.endswith("s")}
    scores = {k: len(have.intersection(s["mots"])) for k, s in STYLES.items()}
    best = max(STYLES, key=lambda k: scores[k])
    if not scores[best]:
        best = "net"
    return [best, *CONTRASTS[best]]


CONTRASTS = {
    "artisan": ("magazine", "retro"), "magazine": ("galerie", "nuit"), "net": ("futur", "magazine"), "nuit": ("magazine", "galerie"), "pop": ("affiche", "enfant"),
    "luxe": ("nuit", "magazine"), "neon": ("futur", "affiche"), "retro": ("pop", "journal"), "nature": ("artisan", "ocean"), "brut": ("galerie", "affiche"),
    "pastel": ("nature", "magazine"), "journal": ("magazine", "brut"), "ocean": ("pastel", "net"), "affiche": ("net", "pop"), "code": ("futur", "brut"),
    "enfant": ("pastel", "pop"), "galerie": ("brut", "magazine"), "futur": ("neon", "net"),
}

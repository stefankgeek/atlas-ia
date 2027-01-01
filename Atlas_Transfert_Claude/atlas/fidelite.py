"""Réponses fidèles : ce qu'Atlas peut vérifier lui-même, sans aucun modèle, avant et après la réponse de l'IA.

Ce qu'il garantit :

- la référence dont on parle (« esp32 vroom ») reste en tête quand la suite dit seulement « cherche la photo » ;
- « que sais-tu faire ? » reçoit l'état réel de ce PC, pas la fiche d'un autre logiciel ;
- [M1] et [S1] ont une origine, relue dans les réponses précédentes ;
- une photo demandée est cherchée et montrée, ou son absence est dite ;
- un numéro de broche est comparé à un tableau vérifié.
"""
import base64
import functools
import io
import json
import re
import unicodedata
import urllib.parse
from pathlib import Path

# ------------------------------------------------------------------ la référence dont on parle
REFERENCE = re.compile(r"(?<![\w/.])[a-z]{2,}\d\w*(?:[-_ ](?:[a-z]{0,6}\d\w*|wroom|vroom|wrover|mini|devkit\w*))*", re.I)
NOT_REFERENCE = re.compile(r"(?i)^(?:mp[34]|utf.?\d+|h26\d|sha\d+|md5|python\s?\d|html5|css3|covid.*|base64|win(?:dows)?\d+|v\d.*)")
# Mots qui parlent de la réponse d'avant sans dire de quel sujet il s'agit.
EMPTY = set("""photo photographie image figure schema dessin pinout brochage broche tableau table original originale internet web ligne explication explique detaille detaillee detail correct correctement incorrect
faux fausse exact exacte vrai vraie reel reelle bon semble represente represent representation correspond correspondre ressemble cherche cherchee chercher recherche recherchee regarde regardee regarder trouve trouvee montre
affiche source notice datasheet lien page document fichier meme version celui celle celles ceux peu peus peut puis son sont autre encore toujours vraiment pareil complet complete entier liste reponse svp stp faire refait refaire
verifie verifier corrige corriger donne voir officiel officielle merci oui non mais que qui pas elle il les des une sur dans avec pour est ce cet cette ces mes ton tes""".split())
POINTER = re.compile(r"\b(?:photos?|images?|figures?|schemas?|dessins?|pinout\w*|brochages?|broches?|tableaux?|tables?|original\w*|internet|explications?|sources?|notice|datasheet|cel(?:ui|le)(?:s)?|ceux)\b")


def plain(text):
    t = unicodedata.normalize("NFKD", str(text).lower())
    return " ".join(re.sub(r"[^a-z0-9+#.]+", " ", "".join(c for c in t if not unicodedata.combining(c))).split())


def compact(text):
    return re.sub(r"[^a-z0-9]", "", plain(text)).replace("vroom", "wroom")


def references(text):
    """Références précises citées : « esp32 vroom » → ESP32-WROOM, « ne555 » → NE555."""
    out = []
    for m in REFERENCE.finditer(str(text)[:4000]):
        if not NOT_REFERENCE.match(m[0]):
            out.append(re.sub(r"[ _]+", "-", m[0].strip()).upper().replace("VROOM", "WROOM"))
    return list(dict.fromkeys(out))


def refers_back(text):
    """« peux-tu chercher la photo sur internet ? » : la phrase n'a pas de sujet à elle, il est dans la discussion."""
    if len(text) > 200 or references(text):
        return False
    from .memory import subject
    t = plain(text)
    return bool(POINTER.search(t)) and not {w for w in subject(text) if w not in EMPTY and w.rstrip("e") not in EMPTY}


def current(text, history):
    """Référence dont parle cette demande : la sienne, sinon la dernière que la personne a citée, si la demande y renvoie."""
    found = references(text)
    if found:
        return found[0]
    from .conversation import follows
    if not (refers_back(text) or follows(text, history)):
        return ""
    for h in [h for h in reversed(history) if h.get("role") == "user"][:8]:
        found = references(h.get("content", ""))
        if found:
            return found[-1]
        if not refers_back(h.get("content", "")) and not follows(h.get("content", ""), history):
            return ""                                       # le sujet a changé depuis
    return ""


def about(ref, text):
    """Ce texte parle-t-il de cette référence ?"""
    return bool(ref) and compact(ref) in compact(text)


# ------------------------------------------------------------------ ce qu'Atlas est et sait faire, ici et maintenant
SELF = re.compile(r"\b(?:que|quoi|ce que|c que) (?:tu )?(?:sais?|peux|peut|peu) (?:tu )?faire\b|\ba quoi (?:tu ser[st]?|ser[st] tu)\b|\btu ser[st]? a quoi\b|\bqu ?(?:est ce que|as?) (?:tu )?(?:as? )?appri\w*"
                  r"|\btu (?:as?|t es) appri\w*|\bton apprentissage\b|\btes (?:capacites?|competences?|fonctions?|fonctionnalites?)\b|\b(?:pour )?(?:t|te) amelior\w*|\bqui es tu\b|\btu es qui\b"
                  r"|\b(?:t|te|toi|tu|s|se)\b.{0,20}\bauto ?(?:evolu|cod|program|amelior|modif|develop)\w*|\b(?:t|te|toi) (?:meme )?(?:modifi|programm|code|evolu|ajout|rajout)\w*|\bton propre (?:code|programme)\b|\b(?:modifi|chang|amelior)\w* ton programme\b")
ALL_SAID = re.compile(r"\b(?:integralite|en entier|tout dit|rien oublie|au complet|completement)\b")
GIVE = re.compile(r"\b(?:ou|endroit|comment)\b.{0,45}\b(?:te|t) (?:les |le |la |en )?(?:donn\w*|fourni\w*|envoy\w*|import\w*|ajout\w*)|\bte les (?:ai )?fourni\w*")
CITED = re.compile(r"\b[ms] ?\d\b|\b(?:document|source|fichier)s?\b.{0,40}\b(?:fourni\w*|donne\w*|joint\w*|vienn\w*|cite\w*)|\b(?:fourni\w*|joint\w*)\b.{0,40}\b(?:document|source|fichier)s?\b")


def about_self(text, history=()):
    t = plain(text)[:600]
    if SELF.search(t):
        return True
    before = next((h.get("content", "") for h in reversed(history) if h.get("role") == "user"), "")
    return bool(ALL_SAID.search(t) and len(t) < 90 and before and SELF.search(plain(before)[:600]))


def wanted_sheets(text):
    """Fiches du manuel à donner même si la phrase n'a pas leurs mots."""
    t = plain(text)
    out = []
    if GIVE.search(t) or CITED.search(t):
        out += ["importer-documents", "joindre-fichier"]
    if re.search(r"\bauto ?\w+|\b(?:modifi|programm|cod|evolu|ajout)\w*|\bcode\b", t) and SELF.search(t):
        out += ["ajouter-fonction", "programme-atlas"]
    if re.search(r"\b(?:appri\w*|apprentissage|amelior\w*)\b", t) and SELF.search(t):
        out += ["facons-apprendre", "importer-documents"]
    return list(dict.fromkeys(out))


def inventory(state, model=""):
    """Relevé réel, au moment de la question. Une partie illisible est omise, jamais devinée."""
    from . import __version__
    lines = [f"Atlas {__version__}, assistant local de cet ordinateur."]

    def add(read):
        try:
            line = read()
            if line:
                lines.append(line)
        except Exception:
            pass
    add(lambda: f"IA qui écrit cette réponse : {model}." if model else "")
    add(lambda: f"IA installées : {len(state.engine.tags())}.")
    add(lambda: "Regarder une image : " + ("possible, avec " + state.engine.vision_models()[0] if state.engine.vision_models() else "indisponible, aucune IA installée ne voit les images") + ".")

    def notes():
        rows = [n for n in state.memory.list_notes() if not n["off"]]
        web = sum(n["kind"] in ("web automatique", "savoir-faire") for n in rows)
        return f"Mémoire locale : {len(rows) - web} note(s) ou document(s) de la personne, {web} fiche(s) tirée(s) du web. Atlas les relit pour répondre ; cela ne change pas les neurones de l'IA."
    add(notes)
    add(lambda: f"Skills et agents rangés : {len(state.skills._all())}. Ce sont des méthodes écrites, pas des preuves de capacité.")

    def learned():
        rows = state.evolutive.store.rows("SELECT domain,state FROM competences")
        ok = [r["domain"] for r in rows if r["state"] == "compétence autonome validée"]
        return ("Exercices réussis à l'examen, sans IA de langage : " + (", ".join(ok[:15]) if ok else "aucun pour l'instant") + "."
                + (f" {len(rows) - len(ok)} autre(s) domaine(s) à l'étude, non validé(s)." if len(rows) > len(ok) else ""))
    add(learned)
    add(lambda: f"Fonctions ajoutées par Atlas et allumées : " + (", ".join(r["name"] for r in state.plus.ajouts.view()["rows"] if r["installed"] and r["on"])[:400] or "aucune pour l'instant") + ".")
    add(lambda: "Intelligence évolutive : " + ("active" if state.evolutive.config["active"] else "arrêtée") + ".")
    return ("ÉTAT RÉEL D'ATLAS, relevé à l'instant sur ce PC :\n- " + "\n- ".join(lines) + "\n"
            "Tu es Atlas. Réponds avec cet état et le manuel, exemples concrets à l'appui. Sépare ce qu'Atlas sait faire (ses fonctions), ce qu'il garde en mémoire et ce qu'il a réussi à l'examen. "
            "Un document ou une fiche d'agent qui décrit un autre logiciel ne décrit pas Atlas.")


def cited_block(history, limit=5):
    """Origine réelle des [M1], [S1] et des fichiers des réponses précédentes."""
    lines, turn = [], 0
    for h in history:
        if h.get("role") == "user":
            turn += 1
            continue
        meta = h.get("metadata") or {}
        parts = [f"[M{i}] « {n.get('title', '')} » : retrouvé dans la mémoire locale, pas joint à la discussion" for i, n in enumerate(meta.get("memory") or [], 1)]
        parts += [f"[{s.get('id')}] « {s.get('title', '')} » : page web, {s.get('url', '')}" for s in meta.get("sources") or []]
        parts += [f"« {f.get('name', '')} » : fichier joint par la personne" for f in meta.get("files") or []]
        if parts:
            lines.append(f"Réponse {turn} : " + " ; ".join(parts))
    head = "ORIGINE DES DOCUMENTS CITÉS. Les numéros recommencent à chaque réponse : [M1] d'une réponse n'est pas forcément [M1] d'une autre. "
    if not lines:
        return head + "Aucun document n'a encore été utilisé dans cette discussion : dis-le simplement."
    return head + "Dis d'où vient chaque document, sans prétendre qu'il a été joint s'il vient de la mémoire locale.\n" + "\n".join(lines[-limit:])[:2600]


def unknown_citations(answer, memory, sources):
    """Citations de la réponse qui ne correspondent à aucun document fourni."""
    text = re.sub(r"```.*?(?:```|$)", "", answer, flags=re.S)
    known = {f"M{i}" for i in range(1, memory + 1)} | {f"S{i}" for i in range(1, sources + 1)}
    return sorted({m for m in re.findall(r"\[([MS]\d{1,2})\]", text)} - known)


# ------------------------------------------------------------------ Internet et images
WEB = re.compile(r"\b(?:sur|via|dans) (?:l )?(?:internet|le web|google|le net)\b|\bcherch\w* en ligne\b")
PICTURE = re.compile(r"\b(?:photos?|images?|figures?|pinout\w*|(?:schema|dessin|brochage)s? (?:original|officiel|du constructeur|du fabricant)\w*|original\w*)\b")
SHOW = re.compile(r"\b(?:donn\w*|montr\w*|affich\w*|cherch\w*|recherch\w*|trouv\w*|regard\w*|voir|envoi\w*)\b")
MAKE = re.compile(r"\b(?:cree\w*|creer|dessin(?:e|er|es|ez)|gener\w*|fabriqu\w*|svg|modifi\w*|retouch\w*|convert\w*|joint\w*|cette (?:photo|image)|ma (?:photo)|mon image|mes (?:photos|images)|code|page web|site)\b")


def wants_web(text):
    return bool(WEB.search(plain(text)))


def wants_picture(text):
    t = plain(text)
    return len(t) < 300 and bool(PICTURE.search(t) and SHOW.search(t)) and not MAKE.search(t)


def picture_query(text, ref):
    if ref:
        return ref + (" pinout" if PINS.search(plain(text)) or "original" in plain(text) else " photo")
    from .memory import subject
    words = [w for w in plain(text).split() if subject(w) and w not in EMPTY]
    return " ".join(dict.fromkeys(words))[:120]


def _raster(raw, small=200):
    """(octets PNG ou JPEG, extension) si c'est une vraie image, assez grande et raisonnable."""
    from PIL import Image
    img = Image.open(io.BytesIO(raw))
    kind = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp", "GIF": "gif"}.get(img.format)
    if not kind or min(img.size) < small or img.size[0] * img.size[1] > 40_000_000:
        raise ValueError("image inutilisable")
    img.load()
    return raw, kind


def pdf_figure(raw, words=("pin layout", "pin definition", "pinout", "pin configuration", "brochage")):
    """(PNG, numéro de page) de la page d'une notice qui montre le brochage. None si aucune ne le fait."""
    import pypdfium2
    from .miniatures import PDFIUM
    with PDFIUM:
        pdf = pypdfium2.PdfDocument(raw)
        try:
            best = (0, 0)
            for i in range(min(len(pdf), 40)):
                text = " ".join(pdf[i].get_textpage().get_text_range().lower().split())
                dots = text.count(". . .") + text.count("....")                       # une table des matières cite tout sans rien montrer
                score = 0 if dots > 3 else sum(text.count(w) for w in words) + 3 * bool(re.search(r"figure \d+[^.]{0,40}pin", text))
                if score > best[0]:
                    best = (score, i)
            if not best[0]:
                return None
            page = pdf[best[1]]
            img = page.render(scale=min(3, 1600 / max(1, *page.get_size()))).to_pil().convert("RGB")
        finally:
            pdf.close()
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue(), best[1] + 1


def image_search(query, limit=15):
    from .web import WebError
    try:
        from ddgs import DDGS
    except ImportError as exc:
        raise WebError("Module de recherche absent. Lance INSTALLER.bat.") from exc
    try:
        return DDGS(timeout=12).images(query[:200], region="fr-fr", safesearch="on", max_results=limit) or []
    except Exception as exc:
        raise WebError("La recherche d'images n'a pas répondu : " + str(exc)[:120]) from exc


def find_pictures(text, ref, store, limit=2):
    """Cherche l'original : la notice officielle connue d'abord, puis le web. ``store(nom, octets)`` range l'image et rend sa carte.
    Rend ({"file", "title", "page", "host", "kind"}…, remarques)."""
    from .web import WebError, fetch
    found, notes, query = [], [], picture_query(text, ref)
    if not query:
        return [], ["La demande ne dit pas de quoi montrer la photo."]
    name = re.sub(r"[^\w-]+", "-", query).strip("-")[:60]
    t = plain(text)
    _, table = pin_table(ref)
    if table and (PINS.search(t) or "original" in t or "figure" in t or "schema" in t):
        try:
            final, _, raw = fetch(table["notice"])
            page = pdf_figure(raw) if raw[:4] == b"%PDF" else None
            if page:
                found.append({"file": store(f"{name}-notice-page-{page[1]}.png", page[0]), "title": f"Notice du fabricant, page {page[1]}", "page": final + f"#page={page[1]}",
                              "host": urllib.parse.urlsplit(final).hostname or "", "kind": "notice"})
        except Exception as exc:
            notes.append(f"Notice du fabricant non lue : {str(exc)[:120]}")
    if not found:
        try:
            rows = image_search(query)
        except WebError as exc:
            return found, notes + [str(exc)]
        tries = 0
        for row in rows:
            title, url, page = str(row.get("title", "")), str(row.get("image", "")), str(row.get("url", ""))
            # Le titre ou l'adresse doit citer la référence : une image voisine n'est pas une réponse.
            if not url.startswith(("https://", "http://")) or not page.startswith(("https://", "http://")) or ref and not about(ref, title + " " + url + " " + page):
                continue
            if tries >= 8 or len(found) >= limit:
                break
            tries += 1
            try:
                _, _, raw = fetch(url)
                raw, ext = _raster(raw)
                found.append({"file": store(f"{name}-{len(found) + 1}.{ext}", raw), "title": title[:160] or query, "page": page, "host": urllib.parse.urlsplit(page).hostname or "", "kind": "web"})
            except Exception:
                continue
        if not found:
            notes.append(f"Aucune image vérifiable trouvée pour « {query} ».")
    return found, notes


def picture_block(found, notes, web_off=False):
    honest = "Ne remplace pas la photo par un dessin SVG ou un tableau de ton invention, et ne promets pas de le faire. "
    if web_off:
        return "PHOTO DEMANDÉE : Internet est coupé pour ce message, rien n'a été cherché. " + honest + "Dis-le, et explique : « Options », sous la zone de texte, puis « Internet » sur « Automatique »."
    if not found:
        return "PHOTO DEMANDÉE : la recherche n'a donné aucune image vérifiable. " + honest + "Dis-le simplement, avec la cause : " + " ".join(notes)[:500]
    return ("PHOTO DEMANDÉE : Atlas a trouvé et affiche sous ta réponse : " + " ; ".join(f"« {p['title']} » ({p['host']})" for p in found) + ". "
            "Annonce-les en une ou deux phrases, avec leur origine. Tu ne les as pas regardées : ne décris pas leur contenu. " + honest)


def picture_state(text, history):
    """« pourquoi ? » après une photo demandée : ce qui a réellement été montré, pour ne rien promettre de faux."""
    rows = history[-10:]
    if references(text) or not any(h.get("role") == "user" and wants_picture(h.get("content", "")) for h in rows):
        return ""
    shown = [p for h in rows for p in (h.get("metadata") or {}).get("pictures") or []]
    return ("ÉTAT DE LA PHOTO DEMANDÉE PLUS HAUT : " + ("affichée, " + " ; ".join(f"« {p['title']} » ({p['host']})" for p in shown[-2:]) + "." if shown else "aucune photo n'a été trouvée ni affichée.")
            + " Un dessin ou un tableau écrit par une IA n'est pas l'original. Donne la vraie raison, sans promettre une copie fidèle.")


# ------------------------------------------------------------------ brochages vérifiés
PINS = re.compile(r"\b(?:pinout\w*|brochages?|broches?|pins?|pinouts?)\b")
BOARD = re.compile(r"\b(?:devkit\w*|nodemcu|carte de developpement|d1 mini|30 broches|38 broches)\b")


@functools.lru_cache(1)
def _tables():
    return json.loads((Path(__file__).parent / "savoir" / "brochages.json").read_text(encoding="utf-8"))


def pin_table(ref):
    """(nom, tableau) d'une référence connue exactement, sinon ("", None). Une autre variante n'est jamais prise à sa place."""
    for name, table in _tables().items():
        if ref and compact(ref) in {compact(x) for x in (name, *table["alias"])}:
            return name, table
    return "", None


def pin_block(text, ref, history=()):
    """Tableau à donner à l'IA quand on parle des broches, ou consigne d'abstention."""
    t = plain(text)
    if not ref or not (PINS.search(t) or not references(text) and any(PINS.search(plain(h.get("content", ""))) for h in history[-10:] if h.get("role") == "user")):
        return ""
    name, table = pin_table(ref)
    if not table:
        return (f"BROCHAGE DE {ref} : Atlas n'a pas de tableau vérifié pour cette référence. Ne donne un numéro de broche que s'il est écrit dans un document fourni ci-dessous, en le citant. "
                "Sinon, dis que tu n'as pas la preuve et conseille la notice du fabricant. Demande la variante exacte si elle compte.")
    return (f"BROCHAGE VÉRIFIÉ du module nu {name} (source : {table['source']} ; notice : {table['notice']}). Recopie ces valeurs, n'en invente aucune. "
            "Une carte de développement a une autre numérotation, et les variantes D, E, S3 ou C3 peuvent différer : dis-le.\n" + " ; ".join(f"{k} = {v}" for k, v in table["broches"].items()))


def _names(text):
    """Noms de signaux comparables d'une broche : « IO23 » et « GPIO23 » se valent, « VDD » et « 3V3 » aussi."""
    t = plain(text).upper().replace("+", "")
    out = {re.sub(r"^(?:GPIO|IO)0*(\d+)$", r"GPIO\1", w) for w in re.findall(r"[A-Z0-9]+", re.sub(r"\b(GPIO|IO) (\d)", r"\1\2", t))}
    if out & {"3V3", "VDD", "3.3V", "VCC", "3V"} or "3.3V" in t or "3.3 V" in t:
        out.add("3V3")
    if out & {"GND", "MASSE", "GROUND"}:
        out.add("GND")
    if out & {"EN", "CHIP", "RESET"}:
        out.add("EN")
    return out


def pin_errors(answer, ref):
    """[(broche, valeur écrite, bonne valeur)] : ce que la réponse affirme contre le tableau vérifié."""
    name, table = pin_table(ref)
    if not table or BOARD.search(plain(answer)):              # une carte complète est numérotée autrement
        return []
    pins, wrong, header = table["broches"], {}, False
    known = set().union(*(_names(v) for v in pins.values()))

    def check(number, said):
        good, names = pins.get(number), _names(said) & known
        if good and names and not names & _names(good):
            wrong[number] = (number, " ".join(said.replace("*", "").split())[:40], good)
    for line in answer.splitlines():
        cells = [c.strip(" *`") for c in line.strip().strip("|").split("|")] if line.strip().startswith("|") else []
        if len(cells) > 1 and not set("".join(cells)) - set("-: "):
            continue
        if len(cells) > 1:
            if re.fullmatch(r"(?:broche|pin)?\s*\d{1,2}", cells[0], re.I):
                if header:
                    check(re.sub(r"\D", "", cells[0]), cells[1])
            else:                                              # « GPIO | Fonction » ne numérote pas des broches
                header = bool(re.search(r"\b(?:broches?|pins?|n|no|numero|#)\b|^#|^n", plain(cells[0]) or cells[0])) and "gpio" not in plain(cells[0])
            continue
        header = False
        for m in re.finditer(r"\b(?:broche|pin)\s*(?:n°\s*)?(\d{1,2})\s*(?:=|:|→|est|\()\s*(?:la |le |l')?([\w./ ]{2,16})", line.replace("*", ""), re.I):
            check(m[1], m[2])
    for signal, number in (("RXD0", "34"), ("TXD0", "35")):
        good = pins.get(number, "")
        gpio = re.search(r"GPIO(\d+)", good)
        for m in re.finditer(signal[:-1] + r"0\b\W{0,8}(?:(?:sur|est|correspond à|broche)\s+)?(?:GPIO|IO)\s?(\d+)", answer, re.I):
            if gpio and m[1] != gpio[1]:
                wrong[signal] = (signal, "GPIO" + m[1], "GPIO" + gpio[1])
    return list(wrong.values())


def pin_correction(answer, ref):
    """Texte ajouté sous une réponse fausse, ou vide. La réponse de l'IA n'est jamais réécrite en cachette."""
    wrong = pin_errors(answer, ref)
    if not wrong:
        return ""
    name, table = pin_table(ref)
    rows = "\n".join(f"- {'Broche ' + n if n.isdigit() else n} : {good}, et non « {said} »" for n, said, good in wrong[:12])
    return f"\n\n**Correction d'Atlas.** Cette réponse contredit le brochage vérifié du module {name} :\n{rows}\n\nSource : {table['source']}. [Notice du fabricant]({table['notice']})."


def to_b64(raw):
    return base64.b64encode(raw).decode()

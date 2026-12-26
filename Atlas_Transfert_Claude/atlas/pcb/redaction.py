"""Demande en français, ou photo de schéma -> description de circuit, écrite par une IA locale puis vérifiée par ``circuit.check``.

L'IA ne touche à aucun fichier de KiCad. Ses erreurs lui sont renvoyées, trois fois au plus. Ce qui reste faux est montré à la personne.
"""
import json
import re

from .circuit import CircuitError, check, dangers, number
from .modeles import MODELES, closest
from .pieces import PIECES

TRIES = 3
NO_MAINS = "Atlas ne relie jamais une carte à la prise de courant : ce circuit attend un bloc d'alimentation du commerce, en basse tension."
FORMAT = """Réponds SEULEMENT avec un objet JSON :
{"nom":"...","description":"...","composants":[{"ref":"R1","type":"resistance","valeur":"330"}],"liaisons":{"GND":["U1.GND","D1.K"]},"courants":{"5V":0.5},"tensions":{"5V":5}}
Règles :
- "type" vient uniquement de la liste donnée. N'invente aucun composant.
- "ref" : R1, C1, D1, Q1, U1, J1, K1, SW1... chaque repère une seule fois.
- "liaisons" : chaque nom de fil donne la liste de TOUTES les broches qu'il relie, écrites REPERE.BROCHE avec les noms de broches donnés.
- La masse s'appelle GND. Une alimentation porte sa tension : 5V, 3V3, 12V.
- Une broche n'est que dans une seule liaison. Une liaison relie au moins deux broches.
- Le circuit est alimenté en continu, 24 V au plus, par un bloc du commerce. Jamais de 230 V, jamais de prise de courant : même si la demande en parle, prévois une entrée 5, 9 ou 12 V.
- Chaque composant a toutes ses broches utiles reliées.
- Ajoute un connecteur pour l'alimentation, une résistance en série avec chaque LED, un condensateur de 100n par puce, une diode sur chaque bobine de relais ou moteur.
- "courants" (en ampères) et "tensions" (en volts) : seulement pour les liaisons d'alimentation et les signaux d'entrée."""


def pins_of(kind):
    p = PIECES[kind]
    return f"{kind} ({p['label']}, repère {p['letter']}) : broches " + (", ".join(dict.fromkeys(x["name"] for x in p["pins"] if x["role"] != "no_connect")) or "aucune")


def example(kinds, text=""):
    m = MODELES[closest(text) or "clignotant"]
    return json.dumps({k: m[k] for k in ("nom", "description", "composants", "liaisons") if k in m} | ({"courants": m["courants"]} if "courants" in m else {}), ensure_ascii=False)


def parts_needed(ask, text):
    """Première question, courte : quels composants ? Les petites IA se trompent moins avec une courte liste."""
    listing = "\n".join(f"{k} : {p['label']}" for k, p in PIECES.items())
    data = ask("Tu es électronicien. Choisis les composants nécessaires au circuit demandé, seulement dans cette liste :\n" + listing
               + '\nRéponds SEULEMENT en JSON : {"possible":true,"types":["resistance","led"],"manque":""}. '
               '"manque" : un composant indispensable absent de la liste, sinon vide.', text, 500) or {}
    kinds = [k for k in data.get("types") or [] if k in PIECES]
    lack = " ".join(str(data.get("manque") or "").split())[:200]
    base = ["resistance", "condensateur", "condensateur_polarise", "bornier_2"] + [c["type"] for c in MODELES[closest(text)]["composants"]] if closest(text) else \
        ["resistance", "condensateur", "condensateur_polarise", "led", "diode", "bornier_2", "connecteur_3"]
    return list(dict.fromkeys(kinds + base))[:24], lack


def _loop(ask, system, first, say, problems=(), base=None):
    """Demande, vérifie, renvoie les erreurs. Rend (circuit brut, problèmes restants)."""
    best, left, question = None, list(problems), first
    for turn in range(TRIES):
        say("Atlas dessine le circuit…" if not turn else f"Atlas corrige le circuit ({turn + 1}/{TRIES})…")
        data = ask(system, question, 2600)
        if data is None:
            break
        if base and data.get("convient") is True and not data.get("composants"):
            return base, []
        raw = tidy(data)
        try:
            check(raw)
            return raw, []
        except CircuitError as exc:
            if best is None or len(exc.problems) <= len(left):
                best, left = raw, exc.problems
            question = (first[:2500] + "\n\nTa réponse précédente :\n" + json.dumps(raw, ensure_ascii=False)[:5000]
                        + "\n\nProblèmes à corriger :\n- " + "\n- ".join(exc.problems[:12]) + "\nRenvoie le circuit complet corrigé.")
    if best is None and base:
        return base, ["Aucune réponse lisible."]
    if best is None:
        raise ValueError("L'IA n'a pas réussi à décrire ce circuit. Reformule plus simplement, ou pars d'un circuit modèle.")
    return best, left


def tidy(data):
    """Ne garde que les champs connus, en texte simple. Les broches restent écrites « U1.GND »."""
    rows = [{"ref": str(c.get("ref", ""))[:8].strip().upper(), "type": str(c.get("type", ""))[:40].strip(), "valeur": str(c.get("valeur") or "")[:40]}
            for c in (data.get("composants") if isinstance(data.get("composants"), list) else [])[:100] if isinstance(c, dict)]
    nets = {}
    for name, ends in list((data.get("liaisons") if isinstance(data.get("liaisons"), dict) else {}).items())[:200]:
        ends = ends if isinstance(ends, list) else re.split(r"[,;\s]+", str(ends))
        nets[str(name).strip()[:24]] = [str(e).strip()[:30] for e in ends if str(e).strip()][:80]
    out = {"nom": " ".join(str(data.get("nom") or "Mon circuit").split())[:60], "description": " ".join(str(data.get("description") or "").split())[:600],
           "composants": rows, "liaisons": nets}
    for key in ("courants", "tensions"):
        values = {}
        for k, v in (data.get(key).items() if isinstance(data.get(key), dict) else ()):
            try:
                values[str(k)[:24]] = float(str(v).replace(",", "."))
            except ValueError:
                pass
        out[key] = values
    return out


def from_text(ask, text, say):
    """(circuit, problèmes, composant manquant, note). Une demande proche d'un circuit modèle part de lui : il est déjà vérifié."""
    kinds, lack = parts_needed(ask, text)
    key = closest(text, sure=True)
    if key:
        base = tidy({k: v for k, v in MODELES[key].items() if k != "mots"})
        named = f"Atlas est parti du circuit modèle « {base['nom']} »"
        system = ("Tu es un électronicien prudent. On te donne un circuit de départ, déjà vérifié, et une demande.\n"
                  'Si le circuit de départ répond déjà à la demande, réponds seulement {"convient":true}.\n'
                  "Sinon, garde ce qui est correct et change ou ajoute le strict nécessaire.\n" + FORMAT
                  + "\nComposants possibles et leurs broches :\n" + "\n".join(map(pins_of, kinds)))
        raw, left = _loop(ask, system, "Circuit de départ :\n" + json.dumps(base, ensure_ascii=False) + "\n\nDemande : " + text, say, base=base)
        if left:
            return base, [], lack, named + ", mais ton IA n'a pas réussi à l'adapter à ta demande. Le voici tel quel : corrige-le, ou demande un changement à la fois."
        return raw, [], lack, named + (", qui semble déjà répondre à ta demande. Vérifie-le." if raw == base else " et l'a adapté. Vérifie ce qui a changé.")
    system = "Tu es un électronicien prudent. Tu décris un circuit simple et complet.\n" + FORMAT + "\nComposants possibles et leurs broches :\n" + "\n".join(map(pins_of, kinds)) \
             + "\nExemple d'un circuit correct :\n" + example(kinds, text)
    raw, left = _loop(ask, system, "Circuit demandé : " + text, say)
    return raw, left, lack, NO_MAINS if "secteur" in dangers(text) else ""


def change(ask, raw, text, say):
    """Modifie un circuit existant selon une demande."""
    kinds, lack = parts_needed(ask, text)
    kinds = list(dict.fromkeys([c["type"] for c in raw["composants"] if c["type"] in PIECES] + kinds))[:28]
    system = "Tu es un électronicien prudent. Tu modifies un circuit existant sans toucher au reste.\n" + FORMAT + "\nComposants possibles et leurs broches :\n" + "\n".join(map(pins_of, kinds))
    new, left = _loop(ask, system, "Circuit actuel :\n" + json.dumps(raw, ensure_ascii=False)[:6000] + "\n\nModification demandée : " + text, say)
    return new, left, lack


COLORS = re.compile(r"(?i)\bled\b|rouge|vert|bleu|jaune|blanc|orange|red|green|blue|yellow|white")
NAMES = {"555": "ne555", "7805": "regulateur_5v", "7809": "regulateur_9v", "7812": "regulateur_12v", "1117": "regulateur_3v3", "317": "regulateur_reglable", "358": "ampli_op", "393": "comparateur",
         "esp32c3": "esp32c3", "esp32": "esp32", "nano": "arduino_nano", "pico": "raspberry_pico", "328": "atmega328p", "tiny85": "attiny85", "dht": "dht11", "18b20": "ds18b20", "595": "registre_595",
         "23017": "expandeur_i2c", "l293": "pont_h", "2003": "uln2003", "485": "rs485", "817": "optocoupleur", "ldr": "photoresistance", "1n4148": "diode_signal", "1n581": "diode_schottky"}


def kind_of(ref, value, pins=0):
    """Type d'un composant lu sur une image, d'après son repère et sa valeur. Un inconnu garde le texte lu, pour que la personne choisisse."""
    letter, plain = re.match(r"[A-Z]*", ref)[0], re.sub(r"[\s\-_]", "", value.lower())
    named = next((k for word, k in NAMES.items() if word in plain and (letter in ("U", "A", "IC", "D", "") or k == "photoresistance")), None)
    if named:
        return named
    if letter == "D":
        return "led" if COLORS.search(value) else "diode"
    if letter == "C":
        return "condensateur_polarise" if (number(value) or 0) >= 1e-6 else "condensateur"
    if letter == "Q":
        return "mosfet_n" if re.search(r"irl|irf|2n7000|bss|mos", plain) else "transistor_pnp" if "pnp" in plain or "557" in plain else "transistor_npn"
    if letter in ("J", "P", "X", "CN"):
        sizes = [n for n in (2, 3, 4, 5, 6, 8, 10) if n >= max(pins, 2)]
        return ("bornier_2" if max(pins, 2) == 2 else f"connecteur_{sizes[0]}") if sizes else value
    return {"R": "resistance", "L": "inductance", "RV": "potentiometre", "SW": "bouton", "S": "bouton", "K": "relais", "F": "fusible", "Y": "quartz", "BZ": "buzzer"}.get(letter, value or ref)


def from_image(look, text, say, read=""):
    """Une IA qui voit recopie un schéma, en deux questions courtes : les composants, puis le fil de chaque broche. C'est un brouillon à relire.

    Demander tout d'un coup faisait inventer des résistances sans fin à une petite IA. Ici, la liste des broches à remplir est fixée par Atlas.
    ``read`` : texte déjà lu sur l'image par la reconnaissance de caractères, s'il y en a."""
    say("Une IA qui voit cherche les composants…")
    aim = (" La personne précise : " + text) if text else ""
    marks = list(dict.fromkeys(re.findall(r"\b(?:RV|SW|BZ|R|C|D|Q|U|J|K|L|F|Y|P|X)\d{1,2}\b", read)))[:40]
    seen = look("Tu regardes un schéma électronique. Relève TOUS les composants dont le repère est écrit sur l'image : une lettre et un numéro. Balaye l'image de gauche à droite, famille par famille : "
                "résistances (R), condensateurs (C), diodes et LED (D), transistors (Q), puces (U), connecteurs (J), boutons (SW), relais (K). À côté de chaque repère, relève la valeur ou le nom écrit. "
                "N'invente aucun repère et n'écris chaque repère qu'une fois. Réponds SEULEMENT avec un objet JSON : {\"composants\":{ repère : valeur écrite, ... }}",
                "Quels composants vois-tu sur cette image ?" + (" Repères déjà lus : " + ", ".join(marks) + "." if marks else "") + aim, 700) or {}
    found = seen.get("composants") if isinstance(seen.get("composants"), dict) else {}
    rows = []
    for ref, value in list(found.items())[:40]:
        ref, value = re.sub(r"\W", "", str(ref)).upper()[:8], " ".join(str(value or "").split())[:40]
        many = re.search(r"(\d+)\s*(?:broches|pins|bornes|points)", value)
        if re.fullmatch(r"[A-Z]{1,3}\d{1,3}", ref):
            rows.append({"ref": ref, "type": kind_of(ref, value, int(many[1]) if many else 0), "valeur": value})
    if not rows:
        raise ValueError("L'IA n'a reconnu aucun composant sur cette image. Essaie une photo plus nette, bien droite, ou décris le circuit avec des mots.")
    say("Une IA qui voit suit les fils…")
    nets = {}
    for start in range(0, len(rows), 6):                          # quelques composants à la fois : une réponse courte reste juste
        pins = [f"{c['ref']}.{n}" for c in rows[start:start + 6] if c["type"] in PIECES
                for n in dict.fromkeys(x["name"] for x in PIECES[c["type"]]["pins"] if x["role"] != "no_connect")][:60]
        if not pins:
            continue
        answer = look("Tu regardes un schéma électronique. Pour chaque broche donnée, écris le nom du fil où elle est branchée : l'étiquette écrite au bout du trait (GND, 5V, SIGNAL...), "
                      "ou N1, N2, N3... si le fil n'a pas de nom. Deux broches reliées par un trait ont le même nom. Laisse vide une broche que tu ne vois pas. "
                      "Fils déjà nommés : " + (", ".join(nets) or "aucun") + ". Réponds SEULEMENT en complétant ce JSON, sans ajouter de ligne.",
                      json.dumps(dict.fromkeys(pins, ""), ensure_ascii=False) + aim, 60 + 16 * len(pins)) or {}
        for pin in pins:
            name = re.sub(r"[^\w+\-]", "", str(answer.get(pin) or "")).upper()[:24]
            if name:
                nets.setdefault("GND" if name in ("GROUND", "MASSE", "VSS", "0V") else name, []).append(pin)
    raw = tidy({"nom": "Circuit lu sur une image", "composants": rows, "liaisons": nets})
    try:
        check(raw)
        return raw, []
    except CircuitError as exc:
        return raw, exc.problems


VERB = r"(?:cr[ée]{1,2}\w*|fai[st]\w*|fabriqu\w+|con[çc]o\w+|dessin\w+|g[ée]n[èée]r\w+|réalis\w+|realis\w+|prépar\w+|convert\w+|transform\w+|rout\w+|reprodui\w+|recopi\w+)"
THING = r"(?:pcb|circuits? imprim[ée]s?|gerbers?|sch[ée]mas? (?:de |d')?(?:pistes?|[ée]lectroniques?|[ée]lectriques?|kicad|du circuit)|cartes? [ée]lectroniques?|typons?)"
WANTS = re.compile(rf"(?i)\b{VERB}\b[^.?!\n]{{0,60}}\b{THING}\b")
ASKS = re.compile(r"(?i)^\s*(?:comment|pourquoi|c'est quoi|qu'est[- ]ce|quel(?:le)?s?\b|est[- ]ce que|explique|combien|résume)|\bcode\b|\bprogramme\b")


CHAT_ANSWER = ("Je peux le faire dans l'**Atelier PCB** : schéma, carte, simulation et fichiers Gerber pour le fabricant. "
               "Appuie sur le bouton ci-dessous : je prépare le circuit, puis tu le relis avant de fabriquer quoi que ce soit.")


def wants(text):
    """La personne demande de fabriquer un schéma ou une carte, et pas seulement une explication."""
    return bool(WANTS.search(text)) and not ASKS.search(text)

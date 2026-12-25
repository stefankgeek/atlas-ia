"""Demande en français, ou photo de schéma -> description de circuit, écrite par une IA locale puis vérifiée par ``circuit.check``.

L'IA ne touche à aucun fichier de KiCad. Ses erreurs lui sont renvoyées, trois fois au plus. Ce qui reste faux est montré à la personne.
"""
import json
import re

from .circuit import CircuitError, check
from .modeles import MODELES, closest
from .pieces import PIECES

TRIES = 3
FORMAT = """Réponds SEULEMENT avec un objet JSON :
{"nom":"...","description":"...","composants":[{"ref":"R1","type":"resistance","valeur":"330"}],"liaisons":{"GND":["U1.GND","D1.K"]},"courants":{"5V":0.5},"tensions":{"5V":5}}
Règles :
- "type" vient uniquement de la liste donnée. N'invente aucun composant.
- "ref" : R1, C1, D1, Q1, U1, J1, K1, SW1... chaque repère une seule fois.
- "liaisons" : chaque nom de fil donne la liste de TOUTES les broches qu'il relie, écrites REPERE.BROCHE avec les noms de broches donnés.
- La masse s'appelle GND. Une alimentation porte sa tension : 5V, 3V3, 12V.
- Une broche n'est que dans une seule liaison. Une liaison relie au moins deux broches.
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
    return raw, left, lack, ""


def change(ask, raw, text, say):
    """Modifie un circuit existant selon une demande."""
    kinds, lack = parts_needed(ask, text)
    kinds = list(dict.fromkeys([c["type"] for c in raw["composants"] if c["type"] in PIECES] + kinds))[:28]
    system = "Tu es un électronicien prudent. Tu modifies un circuit existant sans toucher au reste.\n" + FORMAT + "\nComposants possibles et leurs broches :\n" + "\n".join(map(pins_of, kinds))
    new, left = _loop(ask, system, "Circuit actuel :\n" + json.dumps(raw, ensure_ascii=False)[:6000] + "\n\nModification demandée : " + text, say)
    return new, left, lack


def from_image(look, ask, text, say):
    """Une IA qui voit recopie le schéma, puis l'IA habituelle corrige la forme. Le résultat reste un brouillon à relire."""
    say("Une IA qui voit lit ton image…")
    listing = "\n".join(f"{k} : {p['label']}" for k, p in PIECES.items())
    seen = look("Tu regardes la photo d'un schéma électronique ou d'une carte. Recopie ce que tu vois : chaque composant avec son repère et sa valeur, puis chaque fil avec les broches qu'il relie. "
                "N'invente rien : laisse de côté ce que tu ne vois pas.\n" + FORMAT + "\nTypes possibles :\n" + listing, text or "Recopie ce schéma.", 2600)
    if not seen or not seen.get("composants"):
        raise ValueError("L'IA n'a reconnu aucun composant sur cette image. Essaie une photo plus nette, bien droite, ou décris le circuit avec des mots.")
    raw = tidy(seen)
    try:
        check(raw)
        return raw, [], ""
    except CircuitError as exc:
        problems = exc.problems
    kinds = list(dict.fromkeys(c["type"] for c in raw["composants"] if c["type"] in PIECES))
    system = "Tu corriges la description d'un circuit lue sur une photo. N'ajoute aucun composant et ne devine aucune liaison : corrige seulement l'écriture.\n" + FORMAT \
             + "\nComposants et broches :\n" + "\n".join(map(pins_of, kinds))
    question = "Description lue :\n" + json.dumps(raw, ensure_ascii=False)[:6000] + "\n\nProblèmes :\n- " + "\n- ".join(problems[:12])
    say("Atlas remet la description en ordre…")
    fixed = ask(system, question, 2600)
    if fixed:
        fixed = tidy(fixed)
        try:
            check(fixed)
            return fixed, [], ""
        except CircuitError as exc:
            if len(exc.problems) < len(problems):
                raw, problems = fixed, exc.problems
    return raw, problems, ""


VERB = r"(?:cr[ée]{1,2}\w*|fai[st]\w*|fabriqu\w+|con[çc]o\w+|dessin\w+|g[ée]n[èée]r\w+|réalis\w+|realis\w+|prépar\w+|convert\w+|transform\w+|rout\w+|reprodui\w+|recopi\w+)"
THING = r"(?:pcb|circuits? imprim[ée]s?|gerbers?|sch[ée]mas? (?:de |d')?(?:pistes?|[ée]lectroniques?|[ée]lectriques?|kicad|du circuit)|cartes? [ée]lectroniques?|typons?)"
WANTS = re.compile(rf"(?i)\b{VERB}\b[^.?!\n]{{0,60}}\b{THING}\b")
ASKS = re.compile(r"(?i)^\s*(?:comment|pourquoi|c'est quoi|qu'est[- ]ce|quel(?:le)?s?\b|est[- ]ce que|explique|combien|résume)|\bcode\b|\bprogramme\b")


CHAT_ANSWER = ("Je peux le faire dans l'**Atelier PCB** : schéma, carte, simulation et fichiers Gerber pour le fabricant. "
               "Appuie sur le bouton ci-dessous : je prépare le circuit, puis tu le relis avant de fabriquer quoi que ce soit.")


def wants(text):
    """La personne demande de fabriquer un schéma ou une carte, et pas seulement une explication."""
    return bool(WANTS.search(text)) and not ASKS.search(text)

"""Description d'un circuit : vérifiée ici avant que KiCad ne dessine quoi que ce soit.

    {"nom": "Clignotant", "composants": [{"ref": "R1", "type": "resistance", "valeur": "330"}],
     "liaisons": {"GND": ["U1.GND", "D1.K"]}, "courants": {"VIN": 1.5}, "tensions": {"VCC": 5}}

Une erreur bloque la fabrication. Une remarque prévient, et laisse la personne décider.
"""
import re

from .cartes import BOARDS, ESP, INPUT_ONLY
from .limites import MAINS, dangerous
from .bibliotheque import RANGE, WARNING
from .pieces import LOW_VOLTAGE, PIECES, decoupled, find_pins

MAX_PARTS, MAX_NETS = 80, 150
REF = re.compile(r"[A-Z]{1,3}[0-9]{1,3}")
NET = re.compile(r"[A-Za-z0-9_+\-./]{1,24}")
GROUND = re.compile(r"(?i)^(gnd|masse|0v|vss)$")
VOLTS = re.compile(r"(?i)^\+?(\d{1,3})(?:[.,v](\d{1,2}))?v?$")
LITHIUM = re.compile(r"(?i)\bli-?(?:ion|po|fepo4)\b|\blithium\b|\b(?:18650|21700|tp4056)\b|\bbatteries? (?:au )?li\b|\blipo\b")
DANGERS = {
    "secteur": "Ce circuit parle du 230 V. Le secteur peut tuer et mettre le feu. Atlas ne vérifie ni les distances d'isolement, ni les fusibles, ni les normes. "
               "Utilise un bloc d'alimentation du commerce en basse tension, ou fais vérifier la carte par un électricien ou un électronicien.",
    "lithium": "Ce circuit parle d'une batterie au lithium. Mal chargée, percée ou en court-circuit, elle peut prendre feu. Utilise une batterie avec protection intégrée et un "
               "module de charge du commerce, et ne la laisse pas charger sans surveillance.",
}
UNITS = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "m": 1e-3, "": 1, "r": 1, "k": 1e3, "K": 1e3, "M": 1e6, "meg": 1e6, "G": 1e9}


class CircuitError(ValueError):
    """Description inutilisable. ``problems`` : la liste complète, renvoyée aussi à l'IA pour qu'elle se corrige."""

    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__(" ".join(self.problems[:6]))


def number(text):
    """« 4k7 », « 100n », « 2,2 uF », « 330 Ω » -> valeur en unité de base. None si illisible."""
    s = str(text).strip().replace(",", ".").replace(" ", "")
    s = re.sub(r"(?i)(?:ohms?|Ω|Ω)$", "", s)
    s = re.sub(r"(?<=[pnuµμmkM\d])[FHVA](?:DC)?$", "", s)
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(meg|[pnuµμmrkKRMG]?)(\d*)", s)
    if not m or ("." in m[1] and m[3]):
        return None
    unit = "r" if m[2] == "R" else m[2]
    return float(m[1] + ("." + m[3] if m[3] else "")) * UNITS[unit]


def net_volts(name):
    """Tension annoncée par le nom d'une liaison : « 5V », « +3V3 », « 12V ». None sinon."""
    m = VOLTS.match(name)
    return float(m[1] + "." + (m[2] or "0")) if m and re.search(r"(?i)v|\+", name) else None


def dangers(*texts):
    text = " ".join(str(t) for t in texts)
    return [k for k, pattern in (("secteur", MAINS), ("lithium", LITHIUM)) if pattern.search(text)]


def _parts(data, wrong):
    rows, seen = [], set()
    parts = data.get("composants")
    if not isinstance(parts, list) or not parts:
        raise CircuitError(["Il n'y a aucun composant."])
    if len(parts) > MAX_PARTS:
        raise CircuitError([f"Trop de composants : {MAX_PARTS} au maximum."])
    for row in parts:
        if not isinstance(row, dict):
            wrong.append("Un composant est mal écrit.")
            continue
        ref, kind = str(row.get("ref", "")).strip().upper(), str(row.get("type", "")).strip()
        kind = kind if kind.startswith("kicad:") else kind.lower()
        if not REF.fullmatch(ref):
            wrong.append(f"« {ref[:12]} » n'est pas un repère valable : écris par exemple R1, C2 ou U1.")
        elif ref in seen:
            wrong.append(f"Le repère {ref} sert deux fois.")
        elif kind not in PIECES:
            wrong.append(f"{ref} : Atlas ne connaît pas le composant « {kind.split(':')[-1][:40]} ».")
        else:
            value = " ".join(str(row.get("valeur") or PIECES[kind]["value"]).split())[:40]
            if PIECES[kind]["sim"] in ("R", "C", "L", "POT") and number(value) in (None, 0):
                wrong.append(f"{ref} : la valeur « {value} » est illisible. Écris par exemple 330, 4k7 ou 100n.")
            seen.add(ref)
            rows.append({"ref": ref, "type": kind, "valeur": value})
    return rows


def check(data):
    """Circuit nettoyé : composants, liaisons par numéros de broche, remarques et dangers. Lève CircuitError si c'est inutilisable."""
    if not isinstance(data, dict):
        raise CircuitError(["La description du circuit est illisible."])
    wrong, notes = [], []
    parts = _parts(data, wrong)
    by_ref = {p["ref"]: p for p in parts}
    raw = data.get("liaisons")
    if not isinstance(raw, dict) or len(raw) > MAX_NETS:
        raise CircuitError(wrong + ["Les liaisons sont absentes ou trop nombreuses."])
    nets, owner = {}, {}
    for name, ends in raw.items():
        name = re.sub(r"\s+", "_", str(name).strip())
        name = "GND" if GROUND.match(name) else name
        if not NET.fullmatch(name):
            wrong.append(f"« {name[:24]} » n'est pas un nom de liaison valable : lettres, chiffres, + et _ seulement.")
            continue
        if not isinstance(ends, list):
            wrong.append(f"La liaison {name} est mal écrite.")
            continue
        for end in ends:
            ref, _, pin = str(end).strip().partition(".")
            ref = ref.upper()
            if ref not in by_ref:
                if not any(ref and w.startswith(ref + " ") for w in wrong):
                    wrong.append(f"{name} : le composant {ref[:12]} n'existe pas.")
                continue
            piece = PIECES[by_ref[ref]["type"]]
            found = find_pins(piece, pin)
            if not found:
                names = ", ".join(dict.fromkeys(p["name"] for p in piece["pins"]))
                wrong.append(f"{name} : {ref} n'a pas de broche « {pin[:20]} ». Broches possibles : {names}.")
            for num in found:
                before = owner.get((ref, num))
                if before and before != name:
                    wrong.append(f"La broche {ref}.{pin} est reliée à la fois à {before} et à {name}.")
                elif not before:
                    owner[ref, num] = name
                    nets.setdefault(name, []).append([ref, num])
    for name, ends in nets.items():
        if len({r for r, _ in ends}) < 2 and len(ends) < 2:
            wrong.append(f"La liaison {name} ne va qu'à un seul endroit ({ends[0][0]}).")
    if "GND" not in nets and not wrong:
        wrong.append("Il manque la masse : une liaison doit s'appeler GND.")
    for p in parts:
        piece = PIECES[p["type"]]
        used = {num: owner.get((p["ref"], num)) for num in (x["num"] for x in piece["pins"])}
        if piece["pins"] and not any(used.values()):
            wrong.append(f"{p['ref']} n'est relié à rien.")
            continue
        for pin in piece["pins"]:
            twins = [used[x["num"]] for x in piece["pins"] if x["name"] == pin["name"]]
            if used[pin["num"]] or (pin["role"] != "power_in" and any(twins)):
                continue
            if pin["role"] == "power_in" and "fournit" not in BOARDS.get(p["type"], {}):
                wrong.append(f"{p['ref']} ({piece['label']}) : la broche d'alimentation {pin['name']} n'est pas reliée.")
            elif pin["role"] == "input" and p["type"] not in BOARDS:
                notes.append(f"{p['ref']} : l'entrée {pin['name']} n'est reliée à rien. Une entrée en l'air peut réagir au hasard.")
        if len(piece["pins"]) == 2 and len(set(used.values())) == 1:
            wrong.append(f"{p['ref']} a ses deux broches sur la même liaison : il est court-circuité.")
    known = {**{n: v for n in nets if (v := net_volts(n))}, **_numbers(data.get("tensions"), nets, 1e6)}
    wrong += dangerous(parts, nets, owner, known, _numbers(data.get("courants"), nets, 1e4))
    wrong += _too_high(parts, owner, known)
    if wrong:
        raise CircuitError(dict.fromkeys(wrong))
    notes += _advice(parts, nets, owner)
    amps, volts = _numbers(data.get("courants"), nets, 20), _numbers(data.get("tensions"), nets, 60)
    name = " ".join(str(data.get("nom") or "Mon circuit").split())[:60]
    about = " ".join(str(data.get("description") or "").split())[:600]
    return {"nom": name, "description": about, "composants": parts, "liaisons": nets, "courants": amps, "tensions": volts, "remarques": list(dict.fromkeys(notes)),
            "dangers": dangers(name, about, *(p["valeur"] for p in parts), *nets)}


def _numbers(rows, nets, limit):
    out = {}
    for k, v in (rows.items() if isinstance(rows, dict) else ()):
        try:
            v = float(str(v).replace(",", "."))
        except ValueError:
            continue
        if k in nets and 0 < v <= limit:
            out[k] = v
    return out


def _too_high(parts, owner, known):
    """Composant de KiCad alimenté au-dessus de toutes les tensions citées dans sa description. Un régulateur est laissé de côté : sa description parle aussi de sa sortie."""
    for p in parts:
        piece = PIECES[p["type"]]
        most = max((float(m[2]) for m in RANGE.finditer(piece.get("about", ""))), default=0)
        if not most or piece["symbol"].startswith(("Regulator", "Converter", "Reference", "Battery")):
            continue
        for pin in piece["pins"]:
            net = owner.get((p["ref"], pin["num"]))
            if pin["role"] == "power_in" and net != "GND" and known.get(net, 0) > most * 1.05:
                yield f"{p['ref']} ({piece['label']}) : sa broche {pin['name']} reçoit {known[net]:g} V, alors que KiCad annonce {most:g} V au plus pour ce composant."


STRAPS = {"esp32": {"IO12": "S'il est à 1 à l'allumage, le module ne démarre pas. Prends plutôt IO16 à IO33.", "IO2": "Il doit rester libre ou à 0 pendant la programmation. Prends plutôt IO16 à IO33."},
          "esp32c3": {"IO9": "À 0 à l'allumage, il attend un programme. Garde-le pour le bouton BOOT."},
          "esp32s3": {"IO46": "Laisse-le libre.", "IO45": "Il choisit la tension de la mémoire. Laisse-le libre."}}


def _advice(parts, nets, owner):
    """Oublis fréquents qui n'empêchent pas la fabrication."""
    kind = {p["ref"]: p["type"] for p in parts}
    around = lambda net, *types: [r for r, _ in nets.get(net, []) if kind[r] in types]
    pin = lambda ref, name: next((owner.get((ref, x["num"])) for x in PIECES[kind[ref]]["pins"] if x["name"] == name), None)
    out = []
    for p in parts:
        ref, k = p["ref"], p["type"]
        if k == "led":
            ends = [pin(ref, "A"), pin(ref, "K")]
            if not any(n and n != "GND" and net_volts(n) is None and around(n, "resistance", "potentiometre") for n in ends):
                out.append(f"{ref} : cette LED semble ne pas avoir de résistance en série. Sans elle, elle peut griller.")
        if k in ("relais", "inductance"):
            coil = [pin(ref, "BOBINE1"), pin(ref, "BOBINE2")] if k == "relais" else []
            if coil and not any(kind[r].startswith("diode") for n in coil if n and n != "GND" for r, _ in nets[n]):
                out.append(f"{ref} : ajoute une diode en parallèle de la bobine (cathode côté +), sinon la coupure peut détruire le transistor.")
        if k == "usb_c" and not all(pin(ref, c) and around(pin(ref, c), "resistance") for c in ("CC1", "CC2")):
            out.append(f"{ref} : relie CC1 et CC2 à GND, chacune par une résistance de 5,1 kΩ. Sinon beaucoup de chargeurs ne donnent rien.")
        if k in LOW_VOLTAGE:
            supply = pin(ref, "VDD") or pin(ref, "3V3")
            if supply is None:
                out.append(f"{ref} : alimente ce module en 3,3 V, jamais en 5 V.")
        if k in ESP:
            start = pin(ref, "EN")
            if not start or not around(start, "resistance"):
                out.append(f"{ref} : relie EN à 3V3 par une résistance de 10k. Sans elle, le module peut ne pas démarrer.")
            for name, why in STRAPS.get(k, {}).items():
                net = pin(ref, name)
                if net and net not in ("GND",) and around(net, "led", "relais", "transistor_npn", "mosfet_n", "resistance", "mosfet_n_petit") and not around(net, "bouton"):
                    out.append(f"{ref} : {name} décide du démarrage. {why}")
        if PIECES[k].get("kicad"):
            out.append(f"{ref} ({PIECES[k]['label']}) {WARNING}")
        if decoupled(k):
            supply = next((owner.get((ref, x["num"])) for x in PIECES[k]["pins"] if x["role"] == "power_in" and owner.get((ref, x["num"])) not in (None, "GND")), None)
            if supply and not around(supply, "condensateur"):
                out.append(f"{ref} : ajoute un condensateur de 100n entre {supply} et GND, au plus près de la puce.")
        if k.startswith("mosfet_n") and pin(ref, "G") and not around(pin(ref, "G"), "resistance"):
            out.append(f"{ref} : une résistance de 10k entre la grille et GND évite un allumage au hasard au démarrage.")
    return out


def neighbours(circuit):
    """[(condensateur, puce, liaison)] : chaque puce garde un petit condensateur tout près de sa broche d'alimentation."""
    kind = {p["ref"]: p["type"] for p in circuit["composants"]}
    owner = {(r, n): net for net, ends in circuit["liaisons"].items() for r, n in ends}
    small = sorted((p for p in circuit["composants"] if p["type"] == "condensateur"), key=lambda p: abs((number(p["valeur"]) or 0) - 1e-7))
    caps = [(p["ref"], {owner.get((p["ref"], "1")), owner.get((p["ref"], "2"))}) for p in small]
    big = [(p["ref"], {owner.get((p["ref"], "1")), owner.get((p["ref"], "2"))}) for p in circuit["composants"] if p["type"] == "condensateur_polarise"]
    out, used = [], set()
    for ref, k in kind.items():
        if not decoupled(k) and not k.startswith("regulateur"):
            continue
        for net in dict.fromkeys(owner.get((ref, x["num"])) for x in PIECES[k]["pins"] if x["role"] in ("power_in", "power_out")):
            found = next((c for c, ends in caps + (big if k.startswith("regulateur") else []) if net not in (None, "GND") and ends == {net, "GND"} and c not in used), None)
            if found:
                used.add(found)
                out.append((found, ref, net))
    return out


def bom(circuit):
    """Liste des composants à acheter, regroupés."""
    rows = {}
    for p in circuit["composants"]:
        piece = PIECES[p["type"]]
        rows.setdefault((p["type"], p["valeur"]), {"nom": piece["label"], "type": p["type"], "valeur": p["valeur"], "refs": [], "empreinte": piece["footprint"].split(":")[1]})["refs"].append(p["ref"])
    return [{**r, "nombre": len(r["refs"])} for r in rows.values()]


def track_width(amps, rise=10, copper=0.035):
    """Largeur de piste extérieure en mm (IPC-2221) pour ce courant, avec 10 °C d'échauffement et 35 µm de cuivre."""
    area = (amps / (0.048 * rise ** 0.44)) ** (1 / 0.725) if amps > 0 else 0            # en mil²
    return area * 0.00064516 / copper

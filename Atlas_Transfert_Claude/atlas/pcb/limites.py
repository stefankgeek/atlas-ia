"""Contrôles de sécurité électrique (v0.47.2). Ils ne dépendent d'aucune IA : une erreur ici bloque la carte et ses fichiers Gerber.

- rien de relié à une prise de courant, sauf les contacts d'un relais, un fusible et des borniers, avec l'accord écrit de la personne ;
- aucune puce alimentée au-dessus de ce que sa fiche permet ;
- aucun régulateur chargé au-delà de son courant ;
- aucun composant relié d'un seul côté.
Valeurs des fiches : ST L78, AMS1117, TI LM317, NE555, LM358, LM393, SN74HC595 et L293D, Microchip MCP23017 et ATmega328P, Espressif ESP32 et ESP32-C3, Maxim DS18B20.
"""
import re

from .cartes import BOARDS, INPUT_ONLY
from .pieces import PIECES

SAFE = 60                                             # volts continus : au-delà, une carte d'amateur devient dangereuse
MAINS = re.compile(r"(?i)\b(?:2[23]0|240|1[12]0)\s*v(?:olts?|ac|~)?\b|\bsecteur\b|\bprise murale\b|\bcourant alternatif\b|\bmains\b|\bphase et neutre\b")
SUPPLY_MAX = {"regulateur_5v": 35, "regulateur_9v": 35, "regulateur_12v": 35, "regulateur_3v3": 15, "regulateur_reglable": 40, "ne555": 16, "ampli_op": 32, "comparateur": 36, "registre_595": 6,
              "expandeur_i2c": 5.5, "pont_h": 36, "rs485": 5.5, "dht11": 5.5, "ds18b20": 5.5, "led_adressable": 5.5, **{k: b["limite"] for k, b in BOARDS.items() if "fournit" not in b}}
PIN_MAX = {("arduino_nano", "5V"): 5.5, ("arduino_nano", "3V3"): 3.6, ("arduino_nano", "VIN"): 12, ("arduino_uno", "+5V"): 5.5, ("arduino_uno", "3V3"): 3.6, ("arduino_uno", "VIN"): 12, ("raspberry_pi", "5V"): 5.25, ("raspberry_pi", "3V3"): 3.6,
           ("raspberry_pico_w", "VSYS"): 5.5, ("raspberry_pico_w", "VBUS"): 5.5, ("raspberry_pico_w", "3V3"): 3.6, ("raspberry_pico", "VSYS"): 5.5, ("raspberry_pico", "VBUS"): 5.5, ("raspberry_pico", "3V3"): 3.6,
           ("pont_h", "VCC1"): 7, ("usb_c", "VBUS"): 5.5}
REGULATOR_AMPS = {"regulateur_5v": 1.5, "regulateur_9v": 1.5, "regulateur_12v": 1.5, "regulateur_3v3": 0.8, "regulateur_reglable": 1.5}
MAINS_OK = {"fusible", "relais", "bornier_2", "bornier_3"}
WHOLE = {"transistor_npn", "transistor_pnp", "darlington_npn", "mosfet_n", "mosfet_n_petit", "mosfet_p"} | {k for k, p in PIECES.items() if len(p["pins"]) == 2 and not p["edge"]}
ADAPTER = "Prends un bloc d'alimentation du commerce, qui donne 5, 9 ou 12 V, et branche la carte dessus."


def amount(value):
    return f"{value:g}".replace(".", ",")


def potentials(parts, nets, owner, known):
    """Tension de chaque liaison, quand elle est connue. Un fusible, une diode, une bobine ou un interrupteur la laisse passer."""
    out = dict(known)
    for _ in range(len(parts)):
        before = len(out)
        for p in parts:
            pins = {"fusible": ("1", "2"), "inductance": ("1", "2"), "diode": ("2", "1"), "diode_schottky": ("2", "1"), "interrupteur": ("1", "2")}.get(p["type"])
            if not pins:
                continue
            a, b = owner.get((p["ref"], pins[0])), owner.get((p["ref"], pins[1]))
            for x, y in ((a, b),) if p["type"].startswith("diode") else ((a, b), (b, a)):
                if x in out and y and y != "GND" and y not in out:
                    out[y] = out[x]
        if len(out) == before:
            break
    return out


def dangerous(parts, nets, owner, known, amps):
    """Phrases à montrer pour chaque erreur électrique grave. Liste vide : rien trouvé, ce qui ne prouve pas que le circuit est sûr."""
    kind, value, wrong = {p["ref"]: p["type"] for p in parts}, {p["ref"]: p["valeur"] for p in parts}, []
    volts = potentials(parts, nets, owner, known)
    for net, v in volts.items():
        others = sorted({r for r, _ in nets.get(net, []) if kind[r] not in MAINS_OK or (kind[r] == "relais" and any(n in ("2", "5") for x, n in nets[net] if x == r))})
        if v > SAFE and others:
            wrong.append(f"DANGER : {', '.join(others[:4])} : ce fil porte {amount(v)} V. Atlas ne fait pas de carte alimentée au-dessus de {SAFE} V. {ADAPTER}")
    for ref, k in kind.items():
        plug = value[ref] if PIECES[k]["edge"] and MAINS.search(value[ref]) else ""
        near = sorted({r for x, net in owner.items() if x[0] == ref for r, n in nets[net] if r != ref and not (kind[r] in MAINS_OK and not (kind[r] == "relais" and n in ("2", "5")))}) if plug else []
        if plug and (near or any(net == "GND" for x, net in owner.items() if x[0] == ref)):
            wrong.append(f"DANGER : {ref} amène le courant de la prise (« {plug} ») sur la carte. C'est mortel, et les composants brûleraient. {ADAPTER}")
        for pin in PIECES[k]["pins"]:
            net = owner.get((ref, pin["num"]))
            limit = PIN_MAX.get((k, pin["name"])) or (SUPPLY_MAX.get(k) if pin["role"] == "power_in" or (k == "regulateur_reglable" and pin["name"] == "IN") else None)
            if limit and net and net != "GND" and limit < volts.get(net, 0) <= SAFE:
                wrong.append(f"{ref} ({PIECES[k]['label']}) serait détruit : sa broche {pin['name']} reçoit {amount(volts[net])} V et supporte {amount(limit)} V au plus.")
            if k in REGULATOR_AMPS and pin["name"] == "OUT" and amps.get(net, 0) > REGULATOR_AMPS[k]:
                wrong.append(f"{ref} ({PIECES[k]['label']}) ne peut pas fournir {amount(amps[net])} A : sa limite est {amount(REGULATOR_AMPS[k])} A, avec un radiateur. "
                             "Au-delà, prends un module convertisseur du commerce (« buck »).")
        for pin in PIECES[k]["pins"]:
            net = owner.get((ref, pin["num"]))
            if pin["name"] in INPUT_ONLY.get(k, ()) and net:
                reach = {net} | {owner.get((r, "2" if n == "1" else "1")) for r, n in nets[net] if kind[r] == "resistance"} - {None, "GND"} - set(volts)
                driven = sorted({r for x in reach for r, n in nets[x] if kind[r] in ("led", "relais", "buzzer") or kind[r] in WHOLE and kind[r].startswith(("transistor", "mosfet", "darlington")) and n == {"transistor_npn": "2", "transistor_pnp": "2", "mosfet_n_petit": "2"}.get(kind[r], "1")})
                if driven:
                    wrong.append(f"{ref} : la broche {pin['name']} est seulement une entrée, elle ne peut pas commander {', '.join(driven)}. Prends une autre broche.")
        if k in WHOLE and (lost := [p["name"] for p in PIECES[k]["pins"] if (ref, p["num"]) not in owner]) and len(lost) < len(PIECES[k]["pins"]):
            wrong.append(f"{ref} ({PIECES[k]['label']}) : la broche {', '.join(lost)} n'est reliée à rien, donc il ne sert à rien.")
    return list(dict.fromkeys(wrong))

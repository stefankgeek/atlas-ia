"""Banc d'essai d'une simulation : ce qui est branché, ce qui est appuyé, ce qui varie pendant le calcul.

Atlas choisit un essai parlant tout seul (un bouton est appuyé un moment, la nuit tombe, une sortie clignote), et la personne peut changer chaque réglage.
"""
import math
import re

from .cartes import BOARDS, INPUT_ONLY, REGULATORS, is_signal, supply_pins
from .circuit import net_volts, number
from .limites import potentials
from .pieces import PIECES
from .reel import sources

LUX = {"nuit": 0.1, "interieur": 200, "jour": 10000}
HEAT = {"froid": 0, "ambiant": 25, "chaud": 50}
CHOICES = {
    "bouton": [("appui", "Appuyé un moment"), ("relache", "Relâché"), ("appuye", "Tenu appuyé")],
    "interrupteur": [("bascule", "Change en cours d'essai"), ("a", "Position A"), ("c", "Position C")],
    "lumiere": [("varie", "Jour, nuit, puis jour"), ("nuit", "Nuit"), ("interieur", "Pièce éclairée"), ("jour", "Plein jour")],
    "temperature": [("varie", "0 °C, 50 °C, puis 0 °C"), ("froid", "0 °C"), ("ambiant", "25 °C"), ("chaud", "50 °C")],
    "broche": [("clignote", "Clignote"), ("haut", "Toujours à 1"), ("bas", "Toujours à 0"), ("lecture", "Entrée")],
    "alimentation": [("stable", "Bloc d'alimentation stable")],
    "signal": [("clignote", "Clignote"), ("haut", "Toujours à 1"), ("bas", "Toujours à 0")],
}
MOTOR = re.compile(r"(?i)moteur|ventil|pompe|motor|servo")
DRIVEN = {"led": None, "transistor_npn": "B", "transistor_pnp": "B", "darlington_npn": "B", "mosfet_n": "G", "mosfet_n_petit": "G", "mosfet_p": "G", "relais": "BOBINE", "buzzer": None,
          "optocoupleur": "A", "uln2003": "I", "pont_h": "", "led_adressable": "DIN", "registre_595": ""}
SENSED = {"bouton", "photoresistance", "thermistance", "potentiometre", "interrupteur"}
QUIET = {"dht11", "ds18b20", "expandeur_i2c", "rs485"}               # échanges de messages : rien d'électrique à régler


def supplies(circuit):
    """Tensions appliquées : celles données par la personne ou annoncées par le nom d'un fil, sauf derrière un régulateur, une diode ou un fusible ; puis ce qu'une carte fournit."""
    kind = {p["ref"]: p["type"] for p in circuit["composants"]}
    nets, owner = circuit["liaisons"], {(r, n): net for net, ends in circuit["liaisons"].items() for r, n in ends}
    made = {n for n, ends in nets.items() for r, num in ends if kind[r] in REGULATORS and any(x["num"] == num and x["name"] == "OUT" for x in PIECES[kind[r]]["pins"])}
    known = {**{n: v for n in nets if (v := net_volts(n))}, **circuit["tensions"]}
    plugged = lambda n: any(PIECES[kind[r]]["edge"] for r, _ in nets[n])
    out = {n: v for n, v in known.items() if n not in made}
    for n in [n for n in out if n not in circuit["tensions"]]:
        for m in out:
            if m != n and (m in circuit["tensions"] or plugged(m)) and n in potentials(circuit["composants"], nets, owner, {m: out[m]}):
                out.pop(n)
                break
    for ref, k in kind.items():
        for name, volts in BOARDS.get(k, {}).get("fournit", {}).items():
            net = next((owner.get((ref, x["num"])) for x in PIECES[k]["pins"] if x["name"] == name and owner.get((ref, x["num"]))), None)
            if net and net not in ("GND", *made) and net not in potentials(circuit["composants"], nets, owner, out):
                out[net] = volts
    return out


def pin_name(pin):
    """Nom court d'une broche : « GPIO17 » plutôt que « GPIO17/SPI1_CE1 », « GPIO02 » plutôt que « SDA_I2C1/GPIO02 »."""
    parts = pin["name"].split("/")
    return next((x for x in parts if re.match(r"(?i)(?:gpio|io|d|a|pb|pc|pd)\d", x)), parts[0]).split("_")[0]


class Bench:
    def __init__(self, circuit, chosen, driven=None):
        """``driven`` : {carte: {"sorties": {fil: tracé}, "rappels": [fils] ou None}} quand un vrai programme commande ces cartes."""
        self.circuit, self.chosen = circuit, {str(k): v for k, v in chosen.items()} if isinstance(chosen, dict) else {}
        self.parts, self.nets = circuit["composants"], circuit["liaisons"]
        self.kind = {p["ref"]: p["type"] for p in self.parts}
        self.owner = {(r, n): net for net, ends in self.nets.items() for r, n in ends}
        self.short = {(p["ref"], x["num"]): pin_name(x) for p in self.parts for x in PIECES[p["type"]]["pins"]}
        self.names = {(p["ref"], x["num"]): x["name"] for p in self.parts for x in PIECES[p["type"]]["pins"]}
        self.sources = supplies(circuit)
        self.volts = potentials(self.parts, self.nets, self.owner, {**self.sources, **self._regulated()})
        self.driven, self.outputs, self.defaults = driven or {}, {}, {}
        self.controls, self.notes, self.loads, self.pullups = {}, [], {}, set()
        self.power, self.level, self.pins = {}, {}, {}
        self._sensors()
        self._signals()
        self._boards()
        self._loads()
        self.duration = self._duration()
        self._supplies()

    def board(self, ref):
        """« l'ESP32 », ou « l'ESP32 U2 » s'il y a plusieurs cartes."""
        return BOARDS[self.kind[ref]]["nom"] + ("" if sum(k in BOARDS for k in self.kind.values()) == 1 else " " + ref)

    # ------------------------------------------------------------------ ce qui peut changer
    def _add(self, ident, genre, text, default=None, **more):
        if genre in CHOICES:
            keys = [k for k, _ in more.get("choix", CHOICES[genre])]
            value = str(self.chosen.get(ident, default or keys[0]))
            value = value if value in keys else default or keys[0]
            more["choix"] = [{"v": k, "t": t} for k, t in more.get("choix", CHOICES[genre])]
        else:
            try:
                value = min(more["max"], max(more["min"], float(self.chosen.get(ident, default))))
            except (TypeError, ValueError):
                value = default
            value = default if value != value else value
        self.defaults[ident] = default
        self.controls[ident] = {"id": ident, "genre": genre, "texte": text, "valeur": value, **more}

    def value(self, ident):
        return self.controls[ident]["valeur"]

    def _regulated(self):
        out = {}
        for p in self.parts:
            if p["type"] in REGULATORS and REGULATORS[p["type"]][0]:
                net = next((self.owner.get((p["ref"], x["num"])) for x in PIECES[p["type"]]["pins"] if x["name"] == "OUT"), None)
                if net:
                    out[net] = REGULATORS[p["type"]][0]
        return out

    def _sensors(self):
        label = lambda p: p["ref"] + (f" ({p['valeur']})" if p["valeur"] and not number(p["valeur"]) and p["valeur"] != PIECES[p["type"]]["value"] else "")
        for p in self.parts:
            genre = {"bouton": "bouton", "interrupteur": "interrupteur", "photoresistance": "lumiere", "thermistance": "temperature"}.get(p["type"])
            if genre:
                self._add(p["ref"], genre, {"lumiere": "Lumière sur ", "temperature": "Température de "}.get(genre, "") + label(p))
            elif p["type"] == "potentiometre":
                self._add(p["ref"], "position", "Position de " + p["ref"], 50, min=0, max=100, unite="%")

    def _signals(self):
        """Un fil de commande venu de dehors : tension donnée, et rien d'autre qu'une résistance ou un transistor au bout."""
        soft = {"resistance", "transistor_npn", "transistor_pnp", "darlington_npn", "mosfet_n", "mosfet_n_petit", "mosfet_p", "optocoupleur", "uln2003", "pont_h"}
        for net in self.sources:
            others = {self.kind[r] for r, _ in self.nets[net] if not PIECES[self.kind[r]]["edge"]}
            if net in self.circuit["tensions"] and net_volts(net) is None and others and others <= soft:
                self._add(net, "signal", "Signal " + net)

    def reach(self, net):
        """Broches touchées par ce fil, y compris derrière une résistance en série."""
        seen, todo, out = {net}, [net], []
        while todo:
            for r, n in self.nets[todo.pop()]:
                out.append((r, n))
                if self.kind[r] == "resistance":
                    other = self.owner.get((r, "2" if n == "1" else "1"))
                    if other and other != "GND" and other not in self.sources and other not in self.volts and other not in seen:
                        seen.add(other)
                        todo.append(other)
        return out

    def _boards(self):
        count = 0
        for p in self.parts:
            k, ref = p["type"], p["ref"]
            if k not in BOARDS:
                continue
            power = next((self.owner[ref, n] for n in supply_pins(k, PIECES[k]["pins"]) if (ref, n) in self.owner), None)
            self.power[ref] = power
            self.level[ref] = min(BOARDS[k]["niveau"], self.volts.get(power, 5)) if power else BOARDS[k]["niveau"]
            self.pins[ref] = {}
            for pin in PIECES[k]["pins"]:
                net = self.owner.get((ref, pin["num"]))
                if not net or net == "GND" or net in self.volts or not is_signal(pin) or net in self.pins[ref]:
                    continue
                others = [(r, n) for r, n in self.reach(net) if r != ref]
                kinds = {self.kind[r] for r, _ in others}
                drives = any(self.kind[r] in DRIVEN and (DRIVEN[self.kind[r]] is None or self.names[r, n].startswith(DRIVEN[self.kind[r]])) for r, n in others)
                close = {self.kind[r] for r, _ in self.nets[net]}
                if pin["name"] in INPUT_ONLY.get(k, ()):
                    drives = False
                elif close & SENSED or not drives and kinds & (QUIET | set(BOARDS)):
                    drives = False
                if drives and any(self.pins[o].get(net, "lecture") != "lecture" for o in self.pins if o != ref):
                    drives = False                                      # une autre carte commande déjà ce fil
                self.pins[ref][net] = "lecture"
                if ref in self.driven:
                    self._programme(ref, net, pin, close)
                    continue
                plug = not drives and pin["name"] not in INPUT_ONLY.get(k, ()) and all(PIECES[x]["edge"] or x == "resistance" for x in kinds) and kinds
                if (drives or plug) and count < 16:
                    ident, count = ref + "." + net, count + 1
                    bridge = {self.names[r, n] for r, n in others if self.kind[r] == "pont_h"}         # moteur : vitesse à 1, un seul sens
                    default = "haut" if bridge & {"EN12", "EN34"} else "bas" if bridge & {"2A", "4A"} else "clignote"
                    self._add(ident, "broche", f"{pin_name(pin)} ({net})", default if drives else "lecture", carte=self.board(ref))
                    self.pins[ref][net] = self.value(ident)
                if self.pins[ref][net] == "lecture" and "bouton" in close and not self._pulled(net):
                    self.pullups.add((ref, net))
                    self.notes.append(f"Le bouton de {net} n'a pas de résistance de rappel : l'essai suppose que ton programme active celle de la carte (INPUT_PULLUP).")

    def _programme(self, ref, net, pin, close):
        """Broche d'une carte dont le programme est exécuté : elle suit ce que le programme a fait."""
        done, wants = self.driven[ref], "bouton" in close and not self._pulled(net)
        if done["sorties"].get(net):
            ident = ref + "." + net
            self.outputs[ident] = {"id": ident, "genre": "broche", "texte": f"{pin_name(pin)} ({net})", "valeur": "programme", "carte": self.board(ref), "trace": done["sorties"][net]}
            self.pins[ref][net] = "programme"
        elif net in done["rappels"] if done["rappels"] is not None else wants:
            self.pullups.add((ref, net))
        elif wants:
            self.notes.append(f"Rien ne fixe {net} quand le bouton est relâché : écris INPUT_PULLUP dans le programme, ou ajoute une résistance de rappel.")

    def smooth(self, net):
        """Un condensateur ou une bobine lisse une sortie hachée : le calcul prend alors sa moyenne."""
        return any(self.kind[r].startswith("condensateur") or self.kind[r] == "inductance" for r, _ in self.reach(net))

    @property
    def beat(self):
        """Période à laquelle une sortie hachée est montrée : la vraie, 490 fois par seconde ou plus, serait trop longue à calculer."""
        return self.duration / 125

    @property
    def chopped(self):
        return any(hz and 0 < level < 1 for o in self.outputs.values() for _, level, hz in o["trace"])

    def _pulled(self, net):
        return any(self.kind[r] in ("resistance", "photoresistance", "potentiometre") for r, _ in self.nets[net]) or not any(
            self.kind[r] == "bouton" and self.owner.get((r, "2" if n == "1" else "1")) == "GND" for r, n in self.nets[net])

    def _supplies(self):
        """Ce qui alimente la carte : un bloc stable, ou une pile qui faiblit quand on lui demande trop."""
        for net, volts in self.sources.items():
            kinds = {self.kind[r] for r, _ in self.nets[net]}
            made = any(self.kind[r] in BOARDS and any(self.names[r, n] == name for name in BOARDS[self.kind[r]].get("fournit", {})) for r, n in self.nets[net])
            if net in self.controls or made or not any(PIECES[k]["edge"] for k in kinds) or len(found := sources(volts)) < 2:
                continue
            self._add("alim." + net, "alimentation", "Alimentation " + net, choix=[(k, t) for k, (t, *_) in found.items()])

    def supply(self, net, volts):
        """(texte, volts à vide, ohms internes) de l'alimentation choisie."""
        found = sources(volts)
        return found[self.value("alim." + net) if "alim." + net in self.controls else "stable"]

    def _loads(self):
        """Ce qui est branché sur les connecteurs : un moteur, une lampe, un appareil. Sans lui, un circuit de puissance ne fait rien."""
        for p in self.parts:
            pair = [self.owner.get((p["ref"], n)) for n in "12"]
            if p["type"] not in ("bornier_2", "connecteur_2") or None in pair or pair[0] == pair[1]:
                continue
            a, b = pair if pair[1] != "GND" and pair[0] != "GND" else (next(n for n in pair if n != "GND"), "GND")
            amps, name = self.circuit["courants"], p["valeur"] + " " + a + " " + b
            bridge = [any(self.kind[r] == "pont_h" for r, _ in self.nets[n]) for n in (a, b)]
            if b == "GND":
                if a in self.sources or a not in self.volts:
                    continue
                volts, default = self.volts[a], amps.get(a, 0.1)
            elif all(bridge):
                chip = next(r for r, _ in self.nets[a] if self.kind[r] == "pont_h")
                volts, default = self.volts.get(self.owner.get((chip, "8")), 6), amps.get(a, 0.2)
            elif (a in self.volts) != (b in self.volts):
                a, b = (a, b) if a in self.volts else (b, a)
                volts, default = self.volts[a], amps.get(b, 0.3)
            else:
                continue
            motor = bool(MOTOR.search(name)) or all(bridge)
            self._add(p["ref"], "charge", ("Moteur sur " if motor else "Appareil branché sur ") + p["ref"], round(default * 1000), min=0, max=5000, unite="mA")
            self.loads[p["ref"]] = {"de": a, "vers": b, "volts": volts, "ampères": self.value(p["ref"]) / 1000, "moteur": motor}

    def _duration(self):
        """Durée utile : quelques fois la plus grande constante de temps RC, et assez longtemps pour voir ce qui change."""
        values = lambda *sims: [number(p["valeur"]) or 0 for p in self.parts if PIECES[p["type"]]["sim"] in sims]
        r, c = values("R", "POT"), values("C")
        if self.driven:
            return min(10.0, max(6.0, 5 * max(r, default=0) * max(c, default=0)))
        if any(p["type"] == "ne555" for p in self.parts) and r and c:
            return min(10.0, max(0.005, 6 * sum(sorted(r)[-2:]) * max(c)))
        if any(x["moteur"] and x["ampères"] > 0 for x in self.loads.values()):
            r, c = [*r, 0.4], [*c, 1]                                    # le temps de voir le moteur démarrer
        moves = any(x["genre"] not in ("charge", "position") for x in self.controls.values())
        return min(10.0, max(4.0 if moves else 0.005, 5 * max(r, default=0) * max(c, default=0)))

    # ------------------------------------------------------------------ formes d'onde, en fraction de la durée
    def _turn(self, genre, ident):
        same = [k for k, c in self.controls.items() if c["genre"] == genre]
        return same.index(ident), len(same)

    def windows(self, ident):
        """Moments [(début, fin)] où ce bouton est appuyé ou cette sortie à 1."""
        if ident in self.outputs:
            rows = [*self.outputs[ident]["trace"], (self.duration, 0, 0)]
            return [(a[0], b[0]) for a, b in zip(rows, rows[1:]) if a[1] > 0.02]
        c, end = self.controls[ident], self.duration
        mode, (k, n) = c["valeur"], self._turn(c["genre"], ident)
        if mode in ("appuye", "haut", "c"):
            return [(0, end)]
        if mode in ("relache", "bas", "a", "lecture"):
            return []
        if mode == "bascule":
            return [(end / 2, end)]
        if mode == "appui" and self.driven and any(x["valeur"] == "varie" for x in self.controls.values()):
            return [((0.04 + 0.22 * (k + 0.1) / n) * end, (0.04 + 0.22 * (k + 0.9) / n) * end)]      # avant la nuit : on voit ce que fait chaque cause
        if mode == "appui":
            return [((k + 0.3) / n * end, (k + 0.75) / n * end)]
        period = 1.0 if end >= 3 else end / 4
        start, out = period / 2 + k * period / (2 * max(n, 1)), []
        while start < end:
            out.append((start, start + period / 2))
            start += period
        return out

    def wave(self, ident, high=1.0):
        """La même chose pour SPICE."""
        edge, points = min(1e-4, self.duration / 1e4), [(0, 0)]
        if ident in self.outputs:
            net, rows = ident.split(".", 1)[1], [*self.outputs[ident]["trace"], (self.duration, 0, 0)]
            for (t, level, hz), (after, *_) in zip(rows, rows[1:]):
                if hz and 0 < level < 1 and not self.smooth(net):
                    k = math.floor(t / self.beat)
                    while k * self.beat < after:
                        points += [(max(t, k * self.beat), high), (min(after, (k + level) * self.beat), 0)]
                        k += 1
                else:
                    points.append((t, high * level))
            line, now, last = [(0, 0)], 0, 0
            for t, v in points[1:]:                                       # des marches, avec un front court
                if v != now:
                    t = max(t, last + 1e-6)
                    line += [(t, now), (t + edge, v)]
                    now, last = v, t + edge
            return "PWL(" + " ".join(f"{t:.7g} {v:g}" for t, v in line) + ")"
        spans = self.windows(ident)
        if spans and spans[0][0] <= 0:
            points = [(0, 0), (1e-5, high)] + ([(spans[0][1], high)] if len(spans) > 1 else [])
            spans = spans[1:]
        for a, b in spans:
            points += [(a, 0), (a + edge, high), (b, high), (b + edge, 0)]
        return "PWL(" + " ".join(f"{t:.7g} {v:g}" for t, v in points) + ")"

    def sensed(self, ident, time):
        """Lumière en lux ou température en °C à cet instant."""
        c = self.controls[ident]
        table = LUX if c["genre"] == "lumiere" else HEAT
        if c["valeur"] != "varie":
            return table[c["valeur"]]
        x = abs(2 * time / self.duration - 1)                             # 1 au début et à la fin, 0 au milieu
        return 10 ** (-1 + 5 * x) if c["genre"] == "lumiere" else 50 * (1 - x)

    def varying(self, ident, value):
        """Résistance d'une photorésistance (valeur donnée à 10 lux, pente 0,7) ou d'une thermistance (25 °C, B = 3950), pour SPICE."""
        genre = self.controls[ident]["genre"]
        ohms = lambda x: max(100, value * (x / 10) ** -0.7) if genre == "lumiere" else value * math.exp(3950 * (1 / (x + 273.15) - 1 / 298.15))
        if self.controls[ident]["valeur"] != "varie":
            return f"{ohms(self.sensed(ident, 0)):g}"
        return "pwl(time, " + ", ".join(f"{self.duration * k / 40:g}, {ohms(self.sensed(ident, self.duration * k / 40)):g}" for k in range(41)) + ")"

    def view(self):
        return list(self.controls.values())

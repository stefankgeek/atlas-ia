"""Lit le résultat de ngspice comme un technicien : ce que fait le circuit, ce qui chauffe, ce qui casse."""
import itertools

from .cartes import BOARDS, REGULATORS
from .circuit import number
from .pieces import PIECES
from .reel import BREAK

MAX_CURVES, FRAMES = 6, 200
VERBS = {"led": ("s'allume", "s'éteint", "reste allumée", "reste éteinte", "clignote"), "relais": ("colle", "se relâche", "reste collé", "reste au repos", "bat"),
         "buzzer": ("sonne", "se tait", "sonne sans arrêt", "reste muet", "bipe"), "moteur": ("tourne", "s'arrête", "tourne sans arrêt", "reste arrêté", "démarre et s'arrête"),
         "charge": ("est alimenté", "est coupé", "reste alimenté", "n'est pas alimenté", "est alimenté par à-coups")}
# type: (courant continu maximal en A, puissance sans radiateur en W)
SWITCHES = {"transistor_npn": (0.1, 0.5), "transistor_pnp": (0.1, 0.5), "darlington_npn": (5, 2), "mosfet_n": (30, 2), "mosfet_n_petit": (0.2, 0.35), "mosfet_p": (15, 2)}
DIODES = {"diode": 1.0, "diode_schottky": 1.0, "diode_signal": 0.2, "diode_zener": 0.1}
RATED = (6.3, 10, 16, 25, 35, 50, 63, 100)


def fr(value, digits=2):
    return f"{value:.{digits}f}".rstrip("0").rstrip(".").replace(".", ",") if digits else f"{value:.0f}"


def amps_text(a):
    return fr(a) + " A" if a >= 1 else fr(a * 1000, 1 if a < 0.1 else 0) + " mA"


def watts(w):
    return fr(w) + " W" if w >= 0.1 else fr(w * 1000, 0) + " mW" if w >= 1e-3 else "moins de 1 mW"


def frequency(time, values):
    """Fréquence d'un signal répété, mesurée entre ses montées. None s'il ne se répète pas au moins deux fois."""
    middle = (max(values[len(values) // 3:]) + min(values[len(values) // 3:])) / 2
    ups = [time[i] for i in range(1, len(values)) if values[i - 1] < middle <= values[i]]
    ups = ups[1:] if len(ups) > 3 else ups
    return round((len(ups) - 1) / (ups[-1] - ups[0]), 4) if len(ups) > 2 else None


class Reader:
    """Accès aux courbes par repère et broche."""

    def __init__(self, circuit, data, names, bench):
        self.time, self.amps, self.bench = data["temps"], data["courants"], bench
        self.peaks, self.raw = data.get("pics", {}), data["tensions"]
        self.curves = {net: data["tensions"][n.lower()] for net, n in names.items() if n.lower() in data["tensions"]}
        self.names = names
        self.owner = {(r, n): net for net, ends in circuit["liaisons"].items() for r, n in ends}
        self.zero = [0.0] * len(self.time)
        self.half = range(len(self.time) // 2, len(self.time))
        self.live = range(len(self.time) // 50, len(self.time))                          # le tout début est la mise sous tension

    def at(self, ref, n):
        net = self.owner.get((ref, n))
        return self.zero if net == "GND" else self.curves.get(net)

    def across(self, ref, a, b):
        x, y = self.at(ref, a), self.at(ref, b)
        return [p - q for p, q in zip(x, y)] if x and y else None

    def current(self, name):
        return self.amps.get(name.lower())

    def mean(self, row):
        return sum(row[k] for k in self.live) / len(self.live)

    def top(self, row):
        return max(abs(row[k]) for k in self.live)


def _events(bench, time, moving):
    """[(texte « quand… », masque)] : ce qui peut expliquer qu'une LED s'allume."""
    out = []
    for ident, c in {**bench.controls, **bench.outputs}.items():
        inside = lambda spans: [any(a <= t <= b for a, b in spans) for t in time]
        if c["genre"] == "bouton":
            out.append((f"{ident} est appuyé", inside(bench.windows(ident))))
        elif c["genre"] == "interrupteur":
            out.append((f"{ident} est en position C", inside(bench.windows(ident))))
        elif c["genre"] == "broche":
            ref, net = ident.split(".", 1)
            out.append((f"{c['carte']} met {c['texte'].split(' (')[0]} à 1", inside(bench.windows(ident))))
        elif c["genre"] == "signal":
            out.append((f"le signal {ident} est à 1", inside(bench.windows(ident))))
        elif c["genre"] == "lumiere":
            out += [("il fait sombre", [bench.sensed(ident, t) < lux for t in time]) for lux in ((100, 30, 10, 3) if bench.driven else (30,))]     # chaque programme choisit son seuil
        elif c["genre"] == "temperature":
            out += [("il fait chaud", [bench.sensed(ident, t) > heat for t in time]) for heat in ((22, 25, 30, 38) if bench.driven else (25,))]
    out += [(f"le relais {m['ref']} est collé", m["masque"]) for m in moving if m["genre"] == "relais"]
    return [e for e in out if any(e[1]) and not all(e[1])]


def _cause(on, events, live, start, stop):
    """La phrase qui explique le mieux ce changement. Un bouton ou la lumière passent avant une broche : c'est le programme qui les a suivis."""
    for pins in (False, True):
        best = (0, "")
        for text, mask in events:
            if (" met " in text) != pins:
                continue
            same = sum(on[k] == mask[k] for k in live) / len(live)
            best = max(best, (same, f"{start} quand {text}."), (1 - same, f"{stop} quand {text}."))
        alone = best if best[0] > 0.85 else (0, "")
        if alone[0] > 0.97:
            return alone[1]
        for (one, a), (two, b) in () if pins else itertools.combinations(events[:12], 2):
            if " met " in one + two or one == two:
                continue
            for word, mask in (("ou", [x or y for x, y in zip(a, b)]), ("et", [x and y for x, y in zip(a, b)])):
                same = sum(on[k] == mask[k] for k in live) / len(live)
                best = max(best, (same, f"{start} quand {one} {word} quand {two}.") if any(mask) else (0, ""))
        if best[0] > max(0.88, alone[0] + 0.03):                             # une seconde cause ne se dit que si elle explique nettement mieux
            return best[1]
        if alone[1]:
            return alone[1]
    return ""


def _phrase(actor, events, time, live):
    """« D1 s'allume quand SW1 est appuyé. »"""
    on, name = actor["masque"], actor["nom"]
    start, stop, always, never, beats = VERBS[actor["genre"]]
    share = sum(on[k] for k in live) / len(live)
    if share > 0.98:
        row = actor["ligne"]
        low, high = min(row[k] for k in live), min(1.2, max(row[k] for k in live))
        if actor["genre"] not in ("led", "moteur") or high - low < 0.25:
            return f"{name} {always}."
        change = "luminosité" if actor["genre"] == "led" else "vitesse"
        return (_cause([x > (low + high) / 2 for x in row], events, live, f"{name} {'brille plus fort' if change == 'luminosité' else 'tourne plus vite'}", f"{name} {'brille moins' if change == 'luminosité' else 'ralentit'}")
                or f"{name} {always}, et change de {change}.")
    if share < 0.02:
        return f"{name} {never}."
    if told := _cause(on, events, live, f"{name} {start}", f"{name} {stop}"):
        return told
    beat = frequency(time, [float(x) for x in on])
    if beat:
        return f"{name} {beats} {fr(beat)} fois par seconde." if beat >= 0.95 else f"{name} {beats}, une fois toutes les {fr(1 / beat, 1)} secondes."
    return f"{name} {start} pendant {fr(share * 100, 0)} % de l'essai."


def _steady(r):
    """Moyenne sur une période : l'œil et un moteur ne voient pas une sortie hachée, seulement son niveau moyen."""
    n = max(1, round(r.bench.beat / (r.time[-1] / (len(r.time) - 1))))

    def flat(row):
        total, out = [0.0], []
        for x in row:
            total.append(total[-1] + x)
        for k in range(len(row)):
            a, b = max(0, k - n // 2), min(len(row), k - n // 2 + n)
            out.append((total[b] - total[a]) / (b - a))
        return out
    return flat


def _actors(circuit, r):
    """Ce qui se voit ou s'entend : intensité entre 0 et 1 à chaque instant."""
    out = []
    flat = _steady(r) if r.bench.chopped else lambda row: row
    for p in circuit["composants"]:
        ref, kind, row, genre, level = p["ref"], p["type"], None, "", 0.3
        if kind == "led" and (i := r.current(f"@d{ref}[id]")):
            row, genre, level = [min(1.5, max(0, x) / 0.012) for x in flat(i)], "led", 0.05       # 12 mA : franchement allumée ; 0,6 mA : à peine visible
        elif kind == "relais" and (v := r.across(ref, "2", "5")):
            row, held = [], False
            for x in flat(v):
                held = abs(x) > (0.5 if held else 3.75)
                row.append(float(held))
            genre = "relais"
        elif kind == "buzzer" and (v := r.across(ref, "1", "2")):
            row, genre = flat([min(1, abs(x) / 5) for x in v]), "buzzer"
        elif ref in r.bench.loads and r.bench.loads[ref]["ampères"] > 0:
            load = r.bench.loads[ref]
            a, b = r.curves.get(load["de"], r.zero), r.curves.get(load["vers"], r.zero)
            row, genre = flat([min(1.2, abs(x - y) / load["volts"]) for x, y in zip(a, b)]), "moteur" if load["moteur"] else "charge"
            level = 0.5
            spin, drawn = r.raw.get(f"n_tour_{ref.lower()}"), r.current(f"v{ref}z")
            if load["moteur"] and spin and drawn:                       # la vitesse se voit, mais c'est le courant qui dit si on le commande
                shown = [min(1.2, abs(x)) for x in spin]
                out.append({"ref": ref, "genre": genre, "nom": f"Le moteur sur {ref}", "valeur": p["valeur"], "ligne": shown, "masque": [abs(x) > 0.35 * load["ampères"] for x in flat(drawn)]})
                continue
        if row:
            name = {"moteur": f"Le moteur sur {ref}", "charge": f"L'appareil sur {ref}", "relais": f"Le relais {ref}", "buzzer": f"Le buzzer {ref}"}.get(genre, ref)
            out.append({"ref": ref, "genre": genre, "nom": name, "valeur": p["valeur"], "ligne": row, "masque": [x > level for x in row]})
    return out


def _inputs(r, bench, live):
    """Ce que chaque carte lit sur ses entrées."""
    out = []
    for ref, pins in bench.pins.items():
        kind, level = bench.kind[ref], bench.level[ref]
        for net, mode in pins.items():
            row = r.curves.get(net)
            reach = bench.reach(net)
            near = {bench.kind[x] for x, _ in reach}
            if mode != "lecture" or not row:
                continue
            pin, who = next(bench.short[x, n] for x, n in bench.nets[net] if x == ref), bench.board(ref)[0].upper() + bench.board(ref)[1:]
            low, high = min(row[k] for k in live), max(row[k] for k in live)
            if high > level + 0.4:
                out.append(("alerte", f"{who} : sa broche {pin} reçoit {fr(high, 1)} V, or elle supporte {fr(level, 1)} V. Ajoute deux résistances en diviseur, ou un adaptateur de niveau."))
            if near & {"photoresistance", "thermistance", "potentiometre"} and BOARDS[kind]["adc"]:
                scale = lambda v: round(min(1, max(0, v / level)) * (1023 if ref in bench.driven and kind != "esp32" else BOARDS[kind]["adc"]))      # analogRead compte jusqu'à 1023, même sur un Pico, mais 4095 sur un ESP32
                a, b = scale(low), scale(high)
                out.append(("lecture", f"{who} mesure {a} sur {pin}." if b - a < 3 else f"{who} mesure entre {a} et {b} sur {pin}, selon les réglages de l'essai."))
            elif near & {"bouton", "interrupteur"}:
                if high - low > 0.5 * level:
                    b = next((x for x, _ in reach if bench.kind[x] in ("bouton", "interrupteur")), "")
                    held = [k for k in live if any(s <= r.time[k] <= e for s, e in bench.windows(b))] if b in bench.controls else []
                    if held:
                        read = int(sum(row[k] for k in held) / len(held) > level / 2)
                        out.append(("lecture", f"{who} lit {read} sur {pin} quand {b} est {'appuyé' if bench.kind[b] == 'bouton' else 'en position C'}, {1 - read} sinon."))
                else:
                    out.append(("lecture", f"{who} lit toujours {int(low > level / 2)} sur {pin}."))
    return out


def _wear(circuit, r, bench):
    """(par composant, alertes, conseils) : courant, chaleur et tension de chacun, comparés à sa fiche."""
    parts, alerts, tips = [], [], []
    tell = lambda ref, text: parts.append({"ref": ref, "texte": text})
    for p in circuit["composants"]:
        ref, kind, value = p["ref"], p["type"], number(p["valeur"])
        if PIECES[kind]["sim"] == "R" and kind == "resistance" and (v := r.across(ref, "1", "2")):
            heat = r.mean([x * x for x in v]) / value
            tell(ref, watts(heat))
            if heat > 0.25:
                alerts.append(f"{ref} : {fr(heat)} W, or la résistance prévue supporte 0,25 W. Prends un modèle plus gros ou une valeur plus grande.")
        elif kind == "led" and (i := r.current(f"@d{ref}[id]")):
            top = max(max(i[k] for k in r.live), 0)
            tell(ref, amps_text(top) + " au plus" if top > 1e-4 else "éteinte")
            if top > 0.03:
                alerts.append(f"{ref} : {fr(top * 1000, 0)} mA traversent cette LED. Une LED de 5 mm supporte 20 mA : augmente sa résistance.")
            elif 1e-4 < top < 1e-3:
                tips.append(f"{ref} : {amps_text(top)}, c'est très peu. On verra à peine cette LED : baisse sa résistance.")
        elif kind in REGULATORS:
            i, vin, vout = r.current("v" + ref), r.at(ref, "3" if kind in ("regulateur_3v3", "regulateur_reglable") else "1"), r.at(ref, "2" if kind in ("regulateur_3v3", "regulateur_reglable") else "3")
            if not (i and vin and vout):
                continue
            volts, _, limit, rise = REGULATORS[kind]
            heat, load = r.mean([max(0, a - b) * max(0, x) for a, b, x in zip(vin, vout, i)]), r.top(i)
            hot = 25 + heat * rise
            tell(ref, f"{amps_text(load)}, {watts(heat)}, environ {fr(min(hot, 999), 0)} °C sans radiateur")
            if load > limit:
                alerts.append(f"{ref} : on lui demande {amps_text(load)}, or sa limite est {fr(limit, 1)} A. Il coupera ou grillera.")
            elif hot > 100:
                alerts.append(f"{ref} chaufferait à environ {fr(hot, 0)} °C. " + ("Baisse la tension d'entrée, ou visse-le sur un radiateur." if rise == 50 else "Baisse la tension d'entrée ou le courant."))
            if volts and r.mean(vout) < volts * 0.95 and load <= limit:
                alerts.append(f"{ref} donne {fr(r.mean(vout), 1)} V au lieu de {fr(volts, 1)} V : sa tension d'entrée est trop basse.")
        elif kind in SWITCHES:
            i = r.current({"darlington_npn": f"@q{ref}b[ic]", "transistor_npn": f"@q{ref}[ic]", "transistor_pnp": f"@q{ref}[ic]"}.get(kind, f"@m{ref}[id]"))
            v = r.across(ref, *{"transistor_npn": "13", "transistor_pnp": "13", "mosfet_n_petit": "31"}.get(kind, "23"))
            if not (i and v):
                continue
            limit, most = SWITCHES[kind]
            load, heat = r.mean([abs(x) for x in i]), r.mean([abs(x * y) for x, y in zip(i, v)])
            peak = sorted(abs(i[k]) for k in r.live)[int(len(r.live) * 0.98)]
            tell(ref, f"{amps_text(peak)} au plus, {watts(heat)}")
            if peak > limit:
                alerts.append(f"{ref} : {amps_text(peak)} le traversent, or il supporte {amps_text(limit)}. Prends un transistor plus gros.")
            elif heat > most:
                alerts.append(f"{ref} : {fr(heat)} W de chaleur, or il en supporte {fr(most)} sans radiateur.")
            if (peak := r.peaks.get(f"n_pic_{ref.lower()}", 0)) > BREAK[kind]:
                alerts.append(f"{ref} : un coup de {fr(peak, 0)} V à la coupure, or il supporte {BREAK[kind]} V. Une bobine ou un moteur rend son énergie d'un coup : mets une diode en parallèle, trait côté +.")
        elif kind in DIODES and (i := r.current(f"@d{ref}[id]")):
            load = r.mean([abs(x) for x in i])
            if load > 1e-3:
                tell(ref, amps_text(load) + " en moyenne")
            if load > DIODES[kind]:
                alerts.append(f"{ref} : {amps_text(load)} en moyenne, or cette diode supporte {amps_text(DIODES[kind])}.")
        elif kind == "condensateur_polarise" and (v := r.across(ref, "1", "2")):
            high, low = max(v[k] for k in r.live), min(v[k] for k in r.live)
            if low < -0.5:
                alerts.append(f"{ref} reçoit {fr(-low, 1)} V à l'envers : un condensateur chimique peut éclater. Retourne-le.")
            elif high > 3:
                tips.append(f"{ref} : {fr(high, 1)} V. Achète un modèle prévu pour {fr(next((x for x in RATED if x >= high * 1.5), 100), 1)} V ou plus.")
        elif kind == "fusible" and value and (v := r.across(ref, "1", "2")):
            load = r.mean([abs(x) for x in v]) / 0.2
            tell(ref, amps_text(load) + " en moyenne")
            if load > value:
                alerts.append(f"{ref} coupera : {amps_text(load)}, pour un fusible de {amps_text(value)}.")
        elif kind in BOARDS:
            for net, mode in bench.pins.get(ref, {}).items():
                i = r.current(f"v{ref}_{r.names[net]}")
                if mode == "lecture" or not i:
                    continue
                pin, load = next(bench.short[x, n] for x, n in bench.nets[net] if x == ref), r.top(i)
                if load > 5e-5:
                    tell(ref, f"broche {pin} : {amps_text(load)}")
                if load > BOARDS[kind]["maximum"]:
                    alerts.append(f"{ref} : sa broche {pin} fournirait {amps_text(load)}, or elle supporte {amps_text(BOARDS[kind]['maximum'])}. Passe par un transistor.")
                elif load > BOARDS[kind]["conseille"] * 1.05:
                    tips.append(f"{ref} : sa broche {pin} fournit {amps_text(load)}. Reste sous {amps_text(BOARDS[kind]['conseille'])}, avec une résistance plus grande.")
            power = bench.power.get(ref)
            if power and power in r.curves and r.mean(r.curves[power]) < 0.9 * bench.level[ref]:
                alerts.append(f"{ref} reçoit seulement {fr(r.mean(r.curves[power]), 1)} V : il ne démarrera pas, ou redémarrera sans cesse.")
            if power and BOARDS[kind]["pointe"] >= 0.3:
                tips.append(f"{ref} : prévois une alimentation capable de {amps_text(BOARDS[kind]['pointe'])}. Le Wi-Fi demande ces pointes, que l'essai ne montre pas.")
    for ref, load in bench.loads.items():
        i = r.current(f"v{ref}z") if load["moteur"] else None
        if i and (top := max(abs(x) for x in i)) > 2 * load["ampères"]:
            tips.append(f"Le moteur sur {ref} demande environ {amps_text(top)} pendant un instant au démarrage, contre {amps_text(load['ampères'])} ensuite. L'alimentation et le transistor doivent le supporter.")
    for net, volts in bench.sources.items():
        if "alim." + net in bench.controls and bench.value("alim." + net) != "stable" and (row := r.curves.get(net)):
            text, low = bench.supply(net, volts)[0], min(row[k] for k in r.live)
            if low < 0.95 * volts:
                (alerts if low < 0.8 * volts else tips).append(f"{text} : {net} descend à {fr(low, 1)} V, pour {fr(volts, 1)} V prévus.")
    return parts, alerts, tips


def _outline(time, row):
    """La courbe en moins de points : seulement là où elle change."""
    out = [[time[0], round(row[0], 3)]]
    for k in range(1, len(row)):
        if abs(row[k] - out[-1][1]) > 0.01:
            if time[k - 1] > out[-1][0]:
                out.append([time[k - 1], out[-1][1] if abs(row[k - 1] - out[-1][1]) <= 0.01 else round(row[k - 1], 3)])
            out.append([time[k], round(row[k], 3)])
    return [*out, [time[-1], round(row[-1], 3)]]


def report(circuit, data, names, notes, skipped, bench):
    r = Reader(circuit, data, names, bench)
    time, curves, source = r.time, r.curves, bench.sources
    rows = [{"nom": net, "fin": v[-1], "min": min(v[k] for k in r.live), "max": max(v[k] for k in r.live)} for net, v in curves.items()]
    alive = sorted((x for x in rows if x["nom"] not in source), key=lambda x: x["min"] - x["max"])
    kept = [x["nom"] for x in alive[:MAX_CURVES - 1]] + list(source)[:1]
    drawn = {}
    for net, volts in source.items():
        if i := r.current("v_" + names[net]):
            drawn[net] = {"volts": volts, "moyen": r.mean([abs(x) for x in i]), "max": r.top(i)}
    parts, alerts, tips = _wear(circuit, r, bench)
    for net, d in drawn.items():
        if d["moyen"] > max(3, 1.5 * circuit["courants"].get(net, 0)):
            alerts.insert(0, f"{net} fournirait {amps_text(d['moyen'])} : cela ressemble à un court-circuit.")
    moving = _actors(circuit, r)
    events = _events(bench, time, [])
    held = _events(bench, time, moving)
    story = [_phrase(a, events if a["genre"] == "relais" else held, time, r.live) for a in moving]
    seen = _inputs(r, bench, r.live)
    alerts += [t for k, t in seen if k == "alerte"]
    story += [t for k, t in seen if k == "lecture"]
    rhythm = {x["nom"]: f for x in alive if x["max"] - x["min"] > 0.5 and (f := frequency(time, curves[x["nom"]]))}
    rhythm = {n: f for n, f in rhythm.items() if not bench.chopped or abs(f * bench.beat - 1) > 0.1}
    for ref in bench.pins:                                                # bouton RESET : la broche EN ou RST tombe à zéro
        for n, name in ((n, x) for (o, n), x in bench.names.items() if o == ref and x.strip("~").split("/")[0] in ("EN", "RST", "RESET", "RUN")):
            net = bench.owner.get((ref, n))
            story += [f"{b} redémarre {bench.board(ref)}." for b, _ in bench.nets.get(net, []) if bench.kind[b] == "bouton"]
    if not moving:                                                        # rien à voir : on dit au moins ce que le circuit fournit
        made = [x for x in alive if x["nom"] in bench.volts and x["nom"] not in source]
        story += [f"{x['nom']} donne {fr(x['min'], 1)} V." if x["max"] - x["min"] < 0.1 else f"{x['nom']} varie entre {fr(x['min'], 1)} et {fr(x['max'], 1)} V." for x in made[:3]]
        story += [f"{n} se répète {fr(f)} fois par seconde." for n, f in list(rhythm.items())[:1]]
    step = [round(k * (len(time) - 1) / (FRAMES - 1)) for k in range(FRAMES)]
    films = [{"ref": a["ref"], "genre": a["genre"], "valeur": a["valeur"], "serie": [round(a["ligne"][k], 2) for k in step]} for a in moving]
    for ident, c in {**bench.controls, **bench.outputs}.items():
        if c["genre"] in ("bouton", "interrupteur", "broche", "signal") and not (c["genre"] == "broche" and c["valeur"] == "lecture"):
            spans = bench.windows(ident)
            films.append({"ref": ident, "genre": c["genre"], "valeur": "", "serie": [int(any(a <= time[k] <= b for a, b in spans)) for k in step]})
        elif c["genre"] in ("lumiere", "temperature"):
            films.append({"ref": ident, "genre": c["genre"], "valeur": "", "serie": [float(f"{bench.sensed(ident, time[k]):.3g}") for k in step]})
    fed = {ref: {net: _outline(time, curves[net]) for net, mode in bench.pins[ref].items() if mode == "lecture" and net in curves} for ref in bench.driven if ref in bench.pins}
    if bench.chopped:
        notes = [*notes, "Une sortie réglée par analogWrite change des centaines de fois par seconde. Les courbes la montrent ralentie, avec le même niveau moyen."]
    return {**({"entrees": fed} if fed else {}), "version": 2, "duree": bench.duration, "resume": story, "vivant": films, "reglages": {k: c["valeur"] for k, c in bench.controls.items()}, "temps": time,
            "courbes": {n: curves[n] for n in kept if n in curves}, "tensions": rows, "alimentations": drawn, "composants": parts, "alertes": alerts, "conseils": tips,
            "frequences": rhythm, "notes": notes, "ignores": skipped}

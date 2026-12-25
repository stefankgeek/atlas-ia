"""Simulation d'un circuit simple avec ngspice, livré avec KiCad.

Seuls les composants dont le comportement est connu sont simulés. Un microcontrôleur, un capteur ou un écran est retiré, et la réponse le dit :
Atlas ne fait jamais semblant d'exécuter un programme. Les modèles sont génériques : les ordres de grandeur sont justes, pas la dernière décimale.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from .circuit import net_volts, number
from .kicad import NO_WINDOW
from .pieces import PIECES

MODELS = """.model DGEN D(IS=14n N=1.8 RS=0.03 CJO=15p BV=1000)
.model DSIG D(IS=2.5n N=1.75 RS=0.6 CJO=4p BV=100)
.model DSCH D(IS=2u N=1.1 RS=0.05 CJO=110p BV=40)
.model QNPN NPN(IS=2e-14 BF=290 VAF=70 CJE=11p CJC=4p TF=0.4n RB=10 RC=1)
.model QPNP PNP(IS=2e-14 BF=290 VAF=50 CJE=11p CJC=4p TF=0.6n RB=10 RC=1)
.model QPOW NPN(IS=1e-12 BF=50 VAF=100 RC=0.1 RB=2)
.model MPOW NMOS(LEVEL=1 VTO=1.7 KP=40 LAMBDA=0.01 RD=0.01 RS=0.01)
.model MSIG NMOS(LEVEL=1 VTO=2.0 KP=0.25 LAMBDA=0.01 RD=0.8 RS=0.8)
.model PPOW PMOS(LEVEL=1 VTO=-3.2 KP=15 LAMBDA=0.01 RD=0.05 RS=0.05)
.model SWOP SW(VT=0.5 VH=0.1 RON=0.05 ROFF=1e9)
.model SWDI SW(VT=0.5 VH=0.1 RON=10 ROFF=1e9)
"""
LEDS = {"rouge": 1.8, "red": 1.8, "orange": 2.0, "jaune": 2.0, "yellow": 2.0, "verte": 2.1, "vert": 2.1, "green": 2.1, "bleue": 3.0, "bleu": 3.0, "blue": 3.0, "blanche": 3.0, "blanc": 3.0, "white": 3.0}
MAX_CURVES, POINTS = 6, 400


def _led(value):
    drop = next((v for k, v in LEDS.items() if k in value.lower()), 1.9)
    return f"D(IS={20e-3 / 2.718281828 ** (drop / (2.0 * 0.02585)):.4g} N=2.0 RS=3)"          # 20 mA à la tension habituelle de cette couleur


def supplies(circuit):
    """Tensions appliquées : celles données par la personne, sinon celles que le nom d'une liaison annonce et qu'aucun régulateur ne produit."""
    kind = {p["ref"]: p["type"] for p in circuit["composants"]}
    made = {n for n, ends in circuit["liaisons"].items() for r, num in ends
            if any(x["num"] == num and x["role"] == "power_out" for x in PIECES[kind[r]]["pins"]) and kind[r] not in ("arduino_nano", "raspberry_pico")}
    fused = {}                                       # après un fusible, la tension vient de l'amont
    for p in circuit["composants"]:
        if p["type"] == "fusible":
            a, b = (next((n for n, ends in circuit["liaisons"].items() if [p["ref"], x] in ends), None) for x in "12")
            fused[b] = a
    out = {n: v for n in circuit["liaisons"] if (v := net_volts(n)) and n not in made and n not in circuit["tensions"] and fused.get(n) not in circuit["tensions"]}
    return {**out, **circuit["tensions"]}


def netlist(circuit, pressed=(), duration=None):
    """(texte SPICE, notes, pièces ignorées). ``pressed`` : boutons tenus appuyés."""
    owner = {(r, n): net for net, ends in circuit["liaisons"].items() for r, n in ends}
    node = lambda net: "0" if net == "GND" else "n_" + re.sub(r"\W", lambda m: f"_{ord(m[0]):x}_", net.lower())
    names = {n: node(n) for n in circuit["liaisons"]}
    lines, extra, notes, skipped = [], [], [], []
    for p in circuit["composants"]:
        ref, sim, value = p["ref"], PIECES[p["type"]]["sim"], p["valeur"]
        at = lambda n: names[owner[ref, n]] if (ref, n) in owner else f"libre_{ref.lower()}_{n.lower()}"
        v = number(value)
        if sim == "R":
            lines.append(f"R{ref} {at('1')} {at('2')} {v:g}")
        elif sim == "C":
            lines.append(f"C{ref} {at('1')} {at('2')} {v:g}")
        elif sim == "L":
            lines.append(f"L{ref} {at('1')} m_{ref} {v:g}\nR{ref} m_{ref} {at('2')} 0.5")
        elif sim in ("D", "DS", "LED", "DZ"):
            model = {"D": "DSIG" if p["type"] == "diode_signal" else "DGEN", "DS": "DSCH"}.get(sim) or "D" + ref
            if sim == "LED":
                extra.append(f".model {model} {_led(value)}")
            if sim == "DZ":
                extra.append(f".model {model} D(IS=2n N=1.7 RS=5 BV={number(value) or 5.1:g} IBV=5m)")
            lines.append(f"D{ref} {at('2')} {at('1')} {model}")
        elif sim in ("NPN", "PNP"):
            lines.append(f"Q{ref} {at('1')} {at('2')} {at('3')} Q{sim}")
        elif sim == "NPND":
            lines.append(f"Q{ref}A {at('2')} {at('1')} m_{ref} QPOW\nQ{ref}B {at('2')} m_{ref} {at('3')} QPOW\nR{ref} m_{ref} {at('3')} 5k")
        elif sim in ("NMOS", "PMOS"):
            lines.append(f"M{ref} {at('2')} {at('1')} {at('3')} {at('3')} {'MPOW' if sim == 'NMOS' else 'PPOW'}\nD{ref} "
                         + (f"{at('3')} {at('2')}" if sim == "NMOS" else f"{at('2')} {at('3')}") + " DGEN")
        elif sim == "NMOSP":
            lines.append(f"M{ref} {at('3')} {at('2')} {at('1')} {at('1')} MSIG\nD{ref} {at('1')} {at('3')} DSIG")
        elif sim.startswith("REG"):
            low = sim == "REG3.3"
            i, g, o = (at("3"), at("1"), at("2")) if low else (at("1"), at("2"), at("3"))
            drop = 1.1 if low else 2.0
            lines.append(f"B{ref} m_{ref} {g} V = min({sim[3:]}, max(0, V({i},{g})-{drop}))\nR{ref} m_{ref} s_{ref} 0.02\nV{ref} s_{ref} {o} 0\nB{ref}I {i} {g} I = 0.005+i(V{ref})")
        elif sim == "LM317":
            lines.append(f"B{ref} m_{ref} {at('1')} V = min(1.25, max(0, V({at('3')},{at('1')})-2))\nR{ref} m_{ref} s_{ref} 0.02\nV{ref} s_{ref} {at('2')} 0\n"
                         f"B{ref}I {at('3')} {at('1')} I = 50u+i(V{ref})")
        elif sim == "555":
            lines.append(_ne555(ref, at))
        elif sim in ("OPA", "CMP"):
            for out, minus, plus in (("1", "2", "3"), ("7", "6", "5")):
                if (ref, out) not in owner:
                    continue
                if sim == "OPA":
                    lines.append(f"B{ref}{out} m_{ref}{out} {at('4')} V = max(0.01, min(V({at('8')},{at('4')})-1.4, 1e5*V({at(plus)},{at(minus)})))\n"
                                 f"R{ref}{out} m_{ref}{out} f_{ref}{out} 1k\nC{ref}{out} f_{ref}{out} 0 1n\nE{ref}{out} e_{ref}{out} 0 f_{ref}{out} 0 1\nR{ref}{out}O e_{ref}{out} {at(out)} 50")
                else:
                    lines.append(f"B{ref}{out} c_{ref}{out} 0 V = 0.5-0.5*tanh(2000*V({at(plus)},{at(minus)}))\nR{ref}{out} c_{ref}{out} d_{ref}{out} 1k\nC{ref}{out} d_{ref}{out} 0 1n\n"
                                 f"S{ref}{out} {at(out)} {at('4')} d_{ref}{out} 0 SWDI")
        elif sim == "POT":
            lines.append(f"R{ref}A {at('1')} {at('2')} {v / 2:g}\nR{ref}B {at('2')} {at('3')} {v / 2:g}")
            notes.append(f"{ref} est simulé au milieu de sa course.")
        elif sim == "SW":
            lines.append(f"R{ref} {at('1')} {at('2')} {'0.05' if ref in pressed else '1e9'}")
            notes.append(f"{ref} est " + ("appuyé." if ref in pressed else "relâché."))
        elif sim == "SPDT":
            lines.append(f"R{ref} {at('2')} {at('1')} 0.05")
            notes.append(f"{ref} est en position A.")
        elif sim == "RELAIS":
            lines.append(f"L{ref} {at('2')} m_{ref} 50m\nR{ref} m_{ref} {at('5')} 70\nB{ref} c_{ref} 0 V = abs(V({at('2')},{at('5')})) > 3.75 ? 1 : 0\nS{ref}O {at('1')} {at('3')} c_{ref} 0 SWOP\n"
                         f"B{ref}N x_{ref} 0 V = 1-V(c_{ref})\nS{ref}F {at('1')} {at('4')} x_{ref} 0 SWOP")
        elif sim == "OPTO":
            lines.append(f"D{ref} {at('1')} m_{ref} DSIG\nV{ref} m_{ref} {at('2')} 0\nB{ref} {at('4')} {at('3')} I = max(0, i(V{ref}))*tanh(max(0, V({at('4')},{at('3')}))*5)")
        elif sim == "BUZ":
            lines.append(f"R{ref} {at('1')} {at('2')} 160")
        elif sim == "SHORT":
            lines.append(f"R{ref} {at('1')} {at('2')} 0.2")
        elif sim not in ("CONN", "NONE"):
            skipped.append(f"{ref} ({PIECES[p['type']]['label']})")
    sources = supplies(circuit)
    if not sources:
        raise ValueError("Atlas ne sait pas quelle tension appliquer. Écris-la dans « Tensions », par exemple 5V = 5.")
    for net, volts in sources.items():                                   # alimentation montée en 10 µs, comme un vrai branchement
        lines.append(f"V_{names[net]} src_{names[net]} 0 PWL(0 0 10u {volts:g})\nR_{names[net]} src_{names[net]} {names[net]} 0.05")
    if not any(PIECES[p["type"]]["sim"] not in ("", "CONN", "NONE", "SHORT") for p in circuit["composants"]):
        raise ValueError("Ce circuit ne contient rien qu'Atlas sache simuler.")
    for n in names.values():
        if n != "0":
            lines.append(f"Rfuite_{n} {n} 0 1e10")                        # évite un nœud sans référence quand une puce est retirée
    duration = duration or _duration(circuit)
    step = duration / 2000
    text = "\n".join(["* " + re.sub(r"[^\x20-\x7e]", "?", circuit["nom"]), MODELS.strip(), *extra, *lines, ".options reltol=0.003 method=gear",
                      f".tran {step:g} {duration:g} 0 {step:g} uic", ".end"])
    return text, notes, skipped, names, duration


def _ne555(ref, at):
    """NE555 : pont diviseur, deux comparateurs, bascule et transistor de décharge."""
    g, v, trig, out, rst, ctrl, thr, dis = (at(n) for n in "18234567")
    return "\n".join([f"R{ref}1 {v} {ctrl} 5k", f"R{ref}2 {ctrl} h_{ref} 5k", f"R{ref}3 h_{ref} {g} 5k",
                      f"B{ref}S b_{ref} 0 V = V({rst},{g}) < 0.7 ? 0 : (V({trig},{g}) < V(h_{ref},{g}) ? 1 : (V({thr},{g}) > V({ctrl},{g}) ? 0 : (V(q_{ref}) > 0.5 ? 1 : 0)))",
                      f"R{ref}Q b_{ref} q_{ref} 1k", f"C{ref}Q q_{ref} 0 100p",
                      f"B{ref}O o_{ref} {g} V = V(q_{ref}) > 0.5 ? max(0, V({v},{g})-1.4) : 0.1", f"R{ref}O o_{ref} {out} 10",
                      f"B{ref}D x_{ref} 0 V = 1-V(q_{ref})", f"S{ref} {dis} {g} x_{ref} 0 SWDI", f"R{ref}V {v} {g} 3k"])


def _duration(circuit):
    """Durée utile : quelques fois la plus grande constante de temps RC, entre 5 ms et 10 s."""
    values = lambda sim: [number(p["valeur"]) or 0 for p in circuit["composants"] if PIECES[p["type"]]["sim"] == sim]
    r, c = values("R") + values("POT"), values("C")
    if any(p["type"] == "ne555" for p in circuit["composants"]) and r and c:
        return min(10.0, max(0.005, 6 * sum(sorted(r)[-2:]) * max(c)))
    return min(10.0, max(0.005, 5 * max(r, default=0) * max(c, default=0)))


def simulate(circuit, library, run=None, pressed=(), duration=None, folder=None):
    """Lance la simulation dans un programme à part. Renvoie courbes, valeurs finales et remarques."""
    text, notes, skipped, names, duration = netlist(circuit, pressed, duration)
    if not library:
        raise ValueError("ngspice manque dans ton KiCad : réinstalle KiCad avec son simulateur.")
    source = Path(folder) / "simulation.cir"
    source.write_text(text, encoding="ascii", errors="replace")
    args = [sys.executable, str(Path(__file__).with_name("ngspice.py")), str(library), str(source), str(duration)]
    if run:
        _, raw = run(args, timeout=150)
    else:
        raw = subprocess.run(args, capture_output=True, text=True, timeout=150, creationflags=NO_WINDOW).stdout
    line = next((x for x in reversed(raw.splitlines()) if x.startswith("{")), "")
    try:
        data = json.loads(line)
    except ValueError:
        raise ValueError("Le simulateur s'est arrêté sans donner de résultat.") from None
    if "erreur" in data:
        raise ValueError("Le simulateur n'a pas pu calculer ce circuit. (Détail : " + data["erreur"][:300] + ")")
    return report(circuit, data, names, notes, skipped, duration)


def report(circuit, data, names, notes, skipped, duration):
    time, volts, amps = data["temps"], data["tensions"], data["courants"]
    curves = {net: volts[n.lower()] for net, n in names.items() if n.lower() in volts}
    rows = [{"nom": net, "fin": v[-1], "min": min(v[len(v) // 2:]), "max": max(v[len(v) // 2:])} for net, v in curves.items()]
    source = supplies(circuit)
    alive = sorted((r for r in rows if r["nom"] not in source), key=lambda r: r["min"] - r["max"])
    kept = [r["nom"] for r in alive[:MAX_CURVES - 1]] + list(source)[:1]
    drawn = {}
    for net, volts_in in source.items():
        i = amps.get("v_" + names[net].lower())
        if i:
            half = [abs(x) for x in i[len(i) // 2:]]
            drawn[net] = {"volts": volts_in, "moyen": sum(half) / len(half), "max": max(half)}
    owner = {(r, n): net for net, ends in circuit["liaisons"].items() for r, n in ends}
    at = lambda ref, n: [0.0] * len(time) if owner.get((ref, n)) == "GND" else curves.get(owner.get((ref, n)))
    parts, alerts = [], []
    for p in circuit["composants"]:
        if PIECES[p["type"]]["sim"] not in ("R", "LED"):
            continue
        a, b = at(p["ref"], "1"), at(p["ref"], "2")
        if not a or not b:
            continue
        if p["type"] == "led":
            i = amps.get("@d" + p["ref"].lower() + "[id]")
            if not i:
                continue
            top = max(i[len(i) // 4:])
            parts.append({"ref": p["ref"], "texte": f"{top * 1000:.1f} mA au plus" if top > 1e-4 else "éteinte"})
            if top > 0.03:
                alerts.append(f"{p['ref']} : {top * 1000:.0f} mA traversent cette LED. Une LED de 5 mm supporte 20 mA : augmente sa résistance.")
        else:
            half = range(len(time) // 2, len(time))
            heat = sum((a[k] - b[k]) ** 2 for k in half) / len(half) / number(p["valeur"])
            parts.append({"ref": p["ref"], "texte": f"{heat * 1000:.0f} mW" if heat >= 1e-3 else "moins de 1 mW"})
            if heat > 0.25:
                alerts.append(f"{p['ref']} : {heat:.2f} W, or la résistance prévue supporte 0,25 W. Prends un modèle plus gros ou une valeur plus grande.")
    rhythm = {}
    for r in alive:
        if r["max"] - r["min"] > 0.5 and (f := frequency(time, curves[r["nom"]])):
            rhythm[r["nom"]] = f
    return {"duree": duration, "temps": time, "courbes": {n: curves[n] for n in kept}, "tensions": rows, "alimentations": drawn, "composants": parts, "alertes": alerts,
            "frequences": rhythm, "notes": notes, "ignores": skipped}


def frequency(time, values):
    """Fréquence d'un signal répété, mesurée entre ses montées. None s'il ne se répète pas au moins deux fois."""
    middle = (max(values[len(values) // 3:]) + min(values[len(values) // 3:])) / 2
    ups = [time[i] for i in range(1, len(values)) if values[i - 1] < middle <= values[i]]
    ups = ups[1:] if len(ups) > 3 else ups
    return round((len(ups) - 1) / (ups[-1] - ups[0]), 4) if len(ups) > 2 else None

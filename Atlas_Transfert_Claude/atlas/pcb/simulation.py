"""Simulation d'un circuit simple avec ngspice, livré avec KiCad.

v0.51.0 : le circuit vit. Un bouton est appuyé pendant l'essai, le jour tombe sur une photorésistance, un moteur est branché, une carte programmable
consomme et commande ses sorties (``essai.py``). Le programme lui-même n'est pas exécuté, et la réponse le dit : Atlas ne fait jamais semblant.
v0.71.0 : moteurs, piles, coups de tension et tolérances des pièces (``reel.py``).
Les modèles sont génériques : les ordres de grandeur sont justes, pas la dernière décimale.
"""
import functools
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from .cartes import BOARDS, IDLE, REGULATORS
from .circuit import number
from .essai import Bench, supplies
from .kicad import NO_WINDOW
from .pieces import PIECES
from .reel import BREAK, Spread, esr, motor, robust
from .verdict import report

MODELS = """.model DGEN D(IS=14n N=1.8 RS=0.03 CJO=15p BV=1000)
.model DSIG D(IS=2.5n N=1.75 RS=0.6 CJO=4p BV=100)
.model DSCH D(IS=2u N=1.1 RS=0.05 CJO=110p BV=40)
.model QNPN NPN(IS=2e-14 BF={gain:.0f} VAF=70 CJE=11p CJC=4p TF=0.4n RB=10 RC=1)
.model QPNP PNP(IS=2e-14 BF={gain:.0f} VAF=50 CJE=11p CJC=4p TF=0.6n RB=10 RC=1)
.model QPOW NPN(IS=1e-12 BF=50 VAF=100 RC=0.1 RB=2)
.model MPOW NMOS(LEVEL=1 VTO=1.7 KP=40 LAMBDA=0.01 RD=0.01 RS=0.01)
.model MSIG NMOS(LEVEL=1 VTO=2.0 KP=0.25 LAMBDA=0.01 RD=0.8 RS=0.8)
.model PPOW PMOS(LEVEL=1 VTO=-3.2 KP=15 LAMBDA=0.01 RD=0.05 RS=0.05)
.model SWOP SW(VT=0.5 VH=0.1 RON=0.05 ROFF=1e9)
.model SWDI SW(VT=0.5 VH=0.1 RON=10 ROFF=1e9)
.model SWCO SW(VT=2.125 VH=1.625 RON=0.05 ROFF=1e9)
.model SWNC SW(VT=-2.125 VH=1.625 RON=0.05 ROFF=1e9)
.model SWPB SW(VT=0.5 VH=0.1 RON=0.05 ROFF=1e9)
"""
LEDS = {"rouge": 1.8, "red": 1.8, "orange": 2.0, "jaune": 2.0, "yellow": 2.0, "verte": 2.1, "vert": 2.1, "green": 2.1, "bleue": 3.0, "bleu": 3.0, "blue": 3.0, "blanche": 3.0, "blanc": 3.0, "white": 3.0}


def _led(value, spread):
    drop = next((v for k, v in LEDS.items() if k in value.lower()), 1.9)
    drop = spread.drop(drop)
    return f"D(IS={20e-3 / 2.718281828 ** (drop / (2.0 * 0.02585)):.4g} N=2.0 RS=3)"          # 20 mA à la tension habituelle de cette couleur


def netlist(circuit, chosen=None, driven=None, spread=None):
    """(texte SPICE, notes, pièces ignorées, nœuds, banc d'essai). ``chosen`` : réglages de l'essai choisis par la personne. ``spread`` : pièces un peu différentes de leur valeur écrite."""
    spread = spread or Spread()
    owner = {(r, n): net for net, ends in circuit["liaisons"].items() for r, n in ends}
    node = lambda net: "0" if net == "GND" else "n_" + re.sub(r"\W", lambda m: f"_{ord(m[0]):x}_", net.lower())
    names = {n: node(n) for n in circuit["liaisons"]}
    bench = Bench(circuit, chosen or {}, driven)
    lines, extra, notes, skipped, probes = [], [], list(bench.notes), [], []
    for p in circuit["composants"]:
        ref, kind, sim, value = p["ref"], p["type"], PIECES[p["type"]]["sim"], p["valeur"]
        at = lambda n: names[owner[ref, n]] if (ref, n) in owner else f"libre_{ref.lower()}_{n.lower()}"
        v = number(value)
        v = spread.value(kind, v) if v and kind in ("resistance", "photoresistance", "thermistance", "condensateur", "condensateur_polarise", "inductance", "potentiometre") else v
        if kind in ("photoresistance", "thermistance"):
            lines.append(f"B{ref} {at('1')} {at('2')} I = V({at('1')},{at('2')})/({bench.varying(ref, v)})")
        elif sim == "R":
            lines.append(f"R{ref} {at('1')} {at('2')} {v:g}")
        elif sim == "C":
            lines.append(f"C{ref} {at('1')} m_{ref} {v:g}\nR{ref} m_{ref} {at('2')} {esr(v):g}" if kind == "condensateur_polarise" else f"C{ref} {at('1')} {at('2')} {v:g}")
        elif sim == "L":
            lines.append(f"L{ref} {at('1')} m_{ref} {v:g}\nR{ref} m_{ref} {at('2')} 0.5")
        elif sim in ("D", "DS", "LED", "DZ"):
            model = {"D": "DSIG" if kind == "diode_signal" else "DGEN", "DS": "DSCH"}.get(sim) or "D" + ref
            if sim == "LED":
                extra.append(f".model {model} {_led(value, spread)}")
            if sim == "DZ":
                extra.append(f".model {model} D(IS=2n N=1.7 RS=5 BV={number(value) or 5.1:g} IBV=5m)")
            lines.append(f"D{ref} {at('2')} {at('1')} {model}")
            probes.append(f"@d{ref}[id]")
        elif sim in ("NPN", "PNP"):
            lines.append(f"Q{ref} {at('1')} {at('2')} {at('3')} Q{sim}")
            probes.append(f"@q{ref}[ic]")
        elif sim == "NPND":
            lines.append(f"Q{ref}A {at('2')} {at('1')} m_{ref} QPOW\nQ{ref}B {at('2')} m_{ref} {at('3')} QPOW\nR{ref} m_{ref} {at('3')} 5k")
            probes.append(f"@q{ref}b[ic]")
        elif sim in ("NMOS", "PMOS"):
            lines.append(f"M{ref} {at('2')} {at('1')} {at('3')} {at('3')} {'MPOW' if sim == 'NMOS' else 'PPOW'}\nD{ref} "
                         + (f"{at('3')} {at('2')}" if sim == "NMOS" else f"{at('2')} {at('3')}") + " DGEN")
            probes.append(f"@m{ref}[id]")
        elif sim == "NMOSP":
            lines.append(f"M{ref} {at('3')} {at('2')} {at('1')} {at('1')} MSIG\nD{ref} {at('1')} {at('3')} DSIG")
            probes.append(f"@m{ref}[id]")
        elif sim.startswith("REG"):
            low = sim == "REG3.3"
            i, g, o = (at("3"), at("1"), at("2")) if low else (at("1"), at("2"), at("3"))
            lines.append(f"B{ref} m_{ref} {g} V = min({sim[3:]}, max(0, V({i},{g})-{REGULATORS[kind][1]}))\nR{ref} m_{ref} s_{ref} 0.02\nV{ref} s_{ref} {o} 0\nB{ref}I {i} {g} I = 0.005+i(V{ref})")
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
            part = min(0.999, max(0.001, bench.value(ref) / 100))
            lines.append(f"R{ref}A {at('1')} {at('2')} {v * part:g}\nR{ref}B {at('2')} {at('3')} {v * (1 - part):g}")
        elif sim == "SW":
            lines.append(f"V{ref}K k_{ref} 0 {bench.wave(ref)}\nS{ref} {at('1')} {at('2')} k_{ref} 0 SWPB")
        elif sim == "SPDT":
            lines.append(f"V{ref}K k_{ref} 0 {bench.wave(ref)}\nS{ref}C {at('2')} {at('3')} k_{ref} 0 SWPB\nB{ref}N x_{ref} 0 V = 1-V(k_{ref})\nS{ref}A {at('2')} {at('1')} x_{ref} 0 SWPB")
        elif sim == "RELAIS":                                            # colle à 3,75 V, relâche à 0,5 V, comme un relais 5 V SRD
            lines.append(f"L{ref} {at('2')} m_{ref} 50m\nR{ref} m_{ref} {at('5')} 70\nB{ref} c_{ref} 0 V = abs(V({at('2')},{at('5')}))\nS{ref}O {at('1')} {at('3')} c_{ref} 0 SWCO\n"
                         f"S{ref}F {at('1')} {at('4')} 0 c_{ref} SWNC")
        elif sim == "OPTO":
            lines.append(f"D{ref} {at('1')} m_{ref} DSIG\nV{ref} m_{ref} {at('2')} 0\nB{ref} {at('4')} {at('3')} I = max(0, i(V{ref}))*tanh(max(0, V({at('4')},{at('3')}))*5)")
        elif sim == "BUZ":
            lines.append(f"R{ref} {at('1')} {at('2')} 160")
        elif sim == "SHORT":
            lines.append(f"R{ref} {at('1')} {at('2')} 0.2")
        elif kind == "uln2003":
            for i in range(1, 8):
                if (ref, str(i)) in owner:
                    out = at(str(17 - i))
                    lines.append(f"R{ref}I{i} {at(str(i))} {at('8')} 10k\nB{ref}I{i} c_{ref}{i} 0 V = V({at(str(i))},{at('8')}) > 2.2 ? 1 : 0\nD{ref}O{i} {out} m_{ref}{i} DGEN\n"
                                 f"S{ref}O{i} m_{ref}{i} {at('8')} c_{ref}{i} 0 SWPB\nD{ref}K{i} {out} {at('9')} DGEN")
        elif kind == "pont_h":
            for a, y, en in (("2", "3", "1"), ("7", "6", "1"), ("10", "11", "9"), ("15", "14", "9")):
                if (ref, y) in owner:
                    lines.append(f"B{ref}Y{y} m_{ref}{y} {at('4')} V = V({at(a)},{at('4')}) > 2.3 ? max(0, V({at('8')},{at('4')})-1.4) : 1\nB{ref}E{y} c_{ref}{y} 0 V = V({at(en)},{at('4')}) > 2.3 ? 1 : 0\n"
                                 f"S{ref}Y{y} m_{ref}{y} s_{ref}{y} c_{ref}{y} 0 SWOP\nV{ref}Y{y} s_{ref}{y} {at(y)} 0\nB{ref}V{y} {at('8')} {at('4')} I = max(0, i(V{ref}Y{y}))")
        elif kind in BOARDS:
            lines.append(_board(ref, kind, bench, names))
            if ref not in bench.driven:
                skipped.append(f"le programme de {bench.board(ref)}".replace("de le ", "du "))
        elif kind in IDLE:
            power = next((names[owner[ref, x["num"]]] for x in PIECES[kind]["pins"] if x["role"] == "power_in" and owner.get((ref, x["num"])) not in (None, "GND")), None)
            if power:
                lines.append(f"B{ref} {power} 0 I = {IDLE[kind]:g}*min(1, max(0, V({power})/3))")
            skipped.append(f"les messages de {ref} ({PIECES[kind]['label']})")
        elif sim not in ("CONN", "NONE"):
            skipped.append(f"{ref} ({PIECES[kind]['label']})")
        if kind in BREAK:                                                # une bobine coupée d'un coup : la tension monte jusqu'à la casse
            high, low = {"transistor_npn": "13", "transistor_pnp": "31", "mosfet_n_petit": "31", "mosfet_p": "32"}.get(kind, "23")
            lines.append(f"D{ref}V {at(low)} {at(high)} DV{ref}\nE{ref}V n_pic_{ref} 0 {at(high)} {at(low)} 1")
            extra.append(f".model DV{ref} D(IS=1e-15 N=3 RS=1 BV={BREAK[kind] * 1.2:g} IBV=1m)")
    for ref, load in bench.loads.items():
        if load["ampères"] > 0 and load["moteur"]:
            lines.append(motor(ref, names[load["de"]], names[load["vers"]], load["volts"], load["ampères"]))
        elif load["ampères"] > 0:
            lines.append(f"R{ref}Z {names[load['de']]} {names[load['vers']]} {load['volts'] / load['ampères']:g}")
    sources = bench.sources
    if not sources:
        raise ValueError("Atlas ne sait pas quelle tension appliquer. Écris-la dans la colonne « Volts » d'un fil, par exemple 5 pour 5V.")
    for net, volts in sources.items():                                   # alimentation montée en 10 µs, comme un vrai branchement
        _, real, ohms = bench.supply(net, volts)
        real = spread.supply(real)
        wave = bench.wave(net, real) if net in bench.controls else f"PWL(0 0 10u {real:g})"
        lines.append(f"V_{names[net]} src_{names[net]} 0 {wave}\nR_{names[net]} src_{names[net]} {names[net]} {ohms:g}")
    if not any(PIECES[p["type"]]["sim"] not in ("", "CONN", "NONE", "SHORT") or p["type"] in BOARDS for p in circuit["composants"]):
        raise ValueError("Ce circuit ne contient rien qu'Atlas sache simuler.")
    for n in names.values():
        if n != "0":
            lines.append(f"Rfuite_{n} {n} 0 1e10")                        # évite un nœud sans référence quand une puce est retirée
    step = bench.duration / 2000
    text = "\n".join(["* " + re.sub(r"[^\x20-\x7e]", "?", circuit["nom"]), MODELS.strip().replace("{gain:.0f}", f"{spread.gain():.0f}"), *extra, *lines, f".options reltol=0.003 method=gear temp={spread.temp}", ".save all " + " ".join(probes).lower(),
                      f".tran {step:g} {bench.duration:g} 0 {step:g} uic", ".end"])
    return text, notes, skipped, names, bench


def _board(ref, kind, bench, names):
    """Carte programmable : elle consomme, et ses sorties suivent la tension qu'elle reçoit. Sous 75 % de sa tension, elle ne démarre pas."""
    board, power, out, drawn = BOARDS[kind], bench.power[ref], [], []
    volts = f"V({names[power]})" if power else f"{board['niveau']:g}"
    level = bench.level[ref]
    for net, mode in bench.pins[ref].items():
        tag = f"{ref}_{names[net]}"
        if mode == "lecture":
            if (ref, net) in bench.pullups:
                out.append(f"R{tag}U {names[net]} u_{tag} 45k\nB{tag}U u_{tag} 0 V = {volts} > {0.75 * level:g} ? min({level:g}, {volts}) : 0")
            continue
        out.append(f"V{tag}K k_{tag} 0 {bench.wave(ref + '.' + net)}\nB{tag} o_{tag} 0 V = {volts} > {0.75 * level:g} ? V(k_{tag})*min({level:g}, {volts}) : 0\n"
                   f"R{tag} o_{tag} s_{tag} {board['ohms']}\nV{tag} s_{tag} {names[net]} 0")
        drawn.append(f"max(0, i(V{tag}))")
    if power and board["habituel"]:
        out.append(f"B{ref}I {names[power]} 0 I = " + "+".join([f"{board['habituel']:g}*min(1, max(0, {volts}/{level:g}))", *drawn]))
    return "\n".join(out) or f"* {ref} : aucune broche en essai"


def _ne555(ref, at):
    """NE555 : pont diviseur, deux comparateurs, bascule et transistor de décharge."""
    g, v, trig, out, rst, ctrl, thr, dis = (at(n) for n in "18234567")
    return "\n".join([f"R{ref}1 {v} {ctrl} 5k", f"R{ref}2 {ctrl} h_{ref} 5k", f"R{ref}3 h_{ref} {g} 5k",
                      f"B{ref}S b_{ref} 0 V = V({rst},{g}) < 0.7 ? 0 : (V({trig},{g}) < V(h_{ref},{g}) ? 1 : (V({thr},{g}) > V({ctrl},{g}) ? 0 : (V(q_{ref}) > 0.5 ? 1 : 0)))",
                      f"R{ref}Q b_{ref} q_{ref} 1k", f"C{ref}Q q_{ref} 0 100p",
                      f"B{ref}O o_{ref} {g} V = V(q_{ref}) > 0.5 ? max(0, V({v},{g})-1.4) : 0.1", f"R{ref}O o_{ref} {out} 10",
                      f"B{ref}D x_{ref} 0 V = 1-V(q_{ref})", f"S{ref} {dis} {g} x_{ref} 0 SWDI", f"R{ref}V {v} {g} 3k"])


def simulate(circuit, library, run=None, chosen=None, folder=None, driven=None, spread=None):
    """Lance la simulation dans un programme à part. Renvoie le verdict, les courbes, les valeurs finales et les remarques."""
    text, notes, skipped, names, bench = netlist(circuit, chosen, driven, spread)
    if not library:
        raise ValueError("ngspice manque dans ton KiCad : réinstalle KiCad avec son simulateur.")
    source = Path(folder) / "simulation.cir"
    source.write_text(text, encoding="ascii", errors="replace")
    args = [sys.executable, str(Path(__file__).with_name("ngspice.py")), str(library), str(source), str(bench.duration)]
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
    return report(circuit, data, names, notes, skipped, bench)


def variations(circuit, library, nominal, run=None, chosen=None, folder=None, say=lambda *_: None):
    """Le même essai avec des pièces décalées dans leurs tolérances, une alimentation à 5 % près, et de 5 à 45 °C. None si aucun calcul n'aboutit."""
    seed = hashlib.sha256(json.dumps([circuit["composants"], circuit["liaisons"]], sort_keys=True).encode()).hexdigest()[:12]      # mêmes essais à chaque fois
    return robust(functools.partial(simulate, circuit, library, run, chosen, folder, None), nominal, seed, say)

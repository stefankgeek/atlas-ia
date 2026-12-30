"""Des pièces comme en vrai (v0.71.0) : une pile faiblit, un moteur force au démarrage, une bobine coupée donne un coup de tension, et deux résistances
marquées 10k ne font jamais exactement 10k.

``Spread`` décale les valeurs d'un essai dans les tolérances habituelles. ``robust`` refait le calcul plusieurs fois et dit ce qui change.
Sources des ordres de grandeur : résistances E24 à 5 %, condensateurs chimiques à 20 %, céramiques à 10 %, BC547B (gain de 200 à 450), port USB de 4,75 à 5,25 V,
résistance interne d'une pile 9 V neuve (environ 1,7 ohm) et d'une AA neuve (environ 0,15 ohm) dans les notices Energizer.
"""
import random
import re
import time

TRIALS, BUDGET = 6, 40                                          # nombre d'essais, et secondes au plus pour tous
TOLERANCE = {"resistance": 0.05, "photoresistance": 0.2, "thermistance": 0.05, "condensateur": 0.1, "condensateur_polarise": 0.2, "inductance": 0.2, "potentiometre": 0.2}
# Tension que chaque interrupteur supporte entre ses deux broches de puissance (V), et celle où il casse vraiment dans le calcul.
BREAK = {"transistor_npn": 45, "transistor_pnp": 45, "darlington_npn": 60, "mosfet_n": 55, "mosfet_n_petit": 60, "mosfet_p": 100}
START, SPIN = 5, 0.02                                           # un petit moteur demande 5 fois son courant pour démarrer, et prend sa vitesse en 20 ms environ


class Spread:
    """Décalage des pièces pour un essai. Sans argument : les valeurs écrites sur les pièces."""

    def __init__(self, side=0, seed=None):
        self.side, self.luck = side, random.Random(seed) if seed is not None else None
        self.temp = 25 if not (side or self.luck) else (5 if side < 0 else 45) if side else self.luck.choice((5, 25, 45))

    def draw(self):
        return self.luck.uniform(-1, 1) if self.luck else self.side

    def value(self, kind, v):
        """Une résistance faible va avec un condensateur faible : les deux essais extrêmes poussent dans le même sens."""
        return v * (1 + TOLERANCE.get(kind, 0) * self.draw())

    def supply(self, volts):
        return volts * (1 + 0.05 * self.draw())

    def gain(self):
        return 290 * (1.55 ** self.draw())                      # de 187 à 450

    def drop(self, volts):
        return volts + 0.15 * self.draw()                       # tension d'une LED


def sources(volts):
    """Alimentations proposées pour cette tension : {clé: (texte, volts, ohms internes)}. La première ne change rien au calcul habituel."""
    out = {"stable": ("Bloc d'alimentation stable", volts, 0.05)}
    if 4.7 <= volts <= 5.3:
        out["usb"] = ("Port USB et câble long", volts, 0.4)
    if 8.5 <= volts <= 9.5:
        out |= {"pile9": ("Pile 9 V neuve", 9.0, 1.7), "pile9_usee": ("Pile 9 V presque vide", 7.2, 8.0)}
    cells = round(volts / 1.5)
    if 2 <= cells <= 8 and abs(volts - 1.5 * cells) < 0.05 and not 8.5 <= volts <= 9.5:
        out |= {"piles": (f"{cells} piles AA neuves", 1.5 * cells, 0.15 * cells), "piles_usees": (f"{cells} piles AA presque vides", 1.1 * cells, 0.6 * cells)}
    if 3.6 <= volts <= 4.2:
        out |= {"lithium": ("Batterie au lithium protégée", volts, 0.15), "lithium_basse": ("Batterie au lithium presque vide", 3.2, 0.3)}
    if 11.5 <= volts <= 14:
        out |= {"plomb": ("Batterie 12 V au plomb", 12.6, 0.03), "plomb_basse": ("Batterie 12 V déchargée", 11.0, 0.15)}
    return out


def motor(ref, a, b, volts, amps):
    """Moteur à courant continu : bobinage, et tension qu'il fabrique en tournant. À pleine vitesse, il prend le courant donné ; arrêté, cinq fois plus."""
    ohms = volts / (START * amps)
    back = volts - ohms * amps
    return (f"V{ref}Z {a} z1_{ref} 0\nR{ref}Z z1_{ref} z2_{ref} {ohms:g}\nL{ref}Z z2_{ref} z3_{ref} {ohms * 2e-4:g}\nB{ref}Z z3_{ref} {b} V = {back:g}*V(n_tour_{ref})\n"
            f"B{ref}W 0 n_tour_{ref} I = i(V{ref}Z)/{amps:g}\nR{ref}W n_tour_{ref} 0 1\nC{ref}W n_tour_{ref} 0 {SPIN * START:g}")


def esr(farads):
    """Résistance interne d'un condensateur chimique courant : environ 60 µs divisées par sa valeur."""
    return min(10.0, max(0.03, 60e-6 / farads))


def _plain(text):
    """Une phrase sans ses mesures : « clignote 1,2 fois par seconde » et « 1,4 fois » racontent la même chose."""
    return re.sub(r"[\d,]+", "#", re.sub(r"clignote.*|bipe.*|bat.*|donne .*|varie .*|mesure .*|se répète .*", lambda m: m[0].split()[0].rstrip(","), text))


def robust(simulate, nominal, seed, say=lambda *_: None):
    """Refait l'essai avec des pièces décalées. ``simulate(spread)`` rend un résultat complet. Rend ce qui change, avec le nombre d'essais où cela arrive."""
    plans = [Spread(-1), Spread(1), *(Spread(seed=f"{seed}-{k}") for k in range(TRIALS - 2))]
    base, known = {_plain(t) for t in nominal["resume"]}, {_plain(t) for t in nominal["alertes"]}
    told, alerts, rhythm, bad, done, end = {}, {}, {n: [f, f] for n, f in nominal["frequences"].items()}, 0, 0, time.monotonic() + BUDGET
    for k, spread in enumerate(plans):
        if time.monotonic() > end:
            break
        say(f"Essai avec des pièces un peu différentes ({k + 1} sur {len(plans)})…", 50 + 45 * k / len(plans))
        try:
            out = simulate(spread)
        except ValueError:                                      # un calcul refusé n'est pas une panne du circuit : il ne compte pas
            continue
        done += 1
        lines = {_plain(t): t for t in out["resume"]}
        fresh, hot = {k: t for k, t in lines.items() if k not in base}, {_plain(t): t for t in out["alertes"] if _plain(t) not in known}
        for bag, seen in ((told, fresh), (alerts, hot)):
            for key, text in seen.items():
                bag.setdefault(key, [text, 0])[1] += 1
        bad += bool(fresh or hot)
        for n, f in out["frequences"].items():
            if n in rhythm:
                rhythm[n] = [min(rhythm[n][0], f), max(rhythm[n][1], f)]
    if not done:
        return None
    rows = lambda bag: [{"texte": t, "fois": n} for t, n in sorted(bag.values(), key=lambda x: -x[1])][:8]
    return {"essais": done, "pareils": done - bad, "change": rows(told), "alertes": rows(alerts), "rythmes": {n: v for n, v in rhythm.items() if v[1] > v[0] * 1.02}}

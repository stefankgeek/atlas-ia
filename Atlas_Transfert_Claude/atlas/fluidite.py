"""Garder Windows fluide (v0.57.0) : les tâches de fond laissent la carte graphique et le processeur quand la personne se sert du PC.

La carte qui calcule affiche souvent aussi le bureau. Une lecture qui dure des heures fait alors attendre la barre des tâches et le menu Démarrer.
Seules les tâches de fond attendent : le chat, l'agent et ce que la personne vient de lancer elle-même travaillent toujours.
Windows seulement : ailleurs, l'activité de la personne n'est pas mesurée et rien n'attend.
"""
import ctypes
import os
import sys
import threading

from .installation import read, write

FILE = "fluidite.json"
MODES = ("attendre", "pleine")
DEFAULT = {"background": "attendre"}
QUIET = 120             # secondes sans souris ni clavier avant de reprendre
FULL_SCREEN = (2, 3, 4)     # QUNS_BUSY, QUNS_RUNNING_D3D_FULL_SCREEN, QUNS_PRESENTATION_MODE : jeu, film ou présentation en plein écran


def load(path):
    mode = read(path, FILE).get("background")
    return {"background": mode if mode in MODES else DEFAULT["background"]}


def idle_seconds():
    """Secondes depuis la dernière action à la souris ou au clavier, ou None si Windows ne répond pas."""
    if os.name != "nt":
        return None

    class Info(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("time", ctypes.c_uint32)]
    info = Info(ctypes.sizeof(Info), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return None
    return ((ctypes.windll.kernel32.GetTickCount() - info.time) & 0xFFFFFFFF) / 1000     # ce compteur revient à zéro tous les 49 jours


def full_screen():
    """Un jeu, un film ou une présentation occupe tout l'écran, même sans toucher à la souris."""
    if os.name != "nt":
        return False
    state = ctypes.c_int()
    return ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0 and state.value in FULL_SCREEN


class Fluidity:
    def __init__(self, path, share, idle=idle_seconds, screen=full_screen, every=1):
        self.path, self.share, self.idle, self.screen, self.every = path, share, idle, screen, every
        self.power = None               # v0.68.0 : chaque apprentissage a son propre choix dans « Configuration »
        self.config, self.stop = load(path), threading.Event()
        share.calm = self
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def in_use(self):
        """La personne se sert du PC. None : impossible à savoir."""
        try:
            idle = self.idle()
            return None if idle is None else idle < QUIET or bool(self.screen())
        except (OSError, AttributeError):
            return None

    def must_wait(self):
        return self.config["background"] == "attendre" and self.in_use() is True

    def waits(self, job):
        if self.share.yields(job):
            return True
        kind = getattr(job, "KIND", "")
        if self.power is not None and kind:
            return self.power.idle_only(kind) and self.in_use() is True
        return getattr(job, "patient", False) and self.must_wait()

    def view(self):
        use = self.in_use()
        return {"config": self.config, "available": use is not None, "in_use": bool(use)}

    def configure(self, data):
        if data.get("background") not in MODES:
            raise ValueError("Réglage invalide.")
        self.config = {"background": data["background"]}
        write(self.path, FILE, self.config)
        if self.power is not None:
            self.power.fluid(self.config["background"] == "attendre")
        return self.view()

    def _loop(self):
        """La personne revient pendant une génération de fond : elle est coupée tout de suite, et l'étape sera refaite."""
        while not self.stop.wait(self.every):
            try:
                job = self.share.holder
                if job is not None and self.waits(job):
                    self.share.rest(job)
            except Exception as exc:
                print("Fluidité :", repr(exc), file=sys.stderr)

    def close(self):
        self.stop.set()

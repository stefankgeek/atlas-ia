"""La fenêtre répond-elle ? (v0.86.0) Chaque page d'Atlas donne un signe de vie. Quand une page visible n'en donne plus, Atlas le note dans son activité.

Une page figée ne peut rien écrire elle-même : c'est le serveur qui le remarque. Rien n'est gardé d'autre que l'état du dessin 3D."""
import threading
import time

SILENT = 15                 # secondes sans signe d'une page visible : elle est figée
TICK = 2
PAGES = 8
QUALITIES = {"low": "Basse", "medium": "Moyenne", "high": "Haute", "max": "Maximale", "auto": "Auto"}


def number(value, top):
    return round(min(top, max(0, value))) if isinstance(value, (int, float)) and not isinstance(value, bool) and value == value else 0


class Pulse:
    def __init__(self, say, clock=time.monotonic):
        self.say, self.clock = say, clock
        self.lock, self.stop, self.pages = threading.Lock(), threading.Event(), {}
        self.last = clock()

    def start(self):
        threading.Thread(target=self._run, daemon=True, name="pouls").start()

    def close(self):
        self.stop.set()

    def _run(self):
        while not self.stop.wait(TICK):
            self.look()

    def beat(self, data):
        """Signe de vie d'une page. ``seen`` faux : cachée, fermée, ou arrêtée par une question de Windows ; son silence est alors normal."""
        ident, now, back = str(data.get("id") or "")[:40], self.clock(), None
        if not ident:
            raise ValueError("Page inconnue.")
        with self.lock:
            old = self.pages.pop(ident, None)
            if old and old["told"]:
                back = now - old["at"]
            if data.get("seen") is True:
                while len(self.pages) >= PAGES:
                    self.pages.pop(next(iter(self.pages)))
                self.pages[ident] = {"at": now, "told": False, "live": data.get("window") == "live", "drawn": data.get("drawn") is True,
                                     "quality": data.get("quality") if data.get("quality") in QUALITIES else "auto",
                                     "points": number(data.get("points"), 10 ** 7), "gpu": number(data.get("gpu"), 10 ** 6)}
        if back is not None:
            self.say("atlas", f"La fenêtre répond de nouveau, après {round(back)} secondes.")
        return {"ok": True}

    def look(self):
        now = self.clock()
        with self.lock:
            asleep, self.last = now - self.last > TICK + 8, now
            if asleep:                                  # le PC dormait : le silence des pages ne prouve rien
                for p in self.pages.values():
                    p["at"] = now
            silent = [p for p in self.pages.values() if not p["told"] and now - p["at"] >= SILENT]
            for p in silent:
                p["told"] = True
        for p in silent:
            self.say("erreur", self.describe(p))

    @staticmethod
    def describe(p):
        text = f"{'La fenêtre Neural Live' if p['live'] else 'La fenêtre d’Atlas'} ne répond plus depuis {SILENT} secondes."
        if not p["drawn"]:
            return text + " La grande vue 3D était fermée."
        return text + f" La 3D était ouverte, en qualité « {QUALITIES[p['quality']]} »" + (f", avec {p['points']:,} points".replace(",", " ") if p["points"] else "") + (f". Dernière image : {p['gpu']} ms de carte graphique" if p["gpu"] else "") + "."

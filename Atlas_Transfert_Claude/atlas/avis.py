"""Avis d'Atlas (v0.34.0) : une notification Windows, et une ligne dans l'interface, quand un travail finit ou attend la personne."""
import os
import subprocess
import threading
import time

APP = "{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe"      # identité déclarée dans Windows, exigée pour afficher un avis
# Le texte passe par des variables d'environnement, jamais dans la commande : il ne peut donc rien exécuter.
SCRIPT = """$ErrorActionPreference='Stop'
[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]|Out-Null
$x=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$t=$x.GetElementsByTagName('text')
$t.Item(0).AppendChild($x.CreateTextNode($env:ATLAS_AVIS_TITRE))|Out-Null
$t.Item(1).AppendChild($x.CreateTextNode($env:ATLAS_AVIS_TEXTE))|Out-Null
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:ATLAS_AVIS_APP).Show([Windows.UI.Notifications.ToastNotification]::new($x))"""


def clean(text, limit):
    return "".join(c if c.isprintable() else " " for c in str(text))[:limit]


def windows(title, text, wait=False):
    """True si la commande est partie (ou a réussi, avec ``wait``)."""
    if os.name != "nt":
        return False
    shell = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    try:
        p = subprocess.Popen([shell, "-NoProfile", "-NonInteractive", "-Command", SCRIPT], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             env={**os.environ, "ATLAS_AVIS_TITRE": clean(title, 80), "ATLAS_AVIS_TEXTE": clean(text, 200), "ATLAS_AVIS_APP": APP},
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return p.wait(timeout=30) == 0 if wait else True
    except (OSError, subprocess.TimeoutExpired):
        return False


class Notices:
    def __init__(self):
        self.lock, self.rows, self.next = threading.Lock(), [], 1
        self.send = windows

    def add(self, title, text, kind="info", **more):
        with self.lock:
            row = {"n": self.next, "at": time.time(), "title": clean(title, 80), "text": clean(text, 300), "kind": kind, **more}
            self.next += 1
            self.rows = (self.rows + [row])[-50:]
        threading.Thread(target=self.send, args=(title, text), daemon=True).start()
        return row

    def since(self, n=0):
        with self.lock:
            return {"last": self.next - 1, "rows": [r for r in self.rows if r["n"] > n]}

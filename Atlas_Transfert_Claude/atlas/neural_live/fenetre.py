"""La fenêtre de surveillance : une seconde fenêtre d'Atlas-IA.exe, qui ne montre qu'Atlas Neural Live.

Elle est lancée par le serveur : elle se ferme donc avec Atlas. Sans Atlas-IA.exe (Linux, mode console), l'interface ouvre une fenêtre du navigateur.
"""
import os
import subprocess

from ..updater import APP_DIR

PROGRAM = APP_DIR / "Atlas-IA.exe"
MARK = b"--neural-live"            # option absente des Atlas-IA.exe d'avant la v0.59.0, qui ouvriraient un second Atlas


def forward(pid):
    """Ramène devant la fenêtre de ce programme. Faux s'il n'en a pas."""
    import ctypes
    from ctypes import wintypes
    user, found = ctypes.WinDLL("user32"), []
    visit = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def look(hwnd, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(wintypes.HWND(hwnd)):
            if user.IsIconic(wintypes.HWND(hwnd)):
                user.ShowWindow(wintypes.HWND(hwnd), 9)          # SW_RESTORE
            user.SetForegroundWindow(wintypes.HWND(hwnd))
            found.append(hwnd)
            return False
        return True
    user.EnumWindows(visit(look), 0)
    return bool(found)


def leaving(process):
    """Sans fenêtre, ce programme s'ouvre encore ou finit de se fermer : vrai s'il se ferme dans les 3 secondes."""
    try:
        process.wait(3)
        return True
    except subprocess.TimeoutExpired:
        return False


class Window:
    def __init__(self, program=PROGRAM):
        self.program, self.process, self.checked = program, None, None

    def _knows(self):
        """Vrai si ce programme connaît l'option. Relu seulement quand le fichier change."""
        try:
            at = self.program.stat().st_mtime_ns
            if self.checked is None or self.checked[0] != at:
                self.checked = at, MARK in self.program.read_bytes()
            return self.checked[1]
        except OSError:
            return False

    def open(self, port):
        """{"window": True} si la fenêtre s'ouvre ou est déjà là ; False : à l'interface d'ouvrir une fenêtre du navigateur."""
        if os.name != "nt" or not self._knows():
            return {"window": False}
        if self.process and self.process.poll() is None and (forward(self.process.pid) or not leaving(self.process)):
            return {"window": True, "already": True}
        try:
            self.process = subprocess.Popen([str(self.program), MARK.decode(), str(int(port))], cwd=self.program.parent, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError:
            return {"window": False}
        return {"window": True}

    def close(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()

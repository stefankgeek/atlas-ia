"""Petit coffre des jetons de connexion (v0.36.0) : Google et connecteurs distants.

Sur Windows, le contenu est chiffré par Windows (DPAPI) : seul le compte Windows qui l'a écrit peut le relire. Ailleurs, le fichier n'est lisible
que par son propriétaire. Un coffre illisible (autre compte, autre PC) est vu comme vide : il suffit de se reconnecter.
"""
import json
import os
import threading
from pathlib import Path

from .worker import secure_write


def _dpapi(data, protect):
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]
    crypt, kernel = ctypes.WinDLL("crypt32", use_last_error=True), ctypes.WinDLL("kernel32")
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    buffer = ctypes.create_string_buffer(data, len(data))
    source, out = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), Blob()
    call = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    if not call(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(out)):      # 1 : jamais de fenêtre
        raise OSError(ctypes.get_last_error(), "coffre Windows")
    try:
        return ctypes.string_at(out.data, out.size)
    finally:
        kernel.LocalFree(ctypes.cast(out.data, ctypes.c_void_p))


class Safe:
    def __init__(self, path):
        self.file, self.lock = Path(path) / "coffre.bin", threading.RLock()

    def _all(self):
        try:
            raw = self.file.read_bytes()
            data = json.loads(_dpapi(raw, False) if os.name == "nt" else raw)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def get(self, key):
        with self.lock:
            return self._all().get(key)

    def set(self, key, value):
        with self.lock:
            data = self._all()
            data.pop(key, None)
            if value is not None:
                data[key] = value
            if not data:
                self.file.unlink(missing_ok=True)
                return
            raw = json.dumps(data).encode()
            secure_write(self.file, _dpapi(raw, True) if os.name == "nt" else raw)

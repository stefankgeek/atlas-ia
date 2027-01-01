"""Voix (v0.9.5) : dictée transcrite localement par faster-whisper (modèle Whisper, CPU, int8).

La lecture à voix haute utilise les voix de Windows (synthèse du navigateur intégré) ou une belle voix
installée (``speech.py``) : rien n'est envoyé sur Internet. faster-whisper est optionnel : « Vérifier & réparer » l'installe ;
le modèle Whisper (environ 470 Mo pour « small ») est téléchargé une fois, au premier usage."""
import importlib.util
import os
import re
import sys
import tempfile
import threading
import time
from pathlib import Path

MAX_AUDIO = 25 * 1024 * 1024
EXT = {".webm", ".ogg", ".wav", ".mp3", ".m4a", ".mp4", ".flac"}
_model, _name = None, ""
_lock = threading.Lock()


def available():
    return importlib.util.find_spec("faster_whisper") is not None


def broken():
    """faster-whisper 1.2 ne sait pas lire un enregistrement avec PyAV 19 ou plus récent."""
    from importlib.metadata import PackageNotFoundError, version
    try:
        return int(version("av").split(".")[0]) >= 19
    except (PackageNotFoundError, ValueError):
        return False


def model_name(ram_gb=0):
    """« small » si la RAM le permet (meilleur en français), sinon « base ». Forçable par ATLAS_WHISPER."""
    forced = os.getenv("ATLAS_WHISPER", "").strip()
    if forced:
        return forced
    return "small" if (ram_gb or 0) >= 8 else "base"


def status(ram_gb=0):
    return {"available": available(), "model": model_name(ram_gb), "loaded": _model is not None}


def _cached(name):
    """Dossier où Hugging Face range ce modèle Whisper, partagé avec les autres programmes."""
    return Path(os.getenv("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub" / ("models--Systran--faster-whisper-" + name)


def possible():
    """onnxruntime, dont la dictée a besoin, n'existe pas encore pour les Python plus récents que 3.14."""
    return sys.version_info < (3, 15)


def fetch_model(data_dir, ram_gb=0, log=print):
    """Télécharge le modèle Whisper d'avance, pour que la première dictée réponde tout de suite. Un échec n'est pas grave : il viendra alors."""
    from .setup_auto import _run, record_installed
    name = model_name(ram_gb)
    if _cached(name).is_dir():
        return True
    log("Téléchargement du modèle de dictée…")
    ok = _run([sys.executable, "-c", "import sys;from faster_whisper.utils import download_model;download_model(sys.argv[1])", name], log, timeout=3600)
    if _cached(name).is_dir():
        record_installed(data_dir, "dictee", item=_cached(name).name)
    if not ok:
        log("Modèle de dictée non téléchargé : Atlas le prendra à la première dictée.")
    return ok


def transcribe(raw, ext=".webm", ram_gb=0, language=None, data_dir=None, limit=MAX_AUDIO):
    """Texte prononcé dans l'enregistrement. Lève RuntimeError si faster-whisper manque."""
    global _model, _name
    if not raw:
        raise ValueError("Enregistrement vide.")
    if limit and len(raw) > limit:
        raise ValueError("Enregistrement trop long (25 Mo maximum).")
    ext = ext if ext in EXT or limit is None and re.fullmatch(r"\.\w{2,5}", ext) else ".webm"        # le vrai format est reconnu par PyAV
    if not available():
        raise RuntimeError("Dictée indisponible : ouvre « Vérifier & réparer » pour installer la reconnaissance vocale locale.")
    from faster_whisper import WhisperModel
    name = model_name(ram_gb)
    fd, path = tempfile.mkstemp(suffix=ext)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
        with _lock:
            if _model is None or _name != name:
                new = not _cached(name).is_dir()
                _model, _name = WhisperModel(name, device="cpu", compute_type="int8"), name
                if data_dir and new and _cached(name).is_dir():
                    from .setup_auto import record_installed
                    record_installed(data_dir, "dictee", item=_cached(name).name)
            start = time.monotonic()
            segments, info = _model.transcribe(path, language=language, beam_size=1, vad_filter=True)
            text = " ".join(s.text.strip() for s in segments).strip()
        return {"text": text, "language": getattr(info, "language", ""), "seconds": round(time.monotonic() - start, 2), "model": name}
    finally:
        try:
            os.remove(path)
        except OSError:
            pass

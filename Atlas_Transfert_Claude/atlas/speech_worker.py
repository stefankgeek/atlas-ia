"""Processus séparé qui fait parler Kokoro : python speech_worker.py <dossier de la voix>.

Il est séparé d'Atlas pour deux raisons : sa mémoire est rendue quand il s'arrête, et ses fichiers peuvent alors être
supprimés (Windows garde occupés les fichiers d'un programme en marche).

Entrée : une ligne JSON {"text", "speaker"} par phrase. Sortie : une ligne JSON {"bytes"} suivie du son WAV, ou {"error"}.
Il s'arrête quand Atlas ferme son entrée.
"""
import array
import ctypes
import io
import json
import os
import re
import sys
import wave

# Kokoro lit des phonèmes. espeak-ng les écrit en alphabet international ; quelques sons doubles y ont un seul signe
# (même table que misaki, l'outil d'origine de Kokoro).
SOUNDS = {"a^ɪ": "I", "a^ʊ": "W", "d^z": "ʣ", "d^ʒ": "ʤ", "e^ɪ": "A", "o^ʊ": "O", "ə^ʊ": "Q", "t^s": "ʦ", "t^ʃ": "ʧ", "ɔ^ɪ": "Y"}
SAID = {"Atlas": "Atlasse"}                               # mots dont espeak-ng oublie une lettre
MARKS = re.compile(r"\s*([;:,.!?…]+)(?=\s|$)\s*")          # « 25,5 » garde sa virgule


def clean(sounds):
    """Phonèmes d'espeak-ng -> phonèmes de Kokoro."""
    sounds = re.sub(r"\([^)]*\)", "", sounds)               # (en)…(fr) : marque d'un mot étranger
    for old, new in SOUNDS.items():
        sounds = sounds.replace(old, new)
    return re.sub(r"\s+", " ", sounds.replace("^", "").replace("-", "")).strip()


def phonemes(text, speak):
    """espeak-ng oublie la ponctuation, dont Kokoro se sert pour ses pauses : on la remet entre les morceaux."""
    for word, said in SAID.items():
        text = re.sub(rf"\b{word}\b", said, text)
    text = re.sub(r"[«»“”\"()\[\]{}]", " , ", text)
    text = re.sub(r"\s[–—-]\s", ", ", text)
    out = ""
    for i, part in enumerate(MARKS.split(text)):
        if i % 2:
            mark = "…" if part.startswith("...") else part[0]
            if out and out[-1] not in ";:,.!?…":
                out += mark
            elif out and out[-1] == ",":
                out = out[:-1] + mark
        elif part.strip():
            sounds = clean(speak(part))
            if sounds:
                out += (" " if out else "") + sounds
    return out


def espeak(folder):
    import espeakng_loader
    lib = ctypes.CDLL(espeakng_loader.get_library_path())
    if lib.espeak_Initialize(2, 0, str(espeakng_loader.get_data_path()).encode(), 0) < 0 or lib.espeak_SetVoiceByName(b"fr"):
        raise RuntimeError("espeak-ng ne démarre pas en français.")
    call = lib.espeak_TextToPhonemes
    call.restype, call.argtypes = ctypes.c_char_p, [ctypes.POINTER(ctypes.c_void_p), ctypes.c_int, ctypes.c_int]

    def speak(text):
        buffer = ctypes.create_string_buffer(text.encode("utf-8") + b"\0")
        cursor, out = ctypes.c_void_p(ctypes.addressof(buffer)), []
        while cursor.value:                                 # un appel par groupe de mots ; 0x82 : alphabet international, sons liés par « ^ »
            out.append((call(ctypes.byref(cursor), 1, 0x82 | ord("^") << 8) or b"").decode("utf-8", "replace"))
        return " ".join(out)
    return speak


def wav(samples, rate):
    data = array.array("h", (int(max(-1.0, min(1.0, x)) * 32767) for x in samples))
    if sys.byteorder == "big":
        data.byteswap()
    out = io.BytesIO()
    with wave.open(out, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(data.tobytes())
    return out.getvalue()


def main():
    folder = sys.argv[1]
    # La sortie ne sert qu'aux réponses : les messages des bibliothèques vont dans le journal.
    out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    sys.path.insert(0, os.path.join(folder, "libs"))
    import sherpa_onnx as so
    speak = espeak(folder)
    path = lambda name: os.path.join(folder, "modele", name)
    kokoro = so.OfflineTtsKokoroModelConfig(model=path("model.onnx"), voices=path("voices.bin"), tokens=path("tokens.txt"))
    threads = max(1, min(4, (os.cpu_count() or 2) // 2))    # la moitié du processeur au plus : le PC reste fluide
    engine = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(kokoro=kokoro, num_threads=threads)))
    for line in sys.stdin.buffer:
        try:
            ask = json.loads(line)
            sounds = phonemes(ask["text"], speak)
            if not sounds:
                raise ValueError("Rien à lire.")
            config = so.GenerationConfig()
            config.sid = int(ask["speaker"])
            config.phoneme_codepoints = [[ord(c) for c in sounds]]
            audio = engine.generate("", config)
            if not len(audio.samples):
                raise RuntimeError("Aucun son produit.")
            data = wav(audio.samples, audio.sample_rate)
            out.write(json.dumps({"bytes": len(data)}).encode() + b"\n" + data)
        except Exception as exc:
            out.write(json.dumps({"error": str(exc) or type(exc).__name__}).encode() + b"\n")
        out.flush()


if __name__ == "__main__":
    main()

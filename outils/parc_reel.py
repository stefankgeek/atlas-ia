"""Essai réel du mini-datacenter sur cette machine : moteur officiel, vraie IA, vrai appareil dans un programme séparé.

Mesure le PC seul et réparti, coupe l'appareil au milieu d'une réponse, entraîne un petit réseau à plusieurs, puis installe une petite IA sur l'appareil.
Le PC et l'appareil partagent ici le même processeur et le réseau est interne : ces vitesses ne disent rien de deux machines séparées.

    python outils/parc_reel.py [dossier de travail]
"""
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Atlas_Transfert_Claude"))
WORK = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="parc-"))
os.environ["ATLAS_APPAREIL"] = str(WORK / "modele")

from atlas.background import EngineShare                         # noqa: E402
from atlas.evolutive.store import Store                          # noqa: E402
from atlas.llamacpp import LlamaCpp                              # noqa: E402
from atlas.load import LoadMonitor                               # noqa: E402
from atlas.parc import Parc, appareil, porte, strategie                     # noqa: E402

porte.addresses = lambda: ["127.0.0.1"]
report = {"systeme": platform.platform(), "puce": platform.machine(), "python": platform.python_version()}


def step(name, value):
    report[name] = value
    print("##", name, ":", json.dumps(value, ensure_ascii=False), flush=True)


def until(test, seconds, what):
    end = time.monotonic() + seconds
    while not test():
        if time.monotonic() > end:
            raise SystemExit("Trop long : " + what)
        time.sleep(0.2)


class Engine:
    hub, download = None, {"active": False}

    def __init__(self):
        self.cancel_event = threading.Event()

    def release_ollama(self):
        pass

    def unload(self):
        self.llama.stop()

    def capabilities(self, name):
        return ["completion"]


def too_big(parc, s, ident):
    """Petit modèle MoE déclaré plus gros que la mémoire libre : carte ou processeur, appareil et disque doivent servir ensemble."""
    name, path = "stories-moe", WORK / "stories15M_MOE-F16.gguf"
    if not path.is_file():
        appareil.download("https://huggingface.co/ggml-org/stories15M_MOE/resolve/main/stories15M_MOE-F16.gguf", path, 73466432, "1240dfc1957df9f3550dd6c1d9e64b466fc2f452d8bc34bd4e45e1a1e2ca6055", lambda p: None, name)
    before, spots = s.neurolab.source, parc.strategy.spots
    s.neurolab.source = lambda n: (path, {})
    m = strategie.anatomy([str(path)])
    base = m["total"] - sum(m["experts"]) + m["kv"] * strategie.CTX * len(m["layers"])
    lack = {"cpu": base + max(m["experts"]) * 1.2, "rpc": strategie.SPARE + max(m["experts"]) * 2.2, "gpu": 0}
    parc.strategy.spots = lambda ids: [{**x, "free": lack[x["kind"]]} for x in spots(ids)]
    try:
        parc.strategy.launch(name)
        until(lambda: not parc.strategy.running, 600, "essais d'une IA trop grosse")
        rows = parc.config["results"][name]["rows"] if name in parc.config["results"] else []
        step("ia_trop_grosse", [{k: x.get(k) for k in ("label", "lecture", "ecriture", "parts", "error") if x.get(k)} for x in rows])
        if parc.strategy.error:
            raise SystemExit(parc.strategy.error)
        together = next(x for x in parc.strategy.history() if x["id"] == "cohesion")
        assert not together["error"] and together["appareils"][0]["id"] == ident and any(p[0].startswith("RPC") and p[1] for p in together["parts"]), together
        assert any(x["id"] == "ssd" and not x["error"] for x in parc.strategy.history()) or any(x["id"].startswith("couches") for x in parc.strategy.history())
    finally:
        s.neurolab.source, parc.strategy.spots = before, spots
        parc.strategy.stop()


def main():
    data, name = WORK / "pc", "qwen3-0.6b"
    shutil.rmtree(data, ignore_errors=True)
    (data / "evolutive").mkdir(parents=True)
    step("appareil", appareil.describe())
    model = next(m for m in appareil.MODELS if m[0] == name)
    path = WORK / model[2]
    if not path.is_file():
        appareil.download("https://huggingface.co/%s/resolve/%s/%s" % (model[1], model[6], model[2]), path, model[3], model[4], lambda p: None, name)
    begin = time.monotonic()
    appareil.install_engine()
    step("moteur_installe_s", round(time.monotonic() - begin, 1))

    class Llama(LlamaCpp):
        folder = property(lambda self: appareil.engine_folder())

        def prepare(self, stop=None):
            pass

        def binary(self):
            return appareil.program("llama-server")
    LlamaCpp.folder = Llama.folder                                 # les essais de la stratégie passent par la classe d'origine
    engine = Engine()
    s = types.SimpleNamespace(path=data, engine=engine, chat_lock=threading.Lock(), load=LoadMonitor(), cluster=types.SimpleNamespace(list=lambda: []), activity=types.SimpleNamespace(say=lambda *a, **k: print("  ", a[1], flush=True)))
    engine.llama = s.llama = Llama(data, engine)
    s.share = EngineShare(engine, s.chat_lock)
    s.neurolab = types.SimpleNamespace(models=lambda: [{"name": name, "gb": model[3] / 1e9, "ok": True, "arch": "qwen3"}], source=lambda n: (path, {}))
    s.evolutive = types.SimpleNamespace(mode="classique", store=Store(data / "evolutive" / "evolutive.db"), dir=data / "evolutive")
    parc = Parc(s)
    parc.config.update(port=0, auto=False)
    parc.start()
    parc.switch(True)
    home, device = WORK / "appareil", None
    shutil.rmtree(home, ignore_errors=True)
    env = {**os.environ, "ATLAS_APPAREIL": str(home), "PYTHONUTF8": "1"}
    client = [sys.executable, appareil.__file__]
    try:
        r = subprocess.run([*client, "relier", parc.invite()["invitation"], "--nom", "Essai", "--fixe", "--sans-demarrer"], env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        if r.returncode:
            raise SystemExit(r.stderr)
        device = subprocess.Popen([*client, "travailler"], env=env)
        ident = parc.config["devices"][0]["id"]
        until(lambda: parc.config["devices"][0]["bench"].get("sha"), 120, "mesure")
        step("mesures", parc.config["devices"][0]["bench"])
        parc.measure("pc")
        until(lambda: parc.config["bench"].get("sha"), 120, "mesure du PC")
        for mode in ("auto", "capacite"):                          # capacité : garde la meilleure répartition qui utilise l'appareil
            parc.config["mode"] = mode
            parc.strategy.launch(name)
            until(lambda: not parc.strategy.running, 900, "essais")
            if parc.strategy.error:
                raise SystemExit(parc.strategy.error + "\n" + (data / "llama.log").read_text(errors="replace")[-3000:])
            rows = parc.config["results"][name]["rows"]
            step("essais_" + mode, [{k: x.get(k) for k in ("label", "lecture", "ecriture", "attente_ms", "chargement", "parts", "error") if x.get(k)} for x in rows])
        step("choix", parc.strategy.active["label"])
        assert parc.strategy.active["devices"] == [ident], "l'appareil devait servir"
        text, seen, killed, after = "", 0, 0.0, 0
        ask = {"model": parc.strategy.active["name"], "messages": [{"role": "user", "content": "Raconte une longue histoire de phare."}], "think": False, "options": {"num_ctx": 4096, "num_predict": 160}}
        for piece in s.llama.stream(ask):
            text += piece["message"].get("content") or ""
            seen += 1
            if killed and not parc.strategy.active["devices"]:
                after += len(piece["message"].get("content") or "")
            if seen == 40:
                device.kill()
                killed = time.monotonic()
            elif killed and seen == 41 + 25:
                step("reprise_s", round(time.monotonic() - killed, 1))
        step("reponse", {"caracteres": len(text), "ecrits_sans_lui": after, "apres_la_perte": parc.strategy.active["label"], "debut": text[:80], "fin": text[-80:]})
        # Du texte écrit après la perte : c'est la reprise elle-même. La longueur totale, elle, dépend de l'humeur d'une toute petite IA.
        assert parc.strategy.degraded and not parc.strategy.active["devices"] and after > 0
        gone = time.monotonic()
        device = subprocess.Popen([*client, "travailler"], env=env)
        until(lambda: parc.live[ident]["seen"] > gone and parc.live[ident].get("share"), 60, "retour de l'appareil")     # les nouvelles d'avant la coupure ne comptent pas
        step("retour", "appareil revenu tout seul")
        parc.strategy.stop()
        too_big(parc, s, ident)
        parc.learning.launch("inversion", "commun", seed=5)
        until(lambda: not parc.learning.running, 600, "entraînement")
        if parc.learning.error:
            raise SystemExit(parc.learning.error)
        step("reseau_commun", {k: parc.learning.report[k] for k in ("sealed", "verdict", "seconds", "compute", "work")})
        assert parc.learning.report["sealed"] > 0.9
        parc.install_ai(ident, name)
        until(lambda: parc.config["devices"][0].get("ia_vitesse"), 300, "petite IA de l'appareil")
        parc.config["petites"] = True
        s.engine.resolve = lambda n: (name, None)
        answer = parc.write(types.SimpleNamespace(check=lambda: None), "Réponds seulement en JSON.", 'Donne la capitale de la France, sous la forme {"capitale": "..."}.', 200)
        step("ia_de_l_appareil", {"tokens_par_s": parc.config["devices"][0]["ia_vitesse"], "texte": answer})
        assert json.loads(answer)["capitale"]                      # une IA aussi petite se trompe parfois de ville : on vérifie le trajet, pas sa culture
    finally:
        parc.close()
        s.llama.stop()
        if device:
            device.terminate()
            device.wait(15)
        time.sleep(3)
    left = appareil.run(["tasklist"] if appareil.WINDOWS else ["ps", "-A", "-o", "args="], 20).count("ggml-rpc-server")
    step("programmes_restes", left)
    assert not left, "le moteur de l'appareil tourne encore"
    (WORK / "rapport.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

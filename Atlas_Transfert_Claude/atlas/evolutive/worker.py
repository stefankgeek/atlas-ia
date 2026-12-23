"""Processus de travail des moteurs (ACEE, DNGE, ANRE), supervisé par ATLAS Guardian.

Ordonnanceur permanent : traite la file de tâches persistante, puis, quand elle est vide,
choisit lui-même la prochaine étude, création, croissance ou expérience selon le mode. Les
tâches de l'utilisateur restent prioritaires : Guardian suspend ce processus pendant que tu
utilises ATLAS. Une tâche interrompue (pause, arrêt, redémarrage) est reprise grâce au bail.
"""
import argparse
import json
import os
import random
import sys
import time
import traceback
from pathlib import Path

from . import strict
from .store import Store

MODES = {
    "observation": {"acee.observe", "report.daily"},
    "élève": {"acee.observe", "acee.study", "acee.evaluate", "report.daily"},
    "hybride": {"acee.observe", "acee.study", "acee.evaluate", "report.daily"},
    "autonomie": {"acee.observe", "acee.study", "acee.evaluate", "report.daily"},
    "strict": {"acee.observe", "acee.study", "acee.evaluate", "dnge.create", "dnge.grow", "anre.generation", "anre.confirm",
               "anre.tokenizer", "report.daily"},
    "recherche": {"dnge.create", "dnge.grow", "anre.generation", "anre.confirm", "anre.tokenizer", "report.daily"},
    "évolution": {"acee.observe", "acee.study", "acee.evaluate", "dnge.create", "dnge.grow", "anre.generation", "anre.confirm",
                  "anre.tokenizer", "report.daily"},
}
TEACHER_MODES = {"élève", "hybride", "autonomie", "évolution"}
NEURAL_TASKS = ["addition"]


class Worker:
    def __init__(self, data_dir):
        self.data = Path(data_dir)
        self.store = Store(self.data / "evolutive.sqlite3")
        self.state = self.store.get_meta("evo_state", {}) or {}
        self.mode = self.state.get("mode", "observation")
        strict.install(self.store, self.mode == "strict")   # avant tout autre import de moteur
        threads = int(os.environ.get("ATLAS_EVO_THREADS", "1"))
        try:
            import torch
            torch.set_num_threads(max(1, threads))
        except ImportError:
            pass
        from .acee import ACEE
        teacher = None
        if self.mode in TEACHER_MODES and self.state.get("teacher", True):
            try:
                from .teacher import make_teacher
                teacher = make_teacher(self.state.get("teacher_model", ""))
                self.store.log("acee", f"Professeur disponible : {teacher.model} (ses réponses seront vérifiées, jamais crues).")
            except Exception as exc:
                self.store.log("acee", f"Aucun professeur LLM disponible ({str(exc)[:120]}). ACEE apprend seul.")
        self.acee = ACEE(self.store, teacher)
        self.dnge = self.anre = None
        try:
            from .dnge import DNGE, torch_available
            if torch_available():
                from .anre import ANRE
                self.dnge = DNGE(self.store, self.data / "evolutive", stop_check=self.should_stop)
                self.anre = ANRE(self.store, self.dnge)
            else:
                self.store.log("dnge", "PyTorch absent : DNGE et ANRE en attente. Lance INSTALLER_NEURONAL.bat.", "alerte")
        except Exception as exc:
            self.store.log("dnge", f"DNGE indisponible : {exc}", "alerte")
        self.allowed = set(MODES.get(self.mode, set()))
        if not self.dnge:
            self.allowed -= {"dnge.create", "dnge.grow", "anre.generation", "anre.confirm", "anre.tokenizer"}
        self.rng = random.Random()
        self.idle = 0
        self.store.log("système", f"Moteurs démarrés en mode {self.mode} (pid {os.getpid()}). Indépendance stricte : {'oui' if self.mode == 'strict' else 'non'}.")

    def should_stop(self):
        st = self.store.get_meta("evo_state", {}) or {}
        return not st.get("active") or st.get("mode") != self.mode

    # ------------------------------------------------------------------ choix autonome
    def plan(self):
        """File vide : les moteurs choisissent eux-mêmes leur prochaine activité (curiosité)."""
        today = time.strftime("%Y-%m-%d")
        if "report.daily" in self.allowed and self.store.get_meta("last_report_day") != today:
            return ("report.daily", {"day": today}, 10)
        choices = []
        if "acee.study" in self.allowed:
            nxt = self.acee.next_study()
            if nxt:
                choices.append((f"acee.{nxt['action']}", {"domain": nxt["domain"]}, 40))
        if "dnge.create" in self.allowed:
            for t in NEURAL_TASKS + [x for x in self.store.get_meta("extra_tasks", []) if x not in NEURAL_TASKS]:
                if not self.dnge.active(t):
                    choices.append(("dnge.create", {"task": t}, 35))
                    break
            else:
                plateau = self.store.get_meta("dnge_plateau", {})
                for t in NEURAL_TASKS:
                    if plateau.get(t, 0) < 3:
                        choices.append(("dnge.grow", {"task": t, "how": self.rng.choice(["élargir", "approfondir", "élaguer"])}, 30))
                        break
        if "anre.generation" in self.allowed:
            n = int(self.store.get_meta("anre_since_confirm", 0))
            choices.append(("anre.confirm" if n >= 3 else "anre.generation", {"task": "addition"}, 20))
        if not choices:
            return None
        return self.rng.choice(choices)

    # ------------------------------------------------------------------ exécution
    def run_task(self, t):
        k, p = t["kind"], t["payload"]
        if k == "acee.observe":
            return self.acee.observe(int(p["observation"]))
        if k == "acee.study":
            teacher = self.mode in TEACHER_MODES
            return self.acee.study(p["domain"], n=int(p.get("n", 20)), teacher_allowed=teacher)
        if k == "acee.evaluate":
            return self.acee.evaluate(p["domain"])
        if k == "dnge.create":
            return {k2: v for k2, v in self.dnge.create_for(p["task"], p.get("reason", "aucun réseau pour cette tâche")).items()}
        if k == "dnge.grow":
            try:
                r = self.dnge.grow(p["task"], p.get("how", "élargir"), steps=int(p.get("steps", 300)))
            except ValueError as exc:
                return {"non_applicable": str(exc)}
            plateau = self.store.get_meta("dnge_plateau", {})
            plateau[p["task"]] = 0 if r["accepted"] else plateau.get(p["task"], 0) + 1
            self.store.set_meta("dnge_plateau", plateau)
            return {"accepted": r["accepted"], "detail": r["detail"]}
        if k == "anre.generation":
            r = self.anre.generation(p.get("task", "addition"), size=int(p.get("size", 6)), steps=int(p.get("steps", 300)))
            self.store.set_meta("anre_since_confirm", int(self.store.get_meta("anre_since_confirm", 0)) + 1)
            return {"generation": r["generation"], "best": r["best"], "cost": r["cost"]}
        if k == "anre.confirm":
            self.store.set_meta("anre_since_confirm", 0)
            try:
                return self.anre.confirm(p.get("task", "addition"), seeds=int(p.get("seeds", 3)))
            except ValueError as exc:
                return {"non_applicable": str(exc)}
        if k == "anre.tokenizer":
            from .anre import bytes_vs_tokenizer
            root = Path(__file__).resolve().parents[2]
            texts = [f.read_text(encoding="utf-8", errors="ignore") for f in sorted(root.glob("GUIDE*.md"))]
            r = bytes_vs_tokenizer(texts, steps=int(p.get("steps", 400)), stop_check=self.should_stop)
            better = "octets" if r["octets"]["bits_par_octet"] < r["tokenizer"]["bits_par_octet"] else "tokenizer"
            self.store.experiment("anre", "Octets contre tokenizer (modèle de langage)",
                                  "Un réseau qui lit directement les octets peut égaler un réseau à tokenizer à budget égal.",
                                  "Même architecture GRU, même nombre de pas ; mesure en bits par octet sur un texte jamais vu (les guides d'ATLAS).",
                                  r, f"meilleur : {better}", {"durée_s": r["octets"]["durée_s"] + r["tokenizer"]["durée_s"]},
                                  f"Octets : {r['octets']['bits_par_octet']} bits/octet ({r['octets']['paramètres']} paramètres). "
                                  f"Tokenizer : {r['tokenizer']['bits_par_octet']} bits/octet ({r['tokenizer']['paramètres']} paramètres, vocabulaire {r['tokenizer']['vocabulaire']}). "
                                  "Un seul essai, petit corpus : ce n'est pas une conclusion générale.")
            return r
        if k == "report.daily":
            from .report import daily
            rep = daily(self.store, self.acee, p.get("day"))
            self.store.set_meta("report:" + rep["jour"], rep)
            self.store.set_meta("last_report_day", rep["jour"])
            return {"jour": rep["jour"], "résumé": rep["résumé"]}
        raise ValueError(f"Tâche inconnue : {k}")

    def loop(self):
        self.store.requeue_running()
        while True:
            self.store.set_meta("worker_heartbeat", time.time())
            if self.should_stop():
                self.store.log("système", "Arrêt des moteurs demandé : sortie propre.")
                return 0
            t = self.store.lease(sorted(self.allowed))
            if not t:
                nxt = self.plan()
                if nxt:
                    self.store.enqueue(nxt[0], nxt[1], nxt[2], unique=True)
                    continue
                self.idle += 1
                time.sleep(min(30, 1 + self.idle))
                continue
            self.idle = 0
            self.store.set_meta("worker_current_task", t["id"])
            try:
                result = self.run_task(t)
                self.store.finish(t["id"], result=result)
            except InterruptedError:
                self.store.execute("UPDATE tasks SET state='queued', lease_until=0 WHERE id=?", (t["id"],))
            except Exception as exc:
                self.store.finish(t["id"], error=f"{type(exc).__name__}: {exc}")
                self.store.log("système", f"Tâche {t['kind']} en échec : {exc}", "alerte", trace=traceback.format_exc()[-1500:])
            finally:
                self.store.set_meta("worker_current_task", None)
            time.sleep(0.2)   # respiration entre deux tâches


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    args = ap.parse_args()
    sys.exit(Worker(args.data_dir).loop())


if __name__ == "__main__":
    main()

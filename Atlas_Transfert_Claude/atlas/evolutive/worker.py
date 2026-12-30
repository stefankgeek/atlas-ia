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

from . import adl, consolidation, curriculum, demandes, distillation, eteint, expertise, fusion, inventer, machines, partition, reglage, strict, tasks_data
from .sensors import neural_capacity
from .store import Store

MODES = {
    "observation": {"acee.observe", "report.daily"},
    "élève": {"acee.observe", "acee.study", "acee.evaluate", "report.daily"},
    "hybride": {"acee.observe", "acee.study", "acee.evaluate", "report.daily"},
    "autonomie": {"acee.observe", "acee.study", "acee.evaluate", "report.daily"},
    "strict": {"acee.observe", "acee.study", "acee.evaluate", "dnge.create", "dnge.grow", "dnge.merge", "dnge.partition", "dnge.distill", "dnge.compress", "atlas.réglage", "atlas.exercice", "anre.generation", "anre.confirm",
               "anre.tokenizer", "report.daily"},
    "recherche": {"dnge.create", "dnge.grow", "dnge.merge", "dnge.partition", "dnge.distill", "dnge.compress", "atlas.réglage", "atlas.exercice", "anre.generation", "anre.confirm", "anre.tokenizer", "report.daily"},
    "évolution": {"acee.observe", "acee.study", "acee.evaluate", "dnge.create", "dnge.grow", "dnge.merge", "dnge.partition", "dnge.distill", "dnge.compress", "atlas.réglage", "atlas.exercice", "anre.generation", "anre.confirm",
                  "anre.tokenizer", "report.daily"},
}
TEACHER_MODES = {"élève", "hybride", "autonomie", "évolution"}
TEMPLATES = 4            # nombre de modèles de départ de l'usine (dnge.templates)
GROWTHS = ("élargir", "approfondir", "relier")
GOOD_DONOR, LINKS = 0.6, 3  # note minimale d'un réseau pour qu'un autre s'appuie dessus ; liaisons au plus par réseau
# v0.70.0 : matières proches. Un réseau essaie d'abord de se relier à un voisin, puis au meilleur des autres.
NEAR = ({"addition", "calcul", "ohm"}, {"parenthèses", "hexadécimal", "code"}, {"résistances", "ohm", "electronique"}, {"hexadécimal", "parité", "bases"}, {"inversion", "texte"})
DAY = 86400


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
            self.store.set_meta("pytorch_erreur", "")
        except ImportError as exc:
            # Un module que PyTorch cherche et ne trouve pas n'est pas PyTorch absent.
            self.store.set_meta("pytorch_erreur", "" if getattr(exc, "name", None) == "torch" else str(exc)[:300])
        except OSError as exc:                  # v0.63.1 : un fichier refusé par Windows arrêtait les moteurs, relancés sans fin
            self.store.set_meta("pytorch_erreur", str(exc)[:300])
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
                reglage.use(self.store, self.dnge)
                tasks_data.names(self.store)            # les exercices déjà inventés
                demandes.repair(self.store, self.dnge)
            else:
                self.store.log("dnge", f"PyTorch ne démarre pas : {why}. DNGE et ANRE attendent." if (why := self.store.get_meta("pytorch_erreur")) else "PyTorch absent : DNGE et ANRE attendent. « Vérifier & réparer » l'installe.", "alerte")
        except Exception as exc:
            self.store.log("dnge", f"DNGE indisponible : {exc}", "alerte")
        self.allowed = set(MODES.get(self.mode, set()))
        if self.dnge and self.mode in expertise.MODES:
            self.allowed.add("atlas.expert")
        if not self.dnge:
            self.allowed -= {"dnge.create", "dnge.grow", "dnge.merge", "dnge.partition", "dnge.distill", "dnge.compress", "atlas.réglage", "atlas.exercice", "anre.generation", "anre.confirm", "anre.tokenizer"}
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
        language_due = "acee.study" in self.allowed and (not self.store.get_meta("understanding_report") or not self.store.get_meta("program_language_report") or not self.store.get_meta("cooperation_067_benchmark") or not self.store.get_meta("routeur_appris_067_rapport") or not self.store.get_meta("autonomy_067_report"))
        if "report.daily" in self.allowed and (self.store.get_meta("last_report_day") != today or language_due):
            return ("report.daily", {"day": today}, 10)
        if "atlas.expert" in self.allowed and (nid := expertise.next_publication(self.store)) is not None:
            return ("atlas.expert", {"network": nid}, 38)
        choices = []
        if "acee.study" in self.allowed:
            nxt = self.acee.next_study()
            if nxt:
                choices.append((f"acee.{nxt['action']}", {"domain": nxt["domain"], **({"level":nxt["level"]} if "level" in nxt else {})}, 40))
        if "dnge.create" in self.allowed:
            # La boucle : prendre ses repères, régler ses moteurs, puis inventer, créer ou faire grandir, et toujours mesurer.
            if reglage.due(self.store):
                return ("atlas.réglage", {}, 45)
            if inventer.next_one(self.store, self.score):
                return ("atlas.exercice", {}, 36)
            nxt = self.next_network()
            if nxt:
                if nxt[0]=="dnge.grow" and nxt[1].get("how")=="élaguer" and "dnge.compress" in self.allowed and (candidate:=distillation.compression_candidate(self.dnge,nxt[1]["task"])):
                    choices.append(("dnge.compress",candidate,30))
                elif nxt[0]=="dnge.grow" and "dnge.partition" in self.allowed and (candidate:=partition.candidates(self.dnge,nxt[1]["task"])):
                    choices.append(("dnge.partition",candidate,30))
                elif nxt[0]=="dnge.grow" and "dnge.merge" in self.allowed and (candidate:=fusion.candidates(self.store)):
                    choices.append(("dnge.merge",candidate,30))
                elif nxt[0]=="dnge.grow" and "dnge.distill" in self.allowed and (candidate:=distillation.candidates(self.store)):
                    choices.append(("dnge.distill",candidate,30))
                else:
                    choices.append(nxt)
        if "anre.generation" in self.allowed:
            nxt = self.next_research()
            if nxt:
                choices.append(nxt)
        if not choices:
            return None
        # Faire naître et grandir passe avant le reste : trois fois plus souvent que l'étude ou la recherche d'architectures.
        return self.rng.choices(choices, [3 if c[0].startswith("dnge.") else 1 for c in choices])[0]

    # v0.63.0 : chaque réseau a son carnet : échecs de suite, tours passés, repos jusqu'à une date. Un moteur sans rien d'utile
    # à faire attend, au lieu de relancer sans fin une croissance impossible.
    def rest(self, book, name, change=None):
        rows = self.store.get_meta(book, {}) or {}
        row = {"échecs": 0, "tours": 0, "repos": 0, **rows.get(name, {})}
        if change is not None:
            row.update(change)
            self.store.set_meta(book, {**rows, name: row})
        return row

    def neural_tasks(self):
        """Les tâches connues, plus « quelle machine pour quelle tâche » dès que ce PC a assez de mesures."""
        ready = machines.ready(self.store) and not eteint.off(self.store, "réseau:" + machines.NAME)
        talk = [] if eteint.off(self.store, "réseau:" + demandes.NAME) else [demandes.NAME]
        return talk + tasks_data.names(self.store) + ([machines.NAME] if ready else [])

    def score(self, name):
        net = self.dnge.active(name)
        return json.loads(net["metrics"]).get("test_scellé", 0) if net else None

    @staticmethod
    def room():
        """Paramètres entraînables ici, d'après la mémoire libre du moment : les réseaux grandissent avec la machine."""
        try:
            import psutil
            return neural_capacity(psutil.virtual_memory().available / 4 / 1024 ** 3)["trainable_params"]
        except (ImportError, OSError):
            return 2_000_000

    def donors(self, name):
        """Réseaux auxquels celui-ci peut se relier, du plus prometteur au moins prometteur."""
        cur = self.dnge.active(name)
        if not cur or name in (machines.NAME, demandes.NAME):         # relus sans PyTorch, donc sans liaison
            return []
        have, tried = adl.links(json.loads(cur["spec"])["couches"]), self.rest("dnge_carnet", name).get("reliés", [])
        if len(have) >= LINKS:
            return []
        matter = lambda n: n.split("-")[1] if n.startswith("inv-") else n
        rows = []
        for t in tasks_data.names(self.store):
            net = self.dnge.active(t)
            if t == name or not net or net["id"] in tried or any(x.get("domaine") == t for x in have) or net["params"] + cur["params"] > self.room():
                continue
            score = json.loads(net["metrics"]).get("test_scellé", 0)
            if score < GOOD_DONOR or adl.link_depth(json.loads(net["spec"])["couches"]) >= adl.MAX_LINK_DEPTH:
                continue
            near = 2 if matter(t) == matter(name) else any({matter(t), matter(name)} <= group for group in NEAR)
            rows.append((near, score, net["id"]))
        return [i for _, _, i in sorted(rows, reverse=True)]

    def pick_growth(self, name):
        """Élargir, approfondir ou relier, selon ce qui a déjà aidé ce réseau. Une liaison possible a deux fois plus de chances."""
        evidence, ways = self.rest("dnge_carnet", name).get("plasticité", {}), GROWTHS if self.donors(name) else GROWTHS[:2]
        weights = []
        for how in ways:
            wins, tries = evidence.get(how, [0, 0])
            weights.append((.1 + (1 + wins) / (2 + tries)) * (2 if how == "relier" else 1))
        return self.rng.choices(ways, weights=weights)[0]

    def next_network(self):
        """Créer d'abord les réseaux qui manquent, puis faire grandir ou relier le plus faible de ceux qui ne se reposent pas."""
        now, rows, done = time.time(), [], []
        web = curriculum.web_demands(self.store)
        for t in sorted(self.neural_tasks(), key=lambda n: -curriculum.web_priority(n, web)):
            if self.rest("dnge_carnet", t)["repos"] > now:
                continue
            score = self.score(t)
            # Un réseau faible, né avant l'arrivée de nouveaux modèles de départ, repasse une fois par l'usine.
            if score is None or score < 0.9 and t not in (machines.NAME, demandes.NAME) and self.rest("dnge_carnet", t).get("modèles", 0) < TEMPLATES:
                return ("dnge.create", {"task": t, **({"reason": "réseau trop faible, nouveaux modèles de départ"} if score is not None else {})}, 35)
            if t == demandes.NAME:                      # il sert dans le chat : ce qui compte, ce sont les phrases écrites à la main
                score = demandes.score(self.store)
            (rows if score < 0.999 or t == demandes.NAME else done).append((score, t))       # tout juste : les autres passent d'abord
        if not rows and not done:
            return None
        rows = rows or done                             # tout est juste : seulement alors, une version plus petite est essayée
        score, t = min(rows, key=lambda row: (row[0] - min(.15, .02 * curriculum.web_priority(row[1], web)), row[1]))
        # Plus assez de mémoire pour grandir ici, ou tout est déjà juste : il se resserre. Sinon il grandit.
        how = "élaguer" if score >= 0.999 or self.dnge.active(t)["params"] * 2 > self.room() else self.pick_growth(t)
        tours = self.rest("dnge_carnet", t)["tours"]
        return ("dnge.grow", {"task": t, "how": how, "steps": min(4000, 1000 * 2 ** tours)}, 30)

    def next_research(self):
        """ANRE cherche pour la tâche la moins bien réussie, trois générations puis une confirmation, puis elle passe à une autre."""
        now, rows = time.time(), []
        for t in tasks_data.names(self.store):
            score = self.score(t)
            if score is not None and score < 0.98 and self.rest("anre_carnet", t)["repos"] <= now:
                rows.append((score, t))
        if not rows:
            return None
        web = curriculum.web_demands(self.store)
        t = min(rows, key=lambda row: (row[0] - min(.15, .02 * curriculum.web_priority(row[1], web)), row[1]))[1]
        done = self.rest("anre_carnet", t).get("générations", 0)
        return ("anre.confirm" if done >= 3 else "anre.generation", {"task": t}, 20)

    def grow(self, p):
        """Essaie la croissance demandée, sinon une autre qui convient à ce réseau."""
        name = p["task"]
        if name == machines.NAME:
            machines.refresh(self.store)
        if name == demandes.NAME:
            demandes.task()
        row, why = self.rest("dnge_carnet", name), ""
        for how in (p.get("how", GROWTHS[0]), *(g for g in GROWTHS if g != p.get("how") and self.score(name) < 0.999)):
            donor = next(iter(self.donors(name)), None) if how == "relier" else None
            try:
                r = self.dnge.grow(name, how, steps=int(p.get("steps", 1000)), seed=self.rng.randrange(1, 10 ** 6), donor=donor)
                break
            except ValueError as exc:
                why = str(exc)
        else:
            self.rest("dnge_carnet", name, {"échecs": 0, "repos": time.time() + 7 * DAY})
            return {"non_applicable": why, "repos_jours": 7}
        if name == demandes.NAME:
            r["accepted"] = demandes.keep_better(self.store, self.dnge, r["id"], r["accepted"])
        fails = 0 if r["accepted"] else row["échecs"] + 1
        change = {"échecs": fails}
        if donor and not r["accepted"]:                 # ce réseau-là n'a pas aidé : ne pas le reproposer tant qu'il n'a pas changé
            change["reliés"] = [*row.get("reliés", []), donor][-40:]
        # Le choix des mutations apprend uniquement à partir de la validation, jamais de la note scellée.
        before, after = r["before"].get("validation"),r["after"].get("validation")
        if isinstance(before,(int,float)) and isinstance(after,(int,float)) and 0<=before<=1 and 0<=after<=1:
            evidence=dict(row.get("plasticité",{}))
            wins,n=evidence.get(how,[0,0])
            old_size,new_size=r["before"].get("paramètres",0),r["after"].get("paramètres",0)
            gain=after>before or (after==before and 0<new_size<old_size)
            evidence[how]=[wins+int(gain),n+1]
            change["plasticité"]=evidence
        if fails >= 4:          # quatre essais sans progrès : repos de plus en plus long, puis des entraînements plus longs
            change.update({"échecs": 0, "tours": row["tours"] + 1, "repos": time.time() + min(4, .25 * 2 ** row["tours"]) * DAY})
            self.store.log("dnge", f"« {tasks_data.get(name)['titre']} » : quatre essais sans progrès mesuré. Repos, puis des entraînements plus longs.")
        self.rest("dnge_carnet", name, change)
        if r["accepted"] and name == machines.NAME:
            machines.publish(self.store, self.dnge)
        return {"accepted": r["accepted"], "how": how, "detail": r["detail"], "avant": r["before"].get("test_scellé"), "après": r["after"]["test_scellé"]}

    def confirm(self, p):
        """Confirmation d'ANRE. Une architecture qui gagne passe tout de suite à l'usine : la recherche sert enfin aux réseaux en service."""
        name = p.get("task", "addition")
        try:
            r = self.anre.confirm(name, seeds=int(p.get("seeds", 3)))
        except ValueError as exc:
            self.rest("anre_carnet", name, {"générations": 0, "repos": time.time() + DAY})
            return {"non_applicable": str(exc)}
        self.rest("anre_carnet", name, {"générations": 0, "repos": time.time() + DAY})
        if r["verdict"] == "amélioration confirmée" and self.dnge.active(name):
            row = self.store.one("SELECT spec FROM archs WHERE hash=?", (r["candidate"]["hash"],))
            made = self.dnge.create_for(name, "architecture confirmée par la recherche", candidates=[json.loads(row["spec"])], steps=2000, origin="usine (trouvé par ANRE)")
            r["réseau"] = {"id": made["id"], "intégré": made["accepted"]}
            if made["accepted"]:
                self.rest("dnge_carnet", name, {"échecs": 0, "tours": 0, "repos": 0})
        return r

    def tidy(self):
        """Une fois : retire de la file les tâches à vide laissées par la panne d'avant la v0.63.0. Aucun réseau ni résultat n'est touché."""
        if self.store.get_meta("dnge_réparé"):
            return
        with self.store.connect() as c:
            n = c.execute("DELETE FROM tasks WHERE state='done' AND kind IN ('dnge.grow','anre.confirm') AND result LIKE '{\"non_applicable\"%'").rowcount
        self.store.set_meta("dnge_réparé", time.time())
        self.store.set_meta("tâches_à_vide", n)
        if n:
            self.store.log("dnge", f"Croissance neuronale réparée : {n} tâches qui tournaient à vide retirées de la file. Les réseaux peuvent de nouveau grandir.")

    # ------------------------------------------------------------------ exécution
    def run_task(self, t):
        k, p = t["kind"], t["payload"]
        if p.get("task") and k.startswith(("dnge.", "anre.")) and any(eteint.off(self.store, x + p["task"]) for x in ("réseau:", "exercice:")) or k == "atlas.réglage" and eteint.off(self.store, "réglage"):
            return {"non_applicable": "éteint dans « Créations d'Atlas »"}
        if self.dnge and k.startswith(("dnge.", "anre.")):
            reglage.use(self.store, self.dnge)          # un réglage éteint ou rallumé compte dès l'entraînement suivant
        if k == "acee.observe":
            return self.acee.observe(int(p["observation"]))
        if k == "acee.study":
            teacher = self.mode in TEACHER_MODES
            return self.acee.study(p["domain"], n=int(p.get("n", 20)), teacher_allowed=teacher)
        if k == "acee.evaluate":
            if "level" in p:
                return consolidation.review(self.acee,p["domain"],int(p["level"]))
            return self.acee.evaluate(p["domain"])
        if k == "atlas.expert":
            if not expertise.enabled(self.store):
                return {"non_applicable": "experts désactivés"}
            return expertise.prepare(self.store, self.dnge, int(p["network"]))
        if k == "atlas.réglage":
            return reglage.tune(self.store, self.dnge)
        if k == "atlas.exercice":
            return inventer.invent(self.store, self.score) or {"non_applicable": "il reste assez à apprendre"}
        if k == "dnge.create":
            if p["task"] == machines.NAME:
                return machines.build(self.store, self.dnge)
            if p["task"] == demandes.NAME:
                return demandes.build(self.store, self.dnge)
            self.rest("dnge_carnet", p["task"], {"modèles": TEMPLATES})
            return {k2: v for k2, v in self.dnge.create_for(p["task"], p.get("reason", "aucun réseau pour cette tâche")).items()}
        if k == "dnge.grow":
            return self.grow(p)
        if k == "dnge.partition":
            return partition.run(self.dnge,p["task"],int(p["active"]))
        if k == "dnge.compress":
            return distillation.compress(self.dnge,p["task"],int(p["active"]))
        if k == "dnge.distill":
            return distillation.run(self.dnge,p["task"],int(p["active"]),int(p["donor"]))
        if k == "dnge.merge":
            return fusion.run(self.dnge,p["task"],int(p["active"]),int(p["donor"]))
        if k == "anre.generation":
            r = self.anre.generation(p.get("task", "addition"), size=int(p.get("size", 6)), steps=int(p.get("steps", 600)))
            name = p.get("task", "addition")
            row = self.rest("anre_carnet", name)
            # Plus rien de nouveau à essayer : on confirme tout de suite au lieu de chercher encore.
            self.rest("anre_carnet", name, {"générations": row.get("générations", 0) + 1 if r["evaluated"] else 3})
            return {"generation": r["generation"], "best": r["best"], "cost": r["cost"]}
        if k == "anre.confirm":
            return self.confirm(p)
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
            if "acee.study" in self.allowed:
                from .learned_router import train as train_router
                from .causal import benchmark as benchmark_causal
                router=train_router(self.store,rep["jour"],stop=self.should_stop)
                if router is None:
                    return {"jour":rep["jour"],"résumé":"Entraînement du routeur interrompu."}
                rep["routeur_appris"]=router
                from .autonomy_exam import daily as autonomy_benchmark
                rep["examen_multimoteur"]=autonomy_benchmark(self.store,rep["jour"])
                rep["raisonnement_causal"]=benchmark_causal(self.store,rep["jour"])
                from .cooperation import benchmark as cooperation_benchmark
                result=cooperation_benchmark(self.store,rep["jour"],stop=self.should_stop)
                if result is None:
                    return {"jour":rep["jour"],"résumé":"Contrôle des chaînes interrompu."}
                rep["coopération_native"]=result
                from .benchmark import run as native_benchmark, run_language
                rep["benchmark_natif"]=native_benchmark(self.acee,rep["jour"])
                rep["benchmark_langage_natif"]=run_language(self.acee,rep["jour"])
                from .circuit_skill import benchmark as circuit_benchmark
                rep["benchmark_circuit_natif"]=circuit_benchmark(self.acee,rep["jour"])
                from .code_skill import benchmark as code_benchmark
                rep["benchmark_code_natif"]=code_benchmark(self.store,rep["jour"])
                from .code_pipeline import benchmark as pipeline_benchmark
                rep["benchmark_pipeline_natif"]=pipeline_benchmark(self.store,rep["jour"])
                from .synthesis import benchmark as synthesis_benchmark
                rep["benchmark_synthese_natif"]=synthesis_benchmark(self.store,rep["jour"])
                from .structured_program import benchmark as projects_benchmark
                rep["benchmark_projets_nat"]=projects_benchmark(self.store,rep["jour"])
                from .program_language import report as program_report
                rep["program_language"]=program_report(self.store,rep["jour"])
                from .understanding import train
                result=train(self.store,rep["jour"],stop=self.should_stop)
                if result is None:
                    return {"jour":rep["jour"],"résumé":"Apprentissage du langage interrompu ; à reprendre."}
                rep["compréhension_native"]=result
                from .web_claims import report as claims_report
                rep["déclarations_web"]=claims_report(self.store)
                self.store.set_meta("web_claims_report",rep["déclarations_web"])
            self.store.set_meta("report:" + rep["jour"], rep)
            self.store.set_meta("last_report_day", rep["jour"])
            return {"jour": rep["jour"], "résumé": rep["résumé"]}
        raise ValueError(f"Tâche inconnue : {k}")

    def loop(self):
        self.store.requeue_running()
        self.tidy()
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

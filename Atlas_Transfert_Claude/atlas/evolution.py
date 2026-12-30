"""Gestion du cycle de vie des adaptations : opt-in, données approuvées, évaluation et rollback."""
import json
import os
import re
import subprocess
import threading
import time
import uuid
from pathlib import Path
from .brain import neural_python,PROJECT,offline_env
from .brain_config import BRAINS,IDENTITY,prepared_base,training_profile,recommend_training,free_disk,power_on_ac,base_revision,cpu_training_profile,CPU_TRAIN,CPU_MAX_LENGTH
from . import greffe,memory_training,morceaux,model_learning
from .experience import Experience,MIN_TRAIN,MIN_VALID,MIN_GAIN,decision
from .worker import secure_write

RID=re.compile(r"[a-f0-9]{32}")
DEFAULT={"enabled":False,"auto_activate":True,"base":"auto","min_new":10,"interval_hours":24,"steps":40,"learn_projects":False,"last_attempt":0,"last_digest":"","last_count":0,
       # v0.10.0 : entraînement avec la mémoire locale.
       "memory_selection":None,"memory_target":"auto","memory_last_digest":"",
       # v0.16.0 : limites réglables.
       "max_examples":memory_training.MAX_TRAIN,"min_gain":MIN_GAIN}
TARGET_ORDER=("gpu","remote","morceaux","cluster","cpu")
HOURS=3          # durée visée d'un entraînement morceau par morceau : le nombre de couches qui apprennent s'y adapte
KEPT=2           # versions apprises gardées prêtes dans Ollama (chacune pèse autant que l'IA) ; les autres se refont en quelques minutes
CLUSTER_REQUEST="managed_memory_request.json"

class Evolution:
    def __init__(self,path,memory,engine,engine_lock,cluster=None):
        self.data=Path(path);self.cluster=cluster;self.calm=self.power=None
        self.root=Path(path)/"neuronal";self.root.mkdir(parents=True,exist_ok=True)
        self.jobs=self.root/"versions";self.jobs.mkdir(exist_ok=True)
        self.config_path=self.root/"evolution.json";self.active_path=self.root/"active.json"
        self.experience=Experience(memory);self.memory=memory;self.engine=engine;self.engine_lock=engine_lock
        self.lock=threading.RLock();self.stop_event=threading.Event();self.cancel_event=threading.Event()
        self.thread=None;self.process=None;self.running=None;self.message="Entraînement désactivé."
        self.config=dict(DEFAULT);self.active=None;self.trial=None   # essai d'une version refusée : jamais enregistré, fini à la fermeture
        try:self.config.update(json.loads(self.config_path.read_text(encoding="utf-8")))
        except (OSError,ValueError,TypeError):pass
        try:self.active=json.loads(self.active_path.read_text(encoding="utf-8")).get("id")
        except (OSError,ValueError,TypeError):pass
        for p in self.jobs.iterdir():
            if p.is_dir() and RID.fullmatch(p.name):
                try:
                    r=self._report(p.name)
                    if r.get("state") in ("queued","running"):r["state"]="interrupted";self._save_report(r)
                except Exception:pass
        self.scheduler=threading.Thread(target=self._schedule,daemon=True);self.scheduler.start()
    def _save(self):
        secure_write(self.config_path,json.dumps(self.config,ensure_ascii=False,indent=2).encode())
    def _folder(self,rid):
        if not isinstance(rid,str) or not RID.fullmatch(rid):raise ValueError("Version invalide.")
        return self.jobs/rid
    def _report(self,rid):
        return json.loads((self._folder(rid)/"report.json").read_text(encoding="utf-8"))
    def _save_report(self,r):
        secure_write(self._folder(r["id"])/"report.json",json.dumps(r,ensure_ascii=False,indent=2).encode())
    def revisions(self):
        with self.lock:
            rows=[]
            for p in self.jobs.iterdir():
                if p.is_dir() and RID.fullmatch(p.name):
                    try:rows.append(self._report(p.name))
                    except (OSError,ValueError):pass
            return sorted(rows,key=lambda x:x["created"],reverse=True)
    def active_info(self,trial=True):
        """Version en service ; ``trial=False`` ignore un essai en cours (il ne sert jamais de base à un entraînement)."""
        with self.lock:
            testing=bool(trial and self.trial);rid=self.trial if testing else self.active
            if not rid:return None
            try:
                r=self._report(rid);folder=self._folder(rid)/"adapter"
                if r.get("method")=="morceaux":
                    accepted=r.get("state")=="accepted" and r.get("evaluation",{}).get("decision",{}).get("accepted")
                    if not (accepted or testing and r.get("state")=="rejected") or not r.get("name") or not (folder/"adapter_model.safetensors").is_file():return None
                    return {"id":r["id"],"base":r["base"],"name":r["name"],"adapter":str(folder),"base_revision":r["base_revision"],
                            "evaluation":r["evaluation"]["decision"],"trial":testing,"served":"ollama"}
                approved=r.get("state")=="accepted" and r.get("evaluation",{}).get("decision",{}).get("accepted")
                if not (approved or testing and r.get("state")=="rejected") or not (folder/"adapter_model.safetensors").is_file() or not (folder/"adapter_config.json").is_file() or not prepared_base(self.root,r["base"]) or base_revision(self.root,r["base"])!=r.get("base_revision"):return None
                return {"id":r["id"],"base":r["base"],"name":("atlas-moe:" if BRAINS[r["base"]]["moe"] else "atlas-dense:")+"rev-"+r["id"][:8],
                        "adapter":str(folder),"base_revision":r["base_revision"],"evaluation":r["evaluation"]["decision"],"trial":testing}
            except (OSError,ValueError,KeyError):return None
    def configure(self,data):
        base=str(data.get("base","auto"));steps=int(data.get("steps",40));new=int(data.get("min_new",10));hours=int(data.get("interval_hours",24))
        if base not in ("auto",*BRAINS) or not 10<=steps<=1000 or not 5<=new<=100 or not 6<=hours<=168:raise ValueError("Réglages d'évolution invalides.")
        try:examples=int(data.get("max_examples",self.config["max_examples"]));gain=round(float(data.get("min_gain",self.config["min_gain"])),1)
        except (TypeError,ValueError,OverflowError):raise ValueError("Réglages d'évolution invalides.") from None
        if not 32<=examples<=2000:raise ValueError("Exemples par entraînement : choisis entre 32 et 2 000.")
        if not 0<=gain<=20:raise ValueError("Progrès minimal : choisis entre 0 et 20 %.")
        with self.lock:
            if self.running:raise ValueError("Arrête le cycle avant de changer ses réglages.")
            self.config.update(enabled=data.get("enabled") is True,auto_activate=data.get("auto_activate") is True,base=base,
                               steps=steps,max_examples=examples,min_gain=gain,min_new=new,interval_hours=hours,learn_projects=data.get("learn_projects") is True)
            self._save()
        return self.status()
    def choose_training(self,hw):
        if self.config["base"]!="auto":return self.config["base"]
        options=[(v["rank"],k) for k,v in BRAINS.items() if prepared_base(self.root,k) and training_profile(hw,k,total=True)["eligible"]]
        return max(options)[1] if options else recommend_training(hw)
    def status(self):
        with self.lock:
            hw=self.engine.refresh_hardware();disk=free_disk(self.root);key=self.choose_training(hw)
            profile=training_profile(hw,key,disk,total=True) if key else {"eligible":False,"reasons":["Aucun profil GPU suffisant (NVIDIA CUDA ou AMD ROCm) pour cette version. Mémoire et inférence restent utilisables."]}
            rows=self.revisions()
            active=self.active_info()
            # No private training prompts in status.
            return {"config":dict(self.config),"active":{k:v for k,v in active.items() if k!="adapter"} if active else None,
                    "running":self.running,"message":self.message+(" "+p["last"] if (p:=self.progress()) and p["last"] else ""),"stats":self.experience.stats(),"disk_free":disk,
                    "recommended":key,"profile":profile,"runtime_installed":neural_python().is_file(),
                    "prepared":{k:prepared_base(self.root,k) for k in BRAINS},"revisions":rows[:20],
                    "ac_power":power_on_ac()}
    def activate(self,rid):
        with self.lock:
            if self.running:raise ValueError("Un entraînement est en cours.")
            if rid is not None:
                report=self._report(rid)
                if report.get("state")!="accepted" or not report.get("evaluation",{}).get("decision",{}).get("accepted"):raise ValueError("Seule une version ayant passé l'évaluation peut être activée.")
                folder=self._folder(rid)/"adapter"
                if report.get("method")=="morceaux":self._ready(report)
                elif not prepared_base(self.root,report["base"]) or base_revision(self.root,report["base"])!=report.get("base_revision"):raise ValueError("Checkpoint parent différent ou indisponible.")
                if not (folder/"adapter_model.safetensors").is_file() or not (folder/"adapter_config.json").is_file():raise ValueError("Adaptateur absent.")
            if not self.engine_lock.acquire(False):raise ValueError("Atlas est occupé.")
            try:
                self.engine.unload();self.active=rid;self.trial=None
                secure_write(self.active_path,json.dumps({"id":rid},ensure_ascii=False).encode())
            finally:self.engine_lock.release()
        return self.status()
    def try_version(self,rid):
        """v0.16.0 : essai manuel d'une version refusée par l'évaluation. ``None`` arrête l'essai."""
        with self.lock:
            if self.running:raise ValueError("Un entraînement est en cours.")
            if rid is not None:
                report=self._report(rid)
                if report.get("state")!="rejected":raise ValueError("Seule une version refusée s'essaie ainsi. Une version acceptée s'active.")
                if report.get("method")=="morceaux":self._ready(report)
            before=self.trial;self.trial=rid
            if rid is not None and not self.active_info():
                self.trial=before;raise ValueError("Cette version n'est plus utilisable : fichiers absents ou modèle de base différent.")
            if not self.engine_lock.acquire(False):
                self.trial=before;raise ValueError("Atlas est occupé.")
            try:self.engine.unload()
            except Exception:self.trial=before;raise
            finally:self.engine_lock.release()
        return self.status()
    def add_feedback(self,q,a):
        return self.experience.add(q,a)
    def learn_project(self,report,root):
        with self.lock:enabled=self.config.get("learn_projects")
        if not enabled or not report.get("passed"):return
        files=[]
        for p in sorted(Path(root).rglob("*")):
            if p.is_file() and not p.is_symlink() and p.stat().st_size<=50000:
                files.append(p.name+":\n"+p.read_text(encoding="utf-8",errors="replace")[:2000])
                if len(files)>=4:break
        text=("Expérience issue d'un projet dont les tests exécutés ont réussi. Ce résultat ne garantit ni correction exhaustive "
              "ni sécurité ; ce n'est pas une cible d'entraînement automatique.\n"+report["spec"]+"\nLangage : "+report["runtime"]+
              "\nTentatives : "+str(len(report.get("attempts",[])))+"\n"+"\n".join(files))
        self.memory.add_note("Expérience : "+report["spec"][:130],text[:12000],"experience projet")
    def start(self,automatic=False):
        with self.lock:
            if self.running:raise ValueError("Entraînement en cours.")
            if self.engine.download.get("active"):raise ValueError("Téléchargement en cours.")
            if not neural_python().is_file():raise ValueError("Installe d'abord l'environnement neuronal.")
            snap=self.experience.snapshot()
            if len(snap["train"])<MIN_TRAIN or len(snap["valid"])<MIN_VALID:
                raise ValueError(f"Il faut {MIN_TRAIN} exemples d'entraînement et {MIN_VALID} validations distinctes, actuellement {len(snap['train'])}/{len(snap['valid'])}.")
            if snap["digest"]==self.config["last_digest"]:raise ValueError("Aucune nouvelle correction depuis le dernier cycle. Pas de réentraînement identique.")
            if power_on_ac() is False:raise ValueError("Entraînement suspendu sur batterie.")
            hw=self.engine.refresh_hardware(force=True);key=self.choose_training(hw)
            if not key or not prepared_base(self.root,key) or not training_profile(hw,key,free_disk(self.root),total=True)["eligible"]:
                pick=self._pick([*(o for o in self._remote_options() if o.get("slices")),self._slice_option()],"auto")   # v0.63.0 : l'IA que tu utilises, sans carte ni poids à préparer
                return self._launch_slices(snap,pick)
            prof=training_profile(hw,key,free_disk(self.root),total=True)
            if not prof["eligible"]:raise ValueError(" ".join(prof["reasons"]))
            if not self.engine_lock.acquire(False):raise ValueError("Atlas est occupé.")
            try:
                rid=uuid.uuid4().hex;folder=self._folder(rid);folder.mkdir()
                self.trial=None;parent=self.active_info()
                if parent and parent["base"]!=key:parent=None
                report={"id":rid,"created":time.time(),"state":"queued","base":key,"base_revision":base_revision(self.root,key),"parent":parent["id"] if parent else None,"digest":snap["digest"],"message":"Préparation du cycle…"}
                self._save_report(report);self.running=rid;self.cancel_event.clear()
                self.config["last_attempt"]=time.time();self._save()
                self.thread=threading.Thread(target=self._run,args=(report,snap,parent,bool(self.config["auto_activate"])),daemon=True);self.thread.start()
                return rid
            except Exception:self.engine_lock.release();raise
    def _run(self,r,snap,parent,auto_activate,device="gpu"):
        folder=self._folder(r["id"])
        try:
            self.engine.unload();hw=self.engine.refresh_hardware(force=True)
            prof=cpu_training_profile(hw,r["base"],free_disk(self.root),int(self.config["steps"])) if device=="cpu" else training_profile(hw,r["base"],free_disk(self.root))
            if not prof["eligible"]:raise RuntimeError(" ".join(prof["reasons"]))
            if self.cancel_event.is_set():raise InterruptedError()
            spec={"root":str(self.root),"job":str(folder),"base":r["base"],"base_revision":r["base_revision"],"parent":r["parent"],
                  "parent_adapter":parent["adapter"] if parent else None,"gpu_index":prof["gpu_index"],"device":device,
                  "train":snap["train"][-self.config["max_examples"]:],"valid":snap["valid"][:memory_training.valid_limit(self.config["max_examples"])],"digest":snap["digest"],"steps":int(self.config["steps"]),
                  "max_length":CPU_MAX_LENGTH if device=="cpu" else 1024 if BRAINS[r["base"]]["train_vram"]<=12 else 1536,"seed":734,**self._share()}
            specfile=folder/"training_spec.json";secure_write(specfile,json.dumps(spec,ensure_ascii=False).encode())
            r["state"]="running";r["message"]="Entraînement LoRA "+("sur le processeur (lent)" if device=="cpu" else "local")+" et évaluation.";self._save_report(r)
            self.message=r["message"]
            with (folder/"training.log").open("wb") as log:
                self.process=subprocess.Popen([str(neural_python()),"-m","atlas.neural_runtime","train","--spec",str(specfile)],
                    cwd=PROJECT,stdout=log,stderr=log,env=offline_env(),creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                deadline=time.monotonic()+(24 if device=="cpu" else 8)*3600
                while self.process.poll() is None:
                    if self.cancel_event.wait(1) or self.stop_event.is_set() or power_on_ac() is False or time.monotonic()>deadline:
                        self.process.terminate()
                        try:self.process.wait(timeout=15)
                        except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
                        raise InterruptedError()
                if self.process.returncode!=0:raise RuntimeError("Le moteur neuronal a échoué. Consulte le journal de cette version.")
            evaluation=json.loads((folder/"neural_report.json").read_text(encoding="utf-8"))
            self._conclude(r,snap,evaluation,auto_activate)
        except InterruptedError:
            r["state"]="cancelled";r["message"]="Cycle interrompu, modèle actif inchangé.";self._save_report(r);self.message=r["message"]
        except Exception as exc:
            r["state"]="error";r["message"]=str(exc)[:800];self._save_report(r);self.message=r["message"]
        finally:
            # Supprime la copie de travail des corrections; elles restent dans SQLite.
            try:(folder/"training_spec.json").unlink(missing_ok=True)
            except OSError:pass
            with self.lock:self.running=None;self.process=None;self.engine.last_activity=time.monotonic();self.engine_lock.release()
    def _conclude(self,r,snap,evaluation,auto_activate):
        """Décision recalculée ici (jamais celle d'une autre machine), puis activation éventuelle."""
        folder=self._folder(r["id"])
        if evaluation.get("digest")!=snap["digest"] or evaluation.get("base")!=r["base"] or evaluation.get("parent")!=r["parent"] or evaluation.get("base_revision")!=r["base_revision"]:raise RuntimeError("Rapport incompatible.")
        if not (folder/"adapter"/"adapter_model.safetensors").is_file() or not (folder/"adapter"/"adapter_config.json").is_file():raise RuntimeError("Adaptateur neuronal absent.")
        if r.get("method")=="morceaux":self._examine(r,snap,evaluation)
        gate=decision(evaluation["baseline"],evaluation["candidate"],self.config["min_gain"]);evaluation["decision"]=gate
        r["evaluation"]=evaluation;r["state"]="accepted" if gate["accepted"] else "rejected"
        r["message"]="Candidat accepté par les tests limités." if gate["accepted"] else "Candidat refusé ; ancienne version conservée."
        self._save_report(r)
        with self.lock:
            if r.get("source")=="memory":self.config["memory_last_digest"]=snap["digest"]
            else:self.config["last_digest"]=snap["digest"];self.config["last_count"]=len(snap["train"])+len(snap["valid"])
            self._save()
            if gate["accepted"] and auto_activate and not self.cancel_event.is_set():
                self.active=r["id"];secure_write(self.active_path,json.dumps({"id":self.active}).encode())
        self.message=r["message"]
        if r.get("method")=="morceaux":self._tidy()
    # ------------------------------------------------------------------ v0.63.0 : apprendre morceau par morceau
    def _slice_source(self):
        """L'IA que la personne utilise, lue dans Ollama. Une version déjà apprise ramène à son IA d'origine."""
        model=self.engine.resolve("auto")[0]
        active=self.active_info(trial=False)
        if active and active.get("served")=="ollama" and model==active["name"]:model=active["base"]
        if ":rev-" in model:raise ValueError("L'IA d'origine de cette version est introuvable.")
        origin=greffe.source(model)
        if not origin or not origin["digest"]:raise ValueError("Cette IA ne se trouve pas dans un fichier que l'entraînement peut lire.")
        return origin
    def _slice_option(self):
        """Ce PC peut-il entraîner l'IA utilisée ? Tout vient de ce fichier et de la mémoire libre maintenant."""
        option={"id":"morceaux","label":"Ce PC, morceau par morceau (l'IA que tu utilises)","eligible":False,"reasons":[]}
        if not neural_python().is_file():return {**option,"reasons":["Environnement neuronal non installé."]}
        try:
            origin=self._slice_source();reason,shape=greffe.facts(origin["path"])
        except Exception as exc:return {**option,"reasons":[str(exc)[:200]]}
        option.update(label=f"Ce PC, morceau par morceau ({origin['name']})",base=origin["name"],slices=True,origin=origin)
        if reason:return {**option,"reasons":[reason]}
        option["reasons"] = model_learning.constraints(shape,self.engine.refresh_hardware(),self.root,True,free_disk(self.root))
        past=[x["evaluation"]["mesures"]["secondes"] for x in self.revisions() if x.get("base")==origin["name"] and (x.get("evaluation") or {}).get("mesures") and x["evaluation"].get("trained_on") is None]
        if past:option["estimated_minutes"]=round(past[0]/60);option["label"]+=f" · {max(1,round(past[0]/60))} min la dernière fois"
        return {**option,"eligible":not option["reasons"]}
    def _launch_slices(self,snap,pick,**extra):
        """Le PC reste utilisable : l'entraînement tourne en dernier, et le moteur n'est réservé que pour l'examen."""
        origin=pick["origin"];rid=uuid.uuid4().hex;self._folder(rid).mkdir()
        self.trial=None;parent=self.active_info()
        if parent and (parent["base"]!=origin["name"] or parent["base_revision"]!=origin["digest"] or parent.get("served")!="ollama" or pick["id"]!="morceaux"):parent=None
        r={"id":rid,"created":time.time(),"state":"queued","base":origin["name"],"base_revision":origin["digest"],"parent":parent["id"] if parent else None,"digest":snap["digest"],
           "method":"morceaux","target":pick["label"],"message":"Préparation du cycle…",**extra}
        r["name"]=("atlas-moe" if greffe.facts(origin["path"])[1]["experts"] else "atlas-dense")+":rev-"+rid[:8]
        self._save_report(r);self.running=rid;self.cancel_event.clear();self.config["last_attempt"]=time.time();self._save()
        if pick["id"]=="morceaux":args=(r,snap,parent,bool(self.config["auto_activate"]),origin);run=self._run_slices
        else:args=(r,snap,self.cluster.get(pick["id"].split(":",1)[1]),bool(self.config["auto_activate"]));run=self._run_remote
        try:
            self.thread=threading.Thread(target=run,args=args,daemon=True);self.thread.start()
        except Exception:self.running=None;raise
        return rid
    def _neural(self,folder,command,spec,log,hours):
        """Lance atlas.morceaux et attend sa fin ; s'arrête avec le cycle, sur batterie ou à la fermeture d'Atlas."""
        specfile=folder/"training_spec.json";secure_write(specfile,json.dumps(spec,ensure_ascii=False).encode())
        try:
            self.process=subprocess.Popen([str(neural_python()),"-m","atlas.morceaux",command,"--spec",str(specfile)],cwd=PROJECT,stdout=subprocess.PIPE if command=="graft" else log,stderr=log,env=offline_env(),creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            deadline=time.monotonic()+hours*3600
            while self.process.poll() is None:
                if self.cancel_event.wait(1) or self.stop_event.is_set() or power_on_ac() is False or time.monotonic()>deadline:
                    self.process.terminate()
                    try:self.process.wait(timeout=15)
                    except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
                    raise InterruptedError()
            if self.process.returncode:raise RuntimeError(self._last(folder) or "Le calcul s'est arrêté. Consulte le journal de cette version.")
            return self.process.stdout.read().decode("utf-8","replace") if command=="graft" else ""
        finally:specfile.unlink(missing_ok=True);self.process=None
    def _last(self,folder):
        try:rows=[x for x in (folder/"training.log").read_text(encoding="utf-8",errors="replace").splitlines() if "Atlas neuronal :" in x]
        except OSError:rows=[]
        return rows[-1].split("Atlas neuronal :",1)[1].strip()[:600] if rows else ""
    def _run_slices(self,r,snap,parent,auto_activate,origin):
        folder=self._folder(r["id"])
        try:
            limit=self.config["max_examples"]
            spec={"gguf":origin["path"],"job":str(folder),"base":r["base"],"base_revision":r["base_revision"],"parent":r["parent"],"parent_adapter":parent["adapter"] if parent else None,
                  "train":[{"question":x["question"],"answer":x["answer"]} for x in snap["train"][-limit:]],"valid":[{"question":x["question"],"answer":x["answer"]} for x in snap["valid"][:memory_training.valid_limit(limit)]],
                  "digest":snap["digest"],"system":IDENTITY,"steps":int(self.config["steps"]),"max_length":768,"hours":HOURS,"calm":True,"threads":max(1,(os.cpu_count() or 2)//2),"min_train":MIN_TRAIN,"min_valid":MIN_VALID,"seed":734,**self._share()}
            r["state"]="running";r["message"]="Apprentissage morceau par morceau. Tu peux continuer à te servir d'Atlas.";self._save_report(r);self.message=r["message"]
            with (folder/"training.log").open("wb") as log:self._neural(folder,"train",spec,log,24)
            self._conclude(r,snap,json.loads((folder/"neural_report.json").read_text(encoding="utf-8")),auto_activate)
        except InterruptedError:
            r["state"]="cancelled";r["message"]="Cycle interrompu, modèle actif inchangé.";self._save_report(r);self.message=r["message"]
        except Exception as exc:
            r["state"]="error";r["message"]=str(exc)[:800];self._save_report(r);self.message=r["message"]
        finally:
            with self.lock:self.running=None;self.process=None
    def _build(self,r):
        """Fabrique le fichier complet de l'IA qui a appris et le confie à Ollama."""
        folder=self._folder(r["id"]);origin=greffe.source(r["base"])
        if not origin or origin["digest"]!=r["base_revision"]:raise RuntimeError(f"« {r['base']} » a changé ou n'est plus installée : cette version ne peut pas être refaite.")
        out=folder/"ia.gguf"
        try:
            with (folder/"training.log").open("ab") as log:made=json.loads(self._neural(folder,"graft",{"gguf":origin["path"],"adapter":str(folder/"adapter"),"out":str(out)},log,2).strip().splitlines()[-1])
            greffe.publish(r["name"],out,made["digest"],origin)
        finally:out.unlink(missing_ok=True)
    def _ready(self,r):
        if greffe.source(r["base"]) is None:raise ValueError("L'IA d'origine de cette version n'est plus installée.")
        if r["name"] not in greffe.names():self.cancel_event.clear();self._build(r)
    def _examine(self,r,snap,evaluation):
        """Les deux IA passent le même examen, ici, avec Ollama : la note d'une autre machine ne suffit jamais."""
        r["message"]="Mise en place de la version qui a appris…";self._save_report(r);self.message=r["message"]
        self._build(r)
        def check():
            if self.cancel_event.is_set() or self.stop_event.is_set():raise InterruptedError()
        while not self.engine_lock.acquire(timeout=2):check()      # quelqu'un parle à Atlas : l'examen attend
        try:
            r["message"]="Examen des deux versions sur ce PC…";self._save_report(r);self.message=r["message"]
            for part,model in (("baseline",r["base"] if not r["parent"] else self._report(r["parent"])["name"]),("candidate",r["name"])):evaluation[part].update(greffe.exam(model,snap["valid"],check))
        except InterruptedError:
            greffe.remove(r["name"]);raise
        finally:self.engine_lock.release()
    def _tidy(self):
        """Ne garde dans Ollama que la version en service et la précédente acceptée. Les adaptateurs, eux, restent tous."""
        rows=[x for x in self.revisions() if x.get("method")=="morceaux" and x.get("name")]
        keep=[x["name"] for x in rows if x["id"] in (self.active,self.trial)]+[x["name"] for x in rows if x.get("state")=="accepted"]
        keep=list(dict.fromkeys(keep))[:KEPT]
        try:
            for name in greffe.names() & {x["name"] for x in rows}-set(keep):greffe.remove(name)
        except Exception as exc:self.message="Une ancienne version n'a pas pu être retirée : "+str(exc)[:150]
    # ------------------------------------------------------------------ v0.10.0 : entraîner avec la mémoire
    def memory_selection(self):
        return memory_training.clean_selection(self.config.get("memory_selection") or memory_training.default_selection())
    def memory_preview(self,selection=None):
        return memory_training.preview(self.memory,selection if selection is not None else self.memory_selection(),self.config["max_examples"])
    def memory_configure(self,data):
        selection=memory_training.clean_selection(data.get("selection",data))
        target=str(data.get("target",self.config.get("memory_target","auto")))
        if not (target in ("auto",*TARGET_ORDER) or re.fullmatch(r"remote:[a-f0-9]{32}",target)):raise ValueError("Machine d'entraînement inconnue.")
        with self.lock:
            if self.running:raise ValueError("Arrête le cycle avant de changer la sélection.")
            self.config.update(memory_selection=selection,memory_target=target);self._save()
        return self.memory_preview(selection)
    def _local_option(self,hw,runtime):
        key=self.choose_training(hw)
        if not runtime:return {"id":"gpu","label":"Carte graphique de ce PC","eligible":False,"reasons":["Environnement neuronal non installé."]}
        if not key:return {"id":"gpu","label":"Carte graphique de ce PC","eligible":False,"reasons":["Aucune carte compatible (NVIDIA CUDA ou AMD ROCm)."]}
        prof=training_profile(hw,key,free_disk(self.root),total=True)
        reasons=list(prof["reasons"])
        if not prepared_base(self.root,key):reasons.append(f"Poids « {key} » non préparés sur ce PC.")
        return {"id":"gpu","label":"Carte graphique de ce PC"+(" · "+prof["gpu_name"] if prof.get("gpu_name") else ""),
                "eligible":not reasons,"reasons":reasons,"base":key}
    def _cpu_option(self,hw,runtime):
        steps=int(self.config["steps"]);prepared=[k for k in CPU_TRAIN if prepared_base(self.root,k)]
        option={"id":"cpu","label":"Processeur de ce PC (lent)","eligible":False,"reasons":[],"prepare":"mini"}
        if not runtime:option["reasons"].append("Environnement neuronal non installé.");return option
        if not prepared:
            prof=cpu_training_profile(hw,"mini",free_disk(self.root),steps)
            option["reasons"]=prof["reasons"]+["Poids « mini » (Qwen3 1,7B, environ 4 Go) à préparer d'abord."]
            option["estimated_minutes"]=prof["estimated_minutes"];return option
        profiles=[(BRAINS[k]["rank"],k,cpu_training_profile(hw,k,free_disk(self.root),steps)) for k in prepared]
        ok=[x for x in profiles if x[2]["eligible"]]
        _,key,prof=max(ok or profiles)
        return {**option,"eligible":bool(ok),"reasons":prof["reasons"],"base":key,"estimated_minutes":prof["estimated_minutes"],
                "label":f"Processeur de ce PC (lent, environ {prof['estimated_minutes']} min)"}
    def _remote_options(self):
        out=[]
        if not self.cluster:return out
        for n in self.cluster.training_nodes():
            option={"id":"remote:"+n["key"],"label":"Machine connectée · "+n["name"],"eligible":False,"reasons":[]}
            if not n.get("online"):option["reasons"].append("Hors ligne ou entraînement non autorisé ("+str(n.get("error",""))[:120]+").")
            elif n.get("state") in ("queued","running"):option["reasons"].append("Déjà en cours d'entraînement.")
            else:
                best=None
                for k,rev in (n.get("prepared") or {}).items():
                    dev=(n.get("devices") or {}).get(k,{})
                    if k in BRAINS and dev.get("device") and prepared_base(self.root,k) and base_revision(self.root,k)==rev:
                        if not best or BRAINS[k]["rank"]>BRAINS[best[0]]["rank"]:best=(k,dev)
                mine=self._slice_source_or_none()
                fast=(n.get("slices") or {}).get(mine["digest"]) if mine else None
                if fast and not (best and best[1].get("device")=="gpu"):
                    # v0.63.0 : cette machine a la même IA que ce PC et peut l'entraîner morceau par morceau (sur sa carte NVIDIA si elle en a une)
                    option.update(eligible=True,base=mine["name"],slices=True,origin=mine,label=f"Machine connectée · {n['name']} ({fast.get('label','')}, {mine['name']})")
                elif best:
                    option.update(eligible=True,base=best[0],label=f"Machine connectée · {n['name']} ({best[1].get('label','')})",device=best[1].get("device"))
                else:option["reasons"].append((f"Installe la même IA ({mine['name']}) sur cette machine : elle pourra alors l'entraîner. " if mine else "")+"Autre possibilité : prépare les mêmes poids sur les deux machines, avec une carte compatible ou assez de RAM sur la machine connectée.")
            out.append(option)
        return out
    def _slice_source_or_none(self):
        try:
            origin=self._slice_source();return None if greffe.facts(origin["path"])[0] else origin
        except Exception:return None
    def _cluster_option(self):
        from .managed import read_status
        st=read_status(self.data)
        ok=bool(st.get("ready")) and not st.get("training")
        return {"id":"cluster","label":"Plusieurs machines ensemble (modèle réparti)","eligible":ok,
                "reasons":[] if ok else [str(st.get("message","Coordinateur réparti non démarré (ATLAS_CLUSTER_AUTO.bat)."))[:200]]}
    def memory_targets(self,include_remote=True):
        hw=self.engine.refresh_hardware();runtime=neural_python().is_file()
        options=[self._local_option(hw,runtime)]
        if include_remote:options+=self._remote_options()
        options+=[self._slice_option(),self._cluster_option(),self._cpu_option(hw,runtime)]
        return options
    def memory_status(self,include_remote=False):
        return {"preview":self.memory_preview(),"target":self.config.get("memory_target","auto"),
                "targets":[{k:v for k,v in o.items() if k!="origin"} for o in self.memory_targets(include_remote)],"running":self.running,"message":self.message,
                "cluster_request":(self.data/CLUSTER_REQUEST).is_file()}
    def _pick(self,options,target):
        if target!="auto":
            pick=next((o for o in options if o["id"]==target),None)
            if not pick:raise ValueError("Machine choisie indisponible.")
            if not pick["eligible"]:raise ValueError(pick["label"]+" : "+" ".join(pick["reasons"]))
            return pick
        for kind in TARGET_ORDER:
            for o in options:
                if o["eligible"] and (o["id"]==kind or o["id"].startswith(kind+":")):return o
        details=" · ".join(o["label"]+" : "+" ".join(o["reasons"]) for o in options)
        raise ValueError("Aucune machine ne peut entraîner maintenant. "+details[:900])
    def start_memory(self,target=None):
        """Bouton « Entraîner avec ma mémoire » : carte locale, machine connectée, plusieurs machines, sinon processeur."""
        target=target or self.config.get("memory_target","auto")
        with self.lock:
            if self.running:raise ValueError("Entraînement en cours.")
            if self.engine.download.get("active"):raise ValueError("Téléchargement en cours.")
            snap=memory_training.build(self.memory,self.memory_selection(),self.config["max_examples"])
            if not snap["ready"]:raise ValueError(" ".join(self.memory_preview()["reasons"]))
            if snap["digest"]==self.config.get("memory_last_digest"):raise ValueError("Ta mémoire n'a pas changé depuis le dernier entraînement : rien de nouveau à apprendre.")
            if power_on_ac() is False:raise ValueError("Entraînement suspendu sur batterie : branche le PC sur secteur.")
            pick=self._pick(self.memory_targets(include_remote=target=="auto" or target.startswith("remote:")),target)
            if pick["id"]=="cluster":
                secure_write(self.data/CLUSTER_REQUEST,json.dumps({"id":uuid.uuid4().hex,"created":time.time(),"selection":self.memory_selection(),
                             "digest":snap["digest"],"steps":min(200,int(self.config["steps"]))},ensure_ascii=False).encode())
                self.message="Demande envoyée au coordinateur réparti : il entraînera avec ta mémoire au prochain passage (30 s environ)."
                return {"id":None,"target":pick["label"],"message":self.message}
            if pick.get("slices"):
                rid=self._launch_slices(snap,pick,source="memory",counts=snap["counts"])
                return {"id":rid,"target":pick["label"],"message":"Préparation du cycle avec ta mémoire…"}
            key=pick["base"];local=pick["id"] in ("gpu","cpu")
            if local and not self.engine_lock.acquire(False):raise ValueError("Atlas est occupé.")
            try:
                rid=uuid.uuid4().hex;folder=self._folder(rid);folder.mkdir()
                self.trial=None;parent=self.active_info() if local else None
                if parent and parent["base"]!=key:parent=None
                report={"id":rid,"created":time.time(),"state":"queued","base":key,"base_revision":base_revision(self.root,key),
                        "parent":parent["id"] if parent else None,"digest":snap["digest"],"source":"memory","target":pick["label"],
                        "counts":snap["counts"],"message":"Préparation du cycle avec ta mémoire…"}
                self._save_report(report);self.running=rid;self.cancel_event.clear()
                self.config["last_attempt"]=time.time();self._save()
                if local:
                    args=(report,snap,parent,bool(self.config["auto_activate"]),pick["id"]);run=self._run
                else:
                    args=(report,snap,self.cluster.get(pick["id"].split(":",1)[1]),bool(self.config["auto_activate"]));run=self._run_remote
                self.thread=threading.Thread(target=run,args=args,daemon=True);self.thread.start()
                return {"id":rid,"target":pick["label"],"message":report["message"]}
            except Exception:
                self.running=None
                if local:self.engine_lock.release()
                raise
    def _run_remote(self,r,snap,node,auto_activate):
        """Cycle délégué : envoi des données, suivi, récupération de l'adaptateur, contrôle et décision locale."""
        import base64
        from .cluster import call
        folder=self._folder(r["id"]);job=r["id"];started=False
        log=(folder/"training.log").open("a",encoding="utf-8")
        def note(text):
            log.write(time.strftime("%H:%M:%S ")+text+"\n");log.flush()
        # Limites acceptées par toutes les machines connectées ; les exemples prioritaires sont en tête.
        snap={**snap,"train":snap["train"][:256],"valid":snap["valid"][:64]}
        try:
            note("Envoi de "+str(len(snap["train"])+len(snap["valid"]))+" exemples à "+node["name"]+" (canal chiffré, empreinte vérifiée).")
            call(node,"/train",{"job":job,"base":"gguf" if r.get("method")=="morceaux" else r["base"],"base_revision":r["base_revision"],"steps":min(200,int(self.config["steps"])),   # limites de train_node, aussi pour les machines pas encore à jour
                 "digest":snap["digest"],"train":[{"question":x["question"],"answer":x["answer"]} for x in snap["train"]],
                 "valid":[{"question":x["question"],"answer":x["answer"]} for x in snap["valid"]]},timeout=120)
            started=True
            r["state"]="running";r["message"]="Entraînement LoRA sur "+node["name"]+".";self._save_report(r);self.message=r["message"]
            deadline=time.monotonic()+24*3600;last=""
            while True:
                if self.cancel_event.wait(10) or self.stop_event.is_set() or time.monotonic()>deadline:
                    try:call(node,"/train/cancel",{},timeout=20)
                    except Exception:pass
                    raise InterruptedError()
                try:st=call(node,"/train/status",timeout=20)
                except Exception as exc:note("Machine injoignable, nouvel essai : "+str(exc)[:150]);continue
                if st.get("job")!=job:raise RuntimeError("La machine connectée a perdu ce cycle (redémarrage ?).")
                if st.get("progress") and st["progress"]!=last:last=st["progress"];note(last);r["progress"]=last;self._save_report(r)
                if st.get("state")=="done":break
                if st.get("state") in ("error","cancelled"):raise RuntimeError(str(st.get("message","Échec sur la machine connectée."))[:600])
            note("Récupération de l'adaptateur…")
            res=call(node,"/train/result",{"job":job},timeout=900)
            (folder/"adapter").mkdir(exist_ok=True)
            for name in ("adapter_model.safetensors","adapter_config.json"):
                data=base64.b64decode(str(res["adapter"][name]),validate=True)
                if not data:raise RuntimeError("Adaptateur vide.")
                secure_write(folder/"adapter"/name,data)
            cfg=json.loads((folder/"adapter"/"adapter_config.json").read_text(encoding="utf-8"))
            if not isinstance(cfg,dict) or cfg.get("peft_type")!="LORA":raise RuntimeError("Adaptateur reçu non reconnu.")
            evaluation=res["report"]
            if not isinstance(evaluation,dict):raise RuntimeError("Rapport reçu invalide.")
            evaluation["trained_on"]=node["name"]
            if r.get("method")=="morceaux":evaluation.update(base=r["base"],parent=r["parent"])
            secure_write(folder/"neural_report.json",json.dumps(evaluation,ensure_ascii=False,indent=2).encode())
            self._conclude(r,snap,evaluation,auto_activate)
            note(r["message"])
        except InterruptedError:
            r["state"]="cancelled";r["message"]="Cycle interrompu, modèle actif inchangé.";self._save_report(r);self.message=r["message"]
        except Exception as exc:
            r["state"]="error";r["message"]=("Machine connectée : "+str(exc))[:800];self._save_report(r);self.message=r["message"];note(r["message"])
        finally:
            if started:
                try:call(node,"/train/cleanup",{"job":job},timeout=20)
                except Exception:pass
            log.close()
            with self.lock:self.running=None;self.engine.last_activity=time.monotonic()
    def prepare(self,key):
        """Télécharge les poids complets d'une base (bouton « Préparer les poids ») ; accord déjà donné dans l'interface."""
        if key not in BRAINS:raise ValueError("Variante inconnue.")
        with self.lock:
            if self.running:raise ValueError("Entraînement en cours.")
            if getattr(self,"preparing",None) and self.preparing.poll() is None:raise ValueError("Préparation déjà en cours.")
            if not neural_python().is_file():raise ValueError("Installe d'abord l'environnement neuronal (Diagnostic → Réparer « neuronal »).")
            log=(self.root/"preparation.log").open("wb")
            env=dict(offline_env());[env.pop(k,None) for k in ("HF_HUB_OFFLINE","TRANSFORMERS_OFFLINE")]
            self.preparing=subprocess.Popen([str(neural_python()),"-m","atlas.neural_runtime","prepare","--base",key,"--yes","--root",str(self.root)],
                cwd=PROJECT,stdout=log,stderr=log,env=env,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            log.close()
        return self.prepare_status()
    def prepare_status(self):
        p=getattr(self,"preparing",None);path=self.root/"preparation.log";tail=""
        try:
            with path.open("rb") as f:
                f.seek(max(0,path.stat().st_size-800));tail=f.read().decode("utf-8","replace").strip().splitlines()[-1:]
                tail=tail[0][:300] if tail else ""
        except OSError:pass
        return {"active":bool(p and p.poll() is None),"code":None if not p else p.poll(),"last":tail,
                "prepared":{k:prepared_base(self.root,k) for k in BRAINS}}
    def log(self,rid):
        p=self._folder(rid)/"training.log"
        if not p.is_file():return ""
        with p.open("rb") as f:
            f.seek(max(0,p.stat().st_size-16000));return f.read().decode("utf-8","replace")
    def progress(self):
        """Ce que fait l'entraînement en cours, d'après son journal ; None s'il n'y en a pas."""
        rid=self.running
        if not rid:return None
        try:
            r=self._report(rid);rows=[x for x in self.log(rid).splitlines() if x.strip()]
            return {"id":rid,"base":r["base"],"target":r.get("target") or "Ce PC","message":r["message"],"last":rows[-1][:160] if rows else ""}
        except (OSError,ValueError,KeyError):return None
    def probe(self):
        if not neural_python().is_file():return {"available":False,"message":"Environnement neuronal non installé.","gpu":[]}
        try:
            p=subprocess.run([str(neural_python()),"-m","atlas.neural_runtime","probe"],cwd=PROJECT,env=offline_env(),
                             capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=120,
                             creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            if p.returncode:raise RuntimeError(p.stderr[-500:])
            return json.loads(p.stdout.strip().splitlines()[-1])
        except Exception as exc:return {"available":False,"message":str(exc)[:500],"gpu":[]}
    def _share(self):
        """Part du processeur et de la carte choisie dans « Configuration » (v0.68.0), fixée au départ de l'entraînement."""
        v=self.power and self.power.values()
        return {"threads":self.power.threads(),"part":self.power.gpu()} if v else {}
    def cancel(self):
        self.cancel_event.set()
    def _schedule(self):
        while not self.stop_event.wait(30):
            with self.lock:
                if not self.config.get("enabled") or self.running or self.power and self.power.paused:continue
                if time.time()-self.config.get("last_attempt",0)<self.config.get("interval_hours",24)*3600:continue
                if time.monotonic()-self.engine.last_activity<600:continue
                if self.calm is not None and (self.calm.must_wait() or self.calm.share.yields()):continue   # v0.57.0 : la personne se sert du PC
                stats=self.experience.stats()
                if not stats["ready"] or stats["digest"]==self.config["last_digest"]:continue
                if stats["total"]-self.config["last_count"]<self.config["min_new"] and self.config["last_digest"]:continue
            try:self.start(True)
            except Exception as exc:self.message="Évolution en attente : "+str(exc)[:300]
    def close(self):
        self.stop_event.set();self.cancel_event.set();self.scheduler.join(timeout=3)
        if self.thread and self.thread.is_alive():self.thread.join(timeout=20)

"""Atlas local : création des variantes Ollama et inférence des adaptations LoRA."""
import json
import os
import queue
import subprocess
import threading
import time
from pathlib import Path
from .ollama import Engine,OllamaError,request
from .resources import model_profile,select_installed
from .brain_config import BRAINS,IDENTITY,recommended_brain,training_profile,free_disk,cpu_training_profile
from .worker import secure_write
from .pipeline_bridge import bridge_request,bridge_status,PREFIX
from . import local_backend
from .online import is_online
from .uncensored import is_uncensored

PROJECT=Path(__file__).resolve().parents[1]
def neural_python():
    return PROJECT/".venv_neural"/("Scripts/python.exe" if os.name=="nt" else "bin/python")

def offline_env():
    return dict(os.environ,HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",
                PYTHONUTF8="1",PYTHONUNBUFFERED="1",TOKENIZERS_PARALLELISM="false",WANDB_DISABLED="true",
                CUDA_DEVICE_ORDER="PCI_BUS_ID")

class NeuralProcess:
    def __init__(self,root):
        self.root=Path(root);self.proc=None;self.name=None;self.responses=None;self.reader=None
        self.lock=threading.RLock()
    def stop(self):
        with self.lock:
            p=self.proc;self.proc=None;self.name=None
            if p is None:return
            if p.poll() is None:
                try:p.terminate();p.wait(timeout=10)
                except (OSError,subprocess.TimeoutExpired):
                    try:p.kill();p.wait(timeout=5)
                    except (OSError,subprocess.TimeoutExpired):pass
            for stream in (p.stdin,p.stdout):
                if stream:
                    try:stream.close()
                    except OSError:pass
    def _read(self,p,responses):
        try:
            for line in p.stdout:
                try:responses.put(json.loads(line))
                except ValueError:pass
        except (OSError,ValueError):pass
        finally:responses.put({"error":"Le processus neuronal a quitté. Consulte neuronal_inference.log."})
    def _get(self,timeout=600):
        try:r=self.responses.get(timeout=timeout)
        except queue.Empty as exc:raise OllamaError("Délai du moteur neuronal dépassé.") from exc
        if not isinstance(r,dict) or r.get("error"):raise OllamaError(str(r.get("error","Réponse neuronale invalide")) if isinstance(r,dict) else "Réponse neuronale invalide")
        return r
    def start(self,name,spec):
        with self.lock:
            if self.name==name and self.proc and self.proc.poll() is None:return
            self.stop()
            if not neural_python().is_file():raise OllamaError("Environnement neuronal absent. Lance INSTALLER_NEURONAL.bat.")
            self.root.mkdir(parents=True,exist_ok=True)
            specfile=self.root/"inference_spec.json"
            secure_write(specfile,json.dumps(spec,ensure_ascii=False).encode())
            with (self.root/"neuronal_inference.log").open("ab") as log:
                self.proc=subprocess.Popen([str(neural_python()),"-m","atlas.neural_runtime","serve","--spec",str(specfile)],
                    cwd=PROJECT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True,encoding="utf-8",errors="replace",
                    env=offline_env(),bufsize=1,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            self.responses=queue.Queue();self.reader=threading.Thread(target=self._read,args=(self.proc,self.responses),daemon=True);self.reader.start()
            try:
                ready=self._get(600)
                if not ready.get("ready"):raise OllamaError("Le modèle neuronal n'est pas prêt.")
                self.name=name
            except Exception:self.stop();raise
    def chat(self,name,spec,messages,ctx,predict,json_mode):
        with self.lock:
            self.start(name,spec)
            try:
                self.proc.stdin.write(json.dumps({"messages":messages,"ctx":ctx,"predict":predict,"json_mode":json_mode},ensure_ascii=False)+"\n")
                self.proc.stdin.flush()
                r=self._get(600)
                if not r.get("answer"):raise OllamaError("Réponse neuronale vide.")
                return r
            except Exception:self.stop();raise

class AtlasBrain(Engine):
    def __init__(self,path):
        super().__init__(path)
        self.neural=NeuralProcess(Path(path)/"neuronal")
        self.evolution=None
        self.online=None   # v0.11.0 : IA en ligne facultatives, branchées par le serveur
        self.last_activity=time.monotonic()
        self.arch_cache={}
    def installed_ollama(self):
        try:return super().model_items()
        except (OllamaError,OSError,ValueError):return []
    def model_items(self):
        error=None
        try:rows=super().model_items()
        except (OllamaError,OSError,ValueError) as exc:rows=[];error=exc
        active=self.evolution.active_info() if self.evolution else None
        if active and neural_python().is_file():
            b=BRAINS[active["base"]]
            rows.append({"name":active["name"],"size":int(b["gb"]*1e9),"atlas_revision":True,"base":active["base"]})
        shared=bridge_status(self.path)
        if shared:rows.append({"name":shared["name"],"size":0,"atlas_shared":True})
        rows.extend(local_backend.models(self.path))
        if not rows and error:raise OllamaError(str(error))
        return rows
    def resolve(self,requested,ctx=0,predict=0):
        if is_online(requested):
            if self.online is None:raise OllamaError("IA en ligne indisponibles ici : choisis un modèle local.")
            return self.online.resolve(requested,ctx,predict)
        rows=self.model_items();hw=self.refresh_hardware()
        if requested in ("","auto") and rows:
            rows=[x for x in rows if not is_uncensored(x["name"])]   # v0.22.0 : jamais choisi d'office
            if not rows:raise OllamaError("Aucun modèle normal installé : le modèle « Non censuré » ne sert que dans le chat. Installe une IA dans « Catalogue IA locales ».")
        shared=next((x for x in rows if x.get("atlas_shared")),None)
        external=next((x for x in rows if x.get("atlas_external") and x["name"]==requested),None)
        if not external and requested in ("","auto") and rows and all(x.get("atlas_external") for x in rows):external=rows[0]
        if external:
            c=local_backend.config(self.path);limit_ctx=int(c.get("ctx",4096));limit_pred=int(c.get("predict",1024))
            actual_ctx=min(ctx or limit_ctx,limit_ctx);actual_pred=min(predict or limit_pred,limit_pred)
            return external["name"],actual_ctx,actual_pred,{"fit":True,"ctx":actual_ctx,"predict":actual_pred,"budget_gb":0,"external":True}
        if shared and (requested==shared["name"] or requested in ("","auto") and len(rows)==1):
            return shared["name"],1024,128,{"fit":True,"budget_gb":0,"ctx":1024,"predict":128,"distributed":True}
        if requested in ("","auto"):
            active=self.evolution.active_info() if self.evolution else None
            if active and neural_python().is_file() and (self.neural.name==active["name"] or training_profile(hw,active["base"],total=True)["eligible"]):
                model=active["name"];prof=model_profile(hw,BRAINS[active["base"]]["gb"]);prof["fit"]=True
            else:
                aliases=[]
                by_alias={v["alias"]:v for v in BRAINS.values()}
                for row in rows:
                    b=by_alias.get(row["name"])
                    if b and self.verify_alias(row["name"],next(k for k,v in BRAINS.items() if v["alias"]==row["name"])):
                        prof0=model_profile(hw,b["gb"])
                        if prof0["fit"]:aliases.append((b["rank"],row["name"],prof0))
                if aliases:_,model,prof=max(aliases,key=lambda r:r[0])
                else:
                    ollama=[x for x in rows if not x.get("atlas_revision") and not x.get("atlas_shared") and not x.get("atlas_external") and (
                        x["name"] not in by_alias or self.verify_alias(x["name"],next(k for k,v in BRAINS.items() if v["alias"]==x["name"])))]
                    if not ollama and not any(x.get("atlas_revision") for x in rows):
                        if shared:return shared["name"],1024,128,{"fit":True,"ctx":1024,"predict":128,"budget_gb":0,"distributed":True}
                        ext=next((x for x in rows if x.get("atlas_external")),None)
                        if ext:return ext["name"],4096,1024,{"fit":True,"ctx":4096,"predict":1024,"budget_gb":0,"external":True}
                        raise OllamaError("Aucun modèle Atlas d'architecture vérifiée.")
                    model,prof=select_installed(ollama or rows,hw)
        else:
            row=next((x for x in rows if x["name"]==requested),None)
            if not row:raise OllamaError("Modèle absent ou non local.")
            model=requested;prof=model_profile(hw,row.get("size",0)/1e9)
        actual_ctx=ctx or prof["ctx"];actual_pred=min(predict or prof["predict"],max(512,actual_ctx//2))
        return model,actual_ctx,actual_pred,prof
    def verify_alias(self,name,key):
        if name in self.arch_cache and time.monotonic()-self.arch_cache[name][1]<120:return self.arch_cache[name][0]
        try:
            with request("/api/show",{"model":name},timeout=12) as r:info=json.load(r).get("model_info",{})
            arch=str(info.get("general.architecture","")).lower().replace("_","")
            expected="qwen3moe" if BRAINS[key]["moe"] else "qwen3"
            result=arch==expected
            self.arch_cache[name]=(result,time.monotonic())
            return result
        except (OSError,ValueError,OllamaError):return False
    def install_atlas(self,key,force=False):
        if key=="auto":key=recommended_brain(self.refresh_hardware(force=True))
        if key not in BRAINS:raise ValueError("Variante Atlas inconnue.")
        b=BRAINS[key]
        if not self.ready():
            # Relance (et reprise d'un ancien moteur resté ouvert) avant d'abandonner.
            self.start()
            for _ in range(30):
                if not self.ready():break
                try:
                    with request("/api/version",timeout=1):break
                except OllamaError:time.sleep(0.5)
        if not self.ready():raise OllamaError("Le moteur local d'Atlas n'a pas démarré. "+(self.status_message or "Ouvre Diagnostics puis Réparer « Moteur Ollama »."))
        with self.lock:
            if self.download["active"]:raise OllamaError("Téléchargement déjà en cours.")
            prof=model_profile(self.hw,b["gb"])
            if not prof["fit"] and key!="mini" and not (force and b["gb"]<=float(self.hw.get("ram",0) or 0)*0.8):
                best=BRAINS[recommended_brain(self.hw)]
                raise ValueError(f"{b['alias']} demande environ {b['gb']} Go, mais le budget mémoire estimé maintenant "
                                 f"n'est que de {prof['budget_gb']} Go (RAM libre {self.hw.get('ram_free',0)} Go sur "
                                 f"{self.hw.get('ram',0)} Go). La plus grande variante qui tient : {best['alias']}. "
                                 "Ferme des applications ou coche « Forcer » : Ollama utilisera alors la RAM totale, plus lentement.")
            self.download={"active":True,"text":"Préparation de "+b["alias"],"progress":0}
            threading.Thread(target=self._install,args=(key,),daemon=True).start()
        return key
    def _install(self,key):
        b=BRAINS[key]
        try:
            names={m["name"] for m in self.installed_ollama()}
            if b["alias"] in names:
                if not self.verify_alias(b["alias"],key):raise OllamaError(f"Un modèle nommé {b['alias']} existe déjà mais Ollama n’a pas confirmé qu’il s’agit de {b['ollama']}. "
                                                                         f"Atlas ne l’écrase pas : supprime-le dans « Mes IA installées », puis réinstalle.")
                self.download={"active":False,"text":b["alias"]+" déjà installé.","progress":100};return
            if b["ollama"] not in names:
                with request("/api/pull",{"model":b["ollama"],"stream":True},timeout=180) as r:
                    for line in r:
                        data=json.loads(line)
                        if data.get("error"):raise OllamaError(data["error"])
                        total=data.get("total",0);progress=int(data.get("completed",0)*100/total) if total else 0
                        self.download={"active":True,"text":data.get("status","Téléchargement…"),"progress":min(100,max(0,progress))}
                from .setup_auto import record_installed
                record_installed(self.path,"modeles",item=b["ollama"])
            self.download={"active":True,"text":"Création de "+b["alias"]+" à partir des poids locaux…","progress":100}
            with request("/api/create",{"model":b["alias"],"from":b["ollama"],"system":IDENTITY,"stream":False},timeout=240) as r:
                body=json.load(r)
                if body.get("error"):raise OllamaError(body["error"])
            self.arch_cache.pop(b["alias"],None)
            if b["alias"] not in {m["name"] for m in self.installed_ollama()}:
                raise OllamaError("Création non confirmée. Consulte Ollama.")
            if not self.verify_alias(b["alias"],key):raise OllamaError("Architecture réelle non confirmée par Ollama.")
            self.download={"active":False,"text":b["alias"]+" prêt ("+("MoE véritable" if b["moe"] else "dense")+")","progress":100}
        except Exception as exc:self.download={"active":False,"text":"Échec : "+str(exc)[:650],"progress":0}
    def unload(self):
        self.neural.stop()
        if self.ready():
            try:
                with request("/api/ps",timeout=5) as r:models=json.load(r).get("models",[])
                for row in models:
                    name=row.get("name") or row.get("model")
                    if name:
                        with request("/api/generate",{"model":name,"keep_alive":0,"stream":False},timeout=30):pass
            except Exception:pass
        self.refresh_hardware(force=True)
    def chat(self,model,messages,*,json_mode=False,num_ctx=8192,num_predict=2048,think=False,tools=None):
        self.last_activity=time.monotonic();self.last_thinking="";self.think_note="";self.last_tool_calls=[];self.tools_note=""
        try:
            if is_online(model):
                if self.online is None:raise OllamaError("IA en ligne indisponibles ici : choisis un modèle local.")
                return self.online.chat(self,model,messages,json_mode=json_mode,num_predict=num_predict,think=think)
            if model.startswith(local_backend.PREFIX):
                try:
                    with self.generation_lock:answer,self.last_metrics=local_backend.chat(self.path,model,messages,num_predict,json_mode)
                    return answer
                except Exception as exc:raise OllamaError(str(exc)) from exc
            if model.startswith(PREFIX):
                with self.generation_lock:
                    try:
                        r=bridge_request(self.path,"chat",{"messages":messages,"predict":min(num_predict,128),"json_mode":json_mode},timeout=7200)
                        if not r or not r.get("answer"):raise ValueError("Pont distribué absent ou réponse vide.")
                    except Exception as exc:raise OllamaError(str(exc)) from exc
                self.last_metrics={"model":model,"tokens":r["tokens"],"tokens_per_sec":r["tokens_per_sec"],"timestamp":time.time(),"done_reason":"stop"}
                return r["answer"]
            active=self.evolution.active_info() if self.evolution else None
            if active and model==active["name"]:
                if self.neural.name!=model or not self.neural.proc or self.neural.proc.poll() is not None:
                    self.unload()
                hw=self.refresh_hardware(force=True)
                profile=training_profile(hw,active["base"],free_disk(self.path),total=self.neural.name==model);device="gpu"
                if self.neural.name!=model and not profile["eligible"]:
                    # v0.10.0 : sans carte compatible, la version entraînée répond sur le processeur (plus lentement).
                    cpu=cpu_training_profile(hw,active["base"])
                    if not cpu["eligible"]:raise OllamaError("Ni carte compatible ni assez de RAM pour l'adaptation neuronale : "+" ".join(profile["reasons"]+cpu["reasons"]))
                    profile=cpu;device="cpu"
                spec={"base":active["base"],"root":str(self.evolution.root),"adapter":active["adapter"],"base_revision":active["base_revision"],"gpu_index":profile["gpu_index"],"device":device}
                with self.generation_lock:r=self.neural.chat(model,spec,messages,num_ctx,num_predict,json_mode)
                self.last_metrics={"model":model,**r["metrics"],"timestamp":time.time(),"done_reason":"stop"}
                return r["answer"]
            self.neural.stop()
            # Alias Atlas (Qwen3) : réflexion désactivée, génération en flux et suites automatiques dans Engine.chat.
            if model.startswith("atlas-") and model not in {x["name"] for x in self.installed_ollama()}:
                raise OllamaError("Alias Atlas non installé.")
            return super().chat(model,messages,json_mode=json_mode,num_ctx=num_ctx,num_predict=num_predict,think=think,tools=tools)
        finally:self.last_activity=time.monotonic()
    def status(self):
        s=super().status()
        if s.get("models") and not self.ready():s["message"]="Modèle réparti actif via pont local." if any(m.startswith(PREFIX) for m in s["models"]) else "Moteur externe sur boucle locale." if any(m.startswith(local_backend.PREFIX) for m in s["models"]) else "Adaptation neuronale locale enregistrée, chargement à la demande."
        if s.get("models"):
            try:
                model,ctx,pred,profile=self.resolve("auto")
                s["auto"]={"model":model,**profile,"ctx":ctx,"predict":pred}
            except (ValueError,OllamaError):pass
        return s
    def brain_status(self):
        hw=self.refresh_hardware();names={x["name"] for x in self.installed_ollama()}
        return {"recommended":recommended_brain(hw),"variants":{k:{**v,"installed":v["alias"] in names,
                "fit":model_profile(hw,v["gb"])["fit"],"verified":self.verify_alias(v["alias"],k) if v["alias"] in names else False} for k,v in BRAINS.items()},"download":dict(self.download)}
    def close(self):
        self.neural.stop();super().close()

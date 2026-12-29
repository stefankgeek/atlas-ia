"""Processus neuronal optionnel Transformers + PEFT. Hors ligne après préparation.
Entraîne réellement des matrices LoRA; le checkpoint de base reste inchangé.
"""
import argparse
import contextlib
import json
import math
import os
import random
import sys
import time
from pathlib import Path

from .brain_config import BRAINS,IDENTITY,base_folder,prepared_base,free_disk,training_profile,recommend_training,base_revision
from .experience import BENCH,MIN_TRAIN,MIN_VALID,normalized_answer,decision
from .temoins import CULTURE,right
from .worker import secure_write

def offline():
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",
                      TOKENIZERS_PARALLELISM="false",WANDB_DISABLED="true",CUDA_DEVICE_ORDER="PCI_BUS_ID")
    # v0.9.9 : Linux + RX 6700/6600 (gfx1031/1032) : PyTorch ROCm les accepte en se faisant passer pour une RX 6800.
    if os.name!="nt" and "HSA_OVERRIDE_GFX_VERSION" not in os.environ:
        try:
            from .resources import other_gpus
            override=next((g["support"]["override"] for g in other_gpus() if g.get("support",{}).get("override")),"")
            if override:os.environ["HSA_OVERRIDE_GFX_VERSION"]=override
        except Exception:pass

def quantized_ok(torch):
    """LoRA 4 bits (bitsandbytes) avec CUDA, et avec ROCm seulement sous Linux si bitsandbytes se charge."""
    if not getattr(torch.version,"hip",None):return True
    if os.name=="nt":return False
    try:
        import bitsandbytes  # noqa: F401
        return True
    except Exception:return False

def dependencies():
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    try:from transformers import BitsAndBytesConfig
    except ImportError:BitsAndBytesConfig=None
    from peft import LoraConfig,PeftModel,get_peft_model,prepare_model_for_kbit_training
    return torch,AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig,LoraConfig,PeftModel,get_peft_model,prepare_model_for_kbit_training

def probe():
    try:
        torch,*_=dependencies()
        gpu=[]
        if torch.cuda.is_available():
            for i in range(torch.cuda.device_count()):
                free,total=torch.cuda.mem_get_info(i)
                gpu.append({"index":i,"name":torch.cuda.get_device_name(i),"free":round(free/1024**3,1),"total":round(total/1024**3,1)})
        hip=getattr(torch.version,"hip",None)
        kind=f"ROCm {hip} (AMD)" if hip else "CUDA"
        mode="LoRA 4 bits" if quantized_ok(torch) else "LoRA 16 bits (bitsandbytes indisponible sur ROCm Windows)"
        return {"available":bool(gpu),"lora_libs":True,"torch":torch.__version__,"cuda":torch.version.cuda,"hip":hip,"gpu":gpu,
                "quantized":quantized_ok(torch),
                "message":f"{kind} et dépendances détectés · {mode}." if gpu else
                ("PyTorch ROCm ne détecte aucune carte AMD (pilote Adrenalin à jour ?)." if hip else
                 "PyTorch ne détecte aucune carte NVIDIA (CUDA) ni AMD (ROCm) : version CPU ou pilote absent.")}
    except Exception as exc:return {"available":False,"lora_libs":False,"message":str(exc)[:700],"gpu":[]}

def load(spec,training=False):
    offline()
    torch,AutoModel,AutoTokenizer,Quant,Lora,Peft,get_peft,prepare=dependencies()
    key=spec["base"];root=Path(spec["root"]);base=base_folder(root,key)
    if not prepared_base(root,key) or base_revision(root,key)!=spec.get("base_revision"):raise RuntimeError("Checkpoint local absent, incomplet ou de révision différente.")
    if spec.get("device")=="cpu":return load_cpu(spec,training,torch,AutoModel,AutoTokenizer,Lora,Peft,get_peft,base,key)
    gpu=int(spec["gpu_index"])
    # torch.cuda sert aussi aux cartes AMD avec PyTorch ROCm (HIP).
    if not torch.cuda.is_available() or gpu>=torch.cuda.device_count():raise RuntimeError("GPU CUDA/ROCm demandé indisponible.")
    torch.cuda.set_device(gpu)
    free,total=torch.cuda.mem_get_info(gpu)
    quant=quantized_ok(torch) and Quant is not None
    need=BRAINS[key]["train_vram"] if quant else BRAINS[key]["train_vram16"]
    if free/1024**3<need:
        raise RuntimeError(f"VRAM libre {free/1024**3:.1f} Go, profil prudent {need} Go"+("" if quant else " (LoRA 16 bits)")+".")
    dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    q=Quant(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_compute_dtype=dtype,bnb_4bit_use_double_quant=True) if quant else None
    tokenizer=AutoTokenizer.from_pretrained(str(base),local_files_only=True,trust_remote_code=False)
    if tokenizer.pad_token_id is None:tokenizer.pad_token=tokenizer.eos_token
    print("Chargement checkpoint local :",BRAINS[key]["repo"],flush=True,file=sys.stderr)
    model=AutoModel.from_pretrained(str(base),local_files_only=True,trust_remote_code=False,use_safetensors=True,
                    quantization_config=q,device_map={"":gpu},torch_dtype=dtype)
    if not quant:print("LoRA 16 bits (sans bitsandbytes) sur",torch.cuda.get_device_name(gpu),flush=True,file=sys.stderr)
    if getattr(model.config,"model_type",None)!=BRAINS[key]["arch"]:raise RuntimeError("Architecture réelle incohérente.")
    if training:
        if quant:
            model=prepare(model,use_gradient_checkpointing=True,gradient_checkpointing_kwargs={"use_reentrant":False})
        else:
            model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant":False})
            model.enable_input_require_grads()
        model.config.use_cache=False
    adapter=spec.get("parent_adapter") if training else spec.get("adapter")
    if adapter:
        model=Peft.from_pretrained(model,str(adapter),is_trainable=training,local_files_only=True)
    elif training:
        # LoRA sur l'attention, pas sur les tenseurs d'experts fusionnés : plus modeste en mémoire.
        cfg=Lora(r=8,lora_alpha=16,lora_dropout=0.05,target_modules=["q_proj","v_proj"],bias="none",task_type="CAUSAL_LM")
        model=get_peft(model,cfg)
    elif not adapter:
        raise RuntimeError("Adaptateur manquant.")
    return torch,tokenizer,model,torch.device(f"cuda:{gpu}")

def load_cpu(spec,training,torch,AutoModel,AutoTokenizer,Lora,Peft,get_peft,base,key):
    """v0.10.0 : LoRA sur processeur (float32, sans quantification). Lent mais sans carte compatible."""
    from .brain_config import CPU_TRAIN
    if key not in CPU_TRAIN:raise RuntimeError("Sur processeur, seuls les modèles mini et léger sont pris en charge.")
    try:
        import psutil
        free=psutil.virtual_memory().available/1024**3
        if free<CPU_TRAIN[key]["ram"]*0.6:raise RuntimeError(f"RAM libre {free:.1f} Go, environ {CPU_TRAIN[key]['ram']*0.6:.0f} Go nécessaires.")
    except ImportError:pass
    torch.set_num_threads(int(spec.get("threads") or 0) or max(1,(os.cpu_count() or 2)-1))
    tokenizer=AutoTokenizer.from_pretrained(str(base),local_files_only=True,trust_remote_code=False)
    if tokenizer.pad_token_id is None:tokenizer.pad_token=tokenizer.eos_token
    print("Chargement checkpoint local sur processeur :",BRAINS[key]["repo"],flush=True,file=sys.stderr)
    model=AutoModel.from_pretrained(str(base),local_files_only=True,trust_remote_code=False,use_safetensors=True,
                    torch_dtype=torch.float32,low_cpu_mem_usage=True)
    if getattr(model.config,"model_type",None)!=BRAINS[key]["arch"]:raise RuntimeError("Architecture réelle incohérente.")
    if training:
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant":False})
        model.enable_input_require_grads();model.config.use_cache=False
    adapter=spec.get("parent_adapter") if training else spec.get("adapter")
    if adapter:model=Peft.from_pretrained(model,str(adapter),is_trainable=training,local_files_only=True)
    elif training:
        cfg=Lora(r=8,lora_alpha=16,lora_dropout=0.05,target_modules=["q_proj","v_proj"],bias="none",task_type="CAUSAL_LM")
        model=get_peft(model,cfg)
    else:raise RuntimeError("Adaptateur manquant.")
    return torch,tokenizer,model,torch.device("cpu")

def formatted_prompt(tok,messages):
    return tok.apply_chat_template(messages,tokenize=False,add_generation_prompt=True,enable_thinking=False)

def encode_example(tok,row,max_len):
    prompt=formatted_prompt(tok,[{"role":"system","content":IDENTITY},{"role":"user","content":row["question"]}])
    p=tok.encode(prompt,add_special_tokens=False)
    a=tok.encode(row["answer"],add_special_tokens=False)+([tok.eos_token_id] if tok.eos_token_id is not None else [])
    if not a or len(p)+len(a)>max_len:return None
    return (p+a,[-100]*len(p)+a)

def tensor_batch(torch,device,example):
    ids,labels=example
    return {"input_ids":torch.tensor([ids],device=device,dtype=torch.long),
            "attention_mask":torch.ones((1,len(ids)),device=device,dtype=torch.long),
            "labels":torch.tensor([labels],device=device,dtype=torch.long)}

def loss_score(torch,model,device,examples):
    model.eval()
    total=0.;n=0
    with torch.no_grad():
        for example in examples:
            batch=tensor_batch(torch,device,example);count=sum(x!=-100 for x in example[1])
            loss=float(model(**batch).loss.detach().float().item())
            if not math.isfinite(loss):raise RuntimeError("Perte de validation non finie.")
            total+=loss*count;n+=count
    return total/n

class Observer:
    """v0.59.0 : ce que font vraiment les couches et les experts pendant une réponse, pour Atlas Neural Live.

    Par couche : de combien elle change le dernier mot traité (norme de la différence, rapportée à l'entrée). Par expert : combien de fois
    le routeur l'a choisi. Les calculs restent sur la carte ; un seul transfert, au plus quatre fois par seconde."""
    def __init__(self,torch,model,send):
        self.torch,self.send,self.hooks=torch,send,[]
        self.change,self.chosen,self.passes,self.at={},{},0,time.perf_counter()
        lists=[(n,m) for n,m in model.named_modules() if isinstance(m,torch.nn.ModuleList) and n.endswith("layers")]
        layers=max((m for _,m in lists),key=len,default=[])
        for i,layer in enumerate(layers):
            self.hooks.append(layer.register_forward_hook(self._layer(i,len(layers))))
            gate=getattr(getattr(layer,"mlp",None),"gate",None)
            if isinstance(gate,torch.nn.Module):
                count=getattr(layer.mlp,"top_k",None) or getattr(model.config,"num_experts_per_tok",1)
                self.hooks.append(gate.register_forward_hook(self._gate(i,int(count))))
    def _layer(self,i,last):
        def hook(module,inputs,output):
            before=inputs[0];after=output[0] if isinstance(output,tuple) else output
            a,b=before[0,-1].float(),after[0,-1].float()
            self.change[i]=(b-a).norm()/a.norm().clamp_min(1e-6)
            if i==last-1:
                self.passes+=1
                if time.perf_counter()-self.at>=.25:self.flush()
        return hook
    def _gate(self,i,count):
        def hook(module,inputs,output):
            scores=output[0] if isinstance(output,tuple) else output
            scores=scores.reshape(-1,scores.shape[-1])
            picked=self.torch.bincount(scores.topk(count,dim=-1).indices.reshape(-1),minlength=scores.shape[-1])
            self.chosen[i]=picked if i not in self.chosen else self.chosen[i]+picked
        return hook
    def flush(self):
        if not self.change:return
        layers=self.torch.stack([self.change[i] for i in sorted(self.change)]).cpu().tolist()
        experts={i:c.cpu().tolist() for i,c in self.chosen.items()}
        self.send({"trace":{"layers":[round(x,4) if math.isfinite(x) else None for x in layers],"experts":experts,"tokens":self.passes}})
        self.change,self.chosen,self.passes,self.at={},{},0,time.perf_counter()
    def __enter__(self):return self
    def __exit__(self,*exc):
        for h in self.hooks:h.remove()
        if exc[0] is None:self.flush()

def generate_text(torch,tok,model,device,messages,ctx,predict,json_mode=False):
    msgs=[{"role":str(m["role"]),"content":str(m["content"])} for m in messages]
    if not msgs or msgs[0]["role"]!="system":msgs.insert(0,{"role":"system","content":IDENTITY})
    if json_mode:msgs[0]["content"]+="\nRetourne exclusivement un objet JSON valide, sans bloc Markdown."
    text=formatted_prompt(tok,msgs)
    ids=tok.encode(text,add_special_tokens=False)
    predict=max(1,min(int(predict),4096));ctx=max(1024,min(int(ctx),32768))
    predict=min(predict,ctx//2);ids=ids[-max(512,ctx-predict):]
    inp=torch.tensor([ids],device=device,dtype=torch.long);mask=torch.ones_like(inp)
    if model.config.use_cache is False:model.config.use_cache=True
    model.eval();start=time.perf_counter()
    with torch.no_grad():
        output=model.generate(input_ids=inp,attention_mask=mask,max_new_tokens=predict,do_sample=False,
                              pad_token_id=tok.pad_token_id,eos_token_id=tok.eos_token_id,use_cache=True)
    if device.type=="cuda":torch.cuda.synchronize(device)
    elapsed=time.perf_counter()-start
    generated=output[0,len(ids):]
    answer=tok.decode(generated,skip_special_tokens=True).strip()
    return answer,{"tokens":int(generated.shape[0]),"prompt_tokens":len(ids),"tokens_per_sec":round(generated.shape[0]/max(elapsed,.001),2),
                   "prompt_tokens_per_sec":None,"total_sec":round(elapsed,3),"load_sec":0}

def evaluate(torch,tok,model,device,valid):
    model.config.use_cache=False
    metric={"loss":loss_score(torch,model,device,valid),"validation_count":len(valid),"regression":[],"culture":[]}
    for prompt,answer in BENCH:
        actual,_=generate_text(torch,tok,model,device,[{"role":"user","content":prompt}],1024,24)
        metric["regression"].append(normalized_answer(actual)==normalized_answer(answer))
    for prompt,wanted in CULTURE:
        actual,_=generate_text(torch,tok,model,device,[{"role":"user","content":prompt}],1024,60)
        metric["culture"].append(right(actual,wanted))
    return metric

def train(spec):
    torch,tok,model,device=load(spec,training=True)
    seed=int(spec.get("seed",734));torch.manual_seed(seed);rnd=random.Random(seed)
    max_len=int(spec["max_length"])
    train_data=[p for r in spec["train"] if (p:=encode_example(tok,r,max_len)) is not None]
    valid_data=[p for r in spec["valid"] if (p:=encode_example(tok,r,max_len)) is not None]
    if len(train_data)<MIN_TRAIN or len(valid_data)<MIN_VALID:
        raise RuntimeError(f"Exemples dans le contexte insuffisants : {len(train_data)} train, {len(valid_data)} validation. Réduis la taille des corrections.")
    print("Évaluation du modèle parent (avant entraînement)…",flush=True)
    baseline=evaluate(torch,tok,model,device,valid_data)
    print("Validation initiale :",baseline["loss"],flush=True)
    model.train();model.config.use_cache=False
    params=[p for p in model.parameters() if p.requires_grad]
    if not params:raise RuntimeError("Aucun paramètre LoRA entraînable.")
    optimizer=torch.optim.AdamW(params,lr=5e-5,weight_decay=.01)
    steps=int(spec["steps"]);accum=4
    optimizer.zero_grad(set_to_none=True)
    order=list(range(len(train_data)));rnd.shuffle(order)
    for step in range(steps):
        begin=time.monotonic()
        for j in range(accum):
            index=(step*accum+j)%len(order)
            if index==0 and step>0:rnd.shuffle(order)
            batch=tensor_batch(torch,device,train_data[order[index]])
            loss=model(**batch).loss/accum
            if not torch.isfinite(loss).item():raise RuntimeError("Perte non finie, arrêt de l'entraînement.")
            loss.backward()
        torch.nn.utils.clip_grad_norm_(params,1.0)
        optimizer.step();optimizer.zero_grad(set_to_none=True)
        if step==0 or (step+1)%5==0 or step+1==steps:
            print(f"Étape {step+1}/{steps} · perte {float(loss.detach().item())*accum:.4f}",flush=True)
        part=float(spec.get("part") or 1)
        if part<1:time.sleep(min(60,(time.monotonic()-begin)*(1-part)/part))   # part de la carte choisie dans « Configuration »
    print("Évaluation du candidat…",flush=True)
    candidate=evaluate(torch,tok,model,device,valid_data)
    result=decision(baseline,candidate)
    report={"baseline":baseline,"candidate":candidate,"decision":result,"train_count":len(train_data),
            "steps":steps,"base":spec["base"],"base_revision":spec["base_revision"],"parent":spec.get("parent"),"digest":spec["digest"],
            "trainable_parameters":sum(p.numel() for p in params),"runtime_parameter_elements":sum(p.numel() for p in model.parameters())}
    folder=Path(spec["job"])
    # Enregistre même le candidat refusé pour contrôle, mais il n'est pas activable via Atlas.
    adapter=folder/"adapter";model.save_pretrained(str(adapter),safe_serialization=True)
    secure_write(folder/"neural_report.json",json.dumps(report,ensure_ascii=False,indent=2).encode())
    print("Évaluation terminée :",result,flush=True)

def serve(spec):
    # stdout est réservé au protocole privé; journaux dans stderr.
    protocol=sys.stdout
    def send(obj):
        protocol.write(json.dumps(obj,ensure_ascii=False)+"\n");protocol.flush()
    try:
        with contextlib.redirect_stdout(sys.stderr):
            start=time.perf_counter();torch,tok,model,device=load(spec);load_sec=time.perf_counter()-start
        send({"ready":True,"load_sec":round(load_sec,3)})
    except Exception as exc:send({"error":str(exc)[:1000]});return
    first=True
    for line in sys.stdin:
        try:
            data=json.loads(line)
            if data.get("stop"):return
            messages=data["messages"]
            if not isinstance(messages,list) or len(messages)>30 or any(m.get("role") not in ("system","user","assistant") or not isinstance(m.get("content"),str) for m in messages):
                raise ValueError("Messages invalides.")
            with contextlib.redirect_stdout(sys.stderr),(Observer(torch,model,send) if data.get("trace") is True else contextlib.nullcontext()):
                answer,metrics=generate_text(torch,tok,model,device,messages,data["ctx"],data["predict"],data.get("json_mode",False))
            metrics["load_sec"]=round(load_sec,3) if first else 0;first=False
            send({"answer":answer,"metrics":metrics})
        except Exception as exc:send({"error":str(exc)[:1000]})

def download(root,key):
    from huggingface_hub import snapshot_download,HfApi
    p=base_folder(root,key);p.mkdir(parents=True,exist_ok=True)
    if prepared_base(root,key):
        print("Checkpoint existant conservé, révision :",base_revision(root,key))
        return
    pin=p/"download_pin.json"
    try:revision=json.loads(pin.read_text(encoding="utf-8"))["revision"]
    except (OSError,ValueError,KeyError):
        revision=HfApi().model_info(BRAINS[key]["repo"]).sha
        if not revision:raise RuntimeError("Révision de checkpoint non disponible.")
        secure_write(pin,json.dumps({"revision":revision}).encode())
    if free_disk(root)<BRAINS[key]["disk"]:raise RuntimeError("Espace disque insuffisant pour le checkpoint complet.")
    os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
    print("Téléchargement explicite depuis Hugging Face :",BRAINS[key]["repo"],flush=True)
    snapshot_download(repo_id=BRAINS[key]["repo"],revision=revision,local_dir=str(p),
                      allow_patterns=["*.safetensors","*.json","*.model","*.tiktoken","*.txt","*.jinja"])
    cfg=json.loads((p/"config.json").read_text(encoding="utf-8"))
    if cfg.get("model_type")!=BRAINS[key]["arch"] or not list(p.glob("*.safetensors")):raise RuntimeError("Checkpoint incomplet ou inattendu.")
    marker=p/"atlas_prepared.json"
    secure_write(marker,json.dumps({"repo":BRAINS[key]["repo"],"model_type":cfg["model_type"],"revision":revision,"time":time.time()}).encode())
    if not prepared_base(root,key):
        marker.unlink(missing_ok=True)
        raise RuntimeError("Les fichiers de poids référencés ne sont pas tous présents.")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=["probe","prepare","train","serve"])
    parser.add_argument("--spec",type=Path);parser.add_argument("--root",type=Path)
    parser.add_argument("--base",choices=list(BRAINS))
    parser.add_argument("--yes",action="store_true",help="Préparation lancée depuis l'interface (téléchargement déjà confirmé).")
    args=parser.parse_args()
    if args.command=="probe":print(json.dumps(probe(),ensure_ascii=False));return
    if args.command=="prepare":
        from .resources import hardware
        root=args.root
        if root is None:
            root=Path(os.getenv("LOCALAPPDATA",Path.home()/".local/share"))/"Atlas IA Local"/"neuronal"
        root.mkdir(parents=True,exist_ok=True)
        hw=hardware();suggested=recommend_training(hw)
        if not suggested:
            from .brain_config import cpu_training_profile
            suggested=next((k for k in ("mini","light") if cpu_training_profile(hw,k)["eligible"]),None)
        print("GPU détectés :",hw.get("gpu"),"RAM :",hw.get("ram"),"Go")
        print("Variante d'entraînement estimée :",suggested or "aucune (mémoire seulement)")
        for k,b in BRAINS.items():print(k,"→",b["repo"],"espace conseillé",b["disk"],"Go")
        if args.yes and not args.base:raise ValueError("--yes exige --base.")
        key=args.base or input("Variante à télécharger [Entrée = recommandée, q = quitter] : ").strip().lower() or suggested
        if key=="q" or key is None:return
        if key not in BRAINS:raise ValueError("Variante inconnue.")
        prof=training_profile(hw,key,free_disk(root),total=True,need_download=True)
        if not prof["eligible"]:
            # v0.10.0 : sans carte compatible, le processeur peut entraîner les petits modèles (lentement).
            from .brain_config import cpu_training_profile
            cpu=cpu_training_profile(hw,key,free_disk(root))
            if not cpu["eligible"] or free_disk(root)<BRAINS[key]["disk"]:
                raise RuntimeError("Profil non compatible : "+" ".join(prof["reasons"]+cpu["reasons"]))
            print("Pas de carte compatible : entraînement possible sur processeur (lent, environ",cpu["estimated_minutes"],"min par cycle).",flush=True)
        if not args.yes and input("Confirmer le téléchargement complet des poids ? [o/N] ").strip().lower()!="o":return
        download(root,key);print("Checkpoint préparé. Lance Atlas.")
    else:
        if not args.spec:raise ValueError("Spécification manquante.")
        spec=json.loads(args.spec.read_text(encoding="utf-8"))
        if args.command=="train":train(spec)
        else:serve(spec)

if __name__=="__main__":
    try:main()
    except Exception as exc:
        print("Atlas neuronal :",str(exc)[:800],file=sys.stderr,flush=True)
        sys.exit(1)

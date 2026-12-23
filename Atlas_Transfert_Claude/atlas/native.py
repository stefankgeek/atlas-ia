"""Prototype Atlas-Natif : tokenizer et poids créés exclusivement depuis un corpus local.
Ce n'est pas un modèle compétent pré-entraîné : entraînement intégral expérimental.
"""
import argparse
import hashlib
import json
import math
import os
import random
import time
import uuid
from pathlib import Path
from .worker import secure_write
from .pipeline import offline,DATA

PROFILES={"tiny":{"hidden_size":128,"num_hidden_layers":4,"intermediate_size":384,"num_attention_heads":4,"num_key_value_heads":2,"head_dim":32,"vocab":2048},
          "small":{"hidden_size":512,"num_hidden_layers":8,"intermediate_size":1536,"num_attention_heads":8,"num_key_value_heads":4,"head_dim":64,"vocab":8192},
          "medium":{"hidden_size":768,"num_hidden_layers":12,"intermediate_size":2304,"num_attention_heads":12,"num_key_value_heads":4,"head_dim":64,"vocab":16384}}
SPECIAL=["<|pad|>","<|unk|>","<|end|>","<|system|>","<|user|>","<|assistant|>"]
TEMPLATE="{% for message in messages %}{{ '<|' + message['role'] + '|>' + message['content'] + '<|end|>' }}{% endfor %}{% if add_generation_prompt %}{{ '<|assistant|>' }}{% endif %}"
MAX_CORPUS=256*1024**2

def corpus_files(path):
    path=Path(path)
    if path.is_symlink():raise ValueError("Le corpus ne doit pas être un lien symbolique.")
    if path.is_file():files=[path]
    elif path.is_dir():files=sorted(p for p in path.rglob("*") if p.is_file() and not p.is_symlink() and p.suffix.lower() in (".txt",".jsonl"))
    else:raise ValueError("Corpus local introuvable.")
    if not files or any(p.suffix.lower() not in (".txt",".jsonl") for p in files):raise ValueError("Fichiers UTF-8 .txt/.jsonl attendus.")
    if len(files)>10000 or sum(p.stat().st_size for p in files)>MAX_CORPUS:raise ValueError("Prototype limité à 256 Mio et 10 000 fichiers.")
    return files

def texts(files):
    for p in files:
        with p.open(encoding="utf-8-sig") as f:
            if p.suffix.lower()==".txt":
                for line in f:
                    if line.strip():yield line.rstrip("\r\n")+"\n"
            else:
                for line in f:
                    if not line.strip():continue
                    obj=json.loads(line)
                    if isinstance(obj,dict) and isinstance(obj.get("text"),str):yield obj["text"]
                    elif isinstance(obj,dict) and isinstance(obj.get("messages"),list):
                        parts=[]
                        for m in obj["messages"]:
                            if m.get("role") not in ("system","user","assistant") or not isinstance(m.get("content"),str):raise ValueError("Messages JSONL invalides.")
                            parts.append("<|"+m["role"]+"|>"+m["content"]+"<|end|>")
                        if parts:yield "".join(parts)
                    else:raise ValueError("JSONL : objet text ou messages requis.")

def corpus_digest(files):
    h=hashlib.sha256()
    for p in files:
        with p.open("rb") as f:
            while b:=f.read(1024**2):h.update(b)
        h.update(b"\0")
    return h.hexdigest()
def tokenizer_from(files,vocab):
    from tokenizers import Tokenizer,models,pre_tokenizers,decoders,trainers
    from transformers import PreTrainedTokenizerFast
    t=Tokenizer(models.BPE(unk_token=SPECIAL[1]))
    t.pre_tokenizer=pre_tokenizers.ByteLevel(add_prefix_space=False)
    t.decoder=decoders.ByteLevel()
    trainer=trainers.BpeTrainer(vocab_size=vocab,min_frequency=2,special_tokens=SPECIAL,initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),show_progress=False)
    t.train_from_iterator(texts(files),trainer=trainer)
    tok=PreTrainedTokenizerFast(tokenizer_object=t,pad_token=SPECIAL[0],unk_token=SPECIAL[1],eos_token=SPECIAL[2],additional_special_tokens=SPECIAL[3:])
    tok.chat_template=TEMPLATE
    return tok
def encode_corpus(tok,files,seq):
    # Split par bloc avant échantillonnage, validation séparée et stable.
    import array
    data=array.array("I")
    for t in texts(files):
        data.extend(tok.encode(t,add_special_tokens=False));data.append(tok.eos_token_id)
    if len(data)<max(2048,seq*16):raise ValueError("Corpus trop court : au moins 2048 tokens et 16 séquences.")
    cut=int(len(data)*.90)
    if cut<seq+1 or len(data)-cut<seq+1:raise ValueError("Jeu de validation trop court.")
    return data[:cut],data[cut:]

def run(args):
    offline()
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer,Qwen3Config
    from torch import distributed as dist
    from torch.nn.parallel import DistributedDataParallel as DDP
    rank=int(os.environ.get("RANK","0"));world=int(os.environ.get("WORLD_SIZE","1"));local=int(os.environ.get("LOCAL_RANK","0"))
    if world>1:
        if os.name=="nt" or not torch.cuda.is_available():raise RuntimeError("DDP de ce prototype : Linux + CUDA, un seul rig. Windows : entraînement mono GPU/CPU.")
        # Restriction explicite : pas de collectifs PyTorch nus entre réseaux distants.
        if os.environ.get("MASTER_ADDR") not in ("localhost","127.0.0.1","::1"):raise RuntimeError("DDP natif limité à un rig loopback.")
        if int(os.environ.get("LOCAL_WORLD_SIZE",world))!=world:raise RuntimeError("DDP natif multi-machine non autorisé.")
        torch.cuda.set_device(local);dist.init_process_group("nccl")
    try:
        if args.device=="cpu" and world>1:raise ValueError("DDP ne prend en charge que CUDA.")
        device=torch.device(f"cuda:{local}" if world>1 else (args.device if args.device!="auto" else "cuda:0" if torch.cuda.is_available() else "cpu"))
        if device.type=="cuda":torch.cuda.set_device(device)
        if not 16<=args.seq<=512 or not 1<=args.steps<=100000 or not 1<=args.batch<=16:raise ValueError("Séquence 16–512, étapes 1–100 000, lot 1–16.")
        if args.output.exists():raise ValueError("Le dossier de sortie doit être neuf. Ne jamais écraser un checkpoint.")
        files=corpus_files(args.corpus);fingerprint=corpus_digest(files)
        torch.manual_seed(args.seed)
        if args.resume:
            tok=AutoTokenizer.from_pretrained(str(args.resume),local_files_only=True,trust_remote_code=False)
            model=AutoModelForCausalLM.from_pretrained(str(args.resume),local_files_only=True,trust_remote_code=False,use_safetensors=True)
            meta=json.loads((args.resume/"atlas_prepared.json").read_text())
            if meta.get("origin")!="atlas-native":raise ValueError("Reprise réservée aux poids Atlas-Natif.")
        else:
            profile=dict(PROFILES[args.profile]);vocab=profile.pop("vocab")
            tok=tokenizer_from(files,vocab)
            config=Qwen3Config(**profile,vocab_size=len(tok),pad_token_id=tok.pad_token_id,eos_token_id=tok.eos_token_id,
                               max_position_embeddings=2048,tie_word_embeddings=False,use_cache=False)
            model=AutoModelForCausalLM.from_config(config) # pas de from_pretrained
        if args.seq>model.config.max_position_embeddings:raise ValueError("Séquence incompatible.")
        train,valid=encode_corpus(tok,files,args.seq)
        model.config.use_cache=False;model.to(device)
        params=sum(p.numel() for p in model.parameters())
        net=DDP(model,device_ids=[local]) if world>1 else model
        opt=torch.optim.AdamW(net.parameters(),lr=args.lr)
        rng=random.Random(args.seed+rank*100007)
        def batch(seq_data,rng):
            return torch.tensor([list(seq_data[(i:=rng.randrange(0,len(seq_data)-args.seq)):i+args.seq+1]) for _ in range(args.batch)],dtype=torch.long,device=device)
        def evaluate():
            model.eval();r=random.Random(args.seed+891)
            vals=[]
            with torch.no_grad():
                for _ in range(4):
                    x=batch(valid,r);vals.append(float(model(input_ids=x[:,:-1],labels=x[:,:-1]).loss.item()))
            model.train();return sum(vals)/len(vals)
        before=evaluate()
        if rank==0:print(f"Atlas-Natif : {params:,} paramètres aléatoires ou reprise locale, validation initiale {before:.4f}.",flush=True)
        for step in range(args.steps):
            x=batch(train,rng)
            opt.zero_grad(set_to_none=True)
            loss=net(input_ids=x[:,:-1],labels=x[:,:-1]).loss
            if not torch.isfinite(loss).item():raise RuntimeError("Perte non finie.")
            loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True);opt.step()
            if rank==0 and (step==0 or (step+1)%max(1,args.steps//10)==0):
                print(f"{step+1}/{args.steps} perte {loss.item():.4f}",flush=True)
        after=evaluate()
        if world>1:dist.barrier()
        if rank==0:
            args.output.mkdir(parents=True,exist_ok=False)
            model.eval();model.config.use_cache=True
            model.save_pretrained(str(args.output),safe_serialization=True)
            tok.save_pretrained(str(args.output))
            meta={"origin":"atlas-native","repo":"Atlas/AtlasNative","model_type":"qwen3","revision":uuid.uuid4().hex,
                  "parameters":params,"created":time.time(),"corpus_digest":fingerprint,"training_loss_initial":before,"validation_loss_final":after,
                  "steps":args.steps,"sequence":args.seq,"world_size":world,"profile":args.profile,"warning":"Prototype depuis corpus local, aucune garantie de compétence."}
            secure_write(args.output/"atlas_prepared.json",json.dumps(meta,ensure_ascii=False,indent=2).encode())
            print("Checkpoint local terminé :",args.output,flush=True)
    finally:
        if dist.is_available() and dist.is_initialized():dist.destroy_process_group()

def chat_local(path,device):
    offline()
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    meta=json.loads((path/"atlas_prepared.json").read_text())
    if meta.get("origin")!="atlas-native":raise ValueError("Checkpoint Atlas-Natif requis.")
    device=torch.device(device if device!="auto" else "cuda:0" if torch.cuda.is_available() else "cpu")
    tok=AutoTokenizer.from_pretrained(str(path),local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(str(path),local_files_only=True,trust_remote_code=False,use_safetensors=True).to(device).eval()
    print("Atlas-Natif expérimental : ses réponses ne sont pas fiables sans entraînement suffisant. /quit pour quitter.")
    while True:
        prompt=input("Toi > ").strip()
        if prompt=="/quit":break
        if not prompt:continue
        ids=tok.apply_chat_template([{"role":"user","content":prompt}],tokenize=True,add_generation_prompt=True)
        if len(ids)>1536:print("Question trop longue.");continue
        x=torch.tensor([ids],device=device)
        with torch.no_grad():out=model.generate(x,attention_mask=torch.ones_like(x),max_new_tokens=128,do_sample=False,
                                          pad_token_id=tok.pad_token_id,eos_token_id=tok.eos_token_id,use_cache=True)
        print("Atlas >",tok.decode(out[0,len(ids):],skip_special_tokens=True))

def main():
    p=argparse.ArgumentParser(description="Atlas-Natif : initialiser/entraîner des poids indépendants sans modèle téléchargé.")
    p.add_argument("--chat",action="store_true");p.add_argument("--corpus",type=Path);p.add_argument("--output",type=Path,default=DATA/"neuronal"/"bases"/"native")
    p.add_argument("--resume",type=Path);p.add_argument("--profile",choices=list(PROFILES),default="tiny")
    p.add_argument("--device",default="auto");p.add_argument("--seq",type=int,default=128)
    p.add_argument("--batch",type=int,default=2);p.add_argument("--steps",type=int,default=100)
    p.add_argument("--seed",type=int,default=734);p.add_argument("--lr",type=float,default=3e-4);args=p.parse_args()
    if args.chat:chat_local(args.resume or args.output,args.device);return
    if not args.corpus:raise ValueError("Un corpus local --corpus est requis pour entraîner.")
    if not math.isfinite(args.lr) or not 0<args.lr<=.01:raise ValueError("Taux d'apprentissage invalide.")
    run(args)

if __name__=="__main__":
    try:main()
    except Exception as exc:raise SystemExit("Atlas-Natif : "+str(exc))

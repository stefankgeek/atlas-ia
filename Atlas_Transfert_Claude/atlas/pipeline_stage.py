"""Exécution locale d'une vraie partition Qwen3. Aucun poids des autres couches chargé."""
import base64
import math
from pathlib import Path
from .pipeline_plan import MAX_SEQ

def pack(t):
    x=t.detach().float().cpu().contiguous()
    return {"shape":list(x.shape),"f32":base64.b64encode(x.numpy().tobytes()).decode("ascii")}

def unpack(torch,obj,device,dtype,hidden):
    shape=obj["shape"]
    if len(shape)!=3 or shape[0]!=1 or not 1<=shape[1]<=MAX_SEQ or shape[2]!=hidden:
        raise ValueError("Dimensions d'activation invalides.")
    data=base64.b64decode(obj["f32"],validate=True)
    if len(data)!=math.prod(shape)*4:raise ValueError("Taille d'activation invalide.")
    x=torch.frombuffer(bytearray(data),dtype=torch.float32).reshape(shape).to(device=device,dtype=dtype)
    if not torch.isfinite(x).all().item():raise ValueError("Activation / gradient non fini.")
    return x

class Stage:
    def __init__(self,base,manifest,start,end,device,precision,training=False,offload=False,remote=None,session=None):
        import torch
        from accelerate import init_empty_weights
        from transformers import AutoConfig
        from safetensors import safe_open
        self.t=torch;self.base=Path(base);self.m=manifest;self.a=start;self.b=end
        self.first=start==0;self.last=end==len(manifest["layers"]);self.training=training
        self.device=torch.device(device);self.dtype=torch.bfloat16 if precision=="bf16" else torch.float32
        self.graph=None;self.opt=None;self.ready_step=False;self.adapters={}
        self.offload=offload;self.precision=precision;self.remote=remote or {}
        if self.remote and (training or precision=="int4"):raise ValueError("Experts distants : inférence BF16/FP32 uniquement.")
        if training and (offload or precision=="int4"):raise ValueError("Entraînement réservé aux poids résidents BF16/FP32.")
        cfg=AutoConfig.from_pretrained(str(base),local_files_only=True,trust_remote_code=False)
        cfg._attn_implementation="eager";cfg.use_cache=False
        if cfg.model_type=="qwen3_moe":
            from transformers.models.qwen3_moe.modeling_qwen3_moe import Qwen3MoeDecoderLayer as Layer,Qwen3MoeRotaryEmbedding as Rotary,Qwen3MoeRMSNorm as Norm
        else:
            from transformers.models.qwen3.modeling_qwen3 import Qwen3DecoderLayer as Layer,Qwen3RotaryEmbedding as Rotary,Qwen3RMSNorm as Norm
        self.cfg=cfg
        def load(module,prefix,special=None):
            state={}
            keys=module.state_dict().keys()
            grouped={}
            for k in keys:
                full=special if special else prefix+k
                if full not in manifest["tensors"]:raise RuntimeError("Poids requis absent : "+full)
                grouped.setdefault(manifest["tensors"][full]["file"],[]).append((k,full))
            for filename,pairs in grouped.items():
                with safe_open(str(self.base/filename),framework="pt",device="cpu") as f:
                    for k,full in pairs:state[k]=f.get_tensor(full)
            module.load_state_dict(state,strict=True,assign=True)
            if precision=="int4" and prefix.startswith("model.layers."):
                from .int4 import quantize_linears
                module=quantize_linears(module)
            return module.to(device=self.device,dtype=self.dtype).requires_grad_(False).eval()
        def make_embed():
            with init_empty_weights():module=torch.nn.Embedding(cfg.vocab_size,cfg.hidden_size)
            return load(module,"model.embed_tokens.")
        def make_layer(i):
            with init_empty_weights():module=Layer(cfg,i)
            if self.remote:
                from .expert_stage import proxy
                for (l,j),node in self.remote.items():
                    if l==i:module.mlp.experts[j]=proxy(torch,node,session,i,j,cfg.hidden_size)
            return load(module,f"model.layers.{i}.")
        def make_head():
            with init_empty_weights():
                norm=Norm(cfg.hidden_size,eps=cfg.rms_norm_eps)
                head=torch.nn.Linear(cfg.hidden_size,cfg.vocab_size,bias=False)
            return load(norm,"model.norm."),load(head,"",manifest["head_key"])
        self.make_embed=make_embed;self.make_layer=make_layer;self.make_head=make_head
        self.layers=torch.nn.ModuleList()
        if not offload:
            if self.first:self.embed=make_embed()
            for i in range(start,end):self.layers.append(make_layer(i))
            if self.last:self.norm,self.head=make_head()
        self.rotary=Rotary(cfg,device=self.device).to(self.device)
        # LoRA local sur les projections d'attention. Base et experts restent gelés.
        if training:self.enable_adapters()
    def enable_adapters(self):
        if self.adapters:return
        if self.offload or self.precision=="int4":raise ValueError("Adaptateurs non pris en charge en mode disque/INT4.")
        t=self.t;torch=t
        class LoRA(torch.nn.Module):
            def __init__(self,linear):
                super().__init__();self.base=linear
                self.A=torch.nn.Parameter(torch.empty(8,linear.in_features,device=linear.weight.device,dtype=torch.float32))
                self.B=torch.nn.Parameter(torch.zeros(linear.out_features,8,device=linear.weight.device,dtype=torch.float32))
                torch.nn.init.kaiming_uniform_(self.A,a=math.sqrt(5))
            def forward(self,x):
                return self.base(x)+(2*((x.float()@self.A.T)@self.B.T)).to(x.dtype)
        t.manual_seed(734+self.a)
        for i,layer in enumerate(self.layers,self.a):
            for name in ("q_proj","v_proj"):
                wrapped=LoRA(getattr(layer.self_attn,name))
                setattr(layer.self_attn,name,wrapped)
                self.adapters[f"{i}.{name}.A"]=wrapped.A
                self.adapters[f"{i}.{name}.B"]=wrapped.B
        self.opt=t.optim.AdamW(list(self.adapters.values()),lr=5e-5,weight_decay=.01)
    def tokens(self,ids):
        if not isinstance(ids,list) or not 1<=len(ids)<=MAX_SEQ or any(type(i)!=int or not 0<=i<self.cfg.vocab_size for i in ids):
            raise ValueError("Tokens invalides.")
        return self.t.tensor([ids],device=self.device,dtype=self.t.long)
    def hidden(self,x):
        t=self.t;s=x.shape[1];pos=t.arange(s,device=self.device).unsqueeze(0)
        mask=t.full((s,s),t.finfo(self.dtype).min,dtype=self.dtype,device=self.device).triu(diagonal=1)[None,None,:,:]
        rope=self.rotary(x,pos)
        for i in range(self.a,self.b):
            layer=self.make_layer(i) if self.offload else self.layers[i-self.a]
            r=layer(x,attention_mask=mask,position_ids=pos,cache_position=pos[0],
                    position_embeddings=rope,use_cache=False)
            x=r[0] if isinstance(r,tuple) else r
            if self.offload:del layer,r
        return x
    def forward(self,data):
        t=self.t;mode=data["mode"]
        if mode not in ("infer","eval","train"):raise ValueError("Mode inconnu.")
        train=mode=="train"
        if train and not self.training:raise ValueError("Ce stage n'est pas activé pour l'entraînement.")
        if self.graph is not None or self.ready_step:raise ValueError("Étape précédente non terminée.")
        if train:self.opt.zero_grad(set_to_none=True)
        with t.set_grad_enabled(train):
            if self.first:
                embed=self.make_embed() if self.offload else self.embed
                inp=embed(self.tokens(data["ids"])).detach()
                if self.offload:del embed
            else:inp=unpack(t,data["activation"],self.device,self.dtype,self.cfg.hidden_size).detach()
            if train:inp.requires_grad_(True)
            out=self.hidden(inp)
            if not self.last:
                if train:self.graph=(inp,out)
                return {"activation":pack(out)}
            norm,head=self.make_head() if self.offload else (self.norm,self.head)
            if mode=="infer":
                logits=head(norm(out[:,-1,:]))
                if not t.isfinite(logits).all().item():raise RuntimeError("Logits non finis.")
                return {"token":int(logits.argmax(-1).item())}
            labels=data["labels"]
            if not isinstance(labels,list) or len(labels)!=out.shape[1] or not any(x!=-100 for x in labels[1:]) or any(type(x)!=int or not (x==-100 or 0<=x<self.cfg.vocab_size) for x in labels):
                raise ValueError("Labels invalides.")
            logits=head(norm(out[:,:-1,:])).float()
            target=t.tensor(labels[1:],device=self.device,dtype=t.long)
            loss=t.nn.functional.cross_entropy(logits.reshape(-1,self.cfg.vocab_size),target,ignore_index=-100)
            val=float(loss.detach().item())
            if not math.isfinite(val):raise ValueError("Perte non finie.")
            result={"loss":val}
            if train:
                loss.backward();self.check_grads();self.ready_step=True
                if not self.first:result["gradient"]=pack(inp.grad)
            return result
    def check_grads(self):
        if any(p.grad is None or not self.t.isfinite(p.grad).all().item() for p in self.adapters.values()):
            raise RuntimeError("Gradients LoRA absents ou non finis.")
    def backward(self,data):
        if not self.training or self.graph is None:raise ValueError("Graphe d'entraînement absent.")
        inp,out=self.graph;grad=unpack(self.t,data["gradient"],self.device,self.dtype,self.cfg.hidden_size)
        if grad.shape!=out.shape:raise ValueError("Gradient de dimension incohérente.")
        out.backward(grad);self.graph=None;self.check_grads();self.ready_step=True
        return {} if self.first else {"gradient":pack(inp.grad)}
    def step(self):
        if not self.ready_step:raise ValueError("Aucun gradient validé.")
        self.t.nn.utils.clip_grad_norm_(list(self.adapters.values()),1.,error_if_nonfinite=True)
        self.opt.step();self.opt.zero_grad(set_to_none=True);self.ready_step=False
        if any(not self.t.isfinite(p).all().item() for p in self.adapters.values()):raise RuntimeError("Adaptateur non fini.")
    def export(self):
        from safetensors.torch import save
        if not self.adapters or self.ready_step or self.graph is not None:raise ValueError("Adaptateur pas prêt.")
        return {"adapter":base64.b64encode(save({k:v.detach().cpu().contiguous() for k,v in self.adapters.items()})).decode("ascii")}
    def restore(self,data):
        from safetensors.torch import load
        self.enable_adapters()
        values=load(base64.b64decode(data["adapter"],validate=True))
        if values.keys()!=self.adapters.keys():raise ValueError("Clés d'adaptateur incorrectes.")
        with self.t.no_grad():
            for k,v in values.items():
                p=self.adapters[k]
                if v.shape!=p.shape or v.dtype!=self.t.float32 or not self.t.isfinite(v).all().item():raise ValueError("Adaptateur invalide.")
                p.copy_(v.to(p.device))

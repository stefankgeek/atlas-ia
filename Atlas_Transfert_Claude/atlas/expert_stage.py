"""Experts MoE entiers sur une machine dédiée. Inférence seulement, protocole TLS."""
from pathlib import Path
from .pipeline_stage import pack,unpack
from .pipeline_plan import memory_budget,GIB
def validate_remote(manifest,rows,a,b):
    if not isinstance(rows,list) or len(rows)>32:raise ValueError("Groupes d'experts invalides.")
    from .cluster import validate_node
    from .pipeline import private_ip
    result={};seen=set()
    for row in rows:
        node=validate_node(row["node"])
        if not private_ip(node["host"]):raise ValueError("Expert sur réseau non privé.")
        pairs=row["pairs"]
        for pair in pairs:
            i,j=pair
            if type(i)!=int or type(j)!=int or not a<=i<b or str(j) not in manifest["experts"][i] or (i,j) in seen:raise ValueError("Affectation d'expert invalide.")
            seen.add((i,j));result[(i,j)]=node
    return result

class ExpertStore:
    def __init__(self,base,manifest,pairs,info,dtype):
        import torch
        from accelerate import init_empty_weights
        from transformers import AutoConfig
        from transformers.models.qwen3_moe.modeling_qwen3_moe import Qwen3MoeMLP
        from safetensors import safe_open
        if manifest["arch"]!="qwen3_moe" or dtype not in ("bf16","fp32") or dtype not in info["dtypes"]:raise ValueError("Experts distants Qwen3 MoE BF16/FP32 uniquement.")
        if not isinstance(pairs,list) or not pairs or len(pairs)>20000:raise ValueError("Liste d'experts invalide.")
        self.t=torch;self.device=torch.device(info["device"]);self.dtype=torch.bfloat16 if dtype=="bf16" else torch.float32
        self.hidden=manifest["hidden"];self.models={}
        checked=[];total=0
        for i,j in pairs:
            if type(i)!=int or type(j)!=int or not 0<=i<len(manifest["layers"]) or str(j) not in manifest["experts"][i] or (i,j) in checked:raise ValueError("Expert invalide.")
            checked.append((i,j));total+=manifest["experts"][i][str(j)]
        if total*(2 if dtype=="bf16" else 4)>memory_budget(info,False):raise ValueError("Budget d'experts insuffisant.")
        cfg=AutoConfig.from_pretrained(str(base),local_files_only=True,trust_remote_code=False)
        for i,j in checked:
            with init_empty_weights():model=Qwen3MoeMLP(cfg,intermediate_size=cfg.moe_intermediate_size)
            state={};prefix=f"model.layers.{i}.mlp.experts.{j}."
            for key in model.state_dict():
                f=manifest["tensors"][prefix+key]["file"]
                with safe_open(str(Path(base)/f),framework="pt",device="cpu") as source:state[key]=source.get_tensor(prefix+key)
            model.load_state_dict(state,assign=True,strict=True)
            self.models[(i,j)]=model.to(device=self.device,dtype=self.dtype).requires_grad_(False).eval()
    def forward(self,data):
        model=self.models[(data["layer"],data["expert"])]
        with self.t.no_grad():
            x=unpack(self.t,data["activation"],self.device,self.dtype,self.hidden)
            return {"activation":pack(model(x.squeeze(0)).unsqueeze(0))}

def proxy(torch,node,session,i,j,hidden):
    from .pipeline import rpc
    class RemoteExpert(torch.nn.Module):
        def forward(self,x):
            if x.numel()==0:return x
            if x.ndim!=2:raise ValueError("Entrée de l'expert de dimension inattendue.")
            r=rpc(node,"expert_forward",{"session":session,"layer":i,"expert":j,"activation":pack(x.unsqueeze(0))})
            return unpack(torch,r["activation"],x.device,x.dtype,hidden).squeeze(0)
    return RemoteExpert()

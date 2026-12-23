"""Quantification locale symétrique groupée en nibbles. Inférence expérimentale seulement.
Pas un backend GGUF, ni un kernel INT4 natif : déquantification par blocs avant matmul."""
def quantize_linears(module):
    import torch
    import torch.nn.functional as F
    class Int4Linear(torch.nn.Module):
        def __init__(self,line):
            super().__init__()
            self.in_features=line.in_features;self.out_features=line.out_features
            self.groups=(self.in_features+63)//64
            packed=[];scales=[]
            with torch.no_grad():
                for block in line.weight.detach().cpu().split(128,dim=0):
                    w=F.pad(block.float(),(0,self.groups*64-self.in_features)).reshape(-1,self.groups,64)
                    scale=w.abs().amax(-1,keepdim=True).div(7).clamp(min=1e-8)
                    # stocker les scales en float32 pour les petites valeurs
                    q=(w/scale).round().clamp(-7,7).add(8).to(torch.uint8)
                    packed.append((q[...,::2]|(q[...,1::2]<<4)).contiguous())
                    scales.append(scale.squeeze(-1))
            self.register_buffer("packed",torch.cat(packed))
            self.register_buffer("scales",torch.cat(scales))
            self.register_buffer("bias",line.bias.detach().clone() if line.bias is not None else None)
        def forward(self,x):
            parts=[]
            for a in range(0,self.out_features,128):
                p=self.packed[a:a+128];s=self.scales[a:a+128]
                q=torch.stack((p&15,p>>4),dim=-1).flatten(-2).float().sub(8)
                w=(q*s.unsqueeze(-1)).reshape(p.shape[0],-1)[:,:self.in_features].to(x.dtype)
                parts.append(F.linear(x,w,None if self.bias is None else self.bias[a:a+128].to(x.dtype)))
            return torch.cat(parts,dim=-1)
    names={"q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"}
    def visit(parent):
        for name,child in list(parent.named_children()):
            if isinstance(child,torch.nn.Linear) and name in names:setattr(parent,name,Int4Linear(child))
            else:visit(child)
    visit(module)
    return module

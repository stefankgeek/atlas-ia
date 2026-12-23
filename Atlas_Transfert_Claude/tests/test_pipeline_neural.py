"""Test miniature sans téléchargement : comparaison vrai Qwen3 monolithique / deux stages + LoRA.
Exécuté automatiquement par INSTALLER_DISTRIBUE.bat. Dans le conteneur de développement
sans Torch, les tests sont explicitement ignorés.
"""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from atlas.pipeline_plan import checkpoint

READY=all(importlib.util.find_spec(m) for m in ("torch","transformers","safetensors","accelerate"))
@unittest.skipUnless(READY,"Environnement neuronal torch/transformers absent")
class NeuralTests(unittest.TestCase):
    def run_model(self,moe):
        import torch
        from transformers import Qwen3Config,Qwen3MoeConfig,AutoModelForCausalLM
        from atlas.pipeline_stage import Stage
        cls=Qwen3MoeConfig if moe else Qwen3Config
        cfg=cls(vocab_size=64,hidden_size=64,num_hidden_layers=4,num_attention_heads=4,num_key_value_heads=2,
                intermediate_size=128,head_dim=16,max_position_embeddings=128,tie_word_embeddings=False,
                **({"num_experts":4,"num_experts_per_tok":2,"moe_intermediate_size":32,"decoder_sparse_step":1} if moe else {}))
        cfg._attn_implementation="eager"
        torch.manual_seed(11);model=AutoModelForCausalLM.from_config(cfg).eval()
        ids=[1,4,8,7,9]
        with tempfile.TemporaryDirectory() as d:
            model.save_pretrained(d,safe_serialization=True)
            (Path(d)/"atlas_prepared.json").write_text('{"revision":"tiny-test"}')
            m=checkpoint(d)
            first=Stage(d,m,0,2,"cpu","fp32",True)
            last=Stage(d,m,2,4,"cpu","fp32",True)
            with torch.no_grad():truth=model(torch.tensor([ids]),use_cache=False).logits[0,-1].argmax().item()
            f=first.forward({"mode":"infer","ids":ids})
            r=last.forward({"mode":"infer",**f})
            self.assertEqual(r["token"],truth)
            ref=model(torch.tensor([ids]),labels=torch.tensor([ids]),use_cache=False).loss.item()
            f=first.forward({"mode":"eval","ids":ids})
            r=last.forward({"mode":"eval",**f,"labels":ids})
            self.assertAlmostEqual(r["loss"],ref,places=4)
            before=[{k:v.detach().clone() for k,v in stage.adapters.items()} for stage in (first,last)]
            f=first.forward({"mode":"train","ids":ids})
            r=last.forward({"mode":"train",**f,"labels":ids})
            first.backward({"gradient":r["gradient"]})
            first.step();last.step()
            for s,old in zip((first,last),before):self.assertTrue(any(not torch.equal(p,old[k]) for k,p in s.adapters.items()))
            saved=first.export()
            restored=Stage(d,m,0,2,"cpu","fp32")
            restored.restore(saved)
            for k,v in first.adapters.items():self.assertTrue(torch.equal(v,restored.adapters[k]))
    def test_dense(self):self.run_model(False)
    def test_moe(self):self.run_model(True)


@unittest.skipUnless(READY,"Environnement neuronal torch/transformers absent")
class V05NeuralTests(unittest.TestCase):
    def make(self,d,moe=False):
        import torch
        from transformers import Qwen3Config,Qwen3MoeConfig,AutoModelForCausalLM
        cls=Qwen3MoeConfig if moe else Qwen3Config
        cfg=cls(vocab_size=64,hidden_size=64,num_hidden_layers=2,num_attention_heads=4,num_key_value_heads=2,
                intermediate_size=128,head_dim=16,max_position_embeddings=128,tie_word_embeddings=False,
                **({"num_experts":4,"num_experts_per_tok":2,"moe_intermediate_size":32,"decoder_sparse_step":1} if moe else {}))
        cfg._attn_implementation="eager";torch.manual_seed(17)
        model=AutoModelForCausalLM.from_config(cfg).eval();model.save_pretrained(d,safe_serialization=True)
        (Path(d)/"atlas_prepared.json").write_text('{"revision":"tiny-v05"}')
        return checkpoint(d)
    def test_disk_identical(self):
        from atlas.pipeline_stage import Stage
        with tempfile.TemporaryDirectory() as d:
            m=self.make(d);normal=Stage(d,m,0,2,"cpu","fp32");disk=Stage(d,m,0,2,"cpu","fp32",offload=True)
            data={"mode":"infer","ids":[1,4,8,7]}
            self.assertEqual(normal.forward(data)["token"],disk.forward(data)["token"])
    def test_int4_actual(self):
        import torch
        from atlas.int4 import quantize_linears
        l=torch.nn.Module();l.q_proj=torch.nn.Linear(64,64,bias=False)
        x=torch.randn(1,3,64);ref=l.q_proj(x)
        quantize_linears(l)
        self.assertEqual(l.q_proj.packed.dtype,torch.uint8)
        self.assertLess(l.q_proj.packed.numel()+4*l.q_proj.scales.numel(),64*64*4)
        mse=(ref-l.q_proj(x)).square().mean().item()
        self.assertLess(mse,.02)
        from atlas.pipeline_stage import Stage
        with tempfile.TemporaryDirectory() as d:
            m=self.make(d);s=Stage(d,m,0,2,"cpu","int4")
            self.assertIn(s.forward({"mode":"infer","ids":[1,4,8,7]})["token"],range(64))
    def test_remote_experts(self):
        from unittest.mock import patch
        from atlas.pipeline_stage import Stage
        from atlas.expert_stage import ExpertStore
        with tempfile.TemporaryDirectory() as d:
            m=self.make(d,True);ref=Stage(d,m,0,2,"cpu","fp32")
            pairs=[[0,j] for j in range(4)]
            store=ExpertStore(d,m,pairs,{"device":"cpu","free_gib":10,"dtypes":["fp32"]},"fp32")
            def dispatch(node,action,payload):return store.forward(payload)
            with patch("atlas.pipeline.rpc",side_effect=dispatch) as remote:
                stage=Stage(d,m,0,2,"cpu","fp32",remote={(0,j):{} for j in range(4)},session="0"*48)
                data={"mode":"infer","ids":[1,4,8,7]}
                self.assertEqual(ref.forward(data)["token"],stage.forward(data)["token"])
                self.assertGreater(remote.call_count,0)

if __name__=="__main__":unittest.main()

"""Ne jamais confondre un résultat contrôlé, un réseau présent et une activité mesurée."""
import json
import random
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.evolutive import curriculum, eteint, expertise, exercises, inventer, tasks_data
from atlas.evolutive.acee import ACEE
from atlas.evolutive.controller import Evolutive
from atlas.evolutive.dnge import DNGE, templates, torch_available
from atlas.evolutive.store import Store
from atlas.neural_live.paquets import BUS
from atlas.parc.taches import Queue


class Experts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.s = Store(self.root/"evolutive"/"evolutive.sqlite3")
        self.s.set_meta("evo_state", {"active":True,"mode":"évolution","expert_chat":True})
        BUS.clear()

    def net(self, state="actif", score=.95):
        path = self.root / str(time.time_ns())
        path.mkdir()
        (path/"model.pt").write_bytes(b"fixture")
        return self.s.execute("""INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,origin,created)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)""",("addition","addition","x",1,"{}",100,state,json.dumps({"test_scellé":score}),str(path),"test",time.time()))

    @staticmethod
    def fixture(xs):
        # Stub explicite, et une erreur volontaire ; il ne s'agit pas d'une inférence.
        return [[int(c) for c in f"{sum(map(int,bytes(x).decode().strip().rstrip('=').split('+'))):03d}"]
                if bytes(x).strip()!=b"2+3=" else [0,0,0] for x in xs]

    def test_exact_only_and_telemetry(self):
        nid = self.net()
        self.assertEqual(expertise.next_publication(self.s),nid)
        result = expertise.publish(self.s,nid,self.fixture)
        self.assertEqual((result["calculs"],result["corrects"]),(10000,9999))
        self.assertIsNone(expertise.next_publication(self.s))
        self.assertIsNone(expertise.answer(self.s,"Calcule 2+3"))
        self.assertIsNone(expertise.answer(self.s,"Écris un programme pour 12+34"))
        self.assertIsNone(expertise.answer(self.s,"=12+34"))
        text, meta = expertise.answer(self.s,"Combien font 12 + 34 ?")
        self.assertEqual(text,"12 + 34 = 46.")
        self.assertEqual(meta["expert_neuronal"]["network"],nid)
        self.assertFalse(meta["llm"])
        self.assertTrue(expertise.answer(self.s,"12+34",record=False))
        self.assertEqual(expertise.stats(self.s)[nid]["used"],1)
        self.assertEqual(expertise.stats(self.s)[nid]["consulted"],2)
        self.assertEqual([e["target"] for e in BUS.since(0) if e["type"]=="ROUTE"],[f"dnge:{nid}"])
        self.s.execute("UPDATE expert_answers SET digits='999' WHERE network=? AND input=?",(nid,expertise.request("12+34")[1]))
        self.assertIsNone(expertise.answer(self.s,"12+34"))

    def test_version_bans_and_reactivation(self):
        nid = self.net()
        expertise.publish(self.s,nid,self.fixture)
        eteint.mark(self.s,"réseau:addition","éteint")
        self.assertIsNone(expertise.answer(self.s,"12+34"))
        eteint.mark(self.s,"réseau:addition")
        self.s.execute("UPDATE networks SET state='archivé' WHERE id=?",(nid,))
        new = self.net()
        self.assertIsNone(expertise.answer(self.s,"12+34"))
        expertise.publish(self.s,new,self.fixture)
        self.s.execute("UPDATE networks SET state='archivé' WHERE id=?",(new,))
        self.s.execute("UPDATE networks SET state='actif' WHERE id=?",(nid,))
        self.assertEqual(expertise.next_publication(self.s),nid)
        self.assertIsNone(expertise.answer(self.s,"12+34"))
        expertise.publish(self.s,nid,self.fixture)
        self.assertTrue(expertise.answer(self.s,"12+34"))
        path = Path(self.s.one("SELECT path FROM networks WHERE id=?",(nid,))["path"])/"model.pt"
        path.write_bytes(b"changed")
        self.assertIsNone(expertise.answer(self.s,"12+34"))
        self.assertEqual(expertise.next_publication(self.s),nid)
        self.s.set_meta("evo_state",{"active":True,"mode":"observation","expert_chat":True})
        self.assertIsNone(expertise.next_publication(self.s))

    def test_interruption_no_publication(self):
        nid = self.net()
        def predictor(xs):
            self.s.execute("UPDATE networks SET state='archivé' WHERE id=?",(nid,))
            return self.fixture(xs)
        self.assertIn("non_applicable",expertise.publish(self.s,nid,predictor))
        self.assertFalse(self.s.rows("SELECT * FROM expert_answers"))

    def test_low_score_and_no_model(self):
        nid = self.net(score=.89)
        self.assertIsNone(expertise.next_publication(self.s))
        self.assertIn("non_applicable",expertise.publish(self.s,nid,self.fixture))
        self.s.execute("UPDATE networks SET metrics=?,path='' WHERE id=?",('{"test_scellé":1}',nid))
        self.assertIsNone(expertise.next_publication(self.s))

    def test_canonical_requests(self):
        for question,domain,expected in [
            ("parité de 100000000000","parité","1"),("inverse les chiffres de 12000","inversion","00021"),
            ("convertis 0xff en décimal","hexadécimal","0255"),("vérifie les parenthèses : ([)]","parenthèses","0"),
            ("vérifie les parenthèses : ([{}])","parenthèses","1"),
            ("calcule la tension pour 10 ohms et 2 A","ohm","0020")]:
            got = expertise.request(question)
            self.assertEqual((got[0],got[2]),(domain,expected))
        self.assertIsNone(expertise.request("calcule la tension pour 999 ohms et 2 A"))

    @unittest.skipUnless(torch_available(),"PyTorch non installé")
    def test_vrai_reseau_pytorch_et_activations(self):
        import torch
        from atlas.evolutive import adl
        torch.set_num_threads(1)
        task = tasks_data.get("parité")
        spec = templates(task)[0]
        model = adl.compile(spec)
        # Tous les paramètres nuls : sortie 0. Le lot d'essai ne prétend pas
        # prouver la compétence du modèle, il vérifie le passage réel de ses tenseurs.
        with torch.no_grad():
            for p in model.parameters():
                p.zero_()
        d = DNGE(self.s,self.root)
        nid = d.save(model,spec,"parité",{"paramètres":adl.count_params(model),"test_scellé":.95},"fixture",state="actif")
        subset = {**task,"train":[(list(b"000000000000"),[0]),(list(b"000000000001"),[1])],"valid":[],"sealed":[]}
        with patch.object(tasks_data,"get",return_value=subset):
            r=expertise.prepare(self.s,d,nid)
        self.assertEqual((r["calculs"],r["corrects"]),(2,1))
        self.assertTrue(expertise.answer(self.s,"parité de 000000000000"))
        self.assertIsNone(expertise.answer(self.s,"parité de 000000000001"))
        measured=self.s.rows("SELECT * FROM expert_layer_samples WHERE network=?",(nid,))
        self.assertTrue(measured)
        self.assertTrue(all(x["examples"]==2 and x["seen"]==0 for x in measured))


class Programme(unittest.TestCase):
    def test_sujets_et_consentement(self):
        with tempfile.TemporaryDirectory() as d:
            evo = Evolutive(d,autostart=False)
            try:
                evo.config.update(active=True,observe_chat=True)
                evo.configure({"observe_chat":True,"excluded_chats":[2]})
                oid=evo.observe(1,"Calcule 12+34","46")
                self.assertIsNotNone(oid)
                ACEE(evo.store).observe(oid)
                self.assertIsNone(evo.observe(2,"Calcule 12+34","46"))
                self.assertEqual(curriculum.demands(evo.store)["calcul"]["discussions"],1)
                self.assertEqual(inventer.next_one(evo.store,lambda _:None)["matière"],"calcul")
                evo.configure({"excluded_chats":[1,2]})
                self.assertFalse(curriculum.demands(evo.store))
                evo.configure({"excluded_chats":[]})
                evo.delete_observations(all_=True)
                self.assertFalse(curriculum.demands(evo.store))
                from atlas.memory import Memory
                from atlas.experience import Experience, split_for
                exp=Experience(Memory(Path(d)/"atlas.sqlite3"))
                q=next(f"Calcule {i}+12" for i in range(10,99) if split_for(f"Calcule {i}+12")=="train")
                r=exp.add(q,"Réponse approuvée")
                self.assertFalse(curriculum.demands(evo.store))
                evo.configure({"curriculum_memory":True})
                self.assertEqual(curriculum.demands(evo.store)["calcul"]["corrections"],1)
                exp.delete(r["key"])
                self.assertFalse(curriculum.demands(evo.store))
            finally:
                evo.close()

    def test_nouvelles_familles_exactes(self):
        for matter in ("led","puissance","regulateur","diviseur","unites","logiquenum"):
            task=inventer.build(matter,1)
            self.assertTrue(all(task[k] for k in ("train","valid","sealed")))
            sets=[{bytes(x) for x,_ in task[k]} for k in ("train","valid","sealed")]
            self.assertFalse(sets[0]&sets[1] or sets[0]&sets[2] or sets[1]&sets[2])
            for x,y in task["sealed"][:40]:
                q=bytes(x).decode().strip()
                vals=[int(v) for v in re.findall(r"\d+",q)]
                if matter=="led":
                    u,v,i=vals;expected=(u-v)*1000//i
                elif matter=="puissance":
                    u,i=vals;expected=u*i
                elif matter=="regulateur":
                    u,v,i=vals;expected=(u-v)*i
                elif matter=="diviseur":
                    u,a,b=vals;expected=u*b//(a+b)
                elif matter=="unites":
                    expected=vals[0]*1000
                else:
                    a,b=vals;expected=a&b if "AND" in q else a^b if "XOR" in q else a|b
                self.assertEqual(int("".join(map(str,y))),expected,q)

    def test_pas_de_doublons(self):
        for domain in exercises.DOMAINS:
            ex=exercises.training(domain,1,100,random.Random(42))
            hashes=[exercises.digest(r["question"]) for r in ex]
            self.assertEqual(len(hashes),len(set(hashes)))
            self.assertFalse(set(hashes)&exercises.sealed(domain,1)[1])

    def test_cluster_raison_reelle(self):
        q=Queue()
        reserved=q.add("reseau",{},only="a",priority=1)
        q.add("texte",{},priority=2)
        t=q.take("a")
        self.assertEqual(t["id"],reserved)
        row=next(t for t in q.view()["rows"] if t["id"]==reserved)
        self.assertIn("réservée",row["reason"])
        self.assertIn("priorité 1",row["reason"])
        q.lost("a",back=True)
        self.assertEqual(next(t for t in q.view()["rows"] if t["id"]==reserved)["reason"],"")

from tests.test_plus import Base


class ChatExperts(Base):
    def test_chat_auto_et_ephemere_sans_remplacer_modele_choisi(self):
        evo=self.state.evolutive
        evo.config.update(active=True,mode="évolution",expert_chat=True)
        evo.configure({"expert_chat":True})
        netdir=self.root/"expert"
        netdir.mkdir()
        (netdir/"model.pt").write_bytes(b"fixture")
        nid=evo.store.execute("""INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,origin,created)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?)""",("expert","addition","x",1,"{}",100,"actif",'{"test_scellé":0.95}',str(netdir),"fixture",time.time()))
        expertise.publish(evo.store,nid,Experts.fixture)
        try:
            r=self.ask("Calcule 12+34",web_mode="auto")
            self.assertEqual(r["answer"],"12 + 34 = 46.")
            self.assertEqual(r["metadata"]["expert_neuronal"]["network"],nid)
            self.assertFalse(self.local.seen)
            # Une réponse personnalisée ou un choix d'IA doit continuer jusqu'au moteur.
            r=self.ask("Calcule 12+34",model="local:8b",web_mode="off")
            self.assertNotIn("expert_neuronal",r["metadata"])
            self.assertTrue(self.local.seen)
            brief=self.post("/api/chats/new",{"brief":True})["id"]
            r=self.ask("Calcule 12+34",chat=brief,web_mode="off")
            self.assertEqual(r["metadata"]["expert_neuronal"]["network"],nid)
            self.assertEqual(expertise.stats(evo.store)[nid]["used"],1)
            evo.configure({"expert_chat":False})
            r=self.ask("Calcule 12+34",web_mode="off")
            self.assertNotIn("expert_neuronal",r["metadata"])
        finally:
            evo.config["active"]=False
            evo.configure({})

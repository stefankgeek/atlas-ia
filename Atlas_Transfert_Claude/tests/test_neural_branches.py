"""Atlas Neural Live, 0.78.0 : lexique, index, disque, chemin de la réponse, états, et branches qui se poussent."""
import json
import os
import shutil
import subprocess
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas import rappel
from atlas.neural_live import branches, carte, systeme
from atlas.neural_live.paquets import BUS
from tests import test_fidelite, test_neural_live


class Base(test_neural_live.LiveTests):
    """Les mêmes outils que ``LiveTests``, sans relancer ses essais."""


for name in [n for n in dir(test_neural_live.LiveTests) if n.startswith("test_")]:
    setattr(Base, name, None)


class BranchTests(Base):
    def notes(self, *titles):
        return [self.state.memory.add_note(t, f"Texte de {t}.", "note") for t in titles]

    def weights(self, d):
        ids = [n[0] for n in d["nodes"]]
        return {(ids[a], ids[b], carte.LINKS[k]): v for (a, b, k), v in zip(d["links"], d["l"])}

    def words(self, *rows):
        with self.state.sense._db() as c:
            c.executemany("INSERT INTO lexique(a,b,force) VALUES(?,?,?)", rows)

    def test_lexique_range_autour_du_mot_le_plus_relie(self):
        self.words(("fusible", "tension", .9), ("diode", "tension", .8), ("diode", "fusible", .3), ("farine", "four", .7))
        self.state.sense.fixes = {("cuisson", "four"): {"lie": True, "date": 1.0, "origine": ""}, ("diode", "tension"): {"lie": False, "date": 1.0, "origine": ""}}
        lex = branches.lexicon(self.state.sense, 50)
        heads = {w: h for w, h, *_ in lex["rows"]}
        self.assertEqual(lex["total"], 6)
        self.assertEqual((heads["farine"], heads["cuisson"], heads["four"]), ("four", "four", None))
        self.assertNotEqual(heads["diode"], "tension")                    # séparés à la main
        self.assertEqual({w for w, _, _, mine in lex["rows"] if mine}, {"cuisson", "four"})
        self.assertLessEqual(len(branches.lexicon(self.state.sense, 3)["rows"]), 3)
        d = self.full()
        by = self.names(d)
        self.assertEqual({n["name"] for n in by.values() if n["region"] == "lex"}, {"Lexique", *heads})
        self.assertIn((branches.mark("four"), branches.mark("farine"), "va avec"), self.weights(d))

    def test_chaque_plugin_a_son_point(self):
        """v0.79.0 : présent dès l'installation, relié à son connecteur, animé seulement quand il travaille."""
        p, c = self.state.plus.plugins, self.state.connectors
        for ident, on in (("excel", True), ("heure", False)):
            p.data["items"][ident] = {"id": ident, "title": ident.title(), "version": "1", "dir": str(self.state.path / ident), "plans": [], "connectors": [ident], "skills": 0, "agents": 0, "on": on, "ready": True, "uses": 0, "recent": [], "origin": "catalogue", "origins": ["atlas"]}
            c.cfg["servers"].append({"id": ident, "name": ident, "command": "x", "args": [], "env": {}, "enabled": on, "policies": {}, "plugin": ident})
        d = self.full(selected="plug:excel")
        ids = [n[0] for n in d["nodes"]]
        self.assertTrue({"plug:excel", "plug:heure", "mcp:excel"} <= set(ids))
        self.assertIn(["État", "en veille"], d["detail"]["facts"])
        activity = lambda d: d["a"][[n[0] for n in d["nodes"]].index("plug:excel")]
        self.assertFalse(activity(d))
        with patch.object(p, "map", return_value=[{**next(r for r in p.map() if r["id"] == "excel"), "state": "travail"}]):
            self.assertTrue(activity(self.full()))

    def test_mot_lie_allume_pendant_la_recherche(self):
        self.state.sense.fixes = {("cuisson", "four"): {"lie": True, "date": 1.0, "origine": "personne"}}
        rappel.linked(self.state.memory, "comment régler le four", 3)
        self.assertIn((branches.mark("four"), branches.mark("cuisson")), {(e["source"], e["target"]) for e in BUS.rows})
        self.assertNotIn("cuisson", json.dumps(list(BUS.rows), default=str))

    def test_index_brillant_ou_pale(self):
        self.notes("a", "b")
        with self.state.memory.connect() as c:
            when = c.execute("SELECT id,updated FROM notes ORDER BY id DESC LIMIT 2").fetchall()
        with self.state.sense._db() as c:
            c.execute("INSERT OR REPLACE INTO textes(note,vu,empreinte,genre,termes,modele) VALUES(?,?,'x','note','','m')", (when[0][0], when[0][1]))
            c.execute("INSERT OR REPLACE INTO textes(note,vu,empreinte,genre,termes,modele) VALUES(?,?,'y','note','','m')", (when[1][0], when[1][1] - 5))
        with patch.object(self.state.sense, "on", True, create=True):
            self.live.slow.clear()
            d = self.full(selected=f"note:{when[1][0]}")
        pale = {d["nodes"][i][0] for i in d["pale"]}
        self.assertNotIn(f"note:{when[0][0]}", pale)
        self.assertIn(f"note:{when[1][0]}", pale)                          # modifiée depuis : à relire
        self.assertIn(["Index", "pas encore"], d["detail"]["facts"])
        with patch.object(self.state.sense, "on", False, create=True):
            self.live.slow.clear()
            self.assertEqual(self.full()["pale"], [])                        # sans index, aucune fiche n'est en retard

    def test_boules_du_disque(self):
        root = Path(self.state.path).anchor                  # « / » sous Linux, « C:\\ » sous Windows
        disk = [{"id": root, "total": 1 << 40, "used": 1 << 30, "percent": 1.0}]
        with patch.object(systeme, "disks", lambda: disk), patch.object(systeme, "physical", lambda places: {}):
            self.live.slow.clear()
            real = self.live.processes.read

            def busy(rate):
                return lambda root: [{**p, "io": rate} if p["pid"] == root else p for p in real(root)]
            old = time.time() - 60
            for p in self.live._files():
                for path in (p[2], p[2] + "-wal"):
                    if os.path.exists(path):
                        os.utime(path, (old, old))
            with patch.object(self.live.processes, "read", busy(80 << 20)), patch.object(self.live, "_writing", lambda path: 0.0):
                w = self.weights(self.full())
            self.assertGreater(w["serveur", "vol:" + root, "échange avec"], 30)
            self.assertEqual(w["f:atlas.sqlite3", "vol:" + root, "rangé dans"], 0)
            with patch.object(self.live.processes, "read", busy(2000.0)):
                self.assertEqual(self.weights(self.full())["serveur", "vol:" + root, "échange avec"], 0)      # le bruit de fond n'est pas un travail
            with patch.object(self.live.processes, "read", busy(None)):
                self.assertEqual(self.weights(self.full())["serveur", "vol:" + root, "échange avec"], -1)     # non mesuré : rien n'est inventé
        path = str(self.state.memory.db)
        os.utime(path, None)
        self.assertGreater(self.live._writing(path), 0)
        os.utime(path, (old, old))
        if os.path.exists(path + "-wal"):
            os.utime(path + "-wal", (old, old))
        self.assertEqual(self.live._writing(path), 0)

    def test_disque_physique_retrouve(self):
        found = systeme.physical([d["id"] for d in systeme.disks()])
        self.assertTrue(all(names and all(isinstance(n, str) for n in names) for names in found.values()), found)
        if os.name == "nt":
            self.assertRegex(found["C:\\"][0], r"^PhysicalDrive\d+$")
            return
        part = lambda device, mount: types.SimpleNamespace(device=device, mountpoint=mount)
        with patch.object(systeme.psutil, "disk_partitions", lambda all: [part("/dev/sda2", "/"), part("/dev/nvme0n1p3", "/data"), part("/dev/nvme1n1", "/plein"), part("tmpfs", "/tmp")]):
            self.assertEqual(systeme.physical(["/", "/data", "/plein", "/tmp"]), {"/": ["sda"], "/data": ["nvme0n1"], "/plein": ["nvme1n1"]})

    def test_chemin_de_la_reponse(self):
        self.assertIsNone(self.full()["trail"])
        with self.state.memory.connect() as c:
            c.executemany("INSERT INTO notes(title,text,kind,updated) VALUES(?,?,?,?)", [("secret", "privé", "note", i) for i in range(200)])
        BUS.trail(["s:interface", "note:1", "note:1", "s:moteur"])
        d = self.full(density="low")
        self.assertEqual(d["trail"]["steps"], ["s:interface", "note:1", "s:moteur"])
        self.assertIsNone(d["trail"]["over"])
        self.assertIn("note:1", self.names(d))                              # trop ancienne pour la vue réduite, mais elle a servi
        self.assertNotIn("secret", json.dumps(d))
        self.state.using = {"agent": "", "skills": [], "model": "m", "end": time.time()}
        self.assertLess(self.live.view()["trail"]["over"], 5)
        BUS.path["t"] -= carte.TRAIL + 1
        self.assertIsNone(self.full()["trail"])

    def test_une_vraie_reponse_trace_son_chemin(self):
        from atlas import assistant
        self.state.memory.add_note("Notice du condensateur", "Le condensateur C12 se décharge en 30 secondes avant de toucher la carte.", "document")
        chat, before = self.state.memory.new_chat(), BUS.path["n"]
        assistant.reply(test_fidelite.Engine(), self.state.memory, chat, "Que dit la notice du condensateur C12 ?", "faux", web_mode="off")
        self.assertEqual(BUS.path["n"], before + 1)
        steps = BUS.path["steps"]
        self.assertEqual((steps[0], steps[-2:]), ("s:interface", ["s:moteur", "m:faux"]))
        self.assertIn("note:1", steps)
        self.assertNotIn("condensateur", json.dumps(BUS.path).lower())

    def test_titre_seulement_a_la_demande(self):
        self.state.memory.add_note("Zorglub confidentiel", "texte", "note")
        self.assertEqual(self.live.title("note:1"), "Zorglub confidentiel")
        for wrong in ("note:999", "note:1 OR 1=1", "table:notes", "", None):
            self.assertEqual(self.live.title(wrong), "", wrong)

    def test_couleurs_des_etats(self):
        full = [{"id": "C:\\", "percent": 99.0}, {"id": "D:\\", "percent": 94.0}, {"id": "E:\\", "percent": 50.0}]
        out = branches.states(self.state, full, 96, {}, False)
        self.assertEqual((out["vol:C:\\"][0], out["vol:D:\\"][0], out["ram"][0], out["s:moteur"][0]), ("r", "o", "o", "r"))
        self.assertNotIn("vol:E:\\", out)
        self.assertNotIn("s:moteur", branches.states(self.state, [], 40, {}, None))      # pas encore mesuré : ni vert, ni rouge
        with patch.object(self.state.sense, "progress", lambda: {"state": "bloquee", "message": "Modèle absent.", "on": True, "running": False, "total": 3, "done": 1, "left": 2}):
            d = self.full(selected="s:index")
        index = [n[0] for n in d["nodes"]].index("s:index")
        self.assertEqual(d["halo"][str(index)], "r")
        self.assertIn(["Bloqué", "Modèle absent."], d["detail"]["facts"])
        self.assertEqual(d["grains"][str(index)], [3, 1])

    def test_maximale_toute_la_memoire(self):
        """v0.84.0 : un point par fiche, message, souvenir et mot, dessiné comme élément ou compté dans le nuage de sa catégorie."""
        ids = self.notes(*(f"Note {n}" for n in range(9)))
        with self.state.memory.connect() as c:
            chat = c.execute("INSERT INTO chats(title,updated) VALUES('d',1)").lastrowid
            c.executemany("INSERT INTO messages(chat,role,content) VALUES(?,'user','x')", [(chat,)] * 7)
            c.execute("INSERT INTO personal_facts(text,created,updated) VALUES('a',1,1)")
        self.words(("fusible", "tension", .9), ("farine", "four", .7), ("cuisson", "four", .6))
        with patch.dict(carte.DENSITY, max=(4, 6)), patch.dict(carte.WORDS, max=3):
            d = self.full(density="max")
            again = self.live.view(density="auto")
        names = [n[0] for n in d["nodes"]]
        cloud = {names[int(i)]: v for i, v in d["grains"].items()}
        with self.state.memory.connect() as c:
            count = {t: c.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("notes", "messages", "personal_facts")}
        drawn = sum(n.startswith("note:") for n in names)
        self.assertEqual(drawn, 4)
        self.assertEqual(drawn + sum(v[0] for k, v in cloud.items() if k.startswith("notetype:")), count["notes"])
        self.assertEqual((cloud["table:messages"][0], cloud["table:personal_facts"][0]), (count["messages"], count["personal_facts"]))
        self.assertEqual(sum(n.startswith("mot:") for n in names) + cloud["lex"][0], 5)
        self.assertEqual(d["totals"]["memory"], sum(count.values()) + 5)
        self.assertNotIn("s:index", cloud)                                 # chaque fiche a déjà son point
        self.assertNotIn("Note 1", json.dumps(d["grains"]))
        self.assertEqual(again["totals"]["memory"], 0)
        self.assertEqual(branches.beyond(self.state.sense, [(ids[0], "note", 1.0, 0), (ids[1], "note", 1.0, 1)], set())["note"][0], 2)

    def test_plus_de_reglage_des_skills(self):
        self.library(6000)
        self.assertEqual(len(self.cards(self.full())), 600)                 # la qualité décide seule
        BUS.trail(["skill:lib:x/5999", "s:moteur"])
        self.assertIn("skill:lib:x/5999", self.names(self.full()))

    def test_coeur_dore(self):
        found = {"installed": [{"name": "atlas-perso:latest", "size": 1, "digest": "a"}, {"name": "qwen3:8b", "size": 1, "digest": "b"}], "loaded": {}, "info": {}, "ready": True}
        with patch.object(self.live, "_models", lambda: found):
            self.live.slow.clear()
            d = self.full()
        by = self.names(d)
        self.assertEqual((by["m:atlas-perso:latest"]["region"], by["m:qwen3:8b"]["region"]), ("coeur", "ia"))
        self.assertIn(("coeur", "m:atlas-perso:latest", "contient"), self.weights(d))


class LayoutTests(unittest.TestCase):
    """Le vrai calcul des places de neural.js, sans navigateur."""
    CODE = r"""
globalThis.window=globalThis;globalThis.localStorage={getItem:()=>null,setItem(){}};globalThis.matchMedia=()=>({matches:false});
globalThis.document={addEventListener(){},querySelector:()=>null,hidden:true};
require(process.argv[1]);const f=NeuralLive.feed,node=(id,r,p,z,k="Skill")=>({id,r,k,n:id,p,z,born:0,neurons:0,fresh:0});
function show(kids){const list=[];for(const r of ["coeur","orch","calcul","ia","appr","mem","lex","skills","res","stock"]){const root=list.length;list.push(node(r+":0",r,-1,0));for(let i=0;i<(r==="skills"?kids:40);i++)list.push(node(r+":"+(i+1),r,root,2))}
  f.nodes=list.map((n,i)=>({...n,i,kids:[]}));f.index=new Map(f.nodes.map(n=>[n.id,n]));for(const n of f.nodes)if(n.p>=0)f.nodes[n.p].kids.push(n.i);f.layout();
  const zones=Object.entries(f.zones);let worst=99;for(const [a,x] of zones)for(const [b,y] of zones)if(a<b)worst=Math.min(worst,Math.hypot(x.to[0]-y.to[0],x.to[1]-y.to[1],(x.to[2]-y.to[2])*.3)-x.r-y.r);
  return{worst,at:Object.fromEntries(zones.map(([k,z])=>[k,z.to.map(v=>Math.round(v*10)/10)])),moving:f.moving,r:f.zones.skills.r}}
function settle(){let t=1,n=0;f.drift(t);const from=[...f.nodes[f.nodes.length-1].at];while(f.moving&&n++<5000)f.drift(t+=.05);return{seconds:Math.round((t-1)*10)/10,moving:f.moving,far:Math.max(...f.nodes.map(x=>Math.hypot(...x.to.map((v,i)=>v-x.at[i]))))}}
const small=show(40),a=settle(),big=show(2200);const start=f.nodes.find(n=>n.id==="lex:0").at.slice();f.moved=0;const b=settle(),end=f.nodes.find(n=>n.id==="lex:0").at.slice(),back=show(40);f.moved=0;const c=settle();
console.log(JSON.stringify({small,big,back,a,b,c,start,end}));
"""

    def test_une_branche_qui_grossit_pousse_puis_tout_revient(self):
        if not shutil.which("node"):
            self.skipTest("Node absent")
        out = subprocess.run(["node", "-e", self.CODE, str(test_neural_live.STATIC / "neural.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])
        r = json.loads(out.stdout)
        self.assertFalse(r["small"]["moving"])                              # rien ne bouge sans raison
        self.assertGreater(r["big"]["r"], r["small"]["r"])
        self.assertNotEqual(r["big"]["at"], r["small"]["at"])
        self.assertTrue(r["big"]["moving"])
        for case in ("small", "big", "back"):
            self.assertGreater(r[case]["worst"], -1.5, case)                # aucune région n'en recouvre une autre
        self.assertEqual(r["big"]["at"]["coeur"], [0, 0, 0])
        self.assertEqual(r["back"]["at"], r["small"]["at"])                 # elle rétrécit : tout revient
        self.assertNotEqual(r["start"], r["end"])
        for case in ("b", "c"):
            self.assertFalse(r[case]["moving"], case)                       # lent, puis arrêt
            self.assertGreater(r[case]["seconds"], 1.5)
            self.assertLess(r[case]["seconds"], 20)
            self.assertLess(r[case]["far"], .05)

    def test_maximale_un_point_par_neurone(self):
        """v0.80.1 : le vrai nombre, PC reliés compris. Au-delà de la limite, le nombre de neurones par point est dit."""
        if not shutil.which("node"):
            self.skipTest("Node absent")
        code = self.CODE.split("function show")[0] + r"""
const list=[node("n","coeur",-1,0),{...node("n:0","coeur",0,1),neurons:5000,fresh:120},{...node("n:1","coeur",0,1),neurons:64},node("dev:b","pcs",-1,0),node("dev:b/coeur","pcs",3,1)];list[0].neurons=5064;
f.nodes=list.map((n,i)=>({...n,i,kids:[]}));f.index=new Map(f.nodes.map(n=>[n.id,n]));for(const n of f.nodes)if(n.p>=0)f.nodes[n.p].kids.push(n.i);f.grains={4:[3000,3000]};f.layout();
const tell=c=>({each:c.each,total:c.total,own:c.own,away:c.away,points:c.data.length/4,gold:c.data.filter((v,i)=>i%4===3&&v>.5).length,bad:c.data.some(v=>!Number.isFinite(v)),far:Math.max(...Array.from({length:5000},(_,i)=>Math.hypot(...c.data.subarray(i*4,i*4+3)))),R:f.nodes[1].R});
const said=[tell(f.neurons(300000,true)),{...tell(f.neurons(1000,false)),far:0}];
list.push(node("evo:dnge","appr",-1,0),{...node("vieux","appr",5,1),neurons:2500});f.nodes=list.map((n,i)=>({...n,i,kids:[]}));f.index=new Map(f.nodes.map(n=>[n.id,n]));for(const n of f.nodes)if(n.p>=0)f.nodes[n.p].kids.push(n.i);f.layout();
const c=f.neurons(300000,true);said.push({...tell(c),far:0,tried:c.tried,triesEach:c.triesEach});console.log(JSON.stringify(said))"""
        out = subprocess.run(["node", "-e", code, str(test_neural_live.STATIC / "neural.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])
        real, part, more = json.loads(out.stdout)
        self.assertEqual((real["each"], real["points"], real["own"], real["away"], real["gold"], real["bad"]), (1, 8064, 5064, 3000, 120, False))
        self.assertLessEqual(real["far"], real["R"] + .01)                 # les points restent dans la place prévue pour la couche
        self.assertEqual((part["each"], part["own"], part["away"]), (6, 5064, 3000))
        self.assertLess(part["points"], 1000)
        # v0.85.0 : les essais ont leur part, et ne changent rien au compte des réseaux en service.
        self.assertEqual((more["own"], more["away"], more["each"], more["tried"], more["triesEach"], more["points"], more["bad"]), (5064, 3000, 1, 2500, 1, 10564, False))


if __name__ == "__main__":
    unittest.main()

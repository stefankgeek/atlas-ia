"""Atlas Neural Live (v0.59.0) : rien que du réel, et rien de privé."""
import io
import json
import os
import sqlite3
import re
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from atlas import ollama
from atlas.neural_live import carte, fenetre, paquets, systeme
from atlas.neural_live.paquets import BUS, masked
from tests import test_plus

STATIC = Path(carte.__file__).parents[1] / "static"


def shown(data):
    """Les octets réellement lisibles d'un paquet masqué."""
    return "".join(chr(int(x, 16)) if x not in ("··", "…") else "·" for x in masked(data).split())


class PacketTests(unittest.TestCase):
    def setUp(self):
        BUS.clear()

    def test_aucun_texte_prive_dans_les_octets(self):
        for data in ({"message": "mon mot de passe est zorglub"}, {"code": "48213377"}, {"code": 48213377}, {"content": "zorglub", "role": "user"}, {"zorglub": 1}, {"role": "zorglub"}, {"context": [48213377, 48213377]},
                     {"stop": ["zorglub"]}, {"status": {"pin": 48213377}}, {"a": 'zor"glub'}, {"model": "zorglub"}, ["zorglub", 48213377], {"content": 'x","role":"user', "k": "zorglub"}, {"size": {"x": [48213377]}}):
            for raw in (json.dumps(data).encode(), b"data: " + json.dumps(data).encode(), b"\n " + json.dumps(data, ensure_ascii=False).encode()):
                for cut in range(1, len(raw) + 1):
                    seen = shown(raw[:cut])
                    self.assertNotRegex(seen, r"zor|glub|482|377", (raw[:cut], seen))

    def test_la_forme_reste_lisible(self):
        self.assertTrue(shown(b'{"stream":true,"messages":[{"role":"user","content":"bonjour"}]}').startswith('{"stream":true,"messages":[{"role":"user","co'))
        self.assertEqual(shown(b"%PDF-1.7 secret"), "%PDF-" + "·" * 10)
        self.assertEqual(shown("Bonjour, éà".encode()), "·" * len("Bonjour, éà".encode()))
        self.assertEqual(masked(b""), "")
        self.assertTrue(masked(b"{" * 60).endswith("…"))

    def test_adresse_reduite_au_site(self):
        self.assertEqual(paquets.host("https://exemple.fr/recherche?q=secret"), "exemple.fr")
        self.assertEqual(paquets.host("https://93.184.216.34/x"), "93.184.×.×")
        self.assertEqual(paquets.host("http://[x"), "?")

    def test_un_echange_et_ses_morceaux(self):
        body = b'{"done":false}\n{"done":true}\n'
        with patch.object(ollama.LOCAL, "open", lambda req, timeout: io.BytesIO(body)):
            with ollama.request("/api/chat", {"model": "essai", "messages": [{"role": "user", "content": "zorglub"}]}) as r:
                self.assertEqual([json.loads(x)["done"] for x in r], [False, True])
        sent, got = BUS.since(0)
        self.assertEqual((sent["type"], sent["source"], sent["target"], sent["state"]), ("INF", "s:moteur", "ollama", "envoi"))
        self.assertEqual((got["source"], got["size"], got["state"]), ("m:essai", len(body), "ok"))
        self.assertGreater(sent["size"], 40)
        self.assertNotIn("zorglub", json.dumps(BUS.since(0)))

    def test_lecture_entiere_et_panne(self):
        with patch.object(ollama.LOCAL, "open", lambda req, timeout: io.BytesIO(b'{"models":[]}')):
            with ollama.request("/api/tags") as r:
                self.assertEqual(json.load(r), {"models": []})
        self.assertEqual([(e["type"], e["size"]) for e in BUS.since(0)], [("SYNC", 0), ("SYNC", 13)])

        def broken(req, timeout):
            raise OSError("fermé")
        with patch.object(ollama.LOCAL, "open", broken), self.assertRaises(ollama.OllamaError):
            ollama.request("/api/tags")
        self.assertEqual(BUS.since(0)[-1]["state"], "erreur")

    def test_ses_propres_lectures_ne_comptent_pas(self):
        with BUS.silent():
            self.assertEqual(paquets.emit("PKT", "a", "b", "x"), 0)
        self.assertEqual((BUS.count, BUS.recent("a")), (0, (0, 0)))
        paquets.emit("PKT", "a", "b", "x", size=5)
        self.assertEqual(BUS.recent("a"), (1, 5))

    def test_ne_gene_jamais_atlas(self):
        self.assertEqual(paquets.emit("PKT", None, 3, object(), size="grand"), 0)
        for i in range(paquets.KEEP + 50):
            paquets.emit("PKT", "a", "b", i)
        self.assertEqual(len(BUS.since(0)), paquets.KEEP)


class SystemTests(unittest.TestCase):
    def test_processus_et_fils_reels(self):
        p = systeme.Processes()
        p.read(os.getpid())
        end = time.perf_counter() + .3
        while time.perf_counter() < end:
            pass
        rows = {r["pid"]: r for r in p.read(os.getpid())}
        me = rows[os.getpid()]
        self.assertGreater(me["cpu"], .3)                       # ce test vient d'occuper un cœur
        self.assertGreater(max(t["cpu"] or 0 for t in me["threads"]), .3)
        self.assertGreater(me["ram"], 5_000_000)
        self.assertTrue(all(r["parent"] is None or r["parent"] in rows for r in rows.values()))

    def test_moteurs_de_la_carte(self):
        rows = [("pid_12_luid_0x00000000_0x0000ABCD_phys_0_eng_2_engtype_Compute 0", 80.0), ("pid_7_luid_0x00000000_0x0000ABCD_phys_0_eng_2_engtype_Compute 0", 5.0), ("autre", 1.0)]
        self.assertEqual(systeme.engines(rows), {((0, 0xABCD), 2): {"type": "Compute 0", "load": 85.0, "pids": {12: 80.0, 7: 5.0}}})
        self.assertEqual(systeme.engines(None), {})
        self.assertEqual(systeme.held([("pid_12_luid_0x00000000_0x0000ABCD_phys_0", 4096.0)]), {((0, 0xABCD), 12): 4096.0})


class LiveTests(test_plus.Base):
    def setUp(self):
        super().setUp()
        BUS.clear()
        self.live = self.state.neural_live
        debug = patch.dict(os.environ, {"ATLAS_NEURAL_DEBUG": "1"})
        debug.start()
        self.addCleanup(debug.stop)

    def full(self, **kw):
        """Une carte complète : les lectures lentes se font en arrière-plan."""
        for _ in range(100):
            self.live.at = None
            self.live.view(**kw)
            if not self.live.busy and "base" in self.live.slow:
                break
            time.sleep(.05)
        self.live.at = None
        return self.live.view(**kw)

    def names(self, d):
        return {n[0]: dict(zip(("id", "region", "kind", "name", "parent", "level"), n)) for n in d["nodes"]}

    def test_carte_coherente(self):
        d = self.full()
        nodes = d["nodes"]
        self.assertEqual(len({n[0] for n in nodes}), len(nodes))
        self.assertEqual(len(nodes), len(d["a"]))
        self.assertEqual(len(nodes), len(d["s"]))
        self.assertTrue(all(-1 <= a <= 100 for a in d["a"]))
        self.assertTrue(all(n[1] in carte.REGIONS and n[4] < len(nodes) for n in nodes))
        self.assertTrue(all(i != j and max(i, j) < len(nodes) and k < len(carte.LINKS) for i, j, k in d["links"]))
        self.assertEqual(d["totals"]["nodes"], sum(d["totals"][k] for k in "avh"))
        by = self.names(d)
        for ident in ("serveur", "cpu", "ram", "db:atlas", "table:notes", "s:moteur", "s:agent", "reflexe:sujet", "evo:dnge"):
            self.assertIn(ident, by)
        self.assertEqual(sum(n[2] == "Cœur CPU" for n in nodes), os.cpu_count())
        self.assertEqual({n[1] for n in nodes}, set(carte.REGIONS) - {"ia", "lex", "pcs", "routes"})       # ni IA, ni lexique, ni autre PC, ni route ici : ces régions restent vides, rien n'est inventé

    def flows(self, load, detail, **kw):
        """Poids de chaque liaison du processeur et de la carte graphique : {(de, vers, relation): %}."""
        with patch.object(self.state.load, "read", lambda: load), patch.object(self.state.load, "detail", lambda: detail):
            d = self.full(**kw)
        ids = [n[0] for n in d["nodes"]]
        self.assertEqual(len(d["links"]), len(d["l"]))
        return d, {(ids[a], ids[b], carte.LINKS[k]): v for (a, b, k), v in zip(d["links"], d["l"])}

    def test_transferts_du_processeur_et_de_la_carte(self):
        load = {"cpu": {"percent": 23, "threads": 16}, "ram": {"percent": 41, "used": 13.1, "total": 31.9}, "gpus": [{"name": "Carte", "percent": 64, "vram_used": 6.2, "vram_total": 8.0, "vram_percent": 78}]}
        luid, pid = "luid_0x00000000_0x0000ABCD_phys_0", os.getpid()
        rows = [(f"pid_{pid}_{luid}_eng_{n}_engtype_{kind}", v) for n, kind, v in ((0, "3D", 0.0), (1, "Copy", 18.0), (2, "Compute 0", 64.0))]
        d, link = self.flows(load, ([{"luid": (0, 0xABCD), "name": "Carte", "total": 8 << 30}], rows, []), selected="gpu:0")
        self.assertIn(("serveur", "cpu", "calcule sur"), link)                    # le processeur n'est plus isolé
        self.assertEqual((link["cpu", "ram", "échange avec"], link["gpu:0", "vram:0", "échange avec"], link["cpu", "gpu:0", "échange avec"]), (23, 64, 18))
        self.assertEqual((link["gpu:0", "moteur:0:2", "contient"], link["serveur", "moteur:0:2", "calcule sur"], link["gpu:0", "moteur:0:0", "contient"]), (64, 64, 0))
        self.assertEqual(sum(a == "cpu" and b.startswith("coeur:") for a, b, _ in link), os.cpu_count())
        self.assertIn(["Copies avec la mémoire vive", "18 %"], d["detail"]["facts"])
        # Sans compteur : le trait existe, mais aucun débit n'est inventé.
        load["cpu"]["percent"] = load["gpus"][0]["percent"] = None
        d, link = self.flows(load, None, selected="gpu:0")
        self.assertEqual({link["cpu", "ram", "échange avec"], link["gpu:0", "vram:0", "échange avec"], link["cpu", "gpu:0", "échange avec"]}, {-1})
        self.assertIn(["Copies avec la mémoire vive", "non mesurable"], d["detail"]["facts"])

    def test_ni_titre_ni_texte(self):
        self.state.memory.add_note("Zorglub confidentiel", "le code du coffre est zorglub", "note")
        self.state.memory.relevant("quel est le code du coffre")
        d = self.full(selected="note:1")
        self.assertIn("note:1", self.names(d))
        self.assertNotIn("orglub", json.dumps(d))
        self.assertTrue(any(e["source"] == "note:1" for e in d["events"]), d["events"])
        self.assertTrue(any(e["type"] == "MEM" and e["target"] == "db:atlas" for e in d["events"]))

    def test_qualite_memoire_et_ressources(self):
        with self.state.memory.connect() as c:
            c.executemany("INSERT INTO notes(title,text,kind,updated) VALUES(?,?,?,?)",
                          [("secret unique", "texte confidentiel", "note", i) for i in range(260)])
        cid = self.state.memory.new_chat()
        self.state.memory.add_exchange(cid, "mot confidentiel", "réponse confidentielle", {})
        d = self.full(opened="table:messages", density="low")
        self.assertEqual(d["density"], "low")
        self.assertEqual(sum(n[0].startswith("note:") for n in d["nodes"]), 120)
        self.assertEqual(sum(n[0].startswith("msg:") for n in d["nodes"]), 2)
        self.assertNotIn("confidentiel", json.dumps(d))
        self.assertTrue(any(n[0].startswith("notetype:") for n in d["nodes"]))
        self.assertTrue({"cpu", "ram"}.issubset({n["id"] for n in d["resources"]}))
        d = self.full(opened="table:notes", density="max")
        self.assertEqual(sum(n[0].startswith("note:") for n in d["nodes"]), 260)
        with self.state.memory.connect() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM notes").fetchone()[0], 260)
        self.assertEqual(self.live.view(density="nonsense")["density"], "max")

    def library(self, n):
        """Une bibliothèque de ``n`` fiches allumées : moitié jeux, moitié sécurité, une sur dix est un agent."""
        rows = {f"lib:x/{i}": {"id": f"lib:x/{i}", "kind": "skill" if i % 10 else "agent", "origin": "lib", "name": f"{'godot' if i % 2 else 'security'}-{i:05d}", "category": ""} for i in range(n)}
        rows["user:recette"] = {"id": "user:recette", "kind": "skill", "origin": "user", "name": "recette", "category": ""}
        for name, value in (("_all", lambda: rows), ("enabled", lambda it: it["name"] != "godot-00001")):
            p = patch.object(self.state.skills, name, value)
            p.start()
            self.addCleanup(p.stop)

    def cards(self, d):
        return [n for n in d["nodes"] if n[0].startswith("skill:")]

    def test_peu_de_skills_tous_montres_sans_theme(self):
        self.library(50)
        d = self.full(density="low")
        self.assertEqual(len(self.cards(d)), 50)                       # 50 + la tienne, moins celle qui est éteinte
        self.assertFalse([n for n in d["nodes"] if n[0].startswith("theme:")])

    def test_des_milliers_de_skills_ne_couvrent_pas_la_vue(self):
        self.library(6000)
        self.state.skill_select.choices.data["used"]["lib:x/4001"] = 9
        for density, (few, many) in carte.CARDS.items():
            d = self.full(density=density)
            self.assertEqual(len(self.cards(d)), few, density)
        by = self.names(d)
        self.assertIn("(2999)", by["theme:jeux"]["name"])             # le vrai total, sans la fiche éteinte
        self.assertIn("(3000)", by["theme:securite"]["name"])
        self.assertIn("skill:user:recette", by)                       # les tiennes et les plus choisies d'abord
        self.assertIn("skill:lib:x/4001", by)
        self.assertNotIn("skill:lib:x/1", by)
        self.assertTrue(any("sur 6000 allumés" in n for n in d["notes"]), d["notes"])
        # Ouvrir un thème en montre plus, sans dépasser sa limite, et les autres thèmes ne grossissent pas.
        d = self.full(density="auto", opened="theme:jeux")
        few, many = carte.CARDS["auto"]
        themes = [i for i, n in enumerate(d["nodes"]) if n[0] == "theme:jeux"]
        self.assertEqual(sum(n[4] == themes[0] for n in self.cards(d)), many)
        self.assertLessEqual(len(self.cards(d)), few + many)

    def test_un_skill_non_dessine_se_retrouve(self):
        self.library(6000)
        ident = self.live.find("GODOT-05999")["id"]
        self.assertEqual(ident, "skill:lib:x/5999")
        self.assertNotIn(ident, self.names(self.full(density="low")))
        d = self.full(density="low", selected=ident)
        self.assertEqual(d["detail"]["name"], "godot-05999")
        self.assertEqual(self.live.find("godot-00001")["id"], "")      # éteint : pas dans la carte
        self.assertEqual(self.live.find("  ")["id"], "")
        # Entrer dans la fiche garde son thème ouvert.
        self.live.view(density="low", opened=ident)
        self.assertGreater(len(self.cards(self.full(density="low", opened=ident))), carte.CARDS["low"][1])

    def test_skill_en_service_toujours_montre(self):
        self.library(6000)
        m = carte.Sketch()
        self.live.density, self.live.notes = "low", []
        self.live._cards(m, list(self.state.skills._all().values()), {"godot-05999"})
        n = m.nodes[m.index["skill:lib:x/5999"]]
        self.assertEqual((n["a"], n["s"]), (1.0, "a"))
        self.assertEqual(m.nodes[m.index["theme:jeux"]]["s"] , "v")    # une fiche sur 3 000 : trop peu pour dire que tout le thème travaille

    def test_theme_des_skills(self):
        from atlas.neural_live.themes import theme
        for name, category, wanted in (("godot-multiplayer", "", "jeux"), ("Sécurité web", "", "securite"), ("puzzle", "marketing", "marketing"), ("terracotta", "", "autres"), ("sql-pro", "development", "donnees")):
            self.assertEqual(theme(name, category), wanted, name)

    def test_graphe_cognitif_reel_sans_texte(self):
        from atlas.evolutive.cogmem import CognitiveMemory
        cognitive = CognitiveMemory(self.state.evolutive.store)
        cognitive.touch_concepts(["secretconcept", "secretobjet"], "test")
        cognitive.add_fact("est-un", "secretconcept", "secretobjet", .8, "test")
        d = self.full(opened="cog:memory")
        self.assertTrue(any(n[0].startswith("cog:fact:") for n in d["nodes"]))
        ids = [n[0] for n in d["nodes"]]
        self.assertTrue(any(ids[a].startswith("cog:fact:") and ids[b].startswith("cog:concept:") for a,b,k in d["links"]))
        self.assertNotIn("secretconcept", json.dumps(d))

    def test_topologie_envoyee_une_seule_fois(self):
        d = self.full()
        again = self.live.view(after=d["count"], version=d["version"])
        self.assertNotIn("nodes", again)
        self.assertEqual(again["events"], [])

    def test_pas_de_mesure_pas_de_valeur(self):
        d = self.full(selected="table:notes")
        self.assertIsNone(d["detail"]["activity"])
        self.assertIn("non mesurable", json.dumps(d["detail"], ensure_ascii=False))
        self.assertEqual(d["a"][list(self.names(d)).index("table:notes")], -1)

    def models(self, experts):
        return {"installed": [{"name": "essai:moe", "size": 5 << 30, "digest": "x"}], "loaded": {"essai:moe": {"engine": "ollama", "size": 100, "vram": 60, "ctx": 8192}},
                "info": {"essai:moe": {"layers": 4, "experts": experts, "used": 2, "width": 64, "heads": 4, "file": ""}}}

    def test_experts_d_ollama_presents_mais_sans_activite(self):
        with patch.object(self.live, "_models", lambda: self.models(8)):
            d = self.full(selected="expert:essai:moe:1:3")
        by, order = self.names(d), list(self.names(d))
        self.assertEqual((sum(k.startswith("couche:") for k in by), sum(k.startswith("expert:") for k in by)), (4, 32))
        self.assertTrue(all(d["a"][order.index(k)] == -1 for k in by if k.startswith(("couche:", "expert:"))))
        self.assertIn("ne dit pas quels experts", json.dumps(d["detail"], ensure_ascii=False))

    def test_grand_moe_experts_a_la_demande(self):
        big = self.models(128)
        big["info"]["essai:moe"]["layers"] = 48
        with patch.object(self.live, "_models", lambda: big):
            self.assertFalse(any(k.startswith("expert:") for k in self.names(self.full())))
            self.assertEqual(sum(k.startswith("expert:") for k in self.names(self.full(opened="couche:essai:moe:3"))), 128)

    def test_experts_mesures_dans_le_cerveau_neuronal(self):
        neural = self.state.engine.neural
        neural.name = "cerveau"
        neural._traced({"layers": [.2, .8], "experts": {"0": [0, 5, 1], "1": [3, 0, 0]}, "tokens": 6})
        routes = [e for e in BUS.since(0) if e["type"] == "ROUTE"]
        self.assertEqual([(e["source"], e["target"]) for e in routes], [("couche:cerveau:0", "expert:cerveau:0:1"), ("couche:cerveau:1", "expert:cerveau:1:0")])
        m = carte.Sketch()
        m.node("neuronal", "orch", "Processus", "Cerveau")
        self.live.family, self.live.ident = [], {}
        self.live.drives, self.live.notes = [], []
        self.live._ia(m, {})
        got = {n["id"]: n["a"] for n in m.nodes}
        self.assertEqual((got["couche:cerveau:1"], got["couche:cerveau:0"], got["expert:cerveau:0:1"], got["expert:cerveau:0:0"]), (1.0, .25, 1.0, 0.0))
        neural.name = None

    def test_neurones_des_reflexes(self):
        from atlas.reflexes import Net
        r = self.state.plus.reflexes
        net = Net(["code", "maison"], 4, 1)
        with patch.object(r, "net", lambda task, version: net if task == "sujet" else None):
            d = self.full()
            row = lambda d, k: d["a"][list(self.names(d)).index(k)]
            self.assertEqual(row(d, "reflexe:sujet:n0"), -1)                    # aucun calcul encore : rien à montrer
            r.predict("sujet", r.features("écris un script"))
            hidden = net.forward(r.features("écris un script"))[1]
            d = self.full()
        self.assertAlmostEqual(row(d, "reflexe:sujet:n0") / 100, abs(hidden[0]), delta=.08)
        self.assertTrue(any(e["type"] == "CALC" and e["source"] == "reflexe:sujet" for e in d["events"]))

    def network(self, domain, dims, ago, state="actif", origin="usine", parent=None, version=1):
        layers = [{"op": "embed_octets", "dim": 8}, {"op": "aplatir"}, *({"op": "dense", "dim": d} if isinstance(d, int) else {"op": "résiduel", "corps": [{"op": "dense", "dim": x} for x in d]} for d in dims)]
        return self.state.evolutive.store.execute("INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,parent,origin,created) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                                                  ("périodique", domain, "x", version, json.dumps({"nom": "x", "couches": layers}), 1000, state, '{"test_scellé":0.97}', "", parent, origin, time.time() - ago))

    def births(self, **kw):
        self.live.slow.pop("networks", None)
        for _ in range(100):
            d = self.full(**kw)
            if d["births"]["ready"] and "networks" not in self.live.busy:
                return d
            time.sleep(.05)
        self.fail("résumé des neurones jamais prêt")

    def test_nouveaux_neurones(self):
        day = 86400
        old = self.network("addition", [128], 5 * day, state="archivé")
        wide = self.network("addition", [192], 2 * day, "archivé", "croissance : élargir", old, 2)
        grown = self.network("addition", [256, (64, 64)], 60, "actif", "croissance : approfondir", wide, 3)
        born = self.network("ohm", [96], 120, parent=grown)                    # l'usine repart de zéro, même quand elle remplace un réseau
        calm = self.network("parité", [32], 3 * day)
        d = self.births(selected=f"dnge:{born}")
        b, nodes = d["births"], {n[0]: n for n in d["nodes"]}
        self.assertEqual((b["nets"], b["neurons"], b["fresh"]), (3, 384 + 96 + 32, 64 + 128 + 96))
        self.assertEqual([(r["id"], r["fresh"], r["grown"]) for r in b["rows"]], [(f"dnge:{grown}", 192, True), (f"dnge:{born}", 96, False)])
        self.assertEqual([nodes[f"dnge:{grown}:{j}"][7:] for j in (2, 3)], [[256, 64], [128, 128]])       # seuls les neurones ajoutés sont neufs
        self.assertEqual(nodes[f"dnge:{calm}"][6:], [0, 32, 0])
        self.assertIn("loi d'Ohm", nodes[f"dnge:{born}"][3])
        self.assertIn(["Nouveaux neurones", "96 depuis moins de 24 heures"], d["detail"]["facts"])
        self.assertEqual(d["detail"]["activity"], None)                       # nouveau ne veut pas dire actif
        self.assertFalse(any(e["type"] == "APP" for e in BUS.since(0)))         # déjà là à l'ouverture : aucune fausse naissance
        late = self.network("résistances", [64], 0)
        self.births()
        self.assertEqual([(e["source"], e["target"]) for e in BUS.since(0) if e["type"] == "APP"], [("evo:dnge", f"dnge:{late}")])

    def test_liaisons_et_reseau_du_chat(self):
        donor, joined = self.network("ohm", [96], 600), self.network("résistances", [64], 60)
        layers = json.loads(self.state.evolutive.store.one("SELECT spec FROM networks WHERE id=?", (joined,))["spec"])
        layers["couches"].append({"op": "résiduel", "corps": [{"op": "liaison", "domaine": "ohm", "réseau": donor, "longueur": 8, "fenêtres": 1, "couches": [{"op": "dense", "dim": 96}]}, {"op": "dense", "dim": 64}]})
        store = self.state.evolutive.store
        store.execute("UPDATE networks SET spec=? WHERE id=?", (json.dumps(layers), joined))
        chat = self.network("demandes", [64], 90)
        store.set_meta("demandes_bilan", {"utilisé": True, "id": chat})
        d = self.births(selected=f"dnge:{joined}")
        self.assertEqual(d["births"]["links"], 1)
        ids = [n[0] for n in d["nodes"]]
        self.assertEqual([(ids[a], ids[b]) for a, b, k in d["links"] if k == 9], [(f"dnge:{joined}", f"dnge:{donor}")])
        self.assertTrue(any(k == "Relié à" and "Ohm" in v for k, v in d["detail"]["facts"]))
        node = {n[0]: n for n in d["nodes"]}[f"dnge:{chat}"]
        self.assertEqual(node[2], "Réseau qui sert dans le chat")

    def test_historique_activite_et_utilisation_experts(self):
        old = self.network("addition", [32], 3*86400, "archivé")
        nid = self.network("addition", [48], 60, parent=old, version=2)
        store = self.state.evolutive.store
        store.execute("UPDATE networks SET metrics=? WHERE id=?", (json.dumps({"test_scellé":.81}),old))
        store.execute("INSERT INTO expert_usage(network,consulted,used,last_used) VALUES(?,?,?,?)",(nid,3,2,time.time()))
        store.execute("INSERT INTO expert_publications(network,fingerprint,tested,correct,seconds,created) VALUES(?,?,?,?,?,?)",(nid,"fixture",10,8,1,time.time()))
        store.execute("INSERT INTO expert_layer_samples(network,layer,seen,total,examples) VALUES(?,?,?,?,?)",(nid,2,40,48,8))
        r = self.births(selected=f"dnge:{nid}")
        d = r["detail"]
        self.assertEqual([x["score"] for x in d["history"]],[.81,.97])
        self.assertIn(["Réponses réellement utilisées","2"],d["facts"])
        self.assertIn(["Disponible dans le chat","non"],d["facts"])  # pas de poids disponible
        self.assertIsNone(d["activity"])  # ni le score, ni l'âge, ni un compteur historique ne sont une activation
        d = self.full(selected=f"dnge:{nid}:2")["detail"]
        self.assertIn(["Sorties non nulles","40 / 48 sur 8 exemples du précalcul"],d["facts"])
        self.assertIsNone(d["activity"])

    def test_reseaux_illisibles_ou_base_occupee(self):
        """v0.80.2 : un réseau abîmé n'enlève pas les autres ; base occupée, les derniers connus restent et le cadre dit pourquoi."""
        store = self.state.evolutive.store
        add = lambda domain, spec, metrics: store.execute("INSERT INTO networks(name,domain,hash,version,spec,params,state,metrics,path,parent,origin,created) VALUES('r',?,?,1,?,10,'actif',?,'',NULL,'dnge',?)", (domain, domain, spec, metrics, time.time()))
        add("addition", json.dumps({"couches": [{"op": "dense", "dim": 64}]}), "{}")
        for i, (domain, spec, metrics) in enumerate((("inv-futur", "{}", "{}"), ("inv-a-b-c-d", "null", "[]"), ("inconnu", "[1]", "null"), ("parité", "pas du json", "{abîmé"))):
            add(domain, spec, metrics)
        d = self.full()
        self.assertEqual((d["births"]["ready"], d["births"]["nets"], d["births"]["neurons"], d["births"]["why"]), (True, 5, 64, ""))
        locked = sqlite3.OperationalError("database is locked")
        with patch.object(store, "rows", side_effect=locked), patch.object(self.state.evolutive, "status", side_effect=locked):
            for key in ("networks", "evo"):
                self.live.slow[key] = (0, self.live.slow[key][1])
            d = self.full()
            self.assertEqual((d["births"]["ready"], d["births"]["neurons"]), (True, 64))
            self.assertIn("occupée", d["births"]["why"])
            self.live.slow.clear()                                          # jamais lus depuis l'ouverture : rien d'inventé, mais une raison
            d = self.full()
            self.assertFalse(d["births"]["ready"])
            self.assertIn("occupée", d["births"]["why"])
        self.live.slow.clear()
        self.assertEqual(self.full()["births"]["why"], "")

    def test_familles_variantes_et_corrections(self):
        from atlas.evolutive.dnge import templates
        store, (dense, gru, *_) = self.state.evolutive.store, templates({"length": 8, "positions": 2, "classes": 10})
        mixed = {**gru, "nom": "enfant", "couches": [*gru["couches"], {"op": "activation", "f": {"formule": ["sin", "x"]}}, {"op": "norme"}, {"op": "porte"}]}
        for h, spec, parent, other, gen in (("a", dense, None, None, 0), ("b", gru, None, None, 0), ("c", mixed, "b", "a", 6)):
            store.execute("INSERT INTO archs(hash,spec,parent,generation,run,mutation,fitness,status,created) VALUES(?,?,?,?,1,'x',?,'évaluée',?)", (h, json.dumps(spec), parent, gen, json.dumps({"tâche": "addition", "validation": .5 + gen / 20, "paramètres": 99, "parent2": other}), gen))
        nid = self.network("addition", [16], 300)
        self.state.evolver.variants.add("fiche", "d", "zorglub", {"score": .5, "details": []}, "m")
        self.state.plus.programme.data["repairs"] = [{"id": "r1", "error": "e", "title": "Page : KeyError", "at": time.time(), "state": "travail", "said": "zorglub", "copy": "x", "run": "y"}]
        with patch.object(self.state.plus.agent, "runs", {"y": SimpleNamespace(id="y", data={"id": "y", "goal": "but", "state": "en_cours", "folder": ""})}):
            r = self.births(selected="fam:addition:c")
            names = self.names(r)
        self.assertEqual({n for n in names if n.startswith("fam:")}, {"fam:addition:a", "fam:addition:b", "fam:addition:c"})
        self.assertIn(["État", "nouvelle, protégée"], r["detail"]["facts"])
        self.assertEqual(names["fam:addition:a"]["region"], "appr")
        m = self.live.last.links
        self.assertTrue(any({"fam:addition:c", "fam:addition:a"} == {a, b} and k == 9 for a, b, k in m))
        self.assertTrue(any({"fam:addition:c", f"dnge:{nid}"} == {a, b} for a, b, _ in m))
        self.assertLessEqual({"var:fiche", "rep:r1"}, set(self.live.last.index))
        self.assertNotIn("zorglub", json.dumps(r))

    def test_tache_suspendue_et_cluster(self):
        from atlas.evolutive.exercises import DOMAINS
        store=self.state.evolutive.store
        tid=store.enqueue("acee.study",{"domain":"arithmétique"})
        store.lease(["acee.study"])
        store.set_meta("worker_current_task",tid)
        nid=self.network("addition",[16],300)
        snapshot={"active":True,"worker_alive":True,"guardian":{"state":"en pause","fresh":True},"queue":{"running":1}}
        with patch.object(self.state.evolutive,"status",return_value=snapshot):
            self.live.slow.pop("evo",None)
            r=self.births(selected=f"evot:{tid}")
        self.assertIn(["État","suspendue / reprise en attente"],r["detail"]["facts"])
        self.assertEqual(r["detail"]["activity"],0)
        self.assertTrue(all("acee:domain:"+d in self.names(r) for d in DOMAINS))
        self.assertEqual(self.names(r)[f"dnge:{nid}"]["region"],"coeur")
        task=self.state.parc.queue.add("reseau",{},only="pc")
        self.state.parc.queue.take("pc")
        r=self.full(selected="parc-task:"+task)
        self.assertTrue(any("réservée" in v for k,v in r["detail"]["facts"] if k=="Choix"))
        by={n[0]:i for i,n in enumerate(r["nodes"])}
        self.assertIn([by["parc-task:"+task],by["serveur"],2],r["links"])

    def test_les_essais_ne_chassent_pas_les_reseaux_en_service(self):
        kept = self.network("addition", [128], 60)
        for i in range(80):
            self.network("addition", [64], 30, "rejeté", version=i + 2)
        d = self.births()
        nodes = {n[0]: n for n in d["nodes"]}
        self.assertIn(f"dnge:{kept}", nodes)
        self.assertEqual(sum(n[2] == "Essai non retenu" for n in nodes.values()), carte.TRIES)
        self.assertEqual((d["births"]["nets"], d["births"]["fresh"]), (1, 128))

    def test_maximale_montre_tous_les_essais(self):
        """v0.85.0 : tous les essais avec leurs neurones, sans les compter parmi ceux en service."""
        self.network("addition", [128], 60)
        for i in range(80):
            self.network("addition", [64], 30, "rejeté", version=i + 2)
        old, self.live.density = self.live.density, "max"
        try:
            d = self.births()
        finally:
            self.live.density = old
        tries = [n for n in d["nodes"] if n[2] == "Essai non retenu"]
        self.assertEqual(len(tries), 80)
        self.assertTrue(all(64 in n for n in tries))
        self.assertEqual((d["births"]["nets"], d["births"]["neurons"]), (1, 128))

    def test_aucun_neurone_le_dit(self):
        b = self.births()["births"]
        self.assertEqual((b["nets"], b["fresh"], b["rows"], b["making"]), (0, 0, [], False))
        self.assertEqual(b["active"], bool(self.state.evolutive.config["active"]))

    def test_neurones_elagues_puis_regagnes(self):
        a = self.network("addition", [100], 2 * 86400, "archivé")
        b = self.network("addition", [60], 90, "archivé", "croissance : élaguer", a, 2)
        c = self.network("addition", [120], 60, "actif", "croissance : élargir", b, 3)
        self.assertEqual({r["id"]: r["fresh"] for r in self.births()["births"]["rows"]}, {f"dnge:{c}": 60})

    def test_page_et_protections(self):
        base = f"http://127.0.0.1:{self.app.server_port}"
        with urllib.request.urlopen(base + "/neural") as r:
            page, csp = r.read().decode(), r.headers["Content-Security-Policy"]
        self.assertIn(self.state.token, page)
        self.assertIn("default-src 'self'", csp)
        with self.assertRaises(urllib.error.HTTPError) as no:
            urllib.request.urlopen(base + "/api/neural")
        self.assertEqual(no.exception.code, 403)
        no.exception.close()
        d = self.get("/api/neural?after=0&version=-1")
        self.assertGreater(d["totals"]["nodes"], 30)
        self.assertEqual(d["theme"], ["", ""])
        from atlas import interface
        interface.save(self.state.path, {"theme": "neon"})                   # la fenêtre déjà ouverte change de couleurs
        self.assertEqual(self.get("/api/neural")["theme"], ["dark", "neon"])
        before = BUS.count
        self.get("/api/neural")
        self.assertFalse(any("/api/neural" in e["label"] for e in BUS.since(before)))       # elle ne se montre pas elle-même
        self.assertEqual(self.post("/api/neural/window"), {"window": False}) if os.name != "nt" else None

    def test_rien_ne_tourne_sans_spectateur(self):
        self.full()
        at = self.live.at
        time.sleep(.3)
        self.assertEqual(self.live.at, at)
        self.assertLess(self.state.load.gpu.wanted if hasattr(self.state.load.gpu, "wanted") else 0, time.monotonic() + 11)


class WindowTests(unittest.TestCase):
    def test_ancien_programme_jamais_lance(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "Atlas-IA.exe"
            w = fenetre.Window(exe)
            with patch("atlas.neural_live.fenetre.subprocess.Popen") as run, patch("atlas.neural_live.fenetre.os.name", "nt"):
                self.assertEqual(w.open(8000), {"window": False})              # absent
                exe.write_bytes(b"ancien Atlas")
                self.assertEqual(w.open(8000), {"window": False})              # il ouvrirait un second Atlas
                run.assert_not_called()
                exe.write_bytes(b"x --neural-live x")
                os.utime(exe, (1, 1))
                self.assertEqual(w.open(8000), {"window": True})
                self.assertEqual(run.call_args[0][0][1:], ["--neural-live", "8000"])
                run.return_value.poll.return_value = None                       # encore là
                with patch("atlas.neural_live.fenetre.forward", return_value=True):
                    self.assertTrue(w.open(8000)["already"])
                with patch("atlas.neural_live.fenetre.forward", return_value=False):
                    self.assertEqual((w.open(8000), run.call_count), ({"window": True}, 2))     # elle finissait de se fermer : une nouvelle s'ouvre
                    run.return_value.wait.side_effect = fenetre.subprocess.TimeoutExpired("x", 3)
                    self.assertTrue(w.open(8000)["already"])                    # elle s'ouvre encore : pas de seconde fenêtre

    def test_le_programme_connait_l_option(self):
        source = (Path(carte.__file__).parents[3] / "bureau/src-tauri/src/main.rs")
        if not source.is_file():
            self.skipTest("Sources de la fenêtre absentes de cette installation.")
        self.assertIn('black_box("--neural-live")', source.read_text(encoding="utf-8"))


class ScreenTests(unittest.TestCase):
    def test_pas_de_dessin_decoratif(self):
        js = (STATIC / "neural.js").read_text(encoding="utf-8")
        self.assertNotIn("Math.random()", js.replace("Math.random().toString(36)", ""))     # aucune place, aucun mouvement au hasard
        self.assertEqual(set(re.findall(r'(\w+):\{name:"', js)), set(carte.REGIONS))
        for name in carte.REGIONS.values():
            self.assertIn(f'name:"{name}"', js)
        self.assertEqual(set(re.findall(r"[A-Z]{3,5}(?=:\")", js.split("TYPES={")[1].split("}")[0])), set(paquets.TYPES))

    def test_boules_seulement_sur_un_travail_mesure(self):
        js = (STATIC / "neural.js").read_text(encoding="utf-8")
        flows = {carte.LINKS[int(k)] for k in re.search(r"FLOWS=new Set\(\[([\d,]+)\]\)", js)[1].split(",")}
        self.assertEqual(flows, {"contient", "calcule sur", "rangé dans", "échange avec"})      # une place occupée en mémoire n'est pas un transfert
        self.assertEqual(len(re.search(r"LINKS=\[(.*?)\]", js)[1].split('","')), len(carte.LINKS))
        self.assertIn("level=l[x.at]>0?", js)

    def test_un_seul_ecran_pour_les_deux_fenetres(self):
        page = (STATIC / "neural.html").read_text(encoding="utf-8")
        self.assertNotRegex(page, r"<script>|style=|https?:")
        self.assertIn('src="/neural.js"', page)
        self.assertIn('src="/neural.js"', (STATIC / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

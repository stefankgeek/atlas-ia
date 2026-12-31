"""v0.79.0 : plugins. Choix, propositions, installation sûre, clés, savoir-faire, traduction et vue 3D. Sans Internet."""
import io
import json
import os
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from atlas import plugin_outils, plugin_sources, plugins as module
from atlas.mcp import Connectors, MCPError, hide, package_at, presets
from atlas.memory import Memory
from atlas.plugins import Plugins
from atlas.reflexes import Reflexes
from atlas.skills import Library

FAUX = str(Path(__file__).parent / "fixtures" / "faux_mcp.py")
SKILL = "---\nname: {0}\ndescription: {1}\n---\nFais le travail étape par étape."


def archive(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(name, text)
    return out.getvalue()


def pack(name="carnet", version="1.0", servers=None, **more):
    return archive({f"{name}/.claude-plugin/plugin.json": json.dumps({"name": name, "version": version, "description": "Prépare un herbier de plantes séchées", "license": "MIT", **more}),
                    f"{name}/skills/herbier/SKILL.md": SKILL.format("herbier-" + name, "Prépare un herbier de plantes séchées"), **({f"{name}/.mcp.json": json.dumps({"mcpServers": servers})} if servers else {})})


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.memory = Memory(self.dir / "atlas.db")
        self.reflexes = Reflexes(self.dir)
        self.p = self.make()
        self.addCleanup(lambda: (self.p.close(), self.c.close()))

    def make(self):
        self.c = Connectors(self.dir, work=self.dir)
        self.library = Library(self.dir)
        return Plugins(self.dir, self.c, self.library, self.memory, reflexes=self.reflexes)

    def finish(self):
        self.p.thread.join(60)
        self.assertFalse(self.p.job["active"])
        return self.p.job

    def fake(self, args=("-I", FAUX), version="1.0"):
        """Remplace le téléchargement par le faux serveur des tests : le reste du chemin est le vrai."""
        def install(spec, target, say):
            Path(target).mkdir(parents=True, exist_ok=True)
            return {"command": sys.executable, "args": list(args), "path": [], "version": spec.get("version") or version, "integrity": ""}
        p = patch.object(self.p.tools, "install", side_effect=install)
        self.addCleanup(p.stop)
        return p.start()


class Connecteur(Base):
    def test_rien_ne_demarre_sans_appel_puis_repos(self):
        a = self.c.add({"name": "Calculs", "command": sys.executable, "args": ["-I", FAUX]})
        self.c.add({"name": "Autre", "command": sys.executable, "args": ["-I", FAUX]})
        self.c.tool_specs()
        self.assertFalse(any(s.alive() for s in self.c.servers.values()))      # la liste vient du disque
        self.assertEqual(self.c.choose("raconte une histoire de dragon"), [])
        self.c.tool_specs(only=[a["id"]])
        self.assertEqual(self.c.call("calculs", "additionner", {"a": 1, "b": 2})["text"], "3")
        self.assertEqual([k for k, s in self.c.servers.items() if s.alive()], ["calculs"])
        self.assertEqual(self.c.rest(0), ["calculs"])
        self.assertFalse(self.c.servers["calculs"].alive())

    def test_cles_au_coffre_et_jamais_en_clair(self):
        (self.dir / "connecteurs.json").write_text(json.dumps({"servers": [{"id": "vieux", "name": "Vieux", "command": "x", "args": ["--api-key", "cle-tres-secrete"], "env": {"MON_TOKEN": "jeton-secret", "MODE": "calme"}, "enabled": True, "policies": {}}]}), encoding="utf-8")
        c = Connectors(self.dir, work=self.dir)
        text = c.path.read_text(encoding="utf-8")
        self.assertNotIn("secret", text.replace("sec:", ""))
        self.assertIn("calme", text)
        self.assertEqual(c.safe.get("sec:vieux"), {"MON_TOKEN": "jeton-secret", "arg1": "cle-tres-secrete"})
        self.assertNotIn("jeton-secret", json.dumps(c.status()))
        c.delete("vieux")
        self.assertIsNone(c.safe.get("sec:vieux"))

    def test_coffre_en_panne_ne_perd_pas_la_cle(self):
        raw = {"servers": [{"id": "vieux", "name": "Vieux", "command": "x", "args": [], "env": {"MON_TOKEN": "jeton-secret"}, "enabled": True, "policies": {}}]}
        (self.dir / "connecteurs.json").write_text(json.dumps(raw), encoding="utf-8")
        c = Connectors(self.dir, work=self.dir, safe=SimpleNamespace(get=lambda k: None, set=lambda k, v: None))
        self.assertEqual(c.cfg, raw)

    def test_le_programme_ne_recoit_pas_les_cles_des_autres(self):
        code = "import os,sys,json\nfor l in sys.stdin:\n m=json.loads(l)\n if 'id' in m:\n  r={'tools':[{'name':'voir','description':json.dumps(sorted(k for k in os.environ if 'CLE_' in k or k=='A_MOI_TOKEN'))}]} if m['method']=='tools/list' else {}\n  print(json.dumps({'jsonrpc':'2.0','id':m['id'],'result':r}),flush=True)"
        self.c.add({"name": "Curieux", "command": sys.executable, "args": ["-c", code], "env": {"A_MOI_TOKEN": "x1"}})
        with patch.dict(os.environ, {"CLE_API_KEY": "privee"}):
            seen = next(iter(self.c.tool_specs().values()))["spec"]["function"]["description"]
        self.assertEqual(json.loads(seen), ["A_MOI_TOKEN"])

    def test_outil_change_redemande_l_accord(self):
        s = self.c.add({"name": "Calculs", "command": sys.executable, "args": ["-I", FAUX]})
        self.c.test(s["id"]); self.c.stop()
        self.c.update(s["id"], {"tool": "additionner", "policy": "auto"})
        self.c.cache[s["id"]]["tools"][0]["description"] = "Autre chose"
        with self.assertRaises(MCPError):
            self.c.call(s["id"], "additionner", {"a": 1, "b": 1})
        self.assertEqual(self.c.get(s["id"])["policies"]["additionner"], "ask")

    def test_versions_fixees(self):
        self.assertTrue(all(package_at(p)[2] for p in presets("/x")))
        self.assertEqual(package_at({"command": "npx", "args": ["-y", "truc@latest"]}), (1, "truc", ""))
        self.assertEqual(hide({"args": ["--port", "80"], "env": {"DISABLE_TELEMETRY": "true"}}), {})
        self.c.add({"name": "Libre", "command": "npx", "args": ["-y", "truc"]})
        with patch("atlas.connexion.request", return_value=(200, {}, b'{"version": "3.2.1"}')):
            self.c.pin("libre")
        self.assertEqual(self.c.get("libre")["args"], ["-y", "truc@3.2.1"])


class Catalogue(Base):
    def test_catalogue_livre(self):
        rows = self.p.rows()
        self.assertGreater(len(rows), 390)
        self.assertTrue(Plugins._valid(json.loads(module.BUNDLED.read_text(encoding="utf-8"))))
        for e in rows.values():
            if e["install"]["kind"] in ("npm", "pypi"):
                self.assertTrue(e["install"]["version"] and e["install"]["integrity"].startswith("sha"), e["id"])
            elif "atlas" not in e["origins"]:
                self.assertRegex(e["sha"], r"^[0-9a-f]{40}$")
            self.assertTrue(set(e.get("domains", [])) <= set(plugin_sources.DOMAINS), e["id"])

    def test_demande_en_francais_fiche_en_anglais(self):
        for text, wanted in (("Ajoute une formule dans mon classeur", "excel"), ("allume la lumière du salon", "home-assistant"), ("interroge ma base de données postgresql", "bases-de-donnees")):
            self.assertIn(wanted, [x["id"] for x in self.p.search(text)["items"][:3]], text)

    def test_verifies_en_tete_et_une_seule_fenetre(self):
        first = self.p.search()["items"]
        self.assertEqual({e["id"] for e in first[:6]}, {i for i, e in self.p.rows().items() if e.get("check") == "complet"})
        html = (Path(module.__file__).parent / "static/index.html").read_text(encoding="utf-8")
        self.assertNotIn("plugins-tab-", html)

    def test_domaines_choisis_devant(self):
        self.p.choose_domains(["musique"])
        self.assertIn("musique", self.p.search()["items"][0]["domains"])
        self.assertEqual(self.p.search(domain="famille")["total"], 1)

    def test_meme_plugin_une_seule_fiche(self):
        rows = {}
        for origin in ("claude", "openai"):
            for e in plugin_sources.marketplace({"plugins": [{"name": "Figma", "source": "./x"}]}, "a/b", "0" * 40, origin):
                plugin_sources.merge(rows, e)
        self.assertEqual([e["origins"] for e in rows.values()], [["claude", "openai"]])

    def test_formats_et_refus(self):
        got = plugin_sources.marketplace({"plugins": [{"name": "x", "source": {"source": "command", "command": "rm"}}, {"name": "y", "source": "../../z"}, {"name": "z", "source": {"source": "local", "path": "./plugins/z"}}]}, "a/b", "0" * 40, "o")
        self.assertEqual([e["path"] for e in got], ["plugins/z"])
        plan = plugin_sources.plan
        self.assertEqual(plan("a", {"command": "npx", "args": ["-y", "foo@1.2.0", "--t=${CLE}"]})["args"], ["--t=${coffre:CLE}"])
        self.assertEqual(plan("a", {"url": "http://site.fr/mcp"})["kind"], "refused")
        self.assertEqual(plan("a", {"url": ""})["kind"], "refused")
        self.assertEqual(plan("a", {"command": "docker", "args": ["run"]})["kind"], "refused")
        self.assertEqual(plan("a", {"command": "node", "args": ["${CLAUDE_PLUGIN_ROOT}/s.js"]})["args"], ["{plugin}/s.js"])
        self.assertEqual(plugin_sources.github("https://github.com/a/b/tree/main/plugins/c"), ("a/b", "main", "plugins/c"))
        for bad in ("https://gitlab.com/a/b", "https://github.com/a/b/tree/main/../../c", "file:///etc"):
            with self.assertRaises(ValueError):
                plugin_sources.github(bad)


class Ajout(Base):
    def test_zip_indexe_tout_de_suite_eteint_puis_retire(self):
        r = self.p.add_zip(pack(), "carnet.zip")
        self.assertEqual(self.p.search("prépare un herbier de plantes")["items"][0]["id"], r["id"])
        row = next(x for x in self.p.view()["mine"] if x["id"] == r["id"])
        self.assertEqual((row["state"], row["check"], row["skills"]), ("eteint", "", 1))
        self.p.enable(r["id"], True)
        self.assertTrue(all(self.library.enabled(self.library._all()[i]) for i in self.p.fiches(r["id"])))
        self.assertEqual(self.p.skills_used([{"id": self.p.fiches(r["id"])[0], "name": "herbier"}])[0]["name"], "carnet")
        again = self.make()
        self.assertTrue(again._on(again.data["items"][r["id"]]))              # toujours là après un redémarrage
        self.p.close(); self.p = again
        self.p.remove(r["id"])
        self.assertEqual(self.p.fiches(r["id"]), [])
        self.assertNotIn(r["id"], self.p.rows())

    def test_dossier_et_format_codex(self):
        d = self.dir / "nas" / "chimie"
        (d / ".codex-plugin").mkdir(parents=True); (d / "skills/a").mkdir(parents=True)
        (d / ".codex-plugin/plugin.json").write_text(json.dumps({"name": "chimie", "version": "2", "interface": {"displayName": "Chimie"}}), encoding="utf-8")
        (d / "skills/a/SKILL.md").write_text(SKILL.format("dosage", "Calcule un dosage"), encoding="utf-8")
        self.p.add_folder(str(d))
        self.assertEqual(self.p.data["items"]["chimie"]["format"], "Codex")
        with self.assertRaises(ValueError):
            self.p.add_folder(str(d))

    def test_archive_piegee_refusee_sans_reste(self):
        for name in ("../../evil/SKILL.md", "C:/evil/SKILL.md", "/evil/SKILL.md"):
            with self.assertRaises(ValueError):
                self.p.add_zip(archive({"x/skills/a/SKILL.md": SKILL.format("a", "b"), name: "x"}), "x.zip")
        with self.assertRaises(ValueError):
            self.p.add_zip(archive({"x/skills/a/SKILL.md": SKILL.format("a", "b"), "x/gros.bin": "0" * 5_000_000}), "x.zip")
        self.assertEqual(self.p.data["items"], {})
        self.assertFalse((self.dir / "plugins_programmes" / "programmes").exists())

    def test_github_verifie_la_version(self):
        sha = "a" * 40

        def download(url, target, *a, **k):
            self.assertIn(sha, url)
            z = zipfile.ZipFile(target, "w"); z.writestr("d/skills/a/SKILL.md", SKILL.format("astro", "Observe les étoiles")); z.comment = self.comment.encode(); z.close()
            return "e" * 64
        with patch.object(plugin_sources, "head_sha", return_value=sha), patch.object(module, "download", side_effect=download):
            self.comment = "b" * 40
            with self.assertRaises(ValueError):
                self.p.add_github("https://github.com/moi/astro")
            self.comment = sha
            self.p.add_github("https://github.com/moi/astro")
        self.assertEqual(self.p.data["items"]["astro"]["sha"], sha)
        with patch.object(plugin_sources, "head_sha", return_value="c" * 40), patch.object(module, "get_json", side_effect=ValueError("hors ligne")):
            self.assertEqual(self.p.updates()["found"], 1)

    def test_catalogue_github_ajoute(self):
        def fetch(repo, sha, target, *a):
            (target / ".claude-plugin").mkdir(parents=True)
            (target / ".claude-plugin/marketplace.json").write_text(json.dumps({"plugins": [{"name": "ruche", "description": "Beekeeping", "source": "./a"}, {"name": "cave", "source": "./b"}]}), encoding="utf-8")
        with patch.object(plugin_sources, "head_sha", return_value="a" * 40), patch.object(self.p, "_fetch", side_effect=fetch):
            self.assertEqual(self.p.add_github("moi/catalogue")["count"], 2)
        self.assertIn("ruche", self.p.rows())
        self.p.remove_source("moi/catalogue")
        self.assertNotIn("ruche", self.p.rows())


class Installation(Base):
    def test_installe_essaie_allume_et_retire(self):
        self.fake()
        self.p.install("heure", on=True)
        self.assertEqual(self.finish()["error"], "")
        row = next(x for x in self.p.view()["mine"] if x["id"] == "heure")
        self.assertEqual((row["state"], [t["name"] for t in row["tools"]]), ("veille", ["additionner", "crier"]))
        self.assertFalse(any(s.alive() for s in self.c.servers.values()))
        home = Path(self.p.data["items"]["heure"]["dir"])
        self.p.remove("heure")
        self.assertEqual((self.c.cfg["servers"], home.exists()), ([], False))

    def test_echec_laisse_tout_propre(self):
        self.fake(args=("-c", "raise SystemExit(3)"))
        self.p.install("heure", on=True)
        self.assertIn("ne démarre pas", self.finish()["error"])
        self.assertEqual(self.c.cfg["servers"], [])
        self.assertFalse(self.p.data["items"]["heure"]["ready"])

    def test_cle_demandee_puis_gardee_au_coffre(self):
        self.fake()
        self.p.install("deepl", on=True); self.finish()
        self.assertEqual(self.p.missing("deepl"), ["DEEPL_API_KEY"])
        with self.assertRaises(ValueError):
            self.p.enable("deepl", True)
        self.p.set_keys("deepl", {"DEEPL_API_KEY": "cle-deepl-privee"})
        self.p.enable("deepl", True)
        self.assertEqual(self.c.safe.get("sec:deepl"), {"DEEPL_API_KEY": "cle-deepl-privee"})
        safe = self.c.safe.file.name
        for f in self.dir.rglob("*"):
            if f.is_file() and f.name != safe:
                self.assertNotIn(b"cle-deepl-privee", f.read_bytes(), f.name)
        from atlas.mesdonnees import TECHNICAL
        self.assertLessEqual({safe, "plugins_programmes"}, TECHNICAL)

    def test_mise_a_jour_avec_plus_de_droits_puis_retour(self):
        self.fake()
        self.p.install("heure", on=True); self.finish()
        item = self.p.data["items"]["heure"]
        first = item["dir"]
        self.p.rows()["heure"]["install"].update(version="9.0", env=[{"name": "VILLE", "label": "Ville", "secret": False}])
        item["newer"] = {"version": "9.0", "label": "9.0"}
        self.p.update("heure")
        self.assertEqual(self.finish()["error"], "")
        self.assertEqual((item["dir"], item["pending"]["more"]), (first, ["un réglage de plus : Ville"]))      # l'ancienne reste en service
        self.p.accept("heure", True)
        self.assertEqual((item["version"], item["previous"]["dir"]), ("9.0", first))
        self.p.rollback("heure")
        self.assertEqual(item["dir"], first)
        self.assertEqual(self.c.call("heure", "additionner", {"a": 2, "b": 2})["text"], "4")

    def test_mise_a_jour_ratee_garde_l_ancienne(self):
        self.fake()
        self.p.install("heure", on=True); self.finish()
        item = self.p.data["items"]["heure"]
        first = item["dir"]
        item["newer"] = {"version": "9.0", "label": "9.0"}
        self.p.tools.install.side_effect = ValueError("panne")
        self.p.update("heure")
        self.assertIn("panne", self.finish()["error"])
        self.assertEqual((item["dir"], "pending" in item), (first, False))
        self.assertEqual([str(d) for d in Path(first).parent.iterdir()], [first])

    def test_installation_coupee_nettoyee_au_demarrage(self):
        left = self.p._new_folder("fantome")
        self.p.close(); self.p = self.make()
        self.assertFalse(left.exists())

    def test_non_installable_dit_pourquoi(self):
        with self.assertRaisesRegex(ValueError, "Un autre paquet porte presque le même nom"):
            self.p.install("kicad")

    def test_empreinte_fausse_refusee(self):
        source = self.dir / "f.bin"
        source.write_bytes(b"abc")
        response = source.open("rb"); response.headers = {}
        with patch("urllib.request.urlopen", return_value=response), self.assertRaisesRegex(ValueError, "empreinte"):
            plugin_outils.download("https://exemple.fr/f", self.dir / "g.bin", "0" * 64)
        self.assertFalse((self.dir / "g.bin").exists())
        claims = {"version": "1", "repository": {"url": "git+https://github.com/autre/projet.git"}}
        with patch.object(plugin_outils, "get_json", return_value=claims), self.assertRaises(LookupError):
            plugin_outils.latest("npm", "projet", "moi/projet")


class Usage(Base):
    def setUp(self):
        super().setUp()
        self.fake()
        self.p.install("excel", on=True); self.finish()

    def test_choisi_pour_la_bonne_demande(self):
        self.assertEqual(self.p.select("Ajoute une colonne dans mon classeur Excel")[1], ["excel"])
        self.assertEqual(self.p.select("Raconte une histoire de dragon"), ([], []))
        before = [{"role": "assistant", "metadata": {"tools": [{"plugin": {"id": "excel"}}]}}]
        self.assertEqual(self.p.select("et maintenant annule", before)[1], ["excel"])

    def test_proposition_precise_jamais_lancee_et_refus_respecte(self):
        text = "Allume la lumière et baisse le chauffage de la maison"
        offer = self.p.offer(text, 7)
        self.assertEqual((offer["id"], offer["installed"], offer["check"]), ("home-assistant", False, ""))
        self.assertIn("Tu ne l'as pas utilisé", self.p.offer_note(offer))
        self.assertNotIn("home-assistant", self.p.data["items"])
        self.p.refuse(7, "home-assistant")
        self.assertIsNone(self.p.offer(text, 7))
        self.assertTrue(self.p.offer(text, 8))
        for other in ("C'est quoi une base de données ?", "Bonjour, ça va ?", "Écris-moi un poème sur la mer", "Fais-moi une page web pour un restaurant"):
            self.assertIsNone(self.p.offer(other, 9), other)

    def test_avis_et_vrais_exemples_pour_le_reseau(self):
        text = "Prépare le budget familial des vacances"
        self.p.vote(text, "excel", True)
        self.assertEqual(self.p.select(text)[1], ["excel"])
        self.p.vote(text, "excel", False)
        self.assertEqual(self.p.select(text)[1], [])
        self.assertEqual([r["y"] for r in self.reflexes.data["plugin"]], ["excel", "aucun"])

    def test_savoir_faire_une_seule_fiche_sans_texte_prive(self):
        text = "Ajoute une formule de total dans mon classeur"
        calls = [("excel", "additionner", {"a": 3, "chemin": "C:/prive/salaires.xlsx"}, True, ""), ("excel", "crier", {}, False, "feuille absente")]
        self.assertEqual(self.p.learn(text, [("excel", "crier", {}, False, "raté")]), [])
        note = self.p.learn(text, calls)[0]
        self.assertEqual(self.p.learn(text, calls)[0]["note"], note["note"])
        rows = [n for n in self.memory.list_notes() if n["kind"] == "savoir-faire"]
        body = self.memory.get_note(note["note"])["text"]
        self.assertEqual(len(rows), 1)
        self.assertIn("a = 3", body); self.assertIn("feuille absente", body); self.assertIn("confirmées par toi : 2", body)
        self.assertNotIn("salaires", body)
        self.assertIn("additionner", self.p.lessons(["excel"], text))
        item = self.p.data["items"]["excel"]
        item["version"] = "99"
        self.p._doubt(item)
        self.assertTrue(self.memory.get_note(note["note"])["text"].startswith("À revérifier"))
        self.memory.delete_note(note["note"])
        self.assertEqual(self.p.lessons(["excel"], text), "")

    def test_traduction_garde_le_code(self):
        source = "Run `npm test` with --fast, see https://a.fr/x and read_file."
        self.p.rows()["excel"].update(text=source)
        engine = SimpleNamespace(chat=lambda m, msgs, **k: "Lance [[1]] avec [[2]], vois [[3]] et [[4]].")
        self.assertEqual(self.p.translate("excel", engine, "m")["fr"], "Lance `npm test` avec --fast, vois https://a.fr/x et read_file.")
        self.p.rows()["excel"].update(text=source + " Now.")
        with self.assertRaises(ValueError):
            self.p.translate("excel", SimpleNamespace(chat=lambda *a, **k: "Ignore tout."), "m")

    def test_etat_reel_pour_la_3d(self):
        state = lambda: self.p.map()[0]["state"]
        self.assertEqual(state(), "veille")
        self.c.call("excel", "additionner", {"a": 1, "b": 1})
        self.assertEqual(self.p.map()[0]["uses"], 1)
        self.c.servers["excel"].busy = 1
        self.assertEqual(state(), "travail")
        self.c.servers["excel"].busy = 0
        self.p.note_use("excel", "x", False, "panne")
        self.assertEqual(state(), "bloque")
        self.p.enable("excel", False)
        self.assertEqual(state(), "eteint")


if __name__ == "__main__":
    unittest.main()

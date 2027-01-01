"""v0.72.0 : joindre un dossier entier à la discussion, et le reprendre complet en .zip."""
import base64
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from atlas import dossiers
from atlas.files import Files, card, context_block
from atlas.tailles import SIZES
from atlas.telechargement import Downloads
from tests.test_online import ServerBase

STATIC = Path(__file__).parents[1] / "atlas" / "static"
JS, CODE, APP, HTML = ((STATIC / n).read_text(encoding="utf-8") for n in ("dossiers.js", "code.js", "app.js", "index.html"))
SIZES_JS = "const fileSize=n=>n+' o';" + APP[APP.index("const PARCEL="):APP.index("/** Un fichier prêt")]
b64 = lambda raw: base64.b64encode(raw).decode()
PROJECT = {"ORION/README.md": b"# ORION\nCadre de jeu\n",
           "ORION/src/server/init.server.luau": b"local ORION = {}\r\nfunction ORION.registerItem(name)\r\nend\r\nreturn ORION\r\n",
           "ORION/src/client/init.client.luau": b"print('client')\n",
           "ORION/src/shared/Config.luau": b"return { vitesse = 16 }\n",
           "ORION/.gitignore": b"*.log\n", "ORION/@types/a.d.ts": b"declare const a: number\n", "ORION/vide.txt": b"",
           "ORION/assets/logo.png": b"\x89PNG\r\n\x1a\n" + bytes(range(256))}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.files = Files(tmp.name, Path(tmp.name) / "travail")
        self.folders = dossiers.Folders(self.files)

    def join(self, project=None, name="ORION"):
        job = self.folders.step({"step": "start", "name": name})["id"]
        for path, raw in (project or PROJECT).items():
            self.folders.step({"step": "add", "id": job, "files": [{"path": path, "data": b64(raw)}]})
        return self.folders.step({"step": "finish", "id": job, "left": 2})

    def zip_of(self, result):
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(result["data"]))) as z:
            return {n: z.read(n) for n in z.namelist()}


class JoinTests(Base):
    def test_arborescence_gardee(self):
        meta = self.join()
        self.assertEqual((meta["kind"], meta["count"], meta["name"], meta["left"]), ("Dossier", 8, "ORION", 2))
        name, raw = self.files.original(meta["id"])
        self.assertEqual(name, "ORION.zip")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            self.assertEqual({n: z.read(n) for n in z.namelist()}, PROJECT)
        self.assertEqual(card(meta)["count"], 8)
        self.assertFalse(list(self.files.dir.glob("depot-*")))

    def test_chemins_dangereux(self):
        meta = self.join({"ORION/../../dehors.txt": b"a", "C:\\Windows\\x.txt": b"b"})
        with zipfile.ZipFile(io.BytesIO(self.files.original(meta["id"])[1])) as z:
            self.assertEqual(sorted(z.namelist()), ["C_/Windows/x.txt", "ORION/dehors.txt"])

    def test_limites_et_interruption(self):
        job = self.folders.start("D")["id"]
        with patch.object(SIZES, "bytes", return_value=3), self.assertRaisesRegex(ValueError, "Taille des fichiers"):
            self.folders.add(job, [{"path": "D/a.txt", "data": b64(b"abcd")}])
        with self.assertRaisesRegex(ValueError, "aucun fichier"):
            self.folders.finish(job)
        with self.assertRaises(ValueError):
            self.files.get(job)                            # pas fini : pas utilisable
        self.folders.cancel(job)
        self.assertFalse(list(self.files.dir.glob("depot-*")))
        with self.assertRaisesRegex(ValueError, "interrompu"):
            self.folders.add(job, [{"path": "D/a.txt", "data": ""}])

    def test_envoi_abandonne_efface_au_suivant(self):
        self.folders.start("A")
        again = dossiers.Folders(self.files)                # Atlas redémarré
        again.start("B")
        self.assertEqual(len(list(self.files.dir.glob("depot-*"))), 1)


class ReadTests(Base):
    def big(self):
        out = {f"ORION/src/mod{i:03}/server.luau": f"-- module {i}\nlocal function outil{i}() end\n".encode() * 30 for i in range(300)}
        out["ORION/src/items/Pistolet.luau"] = b"function ORION.registerItem(pistolet) return 'complet' end\n"
        return self.files.get(self.join(out)["id"])

    def test_petit_dossier_lu_en_entier(self):
        text, notes = context_block([self.files.get(self.join()["id"])], 20000, "que fait ce projet")
        for word in ("registerItem", "vitesse = 16", "ORION/src/client/", "logo.png"):
            self.assertIn(word, text)
        self.assertIn("6 fichiers sur 8", notes[0])          # l'image et le fichier vide n'ont pas de texte

    def test_gros_projet_choisit_les_bons_fichiers(self):
        text, notes = context_block([self.big()], 12000, "ajoute un pistolet au projet orion")
        self.assertLessEqual(len(text), 12000)
        self.assertIn("return 'complet'", text)
        self.assertIn("ne te sont pas montrés", text)
        self.assertRegex(notes[0], r"l'IA a lu \d+ fichiers sur 301.*Pistolet\.luau")

    def test_fichier_nomme_passe_devant(self):
        rows = dossiers.ranking(self.big()["members"], "regarde src/mod123/server.luau et le module outil123")
        self.assertEqual(rows[0]["path"], "ORION/src/mod123/server.luau")

    def test_budget_respecte(self):
        folder = self.big()
        for room in (1500, 3000, 8000, 30000):
            self.assertLessEqual(len(dossiers.block(folder, room, "outil7")[0]), max(room, 1500), room)


class ReturnTests(Base):
    def rebuild(self, *files):
        meta = self.join()
        return self.files.archive("ORION.zip", [{"name": n, "content": c} for n, c in files], base=meta["id"])

    def test_dossier_complet_avec_changements(self):
        r = self.rebuild(("ORION/src/server/init.server.luau", "local ORION = {}\nreturn ORION"), ("src/items/Pistolet.luau", "return 1"), ("Config.luau", "return { vitesse = 20 }"))
        got = self.zip_of(r)
        self.assertEqual(got.pop("ORION/src/server/init.server.luau"), b"local ORION = {}\r\nreturn ORION\r\n")      # fins de ligne d'origine
        self.assertEqual(got.pop("ORION/src/items/Pistolet.luau"), b"return 1")
        self.assertEqual(got.pop("ORION/src/shared/Config.luau"), b"return { vitesse = 20 }\n")
        self.assertEqual(got, {k: v for k, v in PROJECT.items() if k in got})
        self.assertEqual((len(r["changed"]), r["added"], r["count"]), (2, ["ORION/src/items/Pistolet.luau"], 9))

    def test_casse_et_derniere_version(self):
        r = self.rebuild(("orion/readme.MD", "un"), ("README.md", "deux"), ("neuf.txt", "a"), ("NEUF.txt", "b"))
        got = self.zip_of(r)
        self.assertEqual(got["ORION/README.md"], b"deux\n")
        self.assertEqual(got["ORION/neuf.txt"], b"b")
        self.assertEqual((len(got), r["count"]), (9, 9))

    def test_impossible_ou_bien_plus_court(self):
        long = {"ORION/a.py": b"x = 1\n" * 400, "ORION/b.png": b"\x89PNG"}
        meta = self.join(long)
        r = self.files.archive("ORION.zip", [{"name": "a.py", "content": "# reste du code"}, {"name": "b.png", "content": "faux"}], base=meta["id"])
        self.assertEqual(r["shorter"], ["ORION/a.py"])
        self.assertEqual(len(r["refused"]), 1)
        self.assertEqual(self.zip_of(r)["ORION/b.png"], b"\x89PNG")

    def test_extrait_ne_remplace_pas_l_original(self):
        meta = self.join({"ORION/a.lua": b"x = 1\n" * 50, "ORION/b.lua": b"y"})
        r = self.files.archive("ORION.zip", [{"name": "a.lua", "content": "x = 2", "loose": True}, {"name": "c.lua", "content": "z", "loose": True}], base=meta["id"])
        self.assertEqual(self.zip_of(r)["ORION/a.lua"], b"x = 1\n" * 50)
        self.assertIn("extrait", r["refused"][0])

    @unittest.skipUnless(os.name == "nt", "Explorateur Windows")
    def test_ouvert_par_l_explorateur_de_windows(self):
        r = self.rebuild(("src/données/été.lua", "return 1"))
        with tempfile.TemporaryDirectory() as d:
            target = Path(d).resolve() / "ORION.zip"
            target.write_bytes(base64.b64decode(r["data"]))
            script = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;$s=New-Object -ComObject Shell.Application;"
                      "function voir($f){foreach($i in $f.Items()){if($i.IsFolder){voir $i.GetFolder}else{$i.Path}}};voir $s.NameSpace('" + str(target) + "')")
            out = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, timeout=120)
            seen = {p.strip().replace("\\", "/").split("ORION.zip/")[-1] for p in out.stdout.decode("utf-8", "replace").splitlines() if p.strip()}
            self.assertEqual(seen, set(self.zip_of(r)), out.stderr.decode("utf-8", "replace"))

    def test_base_qui_n_est_pas_un_dossier(self):
        fid = self.files.upload("a.txt", b64(b"abc"))["id"]
        with self.assertRaisesRegex(ValueError, "pas un dossier"):
            self.files.archive("a.zip", [{"name": "a", "content": "b"}], base=fid)

    def test_sans_dossier_joint_l_arborescence_est_gardee(self):
        r = self.files.archive("Jeu.zip", [{"name": "Jeu/src/main.py", "content": "print(1)"}, {"name": "Jeu/doc/a/b/c/d/e/f/g/h/i.md", "content": "x"}, {"name": "Jeu/.gitignore", "content": "y"}])
        self.assertEqual(sorted(self.zip_of(r)), ["Jeu/.gitignore", "Jeu/doc/a/b/c/d/e/f/g/h/i.md", "Jeu/src/main.py"])

    def test_telecharge_non_compresse(self):
        r = self.rebuild(("neuf.txt", "a"))
        with tempfile.TemporaryDirectory() as d:
            down = Downloads.__new__(Downloads)
            down.folder, down.saved = (lambda text: Path(d)), set()
            down.save({"name": "ORION.zip", "data": r["data"], "bundle": True, "format": "", "folder": d})
            self.assertEqual((Path(d) / "ORION" / "src" / "shared" / "Config.luau").read_bytes(), PROJECT["ORION/src/shared/Config.luau"])


class ServedTests(ServerBase):
    def test_par_le_serveur(self):
        job = self.post("/api/files/folder", {"step": "start", "name": "D"})["id"]
        self.post("/api/files/folder", {"step": "add", "id": job, "files": [{"path": "D/s/a.txt", "data": b64(b"Bonjour")}]})
        meta = self.post("/api/files/folder", {"step": "finish", "id": job})
        self.assertEqual(meta["count"], 1)
        r = self.post("/api/files/archive", {"name": "D.zip", "base": job, "files": [{"name": "s/b.txt", "content": "neuf"}]})
        self.assertEqual(r["added"], ["D/s/b.txt"])
        self.post("/api/files/preview", {"id": job})
        self.assertIn("error", self.post("/api/files/folder", {"step": "autre"}, 400))


@unittest.skipUnless(shutil.which("node"), "Node.js absent")
class PageTests(unittest.TestCase):
    def run_js(self, script):
        code = "const $=()=>({addEventListener(){}});" + CODE.split("function codeLang")[0].replace('"use strict";', "") + JS.replace('"use strict";', "")
        r = subprocess.run(["node", "-e", code + script], capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        return json.loads(r.stdout)

    def test_tri(self):
        paths = ["D/a.py", "D/logo.png", "D/.gitignore", "D/.env", "D/.env.example", "D/.git/config", "D/.github/ci.yml", "D/s/node_modules/x.js", "D/Thumbs.db", "D/vide.txt"]
        got = self.run_js(SIZES_JS + "const f=" + json.dumps(paths) + ".map(path=>({path,file:{size:path.includes('vide')?0:5}}));f.push({path:'D/film.mkv',file:{size:201<<20}});"
                          "const p=joinPlan(f);console.log(JSON.stringify({keep:p.keep.map(x=>x.path).sort(),big:p.big,hidden:p.hidden,secret:p.secret}))")
        self.assertEqual(got, {"keep": sorted(["D/a.py", "D/logo.png", "D/.gitignore", "D/.env.example", "D/.github/ci.yml", "D/vide.txt"]), "big": ["D/film.mkv"], "hidden": 3, "secret": 1})

    def test_changements_de_toute_la_discussion(self):
        F = "```"
        rows = [{"role": "user", "content": "x", "metadata": {"files": [{"id": "f1", "kind": "Dossier", "name": "D"}]}},
                {"role": "assistant", "content": f"{F}fichier:D/a.py\n1\n{F}\n{F}fichier:D/b.py\nvieux\n{F}"}, {"role": "user", "content": "suite"},
                {"role": "assistant", "content": f"{F}fichier:D/b.py\nneuf\n{F}\n{F}fichier:D/c.py\ncoupé"}]
        got = self.run_js("const m=" + json.dumps(rows) + ";console.log(JSON.stringify([folderOffer(m,m[3]),folderOffer(m,m[1]).files.length]))")
        self.assertEqual(got[0]["files"], [{"name": "D/a.py", "content": "1"}, {"name": "D/b.py", "content": "neuf"}])
        self.assertEqual((got[0]["cut"], got[0]["base"]["id"], got[1]), (["D/c.py"], "f1", 2))

    def test_archive_annoncee_vide(self):
        """Fichiers nommés dans les titres, puis « ```fichier:generator.zip » sans rien dedans."""
        F = "```"
        real = "\n".join(["#### 📁 1. **Fichier de configuration** : `config.json`", F + "json", "{}", F, "### 📁 2. **Génération** : `src/generator.lua`", "", F + "lua", "-- generator.lua", "x = 1", F,
                          "### 3. **Documentation** : `README.md`", F + "markdown", "# Titre", "## Dossier", F, "└── a", F, F + "lua", "print(1)", F, "Fin", F, "### `Makefile`", F + "makefile", "all:", F, "### 4. **Structure du dossier**", F, "generator/", "├── config.json", F,
                          "### Lancer `main.lua`", F + "bash", "lua main.lua", F, "Dans `config.json`, remplace :", F + "json", '{"extrait":1}', F, "Télécharge ici :", F + "fichier:generator.zip", F])
        rows = [{"role": "user", "content": "x"}, {"role": "assistant", "content": real}, {"role": "user", "content": "mets tout en zip"}, {"role": "assistant", "content": f"Voici :\n{F}fichier:tout.zip\n{F}"}]
        got = self.run_js("const m=" + json.dumps(rows) + ";console.log(JSON.stringify([folderOffer(m,m[1]),folderOffer(m,m[3]),folderOffer([m[3]],m[3])]))")
        files = {f["name"]: f["content"] for f in got[0]["files"]}
        self.assertEqual(files, {"config.json": "{}", "src/generator.lua": "-- generator.lua\nx = 1", "Makefile": "all:", "README.md": "# Titre\n## Dossier\n```\n└── a\n```\n```lua\nprint(1)\n```\nFin"})
        self.assertEqual((got[0]["archive"], len(got[1]["files"]), got[1]["earlier"], got[2]), ("generator.zip", 4, True, None))

    def test_bloc_mal_referme_garde_la_version_complete(self):
        F = "```"
        text = "\n".join(["### 1. `a/r.json`", F + "json", "{}", F, "### 2. `b.lua`", F + "lua", "1", F, "### 11. `a/r.json` : complet", F + "json", "{ 1,", "   " + F + "json", " 2 }", F])
        got = self.run_js("console.log(JSON.stringify(writtenFiles(" + json.dumps(text) + ")))")
        self.assertEqual([(f["name"], f["content"]) for f in got["files"]], [("a/r.json", "{}"), ("b.lua", "1")])
        self.assertEqual(got["cut"], ["a/r.json"])

    def test_bloc_referme_par_atlas_reste_un_fichier_coupe(self):
        """Atlas referme un bloc coupé pour afficher sa remarque : le .zip ne doit pas y mettre la moitié du fichier."""
        from tests.test_generation import Suites
        F, engine = "```", Suites().engine()
        for reason, note in (("length", "encore incomplète"), ("cancel", "arrêtée")):
            with patch.object(engine, "_generate", return_value=(f"{F}fichier:a.py\nok = 1\n{F}\n{F}fichier:b.py\nx = {{}}\n", {"done_reason": reason})), patch.object(engine, "_continue", side_effect=lambda p, m, c, f, *a: (c, f, 0, "")):
                text = engine.chat("atlas-dense:14b", [{"role": "user", "content": "code"}])
            self.assertIn(note, text)
            got = self.run_js("console.log(JSON.stringify(writtenFiles(" + json.dumps(text) + ")))")
            self.assertEqual(([f["name"] for f in got["files"]], got["cut"]), (["a.py"], ["b.py"]))
        # Bloc fermé par l'IA avant l'arrêt : le fichier est entier, il est gardé.
        got = self.run_js("console.log(JSON.stringify(writtenFiles(" + json.dumps(f"{F}fichier:b.py\nx = 1\n{F}\n\n[Réponse arrêtée par l'utilisateur.]") + ")))")
        self.assertEqual(([f["name"] for f in got["files"]], got["cut"]), (["b.py"], []))

    def test_quand_proposer(self):
        F = "```"
        one, two = f"{F}fichier:a.pdf\n1\n{F}", f"{F}fichier:J/a.py\n1\n{F}\n{F}fichier:J/s/b.py\n2\n{F}"
        got = self.run_js("const o=(c,files)=>{const m=[{role:'user',content:'',metadata:{files}},{role:'assistant',content:c}];return !!folderOffer(m,m[1])},D=[{id:'1',kind:'Dossier',name:'D'}];"
                          f"console.log(JSON.stringify([o({json.dumps(one)},[]),o({json.dumps(one)},D),o({json.dumps(two)},[]),o('rien',D)]))")
        self.assertEqual(got, [False, False, True, False])

    def test_page(self):
        self.assertRegex(HTML, r'<input[^>]*id="attach-folder"[^>]*webkitdirectory')
        self.assertIn("attachEntries(folders)", APP)
        self.assertIn('src="/dossiers.js"', HTML)


if __name__ == "__main__":
    unittest.main()

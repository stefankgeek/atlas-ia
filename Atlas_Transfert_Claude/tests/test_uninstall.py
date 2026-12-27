"""v0.23.0 : désinstallation complète. Tout se passe dans des dossiers temporaires : aucun vrai logiciel n'est touché."""
import hashlib
import io
import json
import shutil
import subprocess
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from atlas import mesdonnees as md
from atlas import uninstall as un
from atlas.setup_auto import INSTALLED, forget_installed, record_installed
from tests.test_online import ServerBase

SHA = "sha256:" + "a" * 64
SHB = "sha256:" + "b" * 64


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.tmp.name)
        for p in (patch.dict(os.environ, {"OLLAMA_MODELS": str(self.root / "ollama"), "HF_HOME": str(self.root / "hf")}),
                  patch.object(un, "close_atlas", return_value=True), patch.object(un, "programs", return_value=[]),
                  patch.object(un, "_shortcuts"), patch("atlas.ollama.executable", return_value=None),
                  patch("atlas.windows_setup.docker_desktop", return_value=None), patch("atlas.windows_setup.wsl_ready", return_value=None),
                  patch.object(un, "docker_view", return_value={"answers": False, "exe": "", "images": {}, "foreign": 0})):
            p.start()
            self.addCleanup(p.stop)
        os.environ.pop("ATLAS_WORKSPACE", None)
        self.addCleanup(self.tmp.cleanup)
        self.places = self.pc("pc")
        self.out = self.root / "cle usb"
        self.out.mkdir()

    def pc(self, name):
        """Un PC avec Atlas tout neuf : son vrai serveur a créé la base et les dossiers."""
        home = self.root / name
        places = md.Places(app=home / "app", home=home, local=home / "local")
        places.app.mkdir(parents=True)
        from atlas.server import State
        with patch("atlas.ollama.hardware", return_value={"ram": 16, "gpu": [], "recommended": "x"}):
            State(places.data).close()
        return places

    def fill(self, places=None):
        p = places or self.places
        c = md._connect(p.data / md.DB)
        with c:
            c.execute("INSERT INTO projects(id,name,description,instructions,settings,memory,memory_at,pinned,archived,created,updated) VALUES(3,'Jeu','','','{}','',0,0,0,1,1)")
            c.execute("INSERT INTO chats(id,title,updated,project) VALUES(7,'Recette/secrète ?',1,3)")
            c.execute("INSERT INTO messages(chat,role,content) VALUES(7,'user','phrase-privée-chat')")
            c.execute("INSERT INTO notes(id,title,text,kind,updated) VALUES(5,'Note','phrase-privée-note','doc',1)")
            c.execute("INSERT INTO pieces(id,note,text) VALUES(9,5,'phrase-privée-note')")
            c.execute("INSERT INTO personal_facts(text,created,updated) VALUES('aime le café',1,1)")
        c.close()
        files = {"projets/a/source/main.py": "print(1)", "neuronal/versions/v1/adapter/poids.bin": "poids", "neuronal/bases/qwen/model.bin": "lourd",
                 "neuronal/bases/native/m.bin": "natif", "skills/mien/SKILL.md": "s", "online.json": "{}", "voix/kokoro/m.onnx": "voix",
                 "voix/ma-voix.wav": "moi", "serveur.log": "x", "cache/bibliotheques/x": "x", "_backups/projets/z.zip": "z", "futur.json": "{}"}
        for rel, text in files.items():
            f = p.data / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
        (p.app / ".env").write_text("GROQ_API_KEY=secret-1\n", encoding="utf-8")
        (p.app / "_backups").mkdir(exist_ok=True)
        (p.app / "_backups" / "v.zip").write_text("v")
        (p.documents / "sous").mkdir(parents=True)
        (p.documents / "sous" / "lettre.txt").write_text("bonjour")
        p.webview.mkdir(parents=True)
        (p.webview / "cache").write_text("x")

    def plan(self, default="garder", items=(), **data):
        return {"data": {k: data.get(k, default) for k in md.IDS}, "items": list(items), "destination": str(self.out)}

    def rows(self, places, table):
        c = md._connect(places.data / md.DB)
        try:
            return c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        finally:
            c.close()


class DonneesTests(Base):
    def test_chaque_table_a_un_type(self):
        """Une table ajoutée plus tard doit être rangée dans TABLES, sinon elle partirait avec les réglages."""
        c = md._connect(self.places.data / md.DB)
        tables = md._tables(c)
        numbered = {t for t in tables if md.owner(t) and "id" in [r[1] for r in c.execute(f"PRAGMA table_info({t})") if r[2].upper() == "INTEGER" and r[5]]}
        c.close()
        known = {t for names in md.TABLES.values() for t in names} | md.INTERNAL
        self.assertEqual({t for t in tables if not t.startswith("pieces_fts")} - known, set())
        self.assertEqual(numbered, md.NUMBERED)

    def test_inventaire(self):
        self.fill()
        rows = {r["id"]: r for r in md.inventory(self.places)}
        self.assertEqual(tuple(rows), md.IDS)
        self.assertFalse(any(r["empty"] for r in rows.values()))
        self.assertIn("1 conversation", rows["discussions"]["detail"])

    def test_suppression_par_type(self):
        self.fill()
        self.assertEqual(md.delete(self.places, {"projets", "souvenirs"}, lambda t: None), [])
        self.assertEqual((self.rows(self.places, "chats"), self.rows(self.places, "projects"), self.rows(self.places, "notes")), (1, 0, 0))
        self.assertFalse((self.places.data / "projets").exists())
        self.assertTrue((self.places.data / "neuronal/versions/v1/adapter/poids.bin").is_file())
        raw = (self.places.data / md.DB).read_bytes()
        self.assertNotIn("phrase-privée-note".encode(), raw)            # vraiment effacé du fichier
        self.assertIn("phrase-privée-chat".encode(), raw)
        self.assertFalse((self.places.data / (md.DB + "-wal")).exists() and (self.places.data / (md.DB + "-wal")).stat().st_size)

    def test_liens_jamais_suivis(self):
        self.fill()
        elsewhere = self.root / "photos"
        elsewhere.mkdir()
        (elsewhere / "vacances.jpg").write_text("x")
        try:
            (self.places.data / "projets" / "lien").symlink_to(elsewhere, target_is_directory=True)
        except OSError:
            self.skipTest("liens symboliques interdits sur ce PC")
        folder = md.export(self.places, ["projets"], self.out, lambda t: None)
        self.assertFalse(list(folder.rglob("vacances.jpg")))
        md.delete(self.places, set(md.IDS), lambda t: None)
        self.assertTrue((elsewhere / "vacances.jpg").is_file())

    def test_espace_de_travail_choisi_par_la_personne(self):
        """ATLAS_WORKSPACE peut être n'importe quel dossier à elle : jamais proposé, jamais supprimé."""
        self.fill()
        self.places.custom_workspace = "D:/Travail"
        md.delete(self.places, set(md.IDS), lambda t: None)
        self.assertTrue((self.places.documents / "sous/lettre.txt").is_file())


class ExportTests(Base):
    def test_export_puis_reprise_sur_un_autre_pc(self):
        self.fill()
        folder = md.export(self.places, md.IDS, self.out, lambda t: None)
        self.assertTrue((self.places.data / md.DB).is_file())          # exporter ne supprime rien
        self.assertIn("phrase-privée-chat", next((folder / "a-lire/discussions").iterdir()).read_text(encoding="utf-8"))
        self.assertIn("clés", (folder / "LISEZ-MOI.txt").read_text(encoding="utf-8"))
        self.assertFalse(list(folder.rglob("model.bin")))               # poids téléchargeables : pas dans l'export
        self.assertTrue(list(folder.rglob("m.bin")))                    # modèle créé ici : si
        other = self.pc("neuf")
        c = md._connect(other.data / md.DB)
        with c:
            c.execute("INSERT INTO chats(id,title,updated) VALUES(7,'Déjà là',1)")
            c.execute("INSERT INTO messages(chat,role,content) VALUES(7,'user','ici')")
        c.close()
        (other.app / ".env").write_text("GROQ_API_KEY=\nATLAS_UPDATE_AUTO=0\n", encoding="utf-8")
        (other.data / "online.json").write_text('{"neuf":1}', encoding="utf-8")
        self.assertTrue(md.plan_restore(other, folder)["restart"])
        self.assertTrue(md.resume(other, lambda t: None)["ok"])
        c = md._connect(other.data / md.DB)
        rows = c.execute("SELECT c.title,m.content,p.name FROM chats c JOIN messages m ON m.chat=c.id LEFT JOIN projects p ON p.id=c.project ORDER BY c.id").fetchall()
        found = c.execute("SELECT COUNT(*) FROM pieces_fts WHERE pieces_fts MATCH 'phrase'").fetchone()[0]
        self.assertEqual(c.execute("PRAGMA foreign_key_check").fetchall(), [])
        c.close()
        self.assertEqual(rows, [("Déjà là", "ici", None), ("Recette/secrète ?", "phrase-privée-chat", "Jeu")])
        self.assertEqual(found, 1)
        self.assertIn("secret-1", (other.app / ".env").read_text(encoding="utf-8"))
        self.assertIn("ATLAS_UPDATE_AUTO=0", (other.app / ".env").read_text(encoding="utf-8"))
        self.assertEqual((other.documents / "sous/lettre.txt").read_text(), "bonjour")
        self.assertTrue(any("neuf" in p.read_text() for p in (other.data / "_backups").rglob("online.json")))
        self.assertTrue(md.take_result(other)["ok"])
        self.assertIsNone(md.take_result(other))
        with self.assertRaisesRegex(ValueError, "déjà été repris"):
            md.plan_restore(other, folder)
        from atlas.server import State                                  # Atlas s'ouvre avec les données reprises
        with patch("atlas.ollama.hardware", return_value={"ram": 16, "gpu": [], "recommended": "x"}):
            s = State(other.data)
        try:
            self.assertEqual(len(s.memory.list_chats()), 2)
        finally:
            s.close()

    def test_export_partiel(self):
        self.fill()
        folder = md.export(self.places, ["souvenirs"], self.out, lambda t: None)
        raw = (folder / "base.sqlite3").read_bytes()
        self.assertIn("phrase-privée-note".encode(), raw)
        self.assertNotIn("phrase-privée-chat".encode(), raw)            # rien d'autre ne sort
        self.assertFalse(list(folder.rglob(".env")))

    def test_echec_d_export_ne_laisse_rien(self):
        self.fill()
        with patch.object(md, "_copy", side_effect=OSError("disque plein")), self.assertRaises(OSError):
            md.export(self.places, ["projets"], self.out, lambda t: None)
        self.assertEqual(list(self.out.iterdir()), [])
        for bad in ("", "relatif", str(self.root / "absent"), str(self.places.data), str(self.places.documents)):
            with self.subTest(bad), self.assertRaises(ValueError):
                md.export(self.places, ["projets"], bad, lambda t: None)

    def test_export_abime_ou_piege(self):
        self.fill()
        folder = md.export(self.places, ["projets", "skills"], self.out, lambda t: None)
        manifest = json.loads((folder / md.MANIFEST).read_text(encoding="utf-8"))
        for rel in ("donnees/../../x", "programme/atlas/server.py", "autre/x", "donnees\\x", "C:/x"):
            with self.subTest(rel):
                (folder / md.MANIFEST).write_text(json.dumps({**manifest, "files": {rel: "0"}}), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Export refusé"):
                    md.read_export(folder)
        (folder / md.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
        next(folder.rglob("main.py")).write_text("autre")
        with self.assertRaisesRegex(ValueError, "abîmé"):
            md.plan_restore(self.places, folder)
        with self.assertRaisesRegex(ValueError, "pas un export"):
            md.read_export(self.root)

    def test_reprise_impossible_n_empeche_pas_atlas(self):
        md._save(self.places.data / md.PENDING, {"folder": str(self.root / "debranche")})
        self.assertFalse(md.resume(self.places, lambda t: None)["ok"])
        self.assertIsNone(md.resume(self.places, lambda t: None))


class VersionTests(unittest.TestCase):
    def test_meme_version_partout(self):
        import atlas
        from atlas import evolutive
        page = (Path(atlas.__file__).parent / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn("· v" + atlas.__version__ + "<", page, "version sous le logo")
        self.assertEqual(evolutive.__version__, atlas.__version__)


class PlanTests(Base):
    def model(self, name, *digests):
        p = self.root / "ollama/manifests/registry.ollama.ai/library" / name.replace(":", "/")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"layers": [{"digest": d, "size": 1000} for d in digests]}))
        for d in digests:
            b = self.root / "ollama/blobs" / d.replace(":", "-")
            b.parent.mkdir(exist_ok=True)
            b.write_text("x")

    def model_v2(self, name, *digests, liste=False):
        """Fiche rangée comme le font les versions récentes d'Ollama : un lien, dans manifests-v2, vers un fichier de blobs."""
        blobs = self.root / "ollama/blobs"
        blobs.mkdir(parents=True, exist_ok=True)

        def store(data):
            raw = json.dumps(data).encode()
            digest = hashlib.sha256(raw).hexdigest()
            (blobs / ("sha256-" + digest)).write_bytes(raw)
            return digest
        for d in digests:
            (blobs / d.replace(":", "-")).write_text("x")
        digest = store({"layers": [{"digest": d, "size": 1000} for d in digests]})
        if liste:
            digest = store({"manifests": [{"digest": "sha256:" + digest, "runner": "ggml"}]})
        p = self.root / "ollama/manifests-v2/ollama.com/library" / name.replace(":", "/")
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            p.symlink_to(blobs / ("sha256-" + digest))
        except OSError:                                     # Windows sans droit de créer un lien
            shutil.copyfile(blobs / ("sha256-" + digest), p)
        return p

    def test_fiches_recentes_d_ollama(self):
        self.model("qwen3:8b", SHA)
        self.model_v2("qwen3:8b", SHA)
        self.model_v2("perso:latest", SHA, SHB, liste=True)
        rows = {m["name"]: m for m in un.ollama_models()}
        self.assertEqual(sorted(rows), ["perso:latest", "qwen3:8b"])
        self.assertEqual(len(rows["qwen3:8b"]["files"]), 2)
        self.assertEqual(rows["perso:latest"]["bytes"], 2000)
        self.assertTrue(all(m["readable"] for m in rows.values()))
        with patch("atlas.ollama.executable", return_value=None):
            self.assertEqual(un.remove_models(["qwen3:8b"], self.places, lambda t: None), [])
        self.assertTrue((self.root / "ollama/blobs" / SHA.replace(":", "-")).exists(), "encore utilisé par perso")
        with patch("atlas.ollama.executable", return_value=None):
            un.remove_models(["perso:latest"], self.places, lambda t: None)
        self.assertEqual([p.name for p in (self.root / "ollama/blobs").iterdir()], [])

    def test_fiche_illisible_protege_les_fichiers(self):
        self.model("qwen3:8b", SHA)
        p = self.model_v2("perso:latest", SHB)
        p.unlink()
        p.write_text("illisible")
        self.assertIn("perso:latest", [m["name"] for m in un.ollama_models()])
        with patch("atlas.ollama.executable", return_value=None):
            un.remove_models(["qwen3:8b"], self.places, lambda t: None)
        self.assertTrue((self.root / "ollama/blobs" / SHA.replace(":", "-")).exists())

    def test_rien_d_inconnu_n_est_coche(self):
        self.model("qwen3:8b", SHA)
        self.model("atlas-dense:8b", SHA)
        self.model("mistral:7b", SHB)
        record_installed(self.places.data, "modeles", item="qwen3:8b")
        record_installed(self.places.data, "ollama", "winget")
        with patch("atlas.ollama.executable", return_value=str(self.root / "ollama.exe")), \
                patch.object(un, "programs", return_value=[{"name": "Ollama version 1", "quiet": "x /S", "uninstall": "", "folder": "", "user": True}]):
            rows = {r["id"]: r for r in un.items(self.places)}
        self.assertTrue(rows["modele:qwen3:8b"]["checked"] and rows["modele:atlas-dense:8b"]["checked"])
        self.assertIn("Partage son fichier avec", rows["modele:qwen3:8b"]["text"])
        self.assertFalse(rows["modele:mistral:7b"]["checked"])
        self.assertIn("mistral:7b", rows["logiciel:ollama"]["warning"])      # installé par Atlas, mais utilisé par autre chose
        self.assertFalse(rows["logiciel:ollama"]["checked"])
        self.assertEqual(set(un.default_plan(self.places, list(rows.values()))["data"].values()), {"garder"})
        forget_installed(self.places.data, "modeles", "qwen3:8b")
        self.assertEqual(json.loads((self.places.data / INSTALLED).read_text(encoding="utf-8"))["modeles"], [])

    def test_docker_et_wsl(self):
        record_installed(self.places.data, "docker", "winget")
        desktop = self.root / "Docker/Docker Desktop.exe"
        desktop.parent.mkdir()
        (desktop.parent / "Docker Desktop Installer.exe").write_text("x")
        view = {"answers": True, "exe": "docker", "images": {"python:3.12-slim": "150MB"}, "foreign": 0}
        with patch.object(un, "WINDOWS", True), patch("atlas.windows_setup.docker_desktop", return_value=desktop), \
                patch("atlas.windows_setup.wsl_ready", return_value=True), patch.object(un, "wsl_distributions", return_value=["Ubuntu"]):
            for change, checked in (({}, True), ({"foreign": 2}, False), ({"answers": False}, False)):
                with self.subTest(change), patch.object(un, "docker_view", return_value={**view, **change}):
                    rows = {r["id"]: r for r in un.items(self.places)}
                    self.assertEqual(rows["logiciel:docker"]["checked"], checked)
                    self.assertIn("Ubuntu", rows["logiciel:wsl"]["warning"])
                    self.assertFalse(rows["image:python:3.12-slim"]["checked"])       # image pas notée par Atlas
        self.assertTrue(un.problems({"data": {}, "items": ["logiciel:wsl"]}, list(rows.values())))
        self.assertFalse(un.problems({"data": {}, "items": ["logiciel:wsl", "logiciel:docker"]}, list(rows.values())))
        script = un.admin_script("C:\\D'x\\Installer.exe", True)
        self.assertIn("'C:\\D''x\\Installer.exe'", script)
        self.assertIn("wsl.exe --uninstall", script)

    def test_ia_de_vision_reconnue(self):
        self.model("qwen3-vl:4b-instruct", SHA)
        row = lambda: {r["id"]: r for r in un.items(self.places)}["modele:qwen3-vl:4b-instruct"]
        self.assertFalse(row()["checked"])                                       # mise par un autre programme : à la personne de voir
        record_installed(self.places.data, "modeles", item="qwen3-vl:4b-instruct")
        self.assertTrue(row()["checked"])
        self.assertIn("IA de vision", row()["label"])
        self.assertEqual(row()["text"], "Téléchargé par Atlas.")

    def test_fichiers_d_origine(self):
        folder = self.root / "IA"
        mine, other = folder / "bartowski/x/x.gguf", folder / "a-moi.txt"
        mine.parent.mkdir(parents=True)
        mine.write_text("poids")
        other.write_text("à garder")
        self.places.data.mkdir(parents=True, exist_ok=True)
        (self.places.data / "originaux_ia.json").write_text(json.dumps({"folder": str(folder), "files": {"x:1": [{"path": str(mine), "digest": SHA}]}}), encoding="utf-8")
        row = {r["id"]: r for r in un.items(self.places)}["origine:x:1"]
        self.assertFalse(row["checked"])                                     # montré, jamais coché d'office
        self.assertIn(str(mine.parent), row["text"])
        self.assertFalse(un.remove_originals("x:1", self.places))
        self.assertEqual([p.name for p in folder.iterdir()], ["a-moi.txt"])

    def test_tailscale(self):
        guid = "{0F64E7F4-4BB8-4F09-821D-A23B1003FDAA}"
        self.assertEqual(un.msi_code({"quiet": "", "uninstall": "MsiExec.exe /X" + guid}), guid)
        self.assertEqual(un.msi_code({"quiet": "", "uninstall": r"C:\x\uninstall.exe"}), "")
        calls = []
        self.places.data.mkdir(parents=True, exist_ok=True)
        file = self.places.data / "telephone.json"
        with patch("atlas.telephone.tailscale", return_value="tailscale.exe"), \
                patch("atlas.telephone.subprocess.Popen", side_effect=lambda cmd, **k: calls.append(cmd[1:]) or SimpleNamespace(stdout=io.BytesIO(), stderr=io.BytesIO(), poll=lambda: 0, returncode=0)):
            self.assertEqual(un.close_phone(self.places, lambda t: None), [])
            self.assertEqual(calls, [])                                      # jamais activé : rien à refermer
            file.write_text(json.dumps({"on": True, "host": "pc.x.ts.net", "devices": []}))
            self.assertEqual(un.close_phone(self.places, lambda t: None), [])
        self.assertEqual(calls, [["serve", "--https=8443", "off"]])

    def test_chemins_des_autres_pc(self):
        """Seuls les chemins posés par Atlas sont retirés de Tailscale."""
        calls = []

        def run(args):
            calls.append(args)
            return json.dumps({"TCP": {"47815": {"TCPForward": "127.0.0.1:47815"}, "47814": {"TCPForward": "127.0.0.1:22"}}}) if args[1] == "status" else ""
        with patch("atlas.telephone.tailscale", return_value="tailscale.exe"), patch("atlas.telephone.command", run):
            self.assertEqual(un.close_bell(self.places, lambda t: None), [])
        self.assertEqual([c for c in calls if c[-1] == "off"], [["serve", "--tcp=47815", "off"]])

    def test_modeles_sans_moteur(self):
        """Ollama déjà parti : les fichiers du modèle choisi sont effacés, pas ceux qu'un autre modèle utilise."""
        self.model("a:1", SHA, SHB)
        self.model("b:1", SHB)
        with patch("atlas.ollama.port_busy", return_value=False):
            self.assertEqual(un.remove_models(["a:1"], self.places, lambda t: None), [])
        self.assertEqual([m["name"] for m in un.ollama_models()], ["b:1"])
        self.assertEqual([p.name for p in (self.root / "ollama/blobs").iterdir()], [SHB.replace(":", "-")])


class ExecutionTests(Base):
    def test_tout_garder(self):
        self.fill()
        record_installed(self.places.data, "docker", "winget")
        report = un.execute(self.plan(), self.places, lambda t: None)
        self.assertEqual((report["left"], report["env"], report["backups"], report["python"]), ([], True, True, ""))
        self.assertEqual(self.rows(self.places, "chats"), 1)
        for rel in ("futur.json", "online.json", "neuronal/bases/qwen/model.bin", "voix/kokoro/m.onnx", INSTALLED):
            self.assertTrue((self.places.data / rel).is_file(), rel)
        for rel in ("serveur.log", "cache"):
            self.assertFalse((self.places.data / rel).exists(), rel)
        self.assertFalse(self.places.webview.exists())

    def test_tout_supprimer(self):
        self.fill()
        (self.places.data / "projets/a/source/main.py").chmod(0o400)     # fichier en lecture seule, comme ceux de Git
        report = un.execute(self.plan("supprimer", ["voix:kokoro", "base:qwen"]), self.places, lambda t: None)
        self.assertEqual((report["left"], report["env"], report["backups"]), ([], False, False))
        self.assertFalse(self.places.data.exists())
        self.assertFalse(self.places.documents.exists())
        self.assertFalse((self.places.app / ".env").exists())

    def test_modele_garde_malgre_tout_supprimer(self):
        self.fill()
        un.execute(self.plan("supprimer"), self.places, lambda t: None)
        self.assertEqual(sorted(p.relative_to(self.places.data).as_posix() for p in md.walk(self.places.data)),
                         ["neuronal/bases/qwen/model.bin", "voix/kokoro/m.onnx"])

    def test_sans_export_valable_rien_ne_part(self):
        self.fill()
        plan = self.plan("exporter")
        for export in ("", str(self.out)):
            with self.subTest(export), self.assertRaises(ValueError):
                un.execute({**plan, "export": export}, self.places, lambda t: None)
        folder = md.export(self.places, ["skills"], self.out, lambda t: None)
        with self.assertRaisesRegex(ValueError, "ne contient pas"):
            un.execute({**plan, "export": str(folder)}, self.places, lambda t: None)
        self.assertEqual(self.rows(self.places, "chats"), 1)
        self.assertTrue((self.places.app / ".env").is_file())

    def test_logiciel_inconnu_refuse(self):
        with self.assertRaisesRegex(ValueError, "n'est plus sur ce PC"):
            un.execute(self.plan(items=["logiciel:autre"]), self.places, lambda t: None)

    def test_fichier_resultat(self):
        with patch.dict(os.environ, {"LOCALAPPDATA": r"C:\Users\Zoé\AppData\Local"}):
            un.write_result(self.root / "r.ini", {"env": True, "backups": False, "python": r'"c:\users\zoé\AppData\Local\Package Cache\p.exe" /uninstall /quiet'})
        text = (self.root / "r.ini").read_text(encoding="utf-8")
        self.assertIn('env=1\nsauvegardes=0\npython="%LOCALAPPDATA%\\Package Cache\\p.exe" /uninstall /quiet', text)

    def test_ligne_de_commande(self):
        self.assertEqual(un.main(["executer", "--plan", str(self.root / "absent.json"), "--silencieux"]), 1)
        self.assertEqual(un.main(["choisir", "--plan", str(self.root / "p.json"), "--silencieux"]), un.NO_UI)


class ServeurTests(ServerBase):
    def test_reprise(self):
        home = self.root / "maison"
        (home / "Documents").mkdir(parents=True)
        source = md.Places(app=home / "app", home=home, local=home / "local")
        with self.state.memory.connect() as c:
            c.execute("INSERT INTO chats(title,updated) VALUES('a',1)")
        source.data = self.state.path
        folder = md.export(source, ["discussions"], home / "Documents", lambda t: None)
        with patch("pathlib.Path.home", return_value=home):
            found = md.find_exports(md.Places(data=self.state.path))
            self.assertEqual([x["folder"] for x in found], [str(folder)])
            self.post("/api/mesdonnees/reprendre", {"folder": str(folder)}, 400)            # sans accord
            self.post("/api/mesdonnees/reprendre", {"folder": str(home), "confirm": True}, 400)
            self.assertTrue(self.post("/api/mesdonnees/reprendre", {"folder": str(folder), "confirm": True})["restart"])
        self.assertTrue((self.state.path / md.PENDING).is_file())


if __name__ == "__main__":
    unittest.main()

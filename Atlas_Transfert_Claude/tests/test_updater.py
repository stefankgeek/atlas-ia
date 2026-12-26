"""Tests de la mise à jour GitHub (atlas/updater.py), sans accès réseau."""
import hashlib
import http.client
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from atlas import updater as u


def make_release(tag, pre=False, draft=False, with_sums=True):
    assets = [{"name": f"atlas_{tag}.zip", "url": "https://api.github.com/x/zip"}]
    if with_sums:
        assets.append({"name": u.SUMS_NAME, "url": "https://api.github.com/x/sums"})
    return {"tag_name": tag, "prerelease": pre, "draft": draft, "assets": assets, "body": "notes"}


def make_app(root, version, extra=None):
    (root / "atlas").mkdir(parents=True)
    (root / "atlas" / "__init__.py").write_text(f'__version__="{version}"\n', encoding="utf-8")
    (root / "requirements.txt").write_text("psutil\n", encoding="utf-8")
    for name, text in (extra or {}).items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def zip_dir(src, dest):
    with zipfile.ZipFile(dest, "w") as z:
        for p in Path(src).rglob("*"):
            if p.is_file():
                z.write(p, p.relative_to(src).as_posix())
    return dest


class VersionTests(unittest.TestCase):
    def test_order(self):
        self.assertTrue(u.is_newer("0.8.1", "0.8.0"))
        self.assertTrue(u.is_newer("v0.9.0-exp", "0.8.9"))
        self.assertTrue(u.is_newer("0.8.0", "0.8.0-exp"))
        self.assertFalse(u.is_newer("0.8.0-exp", "0.8.0"))
        self.assertFalse(u.is_newer("0.8.0-exp", "0.8.0-exp"))
        self.assertTrue(u.is_newer("0.10.0", "0.9.0"))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            u.parse_version("latest")


class PickTests(unittest.TestCase):
    def test_channel_auto_follows_current(self):
        rels = [make_release("v0.8.1"), make_release("v0.9.0-exp", pre=True)]
        self.assertEqual(u.pick_release(rels, "0.8.0-exp")["version"], "0.9.0-exp")
        self.assertEqual(u.pick_release(rels, "0.8.0")["version"], "0.8.1")
        self.assertEqual(u.pick_release(rels, "0.8.0", "exp")["version"], "0.9.0-exp")

    def test_skip_draft_and_unsigned(self):
        rels = [make_release("v1.0.0", draft=True), make_release("v0.9.0", with_sums=False),
                make_release("v0.8.5")]
        self.assertEqual(u.pick_release(rels, "0.8.0")["version"], "0.8.5")
        self.assertIsNone(u.pick_release([make_release("nimporte")], "0.8.0"))

    def test_check_not_newer(self):
        cfg = {"token": "", "repo": "a/b", "canal": "auto", "actif": True}
        with patch.object(u, "fetch_releases", return_value=[make_release("v0.8.0")]):
            self.assertFalse(u.check(cfg, "0.8.0")["newer"])
            self.assertTrue(u.check(cfg, "0.7.0")["newer"])


class EnvTests(unittest.TestCase):
    def test_read_env(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / ".env"
            p.write_text('# commentaire\nATLAS_GITHUB_TOKEN="abc"\nATLAS_UPDATE_AUTO=0\n', encoding="utf-8")
            with patch.dict("os.environ", {}, clear=True):
                cfg = u.settings(p)
            self.assertEqual(cfg["token"], "abc")
            self.assertFalse(cfg["actif"])
            self.assertEqual(cfg["repo"], u.DEFAULT_REPO)
            self.assertEqual(u.read_env(Path(td) / "absent"), {})

    def test_old_token_does_not_block_public_repo(self):
        calls = []

        def fake(req, timeout):
            calls.append("Authorization" in req.unredirected_hdrs)
            if calls[-1]:
                raise u.urllib.error.HTTPError(req.full_url, code, "refus", {}, None)
            return "ok"
        for code in (401, 403, 404):
            calls.clear()
            with patch.object(u.urllib.request, "urlopen", fake):
                self.assertEqual(u._open("https://api.github.com/x", "expire", 5), "ok")
            self.assertEqual(calls, [True, False])

    def test_missing_repo_without_token(self):
        def fake(req, timeout):
            raise u.urllib.error.HTTPError(req.full_url, 404, "absent", {}, None)
        with patch.object(u.urllib.request, "urlopen", fake), self.assertRaises(u.UpdateError):
            u._open("https://api.github.com/x", "", 5)

    def test_token_not_forwarded_on_redirect(self):
        req = u._request("https://api.github.com/x", "secret")
        self.assertNotIn("Authorization", req.headers)
        self.assertEqual(req.unredirected_hdrs["Authorization"], "Bearer secret")


class IntegrityTests(unittest.TestCase):
    def test_verify(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "atlas_v1.0.0.zip"
            f.write_bytes(b"contenu")
            good = hashlib.sha256(b"contenu").hexdigest()
            u.verify(f, f.name, f"{good}  {f.name}\n")
            with self.assertRaises(u.UpdateError):
                u.verify(f, f.name, f"{'0' * 64}  {f.name}\n")
            with self.assertRaises(u.UpdateError):
                u.verify(f, f.name, "")

    def test_zip_slip_refused(self):
        with tempfile.TemporaryDirectory() as td:
            z = Path(td) / "mal.zip"
            with zipfile.ZipFile(z, "w") as zf:
                zf.writestr("atlas/__init__.py", "")
                zf.writestr("../evasion.txt", "x")
            with self.assertRaises(u.UpdateError):
                u.safe_extract(z, Path(td) / "out")

    def test_archive_without_atlas_refused(self):
        with tempfile.TemporaryDirectory() as td:
            z = Path(td) / "vide.zip"
            with zipfile.ZipFile(z, "w") as zf:
                zf.writestr("README.md", "x")
            with self.assertRaises(u.UpdateError):
                u.safe_extract(z, Path(td) / "out")


class ApplyTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        root = Path(self.td.name)
        self.app = root / "app"
        make_app(self.app, "0.8.0", {"ancien.txt": "vieux", "DEMARRER.bat": "v1",
                                     ".env": "ATLAS_GITHUB_TOKEN=secret",
                                     ".venv/marqueur": "venv"})
        new = root / "new"
        make_app(new, "0.9.0", {"DEMARRER.bat": "v2", "nouveau.txt": "neuf"})
        self.zip = zip_dir(new, root / "atlas_v0.9.0.zip")

    def tearDown(self):
        self.td.cleanup()

    def test_success_keeps_protected_and_backs_up(self):
        saved, warnings = u.apply_archive(self.zip, self.app, "0.8.0", tests=False, log=lambda *a: None)
        self.assertIn("0.9.0", (self.app / "atlas" / "__init__.py").read_text())
        self.assertEqual((self.app / "DEMARRER.bat").read_text(), "v2")
        self.assertTrue((self.app / "nouveau.txt").exists())
        self.assertEqual((self.app / ".env").read_text(), "ATLAS_GITHUB_TOKEN=secret")
        self.assertTrue((self.app / ".venv" / "marqueur").exists())
        names = zipfile.ZipFile(saved).namelist()
        self.assertIn("DEMARRER.bat", names)
        self.assertNotIn(".env", names)
        self.assertEqual(warnings, [])
        self.assertEqual(u.notice(self.app, "0.9.0"), {})

    def test_rollback_when_tests_fail(self):
        with patch.object(u, "essential_check", return_value=(None, "")), \
             patch.object(u, "run_tests", return_value=("11 vérifications sur 12 ont échoué.", [], "trace")):
            with self.assertRaisesRegex(u.UpdateError, "Retour à la version 0.8.0 effectué"):
                u.apply_archive(self.zip, self.app, "0.8.0", complete=True, log=lambda *a: None)
        self.assert_restored()
        r = u.notice(self.app, "0.8.0")
        self.assertEqual((r["state"], r["version"], r["detail"]), ("annulee", "0.9.0", "trace"))
        self.assertIn("11 vérifications", r["reason"])

    def assert_restored(self):
        self.assertIn("0.8.0", (self.app / "atlas" / "__init__.py").read_text())
        self.assertEqual((self.app / "DEMARRER.bat").read_text(), "v1")
        self.assertFalse((self.app / "nouveau.txt").exists())
        self.assertTrue((self.app / "ancien.txt").exists())

    def test_rollback_when_essential_fails(self):
        with patch.object(u, "essential_check", return_value=("Atlas ne démarre pas.", "")), \
             patch.object(u, "run_tests") as full:
            with self.assertRaisesRegex(u.UpdateError, "ne démarre pas"):
                u.apply_archive(self.zip, self.app, "0.8.0", log=lambda *a: None)
        full.assert_not_called()
        self.assert_restored()

    def test_avancement_visible_et_verification_courte(self):
        """La fenêtre d'Atlas montre chaque étape ; toute la suite de tests ne tourne plus sur le PC de la personne."""
        data = self.zip.read_bytes()
        rel = {"version": "0.9.0", "zip": {"name": "atlas_v0.9.0.zip", "url": "zip", "size": len(data)}, "sums": {"name": "s", "url": "sums"}}
        sums = f"{u.sha256(self.zip)}  atlas_v0.9.0.zip\n".encode()
        seen = []
        with patch.object(u, "_open", side_effect=lambda url, *a: io.BytesIO(data if url == "zip" else sums)), \
             patch.object(u, "essential_check", return_value=(None, "")) as essential, patch.object(u, "run_tests") as full, \
             patch.object(u, "other_instances", return_value=[]), \
             patch.object(u, "show_progress", side_effect=lambda app, text, percent: seen.append((text, percent))):
            u.update({"token": ""}, {"newer": True, "current": "0.8.0", "release": rel}, self.app, log=lambda *a: None)
        essential.assert_called_once()
        full.assert_not_called()
        self.assertTrue(all(t.startswith("Mise à jour vers la version 0.9.0\n") for t, _ in seen))
        percents = [p for _, p in seen]
        self.assertEqual((percents, percents[0], percents[-1]), (sorted(percents), 0, 100))
        self.assertIn(("Mise à jour vers la version 0.9.0\nTéléchargement : 0 Mo sur 0 Mo", 40), seen)
        u.show_progress(self.app, "Étape", 12)
        self.assertEqual(json.loads((self.app / "_backups/avancement.json").read_text("utf-8")), {"text": "Étape", "percent": 12})

    def test_minor_failure_keeps_new_version_and_warns(self):
        with patch.object(u, "essential_check", return_value=(None, "")), \
             patch.object(u, "run_tests", return_value=(None, ["Examen (test_x)"], "trace")):
            _, warnings = u.apply_archive(self.zip, self.app, "0.8.0", complete=True, log=lambda *a: None)
        self.assertEqual(warnings, ["Examen (test_x)"])
        self.assertEqual(u.installed_version(self.app), "0.9.0")
        self.assertEqual(u.notice(self.app, "0.9.0")["warnings"], ["Examen (test_x)"])
        self.assertEqual(u.notice(self.app, "0.9.1"), {})     # version réinstallée depuis : avertissement périmé
        u.mark_seen(self.app)
        self.assertEqual(u.notice(self.app, "0.9.0"), {})

    def test_replacement_interrupted_is_undone(self):
        """Quel que soit le déplacement refusé, l'ancienne version reste complète et rien n'est effacé."""
        real, before = u.os.rename, self.tree()
        for blocked in range(1, 8):
            calls = []
            def rename(src, dst):
                calls.append(src)
                if blocked <= len(calls) < blocked + 6:      # tenu pendant tous les essais
                    raise PermissionError("fichier occupé")
                return real(src, dst)
            with self.subTest(blocked=blocked), patch.object(u.os, "rename", rename), patch.object(u.time, "sleep"), \
                 self.assertRaisesRegex(u.UpdateError, "utilisé par un autre programme.*Retour à la version"):
                u.apply_archive(self.zip, self.app, "0.8.0", tests=False, log=lambda *a: None)
            self.assertEqual(self.tree(), before)
        self.assertEqual(list((self.app / "_backups").glob(u.STAGE_PREFIX + "*")), [])

    def tree(self):
        return {p.relative_to(self.app).as_posix(): p.read_bytes() for p in self.app.rglob("*")
                if p.is_file() and "_backups" not in p.parts}

    def test_file_held_a_moment_is_retried(self):
        real, busy = u.os.rename, [1, 1, 1]
        def rename(src, dst):
            if busy:
                busy.pop()
                raise PermissionError("antivirus")
            return real(src, dst)
        with patch.object(u.os, "rename", rename), patch.object(u.time, "sleep"):
            u.apply_archive(self.zip, self.app, "0.8.0", tests=False, log=lambda *a: None)
        self.assertEqual(u.installed_version(self.app), "0.9.0")

    @unittest.skipUnless(u.os.name == "nt", "verrou de fichier propre à Windows")
    def test_windows_file_really_open(self):
        before = self.tree()
        with open(self.app / "atlas" / "__init__.py", "rb"), patch.object(u.time, "sleep"):
            with self.assertRaisesRegex(u.UpdateError, "utilisé par un autre programme"):
                u.apply_archive(self.zip, self.app, "0.8.0", tests=False, log=lambda *a: None)
            self.assertEqual(self.tree(), before)
        u.apply_archive(self.zip, self.app, "0.8.0", tests=False, log=lambda *a: None)
        self.assertEqual(u.installed_version(self.app), "0.9.0")

    @unittest.skipUnless(u.os.name == "nt", "exécutable en cours d'usage, propre à Windows")
    def test_windows_running_exe_is_replaced(self):
        exe = self.app / "Atlas-IA.exe"
        u.shutil.copy(Path(u.os.environ["SystemRoot"]) / "System32" / "cmd.exe", exe)
        new = Path(self.td.name) / "new3"
        make_app(new, "0.9.0", {"Atlas-IA.exe": "neuf"})
        run = u.subprocess.Popen([str(exe), "/k"], stdin=u.subprocess.PIPE, stdout=u.subprocess.DEVNULL)   # attend une commande
        try:
            self.assertIsNone(run.poll())
            self.assertTrue(u.other_instances(self.app))
            # Deux mises à jour de suite, la première fenêtre restant ouverte : l'échec du 22/12/2026 (0.19.0 -> 0.20.0).
            for _ in range(2):
                u.apply_archive(zip_dir(new, Path(self.td.name) / "c.zip"), self.app, "0.8.0", tests=False, log=lambda *a: None)
                self.assertEqual(exe.read_text(), "neuf")
            self.assertTrue(u.other_instances(self.app))
        finally:
            run.kill()
            run.communicate()
        u.cleanup_old(self.app, rest=0)
        self.assertEqual(list((self.app / "_backups").glob(u.STAGE_PREFIX + "*")), [])

    def test_rollback_restores_old_requirements(self):
        new = Path(self.td.name) / "new2"
        make_app(new, "0.9.0")
        (new / "requirements.txt").write_text("autre\n", encoding="utf-8")
        installs = []
        def pip(app, before, python=None):
            text = (Path(app) / "requirements.txt").read_bytes()
            if text != before:
                installs.append(text.strip())
            return True
        with patch.object(u, "install_requirements", pip), patch.object(u, "essential_check", return_value=("cassé", "")):
            with self.assertRaisesRegex(u.UpdateError, "Retour à la version"):
                u.apply_archive(zip_dir(new, Path(self.td.name) / "b.zip"), self.app, "0.8.0", log=lambda *a: None)
        self.assertEqual(installs, [b"autre", b"psutil"])
        self.assert_restored()

    def test_impossible_rollback_keeps_the_old_version_aside(self):
        with patch.object(u, "essential_check", return_value=("cassé.", "")), \
             patch.object(u, "undo", side_effect=PermissionError("verrou")), \
             patch.object(u, "restore", side_effect=PermissionError("verrou")):
            with self.assertRaisesRegex(u.UpdateError, r"décompresse .*avant-maj_0\.8\.0"):
                u.apply_archive(self.zip, self.app, "0.8.0", log=lambda *a: None)
        u.cleanup_old(self.app, rest=0)
        stage, = (self.app / "_backups").glob(u.STAGE_PREFIX + "*")
        self.assertTrue((stage / "ancien" / "atlas" / "__init__.py").is_file())

    def test_second_launch_during_an_update_keeps_the_old_version(self):
        """Plantage du 26/12/2026 : le nettoyage d'un autre lancement effaçait l'ancienne version en pleine mise à jour."""
        def check(*a):
            u.cleanup_old(self.app)
            return "cassé.", ""
        with patch.object(u, "essential_check", check), self.assertRaisesRegex(u.UpdateError, "Retour à la version"):
            u.apply_archive(self.zip, self.app, "0.8.0", log=lambda *a: None)
        self.assert_restored()

    def test_lost_old_version_comes_back_from_the_backup(self):
        def check(*a):
            u.cleanup_old(self.app, rest=0)       # l'ancienne version mise de côté disparaît
            return "cassé.", ""
        logs = []
        with patch.object(u, "essential_check", check), self.assertRaisesRegex(u.UpdateError, "Retour à la version"):
            u.apply_archive(self.zip, self.app, "0.8.0", log=logs.append)
        self.assertIn("fichiers repris dans la sauvegarde", "\n".join(logs))
        self.assert_restored()
        self.assertEqual(u.last_result(self.app)["state"], "annulee")

    def test_other_instances_only_counts_this_folder(self):
        import psutil
        class P:
            def __init__(self, pid, exe):
                self.info = {"pid": pid, "name": Path(exe or "?").name, "exe": exe}
        mine = str(self.app / ".venv" / "python.exe")
        rows = [P(-1, "Registry"), P(-2, ""), P(-3, None), P(-4, str(self.app) + "-bis/Atlas-IA.exe"), P(u.os.getpid(), mine)]
        here = u.os.getcwd()
        u.os.chdir(self.app)
        try:
            with patch.object(psutil, "process_iter", return_value=rows):
                self.assertEqual(u.other_instances(self.app), [])
            with patch.object(psutil, "process_iter", return_value=rows + [P(-5, str(self.app / "Atlas-IA.exe.ancien"))]):
                self.assertEqual(u.other_instances(self.app), ["Atlas-IA.exe.ancien"])
        finally:
            u.os.chdir(here)

    def test_refused_while_atlas_is_open(self):
        info = {"newer": True, "current": "0.8.0", "release": {}}
        with patch.object(u, "other_instances", return_value=["Atlas-IA.exe"]), patch.object(u, "download") as get:
            with self.assertRaisesRegex(u.UpdateError, "déjà ouvert"):
                u.update({"token": ""}, info, self.app)
        get.assert_not_called()

    def test_backups_are_pruned(self):
        folder = self.app / "_backups"
        for i in range(u.KEEP_BACKUPS + 2):
            u.backup(self.app, f"t{i}")
        self.assertEqual(len(list(folder.glob("avant-maj_*.zip"))), u.KEEP_BACKUPS)

    def test_main_startup_offline_is_silent_success(self):
        with patch.object(u, "check", side_effect=u.UpdateError("GitHub injoignable")), \
             patch.object(u, "settings", return_value={"token": "", "repo": "a/b", "canal": "auto", "actif": True}), \
             patch.object(u, "cleanup_old") as clean, patch("builtins.print"):     # sinon le nettoyage viserait le vrai dossier d'Atlas
            self.assertEqual(u.main(["demarrage"]), 0)
        clean.assert_called_once_with()


class RetryTests(unittest.TestCase):
    """Un échec passager est ignoré, un petit échec est signalé, un échec massif annule la mise à jour."""

    def project(self, tmp, body):
        (Path(tmp) / "atlas").mkdir()
        (Path(tmp) / "atlas" / "__init__.py").write_text("", "utf-8")
        (Path(tmp) / "tests").mkdir()
        (Path(tmp) / "tests" / "test_x.py").write_text(
            "import unittest\nfrom pathlib import Path\nimport atlas\nclass X(unittest.TestCase):\n" + body, "utf-8")

    def test_echec_passager_puis_reussite(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.project(tmp, "    def test_a(self):\n        p = Path('vu')\n        deja = p.exists()\n        p.touch()\n"
                              "        self.assertTrue(deja)\n    def test_b(self):\n        Path('b').write_text(Path('b').read_text() + 'x' if Path('b').exists() else 'x')\n")
            with patch("builtins.print"):
                self.assertEqual(u.run_tests(tmp)[:2], (None, []))
            self.assertEqual((Path(tmp) / "b").read_text(), "x")     # le test réussi n'est pas relancé

    def test_petit_echec_signale(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.project(tmp, "    def test_a(self):\n        self.fail('cassé')\n")
            with patch("builtins.print"):
                problem, warnings, output = u.run_tests(tmp)
            self.assertIsNone(problem)
            self.assertEqual(warnings, ["test_x.X.test_a"])
            self.assertIn("test_a", output)

    def test_trop_d_echecs_ou_arret_brutal_refuses(self):
        for n, body in ((u.MAX_MINOR + 1, "self.fail('x')"), (1, "import os; os._exit(3)")):
            with self.subTest(body=body), tempfile.TemporaryDirectory() as tmp:
                self.project(tmp, "".join(f"    def test_{i}(self):\n        {body}\n" for i in range(n)))
                problem, warnings, _ = u.run_tests(tmp)
                self.assertTrue(problem)
                self.assertEqual(warnings, [])

    def test_texte_affiche_par_un_test_ignore(self):
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.print"):
            self.project(tmp, "    def test_a(self):\n        print('FAIL: test_z (test_z.Z.test_z)\\nFAILED (failures=99)')\n        self.fail()\n")
            self.assertEqual(u.run_tests(tmp)[:2], (None, ["test_x.X.test_a"]))

    def test_echec_sans_nom_signale(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.project(tmp, "    @classmethod\n    def setUpClass(cls):\n        raise OSError\n    def test_a(self):\n        pass\n")
            self.assertEqual(u.run_tests(tmp)[:2], (None, ["setUpClass (test_x.X)"]))

    def test_nom_comprehensible(self):
        self.assertEqual(u.describe("test_exam.ExamTests.test_limites"), "Examen (test_limites)")
        self.assertEqual(u.describe("test_inconnu.X.test_a"), "test_inconnu.X.test_a")
        for f in Path(__file__).parent.glob("test_*.py"):
            if not f.stem.startswith(("test_v0", "test_ultimate")):
                self.assertIn(f.stem[5:], u.AREAS)


class EssentialTests(unittest.TestCase):
    """Le vrai contrôle de l'essentiel, lancé sur ce code puis sur des copies abîmées."""

    def check(self, name=None, change=None):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            app = Path(tmp) / "app"
            u.shutil.copytree(u.APP_DIR / "atlas", app / "atlas", ignore=u.shutil.ignore_patterns("__pycache__", "vendor"))
            u.shutil.copy(u.APP_DIR / "lancer.py", app)
            if name:
                p = app / "atlas" / name
                old = p.read_text(encoding="utf-8")
                p.write_text(change(old), encoding="utf-8")
                self.assertNotEqual(old, p.read_text(encoding="utf-8"))
            return u.essential_check(app)[0]

    def test_version_saine(self):
        self.assertIsNone(self.check())

    def test_problemes_graves(self):
        cases = {
            "abîmé": ("labo/code.py", lambda s: s + "\ndef ("),
            "démarre pas": ("server.py", lambda s: "import module_absent\n" + s),
            "sans jeton": ("server.py", lambda s: s.replace('if self.headers.get("X-Local-Token") != self.state.token:', "if False:")),
            "pas conservée": ("memory.py", lambda s: s.replace("def add_exchange(self, chat, user, answer, metadata, files=()):",
                                                             "def add_exchange(self, chat, user, answer, metadata, files=()):\n        return")),
            "prochaines mises à jour": ("updater.py", lambda s: s.replace("def replace(app_dir, new_root, stage, done=None):",
                                                                        "def replace(app_dir, new_root, stage, done=None):\n    return []")),
        }
        for said, (name, change) in cases.items():
            with self.subTest(said):
                self.assertIn(said, self.check(name, change) or "")

    def test_archive_incomplete(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn("incomplète", u.essential_check(tmp)[0])


class DownloadTests(unittest.TestCase):
    def test_coupure_reseau_lisible(self):
        class Cut:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, n): raise http.client.IncompleteRead(b"")
        with tempfile.TemporaryDirectory() as tmp, patch.object(u, "_open", return_value=Cut()):
            with self.assertRaisesRegex(u.UpdateError, "interrompu"):
                u.download({"url": "x"}, "", Path(tmp) / "z")


class GuiTests(unittest.TestCase):
    cfg = {"token": "", "repo": "a/b", "canal": "auto", "actif": True}

    def setUp(self):
        p = patch.object(u, "other_instances", return_value=[])   # indépendant de ce qui tourne sur ce PC
        p.start()
        self.addCleanup(p.stop)

    def info(self):
        return {"current": "0.8.2-exp", "latest": "0.8.3-exp", "newer": True,
                "release": {"version": "0.8.3-exp", "notes": "n", "zip": {}, "sums": {}}}

    def test_declined_does_nothing(self):
        with patch.object(u, "check", return_value=self.info()), \
             patch.object(u, "_message_box", return_value=7) as box, \
             patch.object(u, "update") as upd:
            self.assertEqual(u.gui(self.cfg), 0)
        upd.assert_not_called()
        self.assertEqual(box.call_count, 1)

    def test_open_atlas_asks_to_retry(self):
        for answers, updated in (([6, 4, 0], 1), ([6, 2], 0)):       # Réessayer puis fermé ; Annuler
            with self.subTest(answers), patch.object(u, "check", return_value=self.info()), \
                 patch.object(u, "other_instances", side_effect=[["Atlas-IA.exe"], []]), \
                 patch.object(u, "_message_box", side_effect=answers), \
                 patch.object(u, "update", return_value=("zip", [])) as upd:
                self.assertEqual(u.gui(self.cfg), 0)
            self.assertEqual(upd.call_count, updated)

    def test_accepted_updates_and_confirms(self):
        with patch.object(u, "check", return_value=self.info()), \
             patch.object(u, "_message_box", return_value=6) as box, \
             patch.object(u, "update", return_value=("zip", [])) as upd:
            self.assertEqual(u.gui(self.cfg), 0)
        upd.assert_called_once()
        self.assertEqual(box.call_count, 2)

    def test_warning_shown_after_update(self):
        with patch.object(u, "check", return_value=self.info()), \
             patch.object(u, "_message_box", return_value=6) as box, \
             patch.object(u, "update", return_value=("zip", ["Examen (test_x)"])):
            self.assertEqual(u.gui(self.cfg), 0)
        self.assertIn("Examen (test_x)", box.call_args_list[-1][0][0])

    def test_already_cancelled_version_is_flagged(self):
        last = {"state": "annulee", "version": "0.8.3-exp", "reason": "Atlas ne démarre pas."}
        with patch.object(u, "check", return_value=self.info()), patch.object(u, "last_result", return_value=last), \
             patch.object(u, "_message_box", return_value=7) as box:
            u.gui(self.cfg)
        self.assertIn("déjà été annulée", box.call_args_list[0][0][0])

    def test_failure_reported(self):
        with patch.object(u, "check", return_value=self.info()), \
             patch.object(u, "_message_box", return_value=6) as box, \
             patch.object(u, "update", side_effect=u.UpdateError("tests KO")):
            self.assertEqual(u.gui(self.cfg), 1)
        self.assertIn("tests KO", box.call_args_list[-1][0][0])

    def test_offline_is_silent(self):
        with patch.object(u, "check", side_effect=u.UpdateError("hors ligne")), \
             patch.object(u, "_message_box") as box, patch("builtins.print"):
            self.assertEqual(u.gui(self.cfg), 0)
        box.assert_not_called()


if __name__ == "__main__":
    unittest.main()

"""v0.17.0 : labo sécurité. Aucune connexion vers l'extérieur : sites et ports simulés, sauf ce PC."""
import base64
import http.client
import io
import json
import socket
import struct
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from atlas.background import EngineShare
from atlas.labo import Lab, code, defis, fichier, reseau
from atlas.lessons import Lessons
from atlas.memory import Memory
from atlas.sandbox import SandboxError
from atlas.web import WebError
from tests.test_memory_training import wait_for
from tests.test_online import ServerBase

KEY = "AKIA" + "ABCDEFGHIJKLMNOP"


class Local:
    def __init__(self):
        self.cancel_event = threading.Event()
        self.reply, self.calls = {"answer": "42"}, []

    def resolve(self, name, *a):
        return "local", 8192, 1024, {}

    def chat(self, model, messages, **kw):
        self.calls.append(messages)
        return json.dumps(self.reply)


class LabTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.memory = Memory(self.root / "a.db")
        self.lessons, self.local = Lessons(self.memory), Local()
        self.lab = Lab(self.root, self.memory, EngineShare(self.local, threading.Lock()), self.lessons)

    def done(self):
        wait_for(lambda: not self.lab.running)
        return self.lab.reports()[0]

    def test_cibles_refusees(self):
        for address in ("8.8.8.8", "192.168.1.0/24", "exemple.fr", "127.0.0.1", "169.254.169.254", "0.0.0.0", "224.0.0.1", "100.64.0.1", "2001:4860:4860::8888", ""):
            with self.assertRaises(ValueError, msg=address):
                self.lab.add_target("appareil", address, mine=True)
        for address in ("localhost", "8.8.8.8", "a b.fr", ""):
            with self.assertRaises(ValueError, msg=address):
                self.lab.add_target("site", address, mine=True)
        with self.assertRaises(ValueError):
            self.lab.add_target("appareil", "192.168.1.20")          # sans confirmation
        with self.assertRaises(ValueError):
            self.lab.check_target(99)
        self.assertEqual(self.lab.targets(), [])

    def test_appareil_declare(self):
        self.lab.add_target("appareil", " 192.168.1.20 ", "NAS", True)
        seen = []
        with patch("atlas.labo.reseau.is_open", lambda ip, port, timeout=0.7: seen.append(ip) or port in (23, 443)):
            self.lab.check_target(self.lab.targets()[0]["id"])
            report = self.done()
        self.assertEqual(set(seen), {"192.168.1.20"})
        self.assertEqual([(f["where"], f["level"]) for f in report["findings"]], [("192.168.1.20:23", "eleve"), ("192.168.1.20:443", "info")])

    def test_ce_pc(self):
        with patch("atlas.labo.reseau.own_address", return_value="192.168.1.5"), \
                patch("atlas.labo.reseau.is_open", lambda ip, port, timeout=0.7: port == 11434 and ip == "127.0.0.1" or port == 3306):
            self.lab.check_target()
            levels = {f["title"].split()[1]: f["level"] for f in self.done()["findings"]}
        self.assertEqual(levels, {"3306": "eleve", "11434": "info"})
        with socket.create_server(("127.0.0.1", 0)) as s:
            port = s.getsockname()[1]
            self.assertTrue(reseau.is_open("127.0.0.1", port))
        self.assertFalse(reseau.is_open("127.0.0.1", port))

    def test_site_prouve(self):
        self.lab.add_target("site", "https://MonSite.fr/page", "", True)
        t = self.lab.targets()[0]
        asked = []
        pages = {"https://monsite.fr" + reseau.PROOF: (200, [], b"autre", None),
                 "https://monsite.fr/": (200, [("Server", "nginx/1.18"), ("Set-Cookie", "sid=1; Secure")], b"<img src='http://x/y.png'>", ("TLSv1.3", {"notAfter": "Jan  1 00:00:00 2020 GMT"})),
                 "https://monsite.fr/.env": (200, [("Content-Type", "text/plain")], b"CLE=valeursecrete", None), "http://monsite.fr/": (200, [], b"", None)}

        def get(url, limit=0):
            asked.append(url)
            if url not in pages:
                raise WebError("absent")
            return pages[url]
        with patch("atlas.labo.reseau.get", get):
            self.lab.check_target(t["id"])
            self.assertEqual(self.done()["state"], "echec")
            self.assertEqual(len(asked), 1)                       # sans preuve, rien d'autre n'est lu
            pages["https://monsite.fr" + reseau.PROOF] = (200, [], (t["token"] + "\n").encode(), None)
            self.lab.check_target(t["id"])
            report = self.done()
        titles = " | ".join(f["title"] for f in report["findings"])
        for part in ("Certificat", "HSTS", "CSP", "Cookie", ".env", "sans chiffrement", "http ne renvoie pas"):
            self.assertIn(part, titles)
        self.assertNotIn("valeursecrete", json.dumps(report))
        self.lab.allowed = lambda: False
        with self.assertRaises(ValueError):
            self.lab.check_target(t["id"])

    def test_adresse_interne_derriere_un_nom(self):
        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("192.168.1.1", 443))]), self.assertRaises(WebError):
            reseau.get("https://piege.fr/")

    def test_code(self):
        project = self.root / "projet"
        (project / "node_modules").mkdir(parents=True)
        (project / "node_modules" / "x.js").write_text("eval(a)")
        (project / "a.py").write_text("db.execute(f\"SELECT * FROM t WHERE id={x}\")\ndb.execute(\"SELECT * FROM t WHERE id=?\", (x,))\n"
                                      f"cle = '{KEY}'\nrequests.get(u, verify=False)\n# eval(x)\nyaml.safe_load(f)\nmodel.eval()\n")
        (project / "b.js").write_text("box.innerHTML = nom;\nbox.innerHTML = '<b>fixe</b>';\nel.textContent = nom;\n")
        (project / "c.cs").write_text("var f = new BinaryFormatter();\n")
        self.lab.check_code(str(project))
        report = self.done()
        self.assertEqual({f["where"] for f in report["findings"]}, {"a.py:1", "a.py:3", "a.py:4", "b.js:1", "c.cs:1"})
        self.assertNotIn(KEY, json.dumps(report))
        for bad in ("relatif", str(Path.home()), "/", str(self.root / "absent")):
            with self.assertRaises(ValueError):
                code.audit(bad)

    def pe(self):
        """Programme Windows minimal : une section, une fonction importée."""
        data = bytearray(1024)
        data[:2], data[0x3C:0x40] = b"MZ", struct.pack("<I", 0x40)
        data[0x40:0x58] = b"PE\0\0" + struct.pack("<HHIIIHH", 0x8664, 1, 0, 0, 0, 240, 0)
        opt = 0x58
        struct.pack_into("<H", data, opt, 0x20B)
        struct.pack_into("<I", data, opt + 16, 0x1000)
        struct.pack_into("<Q", data, opt + 24, 0x140000000)
        struct.pack_into("<HH", data, opt + 68, 3, 0x100)
        struct.pack_into("<I", data, opt + 112 + 8, 0x1000)
        data[opt + 240:opt + 280] = b".text\0\0\0" + struct.pack("<IIII", 512, 0x1000, 512, 512) + bytes(16)
        struct.pack_into("<IIIII", data, 512, 0x1040, 0, 0, 0x1060, 0x1040)
        struct.pack_into("<Q", data, 512 + 0x40, 0x1080)
        data[512 + 0x60:512 + 0x6D] = b"KERNEL32.dll\0"
        data[512 + 0x82:512 + 0x82 + 19] = b"WriteProcessMemory\0"
        return bytes(data)

    def test_programme_windows(self):
        report, entry = fichier.analyse("x.exe", self.pe())
        self.assertEqual(entry, 0x140001000)
        self.assertEqual(dict(report["lists"])["Fonctions importées"], ["KERNEL32.dll : WriteProcessMemory"])
        titles = [f["title"] for f in report["findings"]]
        self.assertIn("Capacité : Écrire dans un autre programme", titles)
        self.assertIn("Protection absente : adresses aléatoires (ASLR)", titles)
        self.assertNotIn("Protection absente : mémoire non exécutable (DEP)", titles)
        for n in range(0, 1024, 7):                                # fichier coupé n'importe où : jamais d'erreur
            fichier.analyse("x", self.pe()[:n] or b"x")
        fichier.analyse("x", b"\x7fELF" + b"\xff" * 200)

    def test_archive_texte_et_secret(self):
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, "w") as z:
            z.writestr("AndroidManifest.xml", "android.permission.READ_SMS".encode("utf-16-le"))
            z.writestr("../piege.txt", "x")
        report, entry = fichier.analyse("a.apk", raw.getvalue())
        self.assertIsNone(entry)
        self.assertEqual({f["title"] for f in report["findings"]}, {"Chemins piégés", "Autorisations sensibles"})
        report, _ = fichier.analyse("a.bin", b"\0\0" + KEY.encode() + b"\0")
        self.assertNotIn(KEY, json.dumps(report))
        self.assertIn("peut-être une clé", report["findings"][0]["title"])

    def test_fichier_jamais_lance(self):
        commands = []

        def run(runtime, folder, **kw):
            commands.append((runtime, kw["cmd"], (folder / "fichier.bin").read_bytes()[:2]))
            return {"log": "  140001000:\tret\n"}
        with patch("atlas.labo.run_tests", run):
            self.lab.check_file("x.exe", base64.b64encode(self.pe()).decode())
            report = self.done()
        self.assertEqual(report["lists"][0][1], ["  140001000:\tret"])
        self.assertTrue(commands[0][1][2].startswith("objdump -d "))
        self.assertEqual(list((self.root / "labo").iterdir()), [])
        with patch("atlas.labo.run_tests", side_effect=SandboxError("Docker absent")):
            self.lab.check_file("x.exe", base64.b64encode(self.pe()).decode())
            self.assertEqual(self.done()["state"], "termine")
        self.lab.check_file("a.py", base64.b64encode(b"eval(x)\n").decode())
        self.assertEqual(self.done()["findings"][0]["where"], "a.py:1")

    def test_explication(self):
        self.lab.check_file("a.py", base64.b64encode(b"eval(x)\n").decode())
        report = self.done()
        self.local.reply = {"explanation": "Risque", "fix": "Corrige"}
        self.lab.explain(report["id"], 0)
        self.assertEqual(self.done()["findings"][0]["ai"], "Risque\n\nCorrige")
        with self.assertRaises(ValueError):
            self.lab.explain(report["id"], 9)
        self.assertEqual(self.lab.delete_report(report["id"])["reports"], [])

    def test_defis(self):
        self.assertIn("admin", self.lab.play("sql", "admin'-- ")["output"])
        self.assertIn("Erreur", self.lab.play("sql", "a'; DROP TABLE comptes--")["output"])
        good = {"base64": "ROMARIN", "cesar": "Safran", "sql": "admin'--", "chemin": "Tilleul", "xss": "<scr<script>ipt>", "facture": "mimosa",
                "empreinte": "7294", "xor": "lavande", "asm": "42"}
        for k, v in good.items():
            self.assertFalse(self.lab.answer(k, "non")["good"], k)
            self.assertTrue(self.lab.answer(k, v)["good"], k)
        with patch("atlas.labo.run_code", return_value={"passed": True}):
            self.assertTrue(self.lab.answer("corrige", "def cherche(): pass")["good"])
        self.lab.reveal("asm")
        rows = {c["id"]: c for c in self.lab.status()["challenges"]}
        self.assertTrue(all(c["done"] == 2 for c in rows.values()))
        self.assertEqual(len(rows), len(defis.C))
        with self.assertRaises(ValueError):
            self.lab.play("asm", "x")

    def test_solution_cachee_et_correction_reelle(self):
        text = json.dumps(self.lab.status()["challenges"], ensure_ascii=False)
        self.assertNotIn("explanation", text)
        self.assertNotIn("tilleul", text.lower())
        scope = {}
        tests = defis.CHALLENGES["corrige"]["tests"].replace("from solution import cherche", "")
        for body, ok in (("nom=?\", (nom,)).fetchall()", True), ("nom='\" + nom + \"'\").fetchall()", False)):
            scope = {}
            exec("def cherche(db, nom):\n    return db.execute(\"SELECT nom FROM comptes WHERE " + body + "\n" + tests, scope)
            result = unittest.TestResult()
            unittest.defaultTestLoader.loadTestsFromTestCase(scope["T"]).run(result)
            self.assertEqual(result.wasSuccessful(), ok)

    def test_ia_locale(self):
        self.lab.train()
        wait_for(lambda: not self.lab.running)
        rows = {c["id"]: c["ai"] for c in self.lab.status()["challenges"]}
        self.assertEqual((rows["asm"], rows["base64"], rows["sql"]), ("reussi", "appris", ""))
        lessons = self.lessons.list()
        self.assertEqual((lessons["total"], lessons["items"][0]["source"]), (4, "labo"))


class RouteTests(ServerBase):
    def test_routes(self):
        self.post("/api/lab/target/add", {"kind": "appareil", "address": "1.1.1.1", "mine": True}, 400)
        self.post("/api/lab/target/add", {"kind": "appareil", "address": "10.0.0.2", "mine": "oui"}, 400)
        r = self.post("/api/lab/target/add", {"kind": "appareil", "address": "10.0.0.2", "mine": True})
        self.assertEqual(self.post("/api/lab/target/delete", {"id": r["targets"][0]["id"]})["targets"], [])
        self.assertTrue(self.post("/api/lab/answer", {"id": "asm", "text": "42"})["good"])
        c = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=10)
        c.request("POST", "/api/lab/target/check", "{}", {"Content-Type": "application/json"})
        self.assertEqual(c.getresponse().status, 403)               # sans le jeton de l'écran
        c.close()


if __name__ == "__main__":
    unittest.main()

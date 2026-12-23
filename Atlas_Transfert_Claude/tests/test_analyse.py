"""v0.9.6 : résumé exact des tableaux et recherche approfondie."""
import base64
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from atlas.analysis import number, profile, file_profile
from atlas.files import Files
from atlas.assistant import reply, deep_research
from atlas.memory import Memory


class Tableaux(unittest.TestCase):
    def test_nombres(self):
        for txt, val in (("1 234,5", 1234.5), ("1.234,5", 1234.5), ("1,234.5", 1234.5), ("12,5 €", 12.5),
                         ("30 %", 30.0), ("-7", -7.0), (3, 3.0), ("2e3", 2000.0)):
            self.assertEqual(number(txt), val, txt)
        for txt in ("abc", "", "12/03/2024", True):
            self.assertIsNone(number(txt))

    def test_resume_exact(self):
        rows = [["Produit", "Ventes"]] + [[f"P{i % 3}", i] for i in range(1, 101)]
        p = profile(rows)
        self.assertIn("100 lignes × 2 colonnes", p)
        self.assertIn("| Ventes | nombre | 100 | 5 050 | 50,5 | 50,5 | 1 | 100 |", p)
        self.assertIn("P1 (34)", p)

    def test_csv_et_excel_joints(self):
        import openpyxl
        with tempfile.TemporaryDirectory() as d:
            f = Files(d, work=Path(d) / "w")
            meta = f.upload("v.csv", base64.b64encode("mois;ventes\njanv;10,5\nfév;20\n".encode("cp1252")).decode())
            text = f.get(meta["id"])["text"]
            self.assertTrue(text.startswith("ANALYSE CALCULÉE PAR ATLAS"))
            self.assertIn("30,5", text)
            wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Budget"
            ws.append(["poste", "montant"]); ws.append(["loyer", 800]); ws.append(["courses", 350.25])
            buf = io.BytesIO(); wb.save(buf)
            self.assertIn("feuille Budget", file_profile("b.xlsx", buf.getvalue()))
            self.assertIn("1 150,25", file_profile("b.xlsx", buf.getvalue()))
            note = f.upload("n.txt", base64.b64encode(b"texte").decode())
            self.assertNotIn("ANALYSE", f.get(note["id"])["text"])


class Approfondie(unittest.TestCase):
    def test_plusieurs_recherches_sans_doublon(self):
        class Eng:
            def chat(self, model, messages, json_mode=False, **kw):
                self.last = messages
                return json.dumps({"queries": ["a", "b", "mon mot sk-abcdefghijklmnopqr"]}) if json_mode else "# Rapport [S1]"

            def tags(self):
                return ["m"]
        calls = []

        def fake(q, urls=(), progress=None):
            calls.append(q)
            return [{"url": "https://x.org/1", "title": "1", "text": "un", "kind": "page"},
                    {"url": f"https://x.org/{q}", "title": q, "text": q, "kind": "page"}], []
        eng = Eng()
        with patch("atlas.assistant.research", side_effect=fake):
            sources, warnings, queries = deep_research(eng, "m", "Compare les voitures électriques")
            self.assertEqual(queries, ["a", "b"])   # requête avec secret retirée
            self.assertEqual(calls, ["a", "b"])
            self.assertEqual([s["url"] for s in sources], ["https://x.org/1", "https://x.org/a", "https://x.org/b"])
            with tempfile.TemporaryDirectory() as d:
                m = Memory(Path(d) / "a.db"); c = m.new_chat()
                answer, meta = reply(eng, m, c, "Compare les voitures électriques", "m", web_mode="deep", use_memory=False)
        self.assertEqual(answer, "# Rapport [S1]")
        self.assertEqual(len(meta["sources"]), 3)
        self.assertIn("RAPPORT", eng.last[0]["content"])


if __name__ == "__main__":
    unittest.main()

import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from atlas.skills import Library, parse, render, validate, BUILTIN
from atlas.skill_import import install_tree, detect_license, _safe_extract_md, scan_tree, Importer, STARTER, SOURCES

MIT = "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy..."


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class ParseTests(unittest.TestCase):
    def test_frontmatter_variants(self):
        meta, body = parse('---\nname: test-skill\ndescription: "Une description, avec virgule"\ntools: [Read, Write]\nlong: >\n  ligne un\n  ligne deux\n---\n\n# Corps\n')
        self.assertEqual(meta["name"], "test-skill")
        self.assertEqual(meta["description"], "Une description, avec virgule")
        self.assertEqual(meta["tools"], ["Read", "Write"])
        self.assertEqual(meta["long"], "ligne un ligne deux")
        self.assertEqual(body.strip(), "# Corps")

    def test_no_frontmatter(self):
        self.assertEqual(parse("# Titre")[0], {})

    def test_render_roundtrip(self):
        meta, body = parse(render({"name": "a-b", "description": 'Dit "bonjour" : utile'}, "Texte"))
        self.assertEqual(meta["description"], 'Dit "bonjour" : utile')
        self.assertEqual(body.strip(), "Texte")

    def test_validate(self):
        self.assertEqual(validate("skill", "Mon Skill!", "Description assez longue", "x")[0], "mon-skill")
        with self.assertRaises(ValueError):
            validate("skill", "ok", "court", "x")
        with self.assertRaises(ValueError):
            validate("plugin", "ok", "Description assez longue", "x")


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.lib = Library(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_builtin_pack_present_and_enabled(self):
        r = self.lib.list("agent", filter="builtin", limit=200)
        names = {i["name"] for i in r["items"]}
        for n in ("cto", "project-manager", "backup", "design", "marketing", "security", "database",
                  "tester", "docs", "game-engineer", "mobile", "env-manager"):
            self.assertIn(n, names)
        self.assertTrue(all(i["enabled"] for i in r["items"]))
        self.assertGreaterEqual(self.lib.list("skill", filter="builtin")["total"], 6)

    def test_create_edit_delete(self):
        it = self.lib.save({"kind": "skill", "name": "deploiement", "description": "Déployer un site statique", "body": "1. Build"})
        self.assertTrue(it["enabled"] and it["editable"])
        self.assertTrue((Path(self.tmp.name) / "skills/deploiement/SKILL.md").is_file())
        with self.assertRaises(ValueError):
            self.lib.save({"kind": "skill", "name": "deploiement", "description": "Déployer un site statique", "body": "x"})
        self.lib.save({"kind": "skill", "name": "deploiement", "description": "Déployer un site statique v2", "body": "2"}, overwrite=True)
        self.assertEqual(self.lib.get(it["id"])["body"].strip(), "2")
        self.assertEqual(self.lib.list("skill", "deploiement")["total"], 1)
        self.lib.delete(it["id"])
        self.assertEqual(self.lib.list("skill", "deploiement")["total"], 0)
        self.assertTrue(any((Path(self.tmp.name) / "skills_corbeille").rglob("SKILL.md")))

    def test_manual_file_and_toggle(self):
        write(Path(self.tmp.name) / "agents/redacteur.md", "---\nname: redacteur\ndescription: Rédige des articles de blog\n---\nTu es…")
        self.lib.reload()
        it = self.lib.list("agent", "redacteur")["items"][0]
        self.assertEqual(it["origin"], "user")
        self.lib.set_enabled(it["id"], False)
        self.assertFalse(Library(Path(self.tmp.name)).list("agent", "redacteur")["items"][0]["enabled"])

    def test_import_local_sans_ecrasement_ni_activation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            skill=root/"skills"/"calcul"
            skill.mkdir(parents=True)
            content="---\nname: calcul-local\ndescription: Calculer les valeurs théoriques\n---\nInstructions"
            (skill/"SKILL.md").write_text(content,encoding="utf-8")
            (skill/"script.py").write_text("raise RuntimeError('ne pas lancer')")
            (root/"agents").mkdir()
            (root/"agents"/"agent.md").write_text("---\nname: agent-local\ndescription: Agent de test local\n---\nInstructions",encoding="utf-8")
            r=self.lib.import_directory(root)
            self.assertEqual(r["imported"],2)
            self.assertEqual(self.lib.import_directory(root)["unchanged"],2)
            items=self.lib.list("skill","calcul-local",filter="lib")["items"]+self.lib.list("agent","agent-local",filter="lib")["items"]
            self.assertEqual(len(items),2)
            self.assertTrue(all(not it["enabled"] for it in items))
            self.assertFalse(list(Path(self.tmp.name).rglob("script.py")))
            self.lib.set_enabled(items[0]["id"],True)
            (skill/"SKILL.md").write_text(content+" nouvelle version",encoding="utf-8")
            self.assertEqual(self.lib.import_directory(root,"skill")["imported"],1)
            versions=self.lib.list("skill","calcul-local",filter="lib")["items"]
            self.assertEqual(len(versions),2)
            self.assertEqual(sum(it["enabled"] for it in versions),1)
            with self.assertRaises(ValueError):
                self.lib.import_directory(Path(self.tmp.name))

    def test_builtin_cannot_be_deleted_but_copied(self):
        cto = self.lib.list("agent", "cto", filter="builtin")["items"][0]
        with self.assertRaises(ValueError):
            self.lib.delete(cto["id"])
        copy = self.lib.copy(cto["id"], "mon-cto")
        self.assertTrue(copy["editable"])
        self.assertFalse(self.lib.public(self.lib._all()[cto["id"]])["enabled"])


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.repo = root / "repo"
        write(self.repo / "LICENSE", MIT)
        write(self.repo / "skills/alpha/SKILL.md", "---\nname: alpha\ndescription: Skill alpha de test\n---\nCorps alpha")
        write(self.repo / "skills/alpha/references/guide.md", "Référence")
        write(self.repo / "skills/alpha/scripts/run.py", "print('jamais exécuté')")
        write(self.repo / "skills/dup/SKILL.md", "---\nname: alpha\ndescription: Skill alpha de test\n---\nCorps alpha")
        write(self.repo / "skills/prop/SKILL.md", "---\nname: prop\ndescription: Skill propriétaire\nlicense: Proprietary\n---\nX")
        write(self.repo / "agents/reviewer.md", "---\nname: reviewer\ndescription: Relit le code\ntools: Read\n---\nTu es relecteur")
        write(self.repo / "agents/README.md", "---\nname: readme\ndescription: pas un agent\n---\nx")
        write(self.repo / "templates/agents/modele.md", "---\nname: skill_name\ndescription: modèle\n---\nx")
        write(self.repo / "docs/page.md", "---\nname: page\ndescription: Une page de doc\n---\nx")
        self.data = root / "data"
        self.lib = Library(self.data)

    def tearDown(self):
        self.tmp.cleanup()

    def test_install_tree(self):
        r = install_tree(self.repo, "test/repo", self.lib.dirs["skill"], self.lib.dirs["agent"])
        self.assertEqual((r["skills"], r["agents"], r["duplicates"], r["refused_license"]), (1, 1, 1, 1))
        self.lib.reload()
        alpha = self.lib.list("skill", "alpha")["items"][0]
        self.assertEqual(alpha["origin"], "lib")
        self.assertFalse(alpha["enabled"])
        self.assertEqual(alpha["license"], "MIT")
        self.assertTrue(alpha["scripts"])
        base = self.data / "skills/_bibliotheque/test--repo"
        self.assertTrue((base / "alpha/references/guide.md").is_file())
        self.assertFalse(any(base.rglob("*.py")))
        self.assertTrue((base / "LICENSE.txt").is_file())
        self.assertEqual(self.lib.list("agent", filter="lib")["total"], 1)

    def test_no_license_refused(self):
        (self.repo / "LICENSE").unlink()
        r = install_tree(self.repo, "test/repo", self.lib.dirs["skill"], self.lib.dirs["agent"])
        self.assertEqual(r["skills"] + r["agents"], 0)

    def test_reimport_replaces(self):
        install_tree(self.repo, "test/repo", self.lib.dirs["skill"], self.lib.dirs["agent"])
        (self.repo / "agents/reviewer.md").unlink()
        install_tree(self.repo, "test/repo", self.lib.dirs["skill"], self.lib.dirs["agent"])
        self.lib.reload()
        self.assertEqual(self.lib.list("agent", filter="lib")["total"], 0)

    def test_zip_extracts_only_markdown(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("repo-main/LICENSE", MIT)
            z.writestr("repo-main/skills/a/SKILL.md", "---\nname: a\ndescription: skill a\n---\nx")
            z.writestr("repo-main/skills/a/run.sh", "rm -rf /")
            z.writestr("repo-main/../evil.md", "x")
        out = Path(self.tmp.name) / "ex"
        _safe_extract_md(buf.getvalue(), out)
        self.assertTrue((out / "skills/a/SKILL.md").is_file())
        self.assertFalse((out / "skills/a/run.sh").exists())
        self.assertFalse((Path(self.tmp.name) / "evil.md").exists())
        self.assertIn("skills/a/run.sh", (out / ".atlas_files.txt").read_text())

    def test_licenses(self):
        self.assertEqual(detect_license(MIT), "MIT")
        self.assertEqual(detect_license("Apache License\nVersion 2.0, January 2004"), "Apache-2.0")
        self.assertIsNone(detect_license("All rights reserved."))

    def test_starter_and_config(self):
        imp = Importer(self.data, self.lib)
        try:
            self.assertTrue(all(r in {s["repo"] for s in SOURCES} for r in STARTER))
            st = imp.configure({"add": "https://github.com/exemple/skills", "interval_days": 3, "auto_update": True})
            self.assertIn("exemple/skills", [s["repo"] for s in st["sources"]])
            with self.assertRaises(ValueError):
                imp.configure({"add": "pas un dépôt"})
            with self.assertRaises(ValueError):
                imp.configure({"interval_days": 0})
            self.assertEqual(imp.status()["interval_days"], 3)
        finally:
            imp.close()

    def test_enable_many_once(self):
        install_tree(self.repo, "test/repo", self.lib.dirs["skill"], self.lib.dirs["agent"])
        self.lib.reload()
        ident = "lib:agent:test--repo/reviewer"
        self.assertEqual(self.lib.enable_many([ident], "t"), 1)
        self.lib.set_enabled(ident, False)
        self.assertEqual(self.lib.enable_many([ident], "t"), 0)
        self.assertFalse(self.lib.list("agent", filter="lib")["items"][0]["enabled"])

"""v0.43.0 : le panneau de code à droite de la discussion."""
import http.client
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from tests.test_online import ServerBase

STATIC = Path(__file__).parents[1] / "atlas" / "static"
CODE, APP, HTML = ((STATIC / n).read_text(encoding="utf-8") for n in ("code.js", "app.js", "index.html"))

# Partie de code.js qui n'a pas besoin de la page.
NODE = """
const fs=require("fs"),src=fs.readFileSync(0,"utf8").replace(/^\ufeff/,"");
const start=src.indexOf("// --- Lire les blocs"),end=src.indexOf("/** Remplit l'élément"),app=JSON.parse(process.argv[1]);
const go=new Function("RUN_ALIASES","BUILT","state",src.slice(start,end)+"return {artifactsOfChat,colorize,FAMILY_OF}");
const state={messages:[]},t=go(app.aliases,new RegExp(app.built,"i"),state);
"""


class PageTests(unittest.TestCase):
    def test_boutons_du_panneau(self):
        for key in ("version", "tabs", "run", "studio", "wrap", "copy", "download", "reload", "wide", "close", "output", "foot-text"):
            self.assertEqual(HTML.count(f'id="artifact-{key}"'), 1, key)
        for key in set(re.findall(r'"(artifact-[a-z-]+)"', CODE)) - {"artifact-wide"}:
            self.assertIn(f'id="{key}"', HTML)
        self.assertIn('data-info="panneaucode"', HTML)
        self.assertIn("  panneaucode:", APP)
        for name in ("panel-right", "wrap-text"):
            self.assertIn(f'id="i-{name}"', HTML)

    def test_charge_avant_app(self):
        self.assertLess(HTML.index('src="/code.js"'), HTML.index('src="/app.js"'))

    def test_le_code_n_est_jamais_interprete(self):
        self.assertNotRegex(CODE, r"innerHTML|insertAdjacentHTML|document\.write|\beval\(")


class ServedTests(ServerBase):
    def test_fichier_servi(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.app.server_port)
        self.addCleanup(conn.close)
        conn.request("GET", "/code.js")
        r = conn.getresponse()
        self.assertEqual((r.status, r.getheader("Content-Type")), (200, "application/javascript; charset=utf-8"))


@unittest.skipUnless(shutil.which("node"), "Node.js absent")
class NodeTests(unittest.TestCase):
    def node(self, script):
        aliases = dict(re.findall(r'"?([\w+]+)"?:"(\w+)"', re.search(r"const RUN_ALIASES=\{(.*?)\};", APP)[1]))
        built = re.search(r"const BUILT=/(.*)/i;", APP)[1]
        r = subprocess.run(["node", "-e", NODE + script, json.dumps({"aliases": aliases, "built": built})], input=CODE.encode(), capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        return json.loads(r.stdout)

    def test_blocs_et_versions(self):
        rows = self.node(r"""
          const F="```";state.messages=[{role:"user",content:F+"python\nnon\n"+F},{role:"assistant",content:["Voici",F+"py","# outil.py","x = 1",F,F+"chart","{}",F,F+"fichier:rapport.pdf","# T",F,
            F+"fichier:notes.md","# T",F+"python","print(1)",F,"fin",F,F+"html","<title>Jeu</title>",F,F+"python","",F,F+"sql","select 1"].join("\r\n")}];
          console.log(JSON.stringify(t.artifactsOfChat().map(a=>[a.kind,a.lang,a.title,a.content])))""")
        self.assertEqual(rows, [["code", "python", "outil.py", "# outil.py\nx = 1"], ["code", "md", "notes.md", "# T\n```python\nprint(1)\n```\nfin"],
                                ["html", "html", "Jeu", "<title>Jeu</title>"], ["code", "sql", "SQL", "select 1"]])

    def test_couleurs_sans_changer_le_texte(self):
        r = self.node(r"""
          const bad=[],odd=['x = "a\\"b" /* c */ // d # e -- f \'g\' `h` <a b="c"> #fff 12.5e3 é_1 {k: 1}\n"ouvert\n\'\'\'t\n[s]\n k: v\n'.repeat(300),'"'.repeat(20000),"/*".repeat(20000)," ".repeat(40000),
            "<script ".repeat(5000),"a".repeat(40000),"{a ".repeat(15000),"\n ".repeat(20000),"`${".repeat(15000)];
          const at=Date.now();for(const l of [...Object.keys(t.FAMILY_OF),"diff","inconnu",""])odd.forEach((s,i)=>{if(t.colorize(s,l).map(x=>x[1]).join("")!==s)bad.push(l+i)});
          const kinds=t.colorize('"' + '""a 2\nb 3"' + '""\ndef f(x):  # un\n  return 4','python').filter(x=>x[0]);
          console.log(JSON.stringify({bad,kinds,ms:Date.now()-at}))""")
        self.assertEqual(r["bad"], [])
        self.assertLess(r["ms"], 40000)           # un texte étrange ne fige pas la page
        self.assertEqual(r["kinds"], [["str", '"""a 2\nb 3"""'], ["kw", "def"], ["fn", "f"], ["com", "# un"], ["kw", "return"], ["num", "4"]])


if __name__ == "__main__":
    unittest.main()

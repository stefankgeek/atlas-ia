"""v0.46.0 : les options du message, derrière un seul bouton."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

STATIC = Path(__file__).parents[1] / "atlas" / "static"
APP, AGENT, HTML, CSS = ((STATIC / n).read_text(encoding="utf-8") for n in ("app.js", "agent.js", "index.html", "style.css"))
OPTIONS = ["model", "web-mode", "use-think", "use-think-auto", "use-memory", "freedom", "persona", "reply-style", "chat-agent", "use-skills", "use-connectors", "use-team", "use-experts"]


class PageTests(unittest.TestCase):
    def test_toutes_les_options_sont_derriere_le_bouton(self):
        start = HTML.index('id="chat-options"')
        box = HTML[start:HTML.index('class="composer-controls"', start)]
        self.assertEqual([i for i in re.findall(r'<(?:select|input)\b[^>]*\bid="([^"]+)"', box)], OPTIONS)
        self.assertIn('id="chat-options" class="controls-left hidden"', HTML)          # cachées au départ
        self.assertRegex(HTML, r'id="options-toggle"[^>]*aria-expanded="false" aria-controls="chat-options"')
        self.assertIn('data-info="optionschat"', box)
        self.assertIn("  optionschat:", APP)

    def test_ancien_bouton_retire(self):
        for source in (APP, AGENT, HTML, CSS):
            self.assertNotRegex(source, r"more-options|rare-options|moreOptions|Plus d'options")


@unittest.skipUnless(shutil.which("node"), "Node.js absent")
class ResumeTests(unittest.TestCase):
    def resume(self, **changed):
        """Texte écrit à côté du bouton, options cachées."""
        code = APP[APP.index("function optionsNow(){"):]
        code = code[:code.index("\n}") + 2]
        script = """
const [code,changed]=JSON.parse(require("fs").readFileSync(0,"utf8")),nodes={},base={"web-mode":"auto",freedom:"normal",persona:"general","reply-style":"normal","chat-agent":"auto","use-think-auto":true,"use-memory":true,"use-skills":true,"use-connectors":true};
const $=id=>nodes[id]??={value:"",checked:false,textContent:"",classList:{contains:()=>true},selectedOptions:[{textContent:"Automatique (matériel)"}]};
for(const [id,v] of Object.entries({...base,...changed})){const n=$(id);if(typeof v==="boolean")n.checked=v;else{n.value=v;if(id!=="model"&&id in changed)n.selectedOptions=[{textContent:v}]}}
$("use-connectors-wrap").classList.contains=()=>false;
new Function("$",code+";optionsNow()")($);console.log(JSON.stringify($("options-now").textContent));"""
        r = subprocess.run(["node", "-e", script], input=json.dumps([code, changed]).encode(), capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        return json.loads(r.stdout)

    def test_seulement_ce_qui_a_change(self):
        self.assertEqual(self.resume(), "Automatique")
        self.assertEqual(self.resume(**{"web-mode": "deep", "use-think": True, "use-memory": False}), "Automatique · Recherche approfondie · Réflexion · Sans mémoire")
        self.assertEqual(self.resume(**{"use-think-auto": False}), "Automatique · Sans réflexion")
        self.assertEqual(self.resume(freedom="Extrême", **{"chat-agent": "none", "use-connectors": False}), "Extrême · Sans agent · Sans connecteurs")


if __name__ == "__main__":
    unittest.main()

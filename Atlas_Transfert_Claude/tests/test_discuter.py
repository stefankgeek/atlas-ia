"""v0.80.1 : « Discuter » (menu Assistant) et « Discuter avec lui » (fiche d'agent) ont un effet visible."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

STATIC = Path(__file__).parents[1] / "atlas" / "static"
APP, AGENT = ((STATIC / n).read_text(encoding="utf-8") for n in ("app.js", "agent.js"))


def cut(source, start, end):
    code = source[source.index(start):]
    return code[:code.index(end) + len(end)]


@unittest.skipUnless(shutil.which("node"), "Node.js absent")
class DiscuterTests(unittest.TestCase):
    def talk(self, ident, total=450):
        """Choisit un agent parmi `total` agents allumés, servis par 200 au plus comme le fait le serveur."""
        code = cut(APP, "async function loadChatAgents(){", "\n}") + "\n" + cut(AGENT, "async function talk(id){", "\n  }")
        script = """
const [code,id,total]=JSON.parse(require("fs").readFileSync(0,"utf8")),nodes={},done=[];
const el=(t,c,x)=>({textContent:x});
const $=i=>nodes[i]??={value:"auto",checked:false,options:[],replaceChildren(){this.options=[]},append(...o){this.options.push(...o)}};
const api=async u=>{const o=Number(new URL(u,"http://x").searchParams.get("offset"));return {total,items:Array.from({length:Math.max(0,Math.min(200,total-o))},(_,i)=>({id:"a"+(o+i),name:"A"+(o+i)}))}};
new Function("$","el","api","optionsNow","goToChat",code+";return talk")($,el,api,()=>{},()=>done.push(1))(id)
 .then(()=>"",e=>e.message).then(error=>console.log(JSON.stringify({agent:$("chat-agent").value,shown:done.length,error})));"""
        r = subprocess.run(["node", "-e", script], input=json.dumps([code, ident, total]).encode(), capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        return json.loads(r.stdout)

    def test_agent_au_dela_de_200(self):
        self.assertEqual(self.talk("a449"), {"agent": "a449", "shown": 1, "error": ""})

    def test_agent_eteint_est_dit(self):
        r = self.talk("absent")
        self.assertEqual((r["agent"], r["shown"]), ("auto", 0))
        self.assertIn("éteint", r["error"])

    def test_le_menu_montre_la_discussion(self):
        self.assertIn('$("chat-open").closest("details").open=false;goToChat()', APP)
        self.assertIn('classList.add("here")', cut(APP, "function goToChat(){", "\n}"))
        self.assertIn(".composer.here{", (STATIC / "style.css").read_text(encoding="utf-8"))

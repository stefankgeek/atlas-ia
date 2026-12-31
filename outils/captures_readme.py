"""Refait les captures générales de docs/captures : python outils/captures_readme.py

Même Atlas fictif que captures_manuel.py : aucune information personnelle ne peut apparaître. Les autres images du dossier
montrent un travail en cours (carte électronique, travaux, thèmes) et se refont à la main.
"""
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from captures_manuel import ROOT, server

SCREENS = {"accueil": "", "accueil-sombre": "", "catalogue": "catalogue-open", "mes-ia": "installed-open", "qui-fait-quoi": "router-open",
           "ia-en-ligne": "online-open", "labo-neuronal": "neurolab-open", "studio": "studio-open", "manuel": "manual-open"}
SCRIPT = """
const {chromium}=require("playwright");const [url,out,list]=process.argv.slice(1);
(async()=>{const b=await chromium.launch({args:["--lang=fr-FR"]});
for(const [name,button] of Object.entries(JSON.parse(list))){
  const p=await b.newPage({viewport:{width:1280,height:960},deviceScaleFactor:1.25,locale:"fr-FR",colorScheme:name.endsWith("sombre")?"dark":"light"});
  await p.goto(url);await p.waitForTimeout(2500);
  await p.evaluate(()=>document.querySelectorAll("dialog[open]").forEach(d=>d.close()));
  await p.evaluate(()=>document.querySelectorAll(".diag-banner").forEach(b=>b.remove()));
  if(button){await p.evaluate(id=>document.getElementById(id).click(),button);await p.waitForTimeout(2000)}
  await p.screenshot({path:out+"/"+name+".png"});await p.close()}
await b.close()})().catch(e=>{console.error(e);process.exit(1)});
"""


def main():
    import json
    from PIL import Image
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        home = Path(tmp) / "moi"
        home.mkdir()
        os.environ.update(HOME=str(home), USERPROFILE=str(home), LOCALAPPDATA=str(home / "AppData"))
        code = subprocess.run(["node", "-e", SCRIPT, server(home / "donnees"), tmp, json.dumps(SCREENS)]).returncode
        for name in SCREENS if not code else []:
            Image.open(io.BytesIO((Path(tmp) / f"{name}.png").read_bytes())).convert("RGB").save(ROOT / "docs/captures" / f"{name}.webp", quality=80, method=6)
        sys.stdout.flush()
        os._exit(code)          # sans attendre les tâches de fond du serveur d'essai


if __name__ == "__main__":
    main()

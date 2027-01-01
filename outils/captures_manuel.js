// Appelé par captures_manuel.py : ouvre chaque réglage, écrit les valeurs d'exemple, l'entoure et le photographie.
const fs=require("fs"),path=require("path"),{chromium}=require("playwright");
const [url,list,out]=process.argv.slice(2);
const CSS=`*{animation:none!important;transition:none!important;caret-color:transparent!important}
dialog[open]{position:absolute!important;margin:20px auto!important;max-height:none!important}
.sidebar-bottom{position:static!important}
.dialog-body,.guide-body{max-height:none!important;overflow:visible!important}`;

(async()=>{
  const browser=await chromium.launch({args:["--lang=fr-FR"],env:{...process.env,LANGUAGE:"fr"}});let failed=0;
  // Écrans qui n'existent qu'avec un projet ouvert ou un aperçu affiché.
  const PREPARE={"projet-fichiers":()=>openProject(state.projects?.[0]?.id||1),"projet-memoire":()=>openProject(state.projects?.[0]?.id||1),
    "apercu-artefact":async()=>{await new Promise(r=>setTimeout(r,1500));openArtifact({kind:"html",title:"Ma page",content:"<h1>Bonjour</h1><p>Ma première page créée avec Atlas.</p>"})}};
  // Un programme et sa correction, ouverts dans le panneau de droite.
  const partage=button=>new Function("return (async()=>{document.getElementById('pcs-open').click();for(let i=0;i<200&&!document.querySelector('.pc-link');i++)await new Promise(r=>setTimeout(r,100));"+button+".click();await new Promise(r=>setTimeout(r,600))})()");
  PREPARE["partage-choix"]=partage("document.querySelector('.pc-link .button-row button')");PREPARE["versions-remplacees"]=partage("document.getElementById('pc-versions-open')");
  PREPARE["code-a-droite"]=async()=>{await new Promise(r=>setTimeout(r,1500));
    const code=(tri)=>"```python\n# ranger_photos.py\nfrom datetime import datetime\nfrom pathlib import Path\n\nDOSSIER = Path(\"Photos\")\nTYPES = {\".jpg\", \".jpeg\", \".png\"}\n\n\ndef ranger(dossier):\n    \"\"\"Range chaque photo dans un dossier par "+tri[0]+".\"\"\"\n    total = 0\n    for photo in list(dossier.iterdir()):\n        if photo.suffix.lower() not in TYPES:\n            continue\n        date = datetime.fromtimestamp(photo.stat().st_mtime)\n        cible = dossier / date.strftime(\""+tri[1]+"\")\n        cible.mkdir(exist_ok=True)\n        photo.rename(cible / photo.name)\n        total += 1\n    return total\n\n\nprint(ranger(DOSSIER), \"photos rangées\")\n```";
    state.chat=1;state.messages=[{id:1,role:"user",content:"Écris un programme Python qui range mes photos par date.",metadata:{}},{id:2,role:"assistant",content:code(["année","%Y"]),metadata:{model:"qwen3:8b"}},
      {id:3,role:"user",content:"Plutôt par mois.",metadata:{}},{id:4,role:"assistant",content:"Voici la nouvelle version.\n\n"+code(["mois","%Y-%m"]),metadata:{model:"qwen3:8b"}}];renderMessages();
    const all=document.querySelectorAll(".open-side");all[all.length-1].click()};
  // Une page web d'exemple, avec le tiroir que décrit chaque fiche.
  const pageWeb=async(auto)=>{
    await new Promise(r=>setTimeout(r,1500));localStorage.setItem("atlas-trois",auto?"1":"0");
    const card=(i,t,d,p)=>'<article><i data-icone="'+i+'"></i><h3>'+t+"</h3><p>"+d+"</p><b>"+p+"</b></article>";
    const content='<!DOCTYPE html><html lang="fr" data-atlas data-style="artisan"><head><title>Le Fournil</title></head><body><header><strong>Le Fournil</strong><nav><a href="#pains">Nos pains</a></nav></header><main><section class="hero"><div><h1>Du pain chaud, chaque matin</h1><p>Farine locale et levain maison.</p><a class="btn" href="#pains">Voir nos pains</a></div><figure data-image="collines" data-icone="croissant"></figure></section><section id="pains"><h2>Nos pains du jour</h2><div class="cartes">'+card("wheat","La miche au levain","Croûte épaisse, mie souple.","5,80 €")+card("croissant","La baguette","Trois fournées par jour.","1,40 €")+"</div></section></main><footer>Le Fournil</footer></body></html>";
    if(auto)atelier.fresh=content;openArtifact({kind:"html",title:"Le Fournil",content});await new Promise(r=>setTimeout(r,2500))};
  const tiroir=(name,then)=>new Function("return ("+pageWeb+")(false).then(async()=>{document.getElementById('atelier-"+name+"').click();await new Promise(r=>setTimeout(r,2500));"+(then||"")+"})");
  PREPARE["page-web"]=new Function("return ("+pageWeb+")(true)");
  for(const [id,name] of [["page-style","style"],["page-ambiance","style"],["page-retoucher","retouche"],["page-controle","controle"],["page-site","ajouter"]])PREPARE[id]=tiroir(name,id==="page-ambiance"?"document.getElementById('atelier-site').scrollIntoView({block:'center'})":"");
  PREPARE["choix-automatique"]=async()=>{await new Promise(r=>setTimeout(r,1000));$("skills-open").click();await new Promise(r=>setTimeout(r,800));
    $("select-try").value="Vérifie la sécurité de mon formulaire";$("select-preview").click();await new Promise(r=>setTimeout(r,1000))};
  PREPARE["neural-live"]=async()=>{await new Promise(r=>setTimeout(r,1500));document.getElementById("neural-open").click();await new Promise(r=>setTimeout(r,6000))};
  // La même vue, tournée vers ce que décrit chaque fiche.
  const neural=(act)=>new Function("return (async()=>{const wait=ms=>new Promise(r=>setTimeout(r,ms));await wait(1500);document.getElementById('neural-open').click();await wait(3500);const v=[...NeuralLive.feed.views].find(v=>!v.mini);v.turn=false;"+act+";await wait(6000)})()");
  PREPARE["neural-live-couleurs"]=neural("v.go({region:'mem'})");PREPARE["neural-live-pc"]=neural("v.select('dev:chez');v.go({id:'dev:chez'})");
  PREPARE["coder-dossier"]=()=>agentPanel.show("d".repeat(12));PREPARE["continuer-travail"]=()=>agentPanel.show("c".repeat(12));
  PREPARE["avant-apres"]=async()=>{await agentPanel.show("c".repeat(12));document.querySelector(".agent-diff").open=true;await new Promise(r=>setTimeout(r,800))};
  for(const id of ["programme-atlas","programme-installer"])PREPARE[id]=async()=>{await agentPanel.show("");document.getElementById("program-panel").open=true;await new Promise(r=>setTimeout(r,800))};
  PREPARE["suivre-travail"]=()=>agentPanel.show("a".repeat(12));
  for(const id of ["pcb-corriger","pcb-simulation","pcb-realiste","pcb-gerber"])PREPARE[id]=async()=>{await pcb.launch();await pcb.enter((await api("/api/pcb")).projets[0].id)};
  PREPARE["diagnostic-console"]=async()=>{localStorage.setItem("atlas-diagnostic","");await savoir.launch("","switch");
    for(const t of ["Elle ne charge pas","Non","Non"])[...document.querySelectorAll("#savoir-diagnostic .diag-step button")].find(b=>b.textContent===t).click();scrollTo(0,0)};
  PREPARE["variantes-skill"]=async()=>{const pause=ms=>new Promise(r=>setTimeout(r,ms));document.getElementById("skills-open").click();await pause(3000);await showVariants({name:"relecture-de-devis"});await pause(1500);for(const n of $("skill-variants-panel").parentElement.children)if(n.id!=="skill-variants-panel")n.style.display="none"};
  PREPARE["pcb-programme"]=async()=>{await pcb.launch();await pcb.enter((await api("/api/pcb")).projets.find(p=>p.nom==="Lampe de nuit").id);document.querySelector("#pcb-programme details").open=true};
  PREPARE["pcb-bibliotheque"]=async()=>{await pcb.launch();await pcb.enter((await api("/api/pcb")).projets[0].id);$("pcb-find-text").value="capteur de pression";$("pcb-find").requestSubmit();
    for(let i=0;i<50&&!$("pcb-found").children.length;i++)await new Promise(r=>setTimeout(r,100))};
  PREPARE["pcb-catalogue"]=async()=>{await pcb.launch();$("pcb-shop-find").value="BME280";$("pcb-shop-form").requestSubmit();for(let i=0;i<50&&!$("pcb-shop-found").children.length;i++)await new Promise(r=>setTimeout(r,100))};
  PREPARE["pcb-acheter"]=async()=>{await pcb.launch();await pcb.enter((await api("/api/pcb")).projets[0].id);$("pcb-propose").click();for(let i=0;i<50&&!document.querySelector("#pcb-bom a");i++)await new Promise(r=>setTimeout(r,100))};
  PREPARE["pcb-discussion"]=async()=>{await new Promise(r=>setTimeout(r,1500));const id=(await api("/api/pcb")).projets[0].id;state.chat=1;
    state.messages=[{id:1,role:"user",content:"Crée un PCB qui fait clignoter une LED avec une pile 9 V.",metadata:{}},{id:2,role:"assistant",content:"**Clignotant à NE555** : la carte est prête. Pour changer quelque chose, écris-le ici.",metadata:{pcb:{id}}}];renderMessages();
    for(let i=0;i<80&&!document.querySelector(".pcb-live .pcb-picture[src]");i++)await new Promise(r=>setTimeout(r,100))};
  // Fichiers d'exemple, joints comme si on les avait glissés.
  PREPARE["joindre-fichier"]=async()=>{
    const c=document.createElement("canvas");c.width=800;c.height=600;const g=c.getContext("2d");
    const sky=g.createLinearGradient(0,0,0,600);sky.addColorStop(0,"#79b8d8");sky.addColorStop(1,"#f6d9b0");g.fillStyle=sky;g.fillRect(0,0,800,600);
    g.fillStyle="#fff3c4";g.beginPath();g.arc(590,170,60,0,7);g.fill();
    for(const [color,y,points] of [["#5d8a8f",0,[[0,420],[210,220],[380,400],[560,260],[800,430]]],["#2f5d57",0,[[0,500],[260,380],[520,500],[800,400]]]]){g.fillStyle=color;g.beginPath();g.moveTo(0,600);points.forEach(p=>g.lineTo(...p));g.lineTo(800,600);g.fill()}
    const photo=new File([await new Promise(r=>c.toBlob(r,"image/jpeg"))],"vacances.jpg",{type:"image/jpeg"});
    const lines=["Facture","","Atelier Dupont","Peinture du salon : 480 euros","Fournitures : 95 euros","","Total : 575 euros"];
    const text="BT /F 26 Tf 60 740 Td 34 TL "+lines.map(l=>"("+l+") Tj T*").join(" ")+" ET";
    const pdf="%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>>>>>>>endobj\n4 0 obj<</Length "+text.length+">>stream\n"+text+"\nendstream endobj\ntrailer<</Root 1 0 R/Size 5>>\nstartxref\n0\n%%EOF";
    await attachFiles([photo,new File([pdf],"facture.pdf"),new File(["Mois;Ventes;Achats\nJanvier;1200;800\nFévrier;1350;760\nMars;1580;910\nAvril;1490;870\n"],"ventes.csv")]);
  };
  PREPARE["joindre-dossier"]=async()=>{
    const files={"README.md":"# Jeu de course\nUn petit jeu en Python.\n","src/main.py":"from piste import Piste\n\nPiste().lancer()\n","src/piste.py":"class Piste:\n    def lancer(self):\n        print('Partez !')\n","tests/test_piste.py":"import unittest\n","images/voiture.svg":"<svg xmlns='http://www.w3.org/2000/svg'/>"};
    await attachFolder(Object.entries(files).map(([p,t])=>({path:"JeuDeCourse/"+p,file:new File([t],p.split("/").pop())})));$("prompt").value="Ajoute un chronomètre dans src/piste.py, sans rien simplifier.";
  };
  PREPARE["dossier-complet"]=async()=>{
    const files={"README.md":"# Jeu de course\nUn petit jeu en Python.\n","src/main.py":"from piste import Piste\n\nPiste().lancer()\n","src/piste.py":"class Piste:\n    def lancer(self):\n        print('Partez !')\n","tests/test_piste.py":"import unittest\n","images/voiture.svg":"<svg xmlns='http://www.w3.org/2000/svg'/>"};
    await attachFolder(Object.entries(files).map(([p,t])=>({path:"JeuDeCourse/"+p,file:new File([t],p.split("/").pop())})));
    const joined=state.attachments;state.attachments=[];renderAttachments();$("prompt").value="";state.chat=1;
    state.messages=[{id:1,role:"user",content:"Ajoute un chronomètre dans src/piste.py, sans rien simplifier.",metadata:{files:joined}},{id:2,role:"assistant",metadata:{model:"qwen3:8b"},content:"Le chronomètre est ajouté, avec son test.\n\n```fichier:JeuDeCourse/src/piste.py\nimport time\n\nclass Piste:\n    def lancer(self):\n        self.depart = time.monotonic()\n        print('Partez !')\n```\n\n```fichier:JeuDeCourse/tests/test_chrono.py\nimport unittest\n```"}];
    renderMessages();document.querySelector(".folder-card details").open=true;await new Promise(r=>setTimeout(r,800));document.querySelector(".folder-card").scrollIntoView({block:"end"})};
  PREPARE["fiches-ia"]=async()=>{$("fiches-open").click();await new Promise(r=>setTimeout(r,600));$("fiche-way-ailleurs").click();$("fiche-topic").value="purger un radiateur"};
  PREPARE["explorateur-fiches"]=async()=>{$("explorer-dialog").showModal();await loadExplorer();for(const d of $("explorer-trips").querySelectorAll("details"))d.open=true};
  PREPARE["plugins-decouvrir"]=async()=>{$("plugins-open").click();await new Promise(r=>setTimeout(r,900));$("plugins-query").value="modifier un classeur Excel";$("plugins-query").dispatchEvent(new Event("input"));await new Promise(r=>setTimeout(r,1200))};
  PREPARE["plugins-ajouter"]=async()=>{$("plugins-open").click();await new Promise(r=>setTimeout(r,900));$("plugins-add").open=true};
  PREPARE["plugins-chat"]=async()=>{await new Promise(r=>setTimeout(r,1500));state.chat=1;const p={id:"excel",name:"Excel",version:"2.6.6"};state.messages=[{id:1,role:"user",content:"Ajoute le total des ventes dans mon classeur.",metadata:{}},
    {id:2,role:"assistant",content:"Le total est ajouté en bas de la colonne « Ventes » : **4 130 €**.",metadata:{model:"qwen3:8b",tools:[{name:"a",label:"Excel : read_range",plugin:p,tool:"read_range",arguments:{},result:"3 lignes"},{name:"b",label:"Excel : write_range",plugin:p,tool:"write_range",arguments:{},result:"Écrit"}]}}];renderMessages()};
  PREPARE["savoir-technique"]=async()=>{await savoir.launch();$("savoir-text").value="PS4 lumière bleue";$("savoir-form").requestSubmit()};
  PREPARE["fichier-protege"]=()=>{askPassword("bulletin-de-paie.pdf","Ce PDF est protégé par un mot de passe.");$("file-password").value="exemple"};
  // Une fiche proposée dans la discussion, comme après « Crée un agent qui… ».
  PREPARE["creer-discussion"]=async()=>{await new Promise(r=>setTimeout(r,1500));state.chat=1;state.messages=[{id:1,role:"user",content:"Crée un agent qui relit mes devis et refait les calculs.",metadata:{}},
    {id:2,role:"assistant",content:"Voici l'agent **relecteur-de-devis** que je te propose.",metadata:{creation:{added:[],items:[{kind:"agent",name:"relecteur-de-devis",description:"Relit un devis, refait les calculs et signale les erreurs. À utiliser pour contrôler un devis avant de le signer.",body:"Tu es un relecteur attentif.\n1. Lis tout le devis.\n2. Refais chaque calcul.\n3. Liste les erreurs dans un tableau."}]}}}];renderMessages();document.querySelector(".creation-card details").open=true};
  PREPARE["corriger-atlas"]=async()=>{await new Promise(r=>setTimeout(r,1500));state.chat=1;const question="Quelle est la tension d'alimentation d'un ESP32 ?";state.messages=[{id:1,role:"user",content:question,metadata:{}},{id:2,role:"assistant",content:"Un ESP32 s'alimente en 5 V.",metadata:{model:"qwen3:8b"}},{id:3,role:"user",content:"non, c'est 3,3 V, pas 5 V",metadata:{}},
    {id:4,role:"assistant",content:"Tu as raison : un ESP32 s'alimente en 3,3 V.",metadata:{model:"qwen3:8b",erreur:{key:"x",etat:"retenue",question,right:"c'est 3,3 V, pas 5 V",solo:true}}}];renderMessages()};
  PREPARE["telecharger"]=()=>{downloadBlob("rapport.docx",new Blob([new Uint8Array(148000)]))};
  PREPARE["creer-document"]=async()=>{await new Promise(r=>setTimeout(r,1500));state.chat=1;state.messages=[{id:1,role:"user",content:"Fais-moi un tableau Excel de mes ventes du trimestre.",metadata:{}},
    {id:2,role:"assistant",metadata:{model:"qwen3:8b"},content:"Voici ton tableau.\n\n```fichier:ventes.xlsx\nMois;Ventes;Achats;Reste\nJanvier;1200;800;400\nFévrier;1350;760;590\nMars;1580;910;670\n```"}];renderMessages();
    for(let i=0;i<50&&!document.querySelector(".file-block .thumb-image");i++)await new Promise(r=>setTimeout(r,100))};
  const queue=JSON.parse(fs.readFileSync(list,"utf8"));
  const worker=async()=>{
  const page=await browser.newPage({viewport:{width:1180,height:900},deviceScaleFactor:1.6,bypassCSP:true,locale:"fr-FR"});
  let busy=0,last=0;for(const [e,n] of [["request",1],["requestfinished",-1],["requestfailed",-1]])page.on(e,()=>{busy+=n;last=Date.now()});
  const calm=async()=>{for(let i=0;i<80&&(busy>0||Date.now()-last<400);i++)await page.waitForTimeout(100)};
  page.on("dialog",d=>d.dismiss());page.on("pageerror",e=>console.log("  erreur de page :",e.message));
  for(let s;(s=queue.shift());){
    try{
      // Cette fiche explique le mode Intensif : le parc fictif le montre choisi.
      await page.unroute("**/api/parc*").catch(()=>{});
      if(s.id==="parc-intensif")await page.route("**/api/parc*",async r=>{const a=await r.fetch();await r.fulfill({response:a,json:{...await a.json(),mode:"intensif"}})});
      await page.goto(url);await page.waitForFunction(()=>state.status);await page.addStyleTag({content:CSS});
      const inDialog=await page.evaluate(s=>{const n=document.querySelector(s.montre);return n?!!n.closest("dialog"):true},s);
      if(PREPARE[s.id]){await page.evaluate(PREPARE[s.id]);await page.waitForTimeout(900)}
      else if(inDialog){
        if(s.ouvre.startsWith("evotab:")){const t=s.ouvre.slice(7);await page.evaluate(t=>{document.querySelector(".evo-nav").click();document.querySelector('.evo-tabs [data-tab="'+t+'"]').click()},t)}
        else await page.evaluate(id=>document.getElementById(id).click(),s.ouvre);
        await page.waitForSelector("dialog[open]");
      }
      await page.waitForFunction(q=>document.querySelector(q),s.montre,{timeout:8000});
      await page.waitForTimeout(500);await calm();
      await page.waitForFunction(()=>![...document.querySelectorAll("dialog[open] .pill,dialog[open] #diag-state")].some(n=>n.textContent.startsWith("Vérification")),null,{timeout:8000});
      const box=await page.evaluate(s=>{
        const set=(id,v)=>{const n=document.getElementById(id);n.value=v;n.dispatchEvent(new Event("input",{bubbles:true}));n.dispatchEvent(new Event("change",{bubbles:true}))};
        for(const [id,v] of Object.entries(s.saisie))set(id,v);
        // Rien de propre à la machine qui fait les captures.
        const put=(id,t)=>{const n=document.getElementById(id);if(n)n.textContent=t};
        document.getElementById("rig-name").value=s.saisie["rig-name"]||"Mon PC";document.activeElement?.blur();
        put("data-path","C:\\Users\\moi\\AppData\\Local\\Atlas IA Local");put("project-folder","Dossier des fichiers du projet : C:\\Users\\moi\\Documents\\Atlas\\Mon jeu vidéo");put("catalogue-distributed-info","Dossier : C:\\Users\\moi\\AppData\\Local\\Atlas IA Local\\neuronal · 60 Gio libres.");put("workspace-path","C:\\Users\\moi\\Documents\\Atlas");
        const first=document.querySelector(s.montre),custom=!s.reglages.length||s.montre!=="#"+s.reglages[0];
        const dialog=first.closest("dialog"),seen=n=>n&&n.getClientRects().length>0;
        const zone=n=>n.matches("input,select,textarea")?n.closest("label")||n:n;
        let marked=(custom?[first]:s.reglages.map(id=>document.getElementById(id))).filter(n=>n.closest("dialog")===dialog);
        marked.forEach(reveal);
        marked=[...new Set(marked.map(zone))].filter(seen);
        if(!marked.length)return null;
        // Une fiche peut porter sur plusieurs parties d'un écran : la capture montre celle du premier réglage.
        const area=marked[0].closest(".panel,section.manual,.composer,.topbar,.brand,.sidebar-bottom,.chat-search")||marked[0].closest("dialog")||marked[0].parentElement;
        const near=marked.filter(n=>area.contains(n));marked=near.length?near:[marked[0]];
        if(first.closest('.sidebar'))first.scrollIntoView({block:'center'});
        const rect=n=>{const r=n.getBoundingClientRect();return{x:r.x+scrollX,y:r.y+scrollY,r:r.right+scrollX,b:r.bottom+scrollY}};
        const union=l=>({x:Math.min(...l.map(r=>r.x)),y:Math.min(...l.map(r=>r.y)),r:Math.max(...l.map(r=>r.r)),b:Math.max(...l.map(r=>r.b))});
        const rows=marked.map(rect),all=union(rows),a=rect(area),host=dialog||document.body,h=rect(host);
        for(const r of rows.length<=3?rows:[all]){
          const m=document.createElement("div");
          m.style.cssText=`position:absolute;z-index:99;pointer-events:none;border:3px solid #e07a2f;border-radius:9px;left:${r.x-h.x-6}px;top:${r.y-h.y-5}px;width:${r.r-r.x+12}px;height:${r.b-r.y+10}px`;
          if(!dialog)document.body.style.position="relative";host.append(m);
        }
        // Cadre : la partie de l'écran, limitée autour du réglage quand elle est trop haute.
        const MAX=marked[0].closest(".sidebar")?300:560;let y=Math.min(a.y,all.y)-14,b=Math.max(a.b,all.b)+14;
        if(b-y>MAX){const h=Math.max(MAX,all.b-all.y+60);const want=Math.max(y,(all.y+all.b)/2-h/2);b=Math.min(b,want+h);y=Math.max(y,b-h)}
        let x=Math.min(a.x,all.x)-14,r=Math.max(a.r,all.r)+14;
        if(dialog){x=Math.max(x,h.x);r=Math.min(r,h.r);y=Math.max(y,h.y);b=Math.min(b,h.b)}
        else{if(b-y<200){const c=(y+b)/2;y=c-100;b=c+100}if(r-x<264)r=x+264}
        if(marked[0].closest(".sidebar")){x=0;r=264}
        x=Math.max(0,x);y=Math.max(0,y);r=Math.min(r,innerWidth);
        return{x,y,width:r-x,height:b-y};
      },s);
      if(!box){console.log("masqué :",s.id);failed++;continue}
      // La fenêtre s'agrandit pour contenir la zone : un élément hors de l'écran serait blanc.
      if(inDialog)await page.setViewportSize({width:1180,height:Math.max(900,Math.ceil(box.y+box.height+20))});
      await page.screenshot({path:path.join(out,s.id+".png"),clip:box});
      await page.setViewportSize({width:1180,height:900});
    }catch(e){console.log("échec :",s.id,e.message.split("\n")[0]);failed++}
  }
  };
  await Promise.all([1,2,3,4].map(worker));
  await browser.close();process.exit(failed?1:0);
})();

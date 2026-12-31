"use strict";
// Mes fiches (v0.80.0) : des fiches de savoir-faire écrites par la personne, avec son IA ou reçues d'ailleurs. Utilise app.js et agent.js.
const sheets=(()=>{
  const BOXES={sujet:"fiche-sujet",quand:"fiche-quand",etapes:"fiche-etapes",eviter:"fiche-eviter",verifier:"fiche-verifier"},WAYS=["main","ia","ailleurs"];
  const post=(act,body)=>api("/api/fiches/"+act,body);
  let data=null,editing=0,origin="moi",writing=false;
  const say=(text,bad)=>{const p=$("fiche-message");p.textContent=text;p.classList.toggle("warning-text",!!bad);hear("")};
  /** Message à côté des boutons « Préparer », « Ranger » et « Importer ». */
  const hear=(text,bad)=>{const p=$("fiche-progress");p.textContent=text;p.classList.toggle("warning-text",!!bad)};
  const told=(text,bad)=>{const p=$("fiches-message");p.textContent=text;p.classList.toggle("warning-text",!!bad)};
  const lines=v=>Array.isArray(v)?v.join("\n"):v||"";
  const now=()=>Object.fromEntries(Object.entries(BOXES).map(([k,id])=>[k,$(id).value]));
  const filled=()=>Object.values(now()).some(v=>v.trim());
  const cancel=()=>$("fiche-cancel").classList.toggle("hidden",!editing&&!filled());

  function way(name){
    for(const w of WAYS){$("fiche-way-"+w).setAttribute("aria-selected",w===name);$("fiche-way-"+w).className=w===name?"primary":"secondary";if(w!=="main")$("fiche-by-"+w).classList.toggle("hidden",w!==name)}
    say("");
  }
  /** Remplit les cases. `from` : moi, ia ou ailleurs. */
  function fill(f,from,id=0,pending=false){
    for(const [k,box] of Object.entries(BOXES))$(box).value=lines(f?.[k]);
    editing=id;origin=from;$("fiche-heading").textContent=id?"Modifier la fiche":"La fiche";$("fiche-save").textContent=id?"Enregistrer les changements":"Enregistrer la fiche";
    cancel();$("fiche-checked-row").classList.toggle("hidden",from!=="ailleurs");$("fiche-checked").checked=from==="ailleurs"&&!!id&&!pending;
    $("fiche-same").classList.add("hidden");
  }
  const replaceOk=()=>!filled()||confirm("Remplacer ce qui est déjà dans les cases ?");
  /** « Une fiche semblable existe » : la personne choisit. */
  function same(rows,again){
    const box=$("fiche-same"),bar=el("div","button-row");
    for(const r of rows.filter(r=>r.a_toi))bar.append(button("Ouvrir « "+r.titre+" »",()=>edit(r.id),"secondary"));
    if(again)bar.append(button("Enregistrer quand même",again,"secondary"));
    box.replaceChildren(el("p","","Une fiche semblable existe déjà : "+rows.map(r=>"« "+r.titre+" »"+(r.a_toi?"":" (écrite par Atlas)")).join(", ")+"."),bar);box.classList.remove("hidden");
  }
  async function save(force){
    const b=$("fiche-save");b.disabled=true;say("");
    try{
      const r=await post("enregistrer",{id:editing,fiche:now(),origine:origin,verifiee:$("fiche-checked").checked,quand_meme:force===true});
      if(!r.id){same(r.semblables,()=>save(true));say("Rien n'est encore enregistré.");return}
      fill(null,"moi");for(const id of ["fiche-raw","fiche-paste"])$(id).value="";
      await load();say(data.fiches.find(f=>f.id===r.id)?.allumee===false?"Changements enregistrés. La fiche reste éteinte.":"Fiche enregistrée. Atlas s'en sert dès ta prochaine question sur ce sujet.");
    }catch(e){say(e.message,true)}finally{b.disabled=false}
  }
  async function write(){
    if(!replaceOk())return;
    const b=$("fiche-write");b.disabled=writing=true;$("fiche-write-stop").classList.remove("hidden");say("");hear("Ton IA range tes explications dans les cases…");
    try{const r=await post("ecrire",{texte:$("fiche-raw").value,model:$("model").value||"auto"});fill(r.fiche,"ia");if(r.semblables.length)same(r.semblables);say("La fiche est prête, mais pas encore enregistrée. Relis-la, corrige, puis enregistre.");$("fiche-sujet").focus()}
    catch(e){hear(e.message,true)}finally{b.disabled=writing=false;$("fiche-write-stop").classList.add("hidden")}
  }
  const prompt=()=>(data?.prompt||"").replace("[mon sujet]",()=>$("fiche-topic").value.trim()||"[mon sujet]");
  const showPrompt=()=>{$("fiche-prompt").textContent=prompt()};
  /** Une seule fiche collée : elle va dans les cases. Plusieurs : elles sont rangées d'un coup. */
  async function paste(){
    const b=$("fiche-sort");b.disabled=true;say("");
    try{
      const texte=$("fiche-paste").value,{fiches}=await post("lire",{texte});
      if(fiches.length===1){if(!replaceOk())return;fill(fiches[0],"ailleurs");say("Atlas a rempli les cases, mais rien n'est encore enregistré. Relis, puis enregistre.");$("fiche-sujet").focus()}
      else{const r=await post("importer",{texte});$("fiche-paste").value="";await load();report([r])}
    }catch(e){hear(e.message,true)}finally{b.disabled=false}
  }
  async function files(){
    const input=$("fiche-files"),done=[],b=$("fiche-files-open");b.disabled=true;
    try{
      for(const f of [...input.files]){
        hear("Lecture de "+f.name+"…");
        try{if(f.size>8*1024*1024)throw Error("8 Mio maximum");done.push(await sendFile("/api/fiches/importer",{name:f.name,data:await base64File(f)}))}
        catch(e){done.push({ajoutees:[],doublons:[],refusees:[{titre:f.name,pourquoi:e.message}]})}
      }
      await load();report(done);
    }catch(e){hear(e.message,true)}finally{input.value="";b.disabled=false}
  }
  function report(all){
    const got=k=>all.flatMap(r=>r[k]),added=got("ajoutees"),twins=got("doublons"),bad=got("refusees"),box=$("fiche-report");
    hear(plural(added.length,"fiche ajoutée","fiches ajoutées")+(added.length?", à vérifier":"")+(twins.length?" · "+plural(twins.length,"déjà connue","déjà connues"):"")+(bad.length?" · "+plural(bad.length,"non lue","non lues"):"")+".",!added.length);
    box.replaceChildren(...twins.map(t=>{
      const row=noteItem(t.fiche.sujet,"Semblable à « "+t.semblables[0].titre+" ». Pas ajoutée.",button("Comparer et choisir",()=>{if(!replaceOk())return;fill(t.fiche,"ailleurs");same(t.semblables,()=>save(true));row.remove();$("fiche-sujet").focus()},"secondary"));return row}),
      ...bad.map(x=>noteItem(x.titre,x.pourquoi)));
  }
  async function edit(id){
    if(!$("fiches-dialog").open)await open();
    try{const r=await api("/api/fiches/une?id="+id);way("main");fill(r.fiche,r.origine,id,r.a_verifier);$("fiche-heading").scrollIntoView({block:"start"});$("fiche-sujet").focus({preventScroll:true})}catch(e){told(e.message,true)}
  }
  const run=(name,title,look,work,done)=>{const b=button(name,async()=>{b.disabled=true;try{if(await work()===false)return;await load();told(done||"")}catch(e){told(e.message,true)}finally{b.disabled=false}},look);b.title=title;b.type="button";return b};
  const ORIGIN={moi:"écrite par toi",ia:"préparée avec ton IA",ailleurs:"venue d'ailleurs"};
  function item(f){
    const row=noteItem(f.titre,f.quand),bar=el("div","button-row"),text=row.firstChild;
    text.append(el("small","",[ORIGIN[f.origine],plural(f.etapes,"étape"),new Date(f.date*1000).toLocaleDateString("fr-FR")].join(" · ")));
    if(f.a_verifier)bar.append(run("C'est vérifié","Tu as relu cette fiche et elle est juste","secondary",()=>post("verifier",{ids:[f.id]}),"« "+f.titre+" » est vérifiée."));
    bar.append(run("Modifier","Ouvre la fiche dans les cases","secondary",()=>edit(f.id)),
      run(f.allumee?"Éteindre":"Rallumer",f.allumee?"Atlas ne s'en sert plus. La fiche est gardée":"Atlas s'en sert de nouveau","secondary",()=>post("allumer",{id:f.id,on:!f.allumee}),"« "+f.titre+" » : "+(f.allumee?"éteinte.":"rallumée.")),
      run("Supprimer","Efface cette fiche pour de bon","secondary danger",async()=>{if(!confirm("Supprimer « "+f.titre+" » pour de bon ?\n\nPour ne plus t'en servir sans la perdre, choisis « Éteindre »."))return false;await post("supprimer",{id:f.id});if(editing===f.id)fill(null,"moi")},"« "+f.titre+" » est supprimée."));
    text.append(bar);row.append(el("span","pill"+(!f.allumee||f.a_verifier?" off":""),!f.allumee?"Éteinte":f.a_verifier?"À vérifier":"En service"));return row;
  }
  function list(){
    const q=$("fiches-find").value.trim().toLowerCase(),rows=data.fiches.filter(f=>(f.titre+" "+f.quand).toLowerCase().includes(q)),wait=rows.filter(f=>f.a_verifier);
    $("fiches-count").textContent=data.fiches.length;
    $("fiches-check").classList.toggle("hidden",wait.length<2);$("fiches-check").textContent="Marquer les "+wait.length+" comme vérifiées";
    $("fiches-check").onclick=async()=>{if(!confirm("Tu as relu ces "+wait.length+" fiches et elles sont justes ?"))return;try{await post("verifier",{ids:wait.map(f=>f.id)});await load();told(wait.length+" fiches vérifiées.")}catch(e){told(e.message,true)}};
    $("fiches-list").replaceChildren(...(rows.length?rows.slice(0,200).map(item):[el("p","hint",q?"Aucune fiche trouvée.":"Tu n'as pas encore de fiche. Commence par une chose que tu sais bien faire.")]));
    if(rows.length>200)$("fiches-list").append(el("p","hint","Les 200 premières sur "+rows.length+". Cherche un mot pour voir les autres."));
  }
  async function load(){data=await api("/api/fiches");list();showPrompt();loadNotes().catch(()=>{})}
  async function open(){$("fiches-dialog").showModal();told("");if(!writing)say("");$("fiche-report").replaceChildren();try{await load()}catch(e){told(e.message,true)}}

  for(const w of WAYS)$("fiche-way-"+w).onclick=()=>way(w);
  for(const box of Object.values(BOXES))$(box).addEventListener("input",cancel);
  $("fiches-open").onclick=open;$("fiches-from-memory").onclick=()=>{$("memory-dialog").close();open()};
  $("fiche-save").onclick=()=>save();$("fiche-cancel").onclick=()=>{if(filled()&&!confirm("Vider les cases ? Ce qui n'est pas enregistré est perdu."))return;fill(null,"moi");say("")};
  $("fiche-write").onclick=write;$("fiche-write-stop").onclick=()=>api("/api/chat/stop",{}).catch(()=>{});
  $("fiche-topic").oninput=showPrompt;$("fiche-copy").onclick=e=>copyText(prompt(),e.currentTarget);$("fiche-sort").onclick=paste;
  $("fiche-files-open").onclick=()=>$("fiche-files").click();$("fiche-files").onchange=files;$("fiches-find").oninput=()=>data&&list();
  return {open,edit};
})();

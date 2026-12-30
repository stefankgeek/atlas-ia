"use strict";
// Trier et faire relire la mémoire (v0.73.0) : fiches d'Atlas, pages lues, documents. Utilise app.js (review) et agent.js.
const relire=(()=>{
  const PAGE=40,AVIS={bonne:["Bon","pill tested"],douteuse:["Douteux","pill warn"],hors_sujet:["Hors sujet","pill off"],double:["En double","pill off"]};
  const GENRE={fiches:"Fiche d'Atlas",pages:"Page lue",documents:"Document",miennes:"Note"};
  let offset=0,total=0,timer=null,wait=null,seen="",last=0;const n=x=>x.toLocaleString("fr-FR");
  const which=()=>({q:$("reread-query").value.trim(),kind:$("reread-kind").value,etat:$("reread-state-filter").value,avis:$("reread-avis").value});
  function item(r){
    const row=el("div","note-item skill-item"),box=el("input"),text=el("div"),badges=el("div","badges");
    box.type="checkbox";box.checked=!r.off;box.title=r.off?"Éteint : Atlas ne s'en sert pas":"Allumé : Atlas peut s'en servir";box.setAttribute("aria-label","En service : "+r.title);
    box.onchange=async()=>{try{await api("/api/relecture/notes/un",{id:r.id,on:box.checked});await list()}catch(e){box.checked=!box.checked;dialogError(e)}};
    text.append(el("strong","",r.title));badges.append(el("span","pill",GENRE[r.genre]));
    if(r.avis!=="aucun"){
      const v=AVIS[r.avis],p=el("span",v[1],v[0]);p.title=(r.ia?"Avis de « "+r.ia+" »":"Trouvé en comparant les textes")+", le "+new Date(r.date*1000).toLocaleDateString("fr-FR");badges.append(p);
      text.append(el("small","desc",[r.resume,r.raison,r.alertes.length?"Attention, ce texte "+r.alertes.join(" ; ")+".":"",r.partiel?"Texte long, lu en partie.":""].filter(Boolean).join(" ")));
    }
    text.append(badges);
    const open=button("Lire",async()=>{
      const old=row.nextElementSibling;if(old?.classList.contains("code-preview")){old.remove();open.textContent="Lire";return}
      try{const d=await api("/api/note?id="+r.id);row.after(el("pre","code-preview",d.text.slice(0,20000)+(d.text.length>20000?"\n\n[…]":"")));open.textContent="Refermer"}catch(e){dialogError(e)}});
    row.append(box,text,open);return row;
  }
  async function list(){
    const r=await api("/api/relecture/notes?"+new URLSearchParams({...which(),offset}));
    if(offset&&offset>=r.total){offset=Math.max(0,offset-PAGE);return list()}
    total=r.total;$("reread-list").replaceChildren(...r.items.map(item));
    $("reread-summary").textContent=r.total?n(r.total)+" texte(s), affichage "+n(offset+1)+"–"+n(Math.min(offset+PAGE,r.total))+". "+n(r.on)+" allumé(s). Avis : "+[["bonne","bons"],["douteuse","douteux"],["hors_sujet","hors sujet"],["double","en double"],["aucun","pas encore relus"]].filter(([k])=>r.avis[k].total).map(([k,t])=>n(r.avis[k].total)+" "+t).join(", ")+".":"Aucun texte ne correspond.";
    $("reread-start").textContent="Faire relire ("+n(r.total)+")";$("reread-start").disabled=!r.total;
    $("reread-off").textContent="Éteindre ("+n(r.on)+")";$("reread-off").disabled=!r.on;$("reread-on").textContent="Rallumer ("+n(r.total-r.on)+")";$("reread-on").disabled=r.on===r.total;
    $("reread-undo").classList.toggle("hidden",!r.undo);$("reread-prev").disabled=!offset;$("reread-next").disabled=offset+PAGE>=r.total;
  }
  function show(r){
    const busy=r.left>0;suivi.draw("reread","relecture",r,"reread-progress");
    for(const id of ["reread-pause","reread-stop"])$(id).classList.toggle("hidden",!busy);
    $("reread-pause").textContent=r.paused?"Reprendre":"Pause";$("reread-pause").dataset.on=r.paused?"1":"";
    const mark=r.done+"/"+r.left;if(!seen)seen=mark;
    if(mark!==seen&&(!busy||Date.now()-last>15000)&&!$("reread-list").querySelector(".code-preview")){seen=mark;last=Date.now();list().catch(()=>{})}     // jamais pendant une lecture
  }
  const load=async()=>show(await api("/api/skills/relecture"));
  async function start(redo=false){
    try{if(!await suivi.ready("faire relire"))return}catch(e){return dialogError(e)}
    if(!redo&&total>100&&!confirm("Faire relire "+n(total)+" textes par ton IA locale ?\n\nLes fiches d'Atlas passent en premier, tes documents en dernier. Ce qui a déjà un avis est sauté. Des milliers de textes demandent des heures, parfois des jours."+($("reread-kind").value?"":" Pour aller plus vite, annule et choisis « Fiches écrites par Atlas » dans « Quoi ».")+"\n\nTu peux continuer à discuter, mettre en pause ou fermer Atlas."))return;
    suivi.check("reread","relecture");$("reread-start").disabled=true;$("reread-job").classList.remove("hidden");$("reread-title").textContent="Relecture · Démarrage";$("reread-progress").textContent="Atlas prépare la liste.";$("reread-bar").classList.remove("hidden");$("reread-bar").removeAttribute("value");
    try{const r=await api("/api/relecture/notes/start",{...which(),redo});
      if(!r.added&&r.already&&!redo&&confirm("Ces textes ont déjà un avis. Les faire relire de nouveau ?"))return await start(true);
      await load();$("reread-job").scrollIntoView({block:"nearest"});suivi.started("relecture")}catch(e){load().catch(()=>{});dialogError(e)}finally{$("reread-start").disabled=!total}
  }
  async function all(on){
    const body={...which(),on};
    try{let r=await api("/api/relecture/notes/tous",body);
      if(!r.count){alert("Rien à changer. Une copie ne s'éteint que si son original est allumé.");return}
      if(!confirm(on?"Rallumer "+n(r.count)+" texte(s) ? Atlas pourra s'en servir pour répondre.":"Éteindre "+n(r.count)+" texte(s) ?\n\nAtlas ne s'en servira plus pour répondre. Rien n'est supprimé, et « Annuler » revient en arrière."))return;
      r=await api("/api/relecture/notes/tous",{...body,confirm:true});await list();$("reread-summary").textContent=n(r.changed)+" texte(s) "+(on?"rallumé(s)":"éteint(s)")+". "+$("reread-summary").textContent;loadNotes().catch(()=>{});
    }catch(e){dialogError(e)}
  }
  const again=()=>{offset=0;list().catch(dialogError)},act=(path,body)=>async()=>{try{show(await api("/api/skills/relecture/"+path,body()))}catch(e){dialogError(e)}};
  $("reread-query").oninput=()=>{clearTimeout(wait);wait=setTimeout(again,300)};
  for(const id of ["reread-kind","reread-avis","reread-state-filter"])$(id).onchange=again;
  $("reread-prev").onclick=()=>{offset=Math.max(0,offset-PAGE);list().catch(dialogError)};$("reread-next").onclick=()=>{offset+=PAGE;list().catch(dialogError)};
  $("reread-start").onclick=()=>start();$("reread-pause").onclick=act("pause",()=>({paused:!$("reread-pause").dataset.on}));$("reread-stop").onclick=act("stop",()=>({}));
  $("reread-off").onclick=()=>all(false);$("reread-on").onclick=()=>all(true);
  $("reread-undo").onclick=async()=>{try{await api("/api/relecture/notes/annuler",{});await list();loadNotes().catch(()=>{})}catch(e){dialogError(e)}};
  function opened(){
    offset=0;list().catch(dialogError);load().catch(()=>{});clearInterval(timer);
    timer=setInterval(()=>{if(!$("memory-dialog").open){clearInterval(timer);return}load().catch(()=>{})},2500);
  }
  suivi.after.push(()=>{if($("memory-dialog").open)load().catch(()=>{})});
  for(const id of ["memory-open","quick-memory"])$(id).addEventListener("click",opened);
  $("creations-reread").onclick=()=>{
    $("creations-dialog").close();$("reread-query").value="";$("reread-avis").value="";$("reread-state-filter").value="";$("reread-kind").value="fiches";
    $("memory-open").click();setTimeout(()=>$("reread").scrollIntoView({block:"start"}),100);
  };
  return {opened};
})();

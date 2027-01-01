"use strict";
// Journaux (v0.86.0) : erreurs, évolution, activité et discussions, avec le résumé du jour. Utilise app.js et agent.js ($, el, button, plus, plural, downloadBlob, copyText).
const journaux=(()=>{
  const ABOUT={erreurs:"Ce qui a raté. Une erreur qui se répète reste sur une seule ligne, avec le nombre de fois.",evolution:"Ce qu'Atlas a appris ou créé, et ses changements de version.",
    activite:"Ses travaux terminés, arrêtés ou ratés, et ses actions sur tes fichiers.",discussions:"Une note par réponse : l'IA utilisée, les souvenirs relus et les sites consultés. Le texte de la discussion n'est pas recopié."};
  const STATUS={nouvelle:["Nouvelle"," warn","Vue pour la première fois il y a moins de 24 heures"],revenue:["Revenue"," warn","Déjà vue avant, et de nouveau depuis moins de 24 heures"],ancienne:["Ancienne"," off","Pas revue depuis plus de 24 heures"],"reglee":["Réglée"," tested","Tu l'as marquée réglée. Si elle revient, elle se rouvre"]};
  const EMPTY={erreurs:"Aucune erreur notée. Elles le sont depuis l'installation de cette version.",evolution:"Rien de noté sur cette période.",activite:"Aucun travail noté sur cette période.",discussions:"Aucune réponse sur cette période."};
  const CLEAR={erreurs:"Effacer toutes les erreurs notées ?",evolution:"Vider ce journal ? Ce qu'Atlas a appris reste en place : seules ces lignes disparaissent.",activite:"Effacer le journal des travaux et le journal des actions ? « Accès d'Atlas » lit ce dernier aussi. Tes fichiers ne changent pas.",discussions:"Vider ce journal ? Tes discussions restent entières : seules ces notes disparaissent."};
  let tab="erreurs",limit=100,turn=0,timer=0;
  const when=t=>{const d=new Date(t*1000),n=new Date(),hm=d.toLocaleTimeString("fr-FR",{hour:"2-digit",minute:"2-digit"}),day=new Date(n.getFullYear(),n.getMonth(),n.getDate())-new Date(d.getFullYear(),d.getMonth(),d.getDate());
    return (day<=0?"Aujourd'hui":day<=90000000?"Hier":d.toLocaleDateString("fr-FR",{day:"numeric",month:"long",...(d.getFullYear()!==n.getFullYear()?{year:"numeric"}:{})}))+" à "+hm};
  const say=(text,bad)=>{$("journals-message").textContent=text||"";$("journals-message").classList.toggle("warning-text",!!bad)};
  const query=()=>"j="+tab+"&q="+encodeURIComponent($("journals-find").value.trim())+"&jours="+$("journals-period").value;
  const act=work=>async()=>{say("");try{await work()}catch(e){say(e.message,true)}};

  function item(r){
    const box=el("article","brain-row journal-row"+(r.bad?" bad":"")),t=el("div"),bar=el("div","button-row"),s=STATUS[r.status],pill=el("span","pill"+(s?s[1]:r.bad?" warn":" off"),s?s[0]:r.label);
    if(s)pill.title=s[2];
    t.append(el("strong","",r.title),el("small","",(r.about?"Vers ":"")+when(r.at)+(r.count?" · "+r.label+" · vue "+r.count+" fois"+(r.count>1?", la première : "+when(r.first).toLowerCase():""):"")));
    if(r.text)t.append(el("p","",r.text));
    if(r.facts)t.append(el("p","",r.facts.join(" · ")));
    if(r.sites?.length){const d=el("details","hint");d.append(el("summary","",plural(r.sites.length,"site consulté","sites consultés")));for(const u of r.sites){const url=safeURL(u);if(!url)continue;const a=el("a","",url);a.href=url;a.target="_blank";a.rel="noopener noreferrer";d.append(a)}t.append(d)}
    if(r.detail){const d=el("details","hint");d.append(el("summary","","Détail technique"),el("p","",r.detail+(r.version?" · version "+r.version:"")));t.append(d)}
    if(r.status){
      const on=r.status!=="reglee",fix=button(on?"Marquer réglée":"Rouvrir",act(async()=>{await plus("journaux/regler",{id:r.id,on});await load()}),"secondary");fix.title=on?"Elle ne compte plus. Si elle revient, elle se rouvre":"La remettre dans les erreurs à regarder";
      const copy=button("Copier le rapport",act(async()=>copyText((await plus("journaux/rapport?id="+r.id)).text,copy)),"secondary");copy.title="Un texte sans clé ni nom de compte, à coller où tu demandes de l'aide. Relis-le avant";bar.append(fix,copy);
      if(r.fixable){const repair=button("Préparer une correction",act(async()=>{if(!confirm("Atlas va copier son programme et chercher la cause dans la copie. Il te demandera ton accord avant de lancer des commandes. Rien ne sera installé sans toi. Commencer ?"))return;const made=await plus("programme/repair",{id:r.id});$("journals-dialog").close();await agentPanel.show(made.run)}),"secondary");
        repair.title="Atlas corrige et teste une copie de son programme. Toi seul l'installes";bar.append(repair,infoButton(INFOS.corrigerpanne,"préparer une correction",t))}
    }
    if(r.chat){const go=button("Ouvrir la discussion",act(async()=>{if(state.busy)throw Error("Attends la fin de la réponse en cours.");await selectChat(r.chat);$("journals-dialog").close();flashMessage(r.message)}),"secondary");go.title="Va à cette réponse";bar.append(go)}
    if(bar.children.length)t.append(bar);
    box.append(t,pill);return box;
  }
  function summary(d){
    const line=(name,text)=>{const p=el("p");p.append(el("strong","",name+" : "),text);return p},t=d.today;
    const look=t.look.map(x=>{const p=el("p","journal-look");p.append(el("span","",x.text+" "),button("Voir",()=>{if(x.open==="agent"){$("journals-dialog").close();$("agent-open").click()}else show("erreurs").then(()=>$("journals-tabs").scrollIntoView({block:"start",behavior:"smooth"}))},"link-button"));return p});
    $("journals-today").replaceChildren(line("Appris",t.learned),...(t.created?[line("Créé ou changé",t.created)]:[]),line("Fait",t.done),line("Raté",t.failed),...(look.length?[line("À regarder",""),...look]:[line("À regarder","rien.")]));
  }
  function count(n){$("journals-count").textContent=n;$("journals-count").classList.toggle("hidden",!n)}
  async function load(){
    const mine=++turn,d=await plus("journaux?"+query()+"&n="+limit);if(mine!==turn)return;
    summary(d);count(d.fresh);$("journals-about").textContent=ABOUT[tab];$("journals-off").classList.toggle("hidden",tab!=="activite"||d.noting);
    $("journals-list").replaceChildren(...(d.rows.length?d.rows.map(item):[el("p","hint",$("journals-find").value.trim()?"Aucune ligne ne correspond à ta recherche.":EMPTY[tab])]));
    $("journals-total").textContent=plural(d.total,"ligne");$("journals-more").classList.toggle("hidden",d.total<=d.rows.length);
    $("journals-export").disabled=$("journals-clear").disabled=!d.total;$("journals-days").value=String(d.days);
  }
  function show(name){
    tab=name;limit=100;say("");
    for(const b of $("journals-tabs").children){const on=b.dataset.journal===name;b.className=on?"primary":"secondary";b.setAttribute("aria-selected",on)}
    return load().catch(e=>say(e.message,true));
  }
  const open=()=>{if(!$("journals-dialog").open)$("journals-dialog").showModal();return show(tab)};
  $("journals-open").onclick=open;
  for(const b of $("journals-tabs").children)b.onclick=()=>show(b.dataset.journal);
  $("journals-find").oninput=()=>{clearTimeout(timer);limit=100;timer=setTimeout(()=>load().catch(e=>say(e.message,true)),250)};
  $("journals-period").onchange=act(()=>{limit=100;return load()});$("journals-more").onclick=act(()=>{limit+=200;return load()});
  $("journals-days").onchange=act(async()=>{await plus("journaux/config",{days:+$("journals-days").value});await load();say("Enregistré. Les lignes plus anciennes sont enlevées chaque jour.")});
  $("journals-export").onclick=act(async()=>{const r=await plus("journaux/export?"+query());await downloadBlob(r.name,new Blob([r.text],{type:"text/plain;charset=utf-8"}))});
  $("journals-clear").onclick=act(async()=>{if(!confirm(CLEAR[tab]))return;await plus("journaux/effacer",{j:tab});await load();say("Journal vidé.")});

  // Le compteur du menu : les erreurs à regarder.
  const refresh=()=>{if(!document.hidden)plus("journaux/neuves").then(r=>count(r.fresh)).catch(()=>{})};
  refresh();setInterval(refresh,60000);

  // Les erreurs de l'écran : au plus 20 par ouverture, chacune une fois.
  const told=new Set();
  function bug(text,where){const key=text+where;if(!text||told.size>=20||told.has(key))return;told.add(key);plus("journaux/ecran",{text,where}).catch(()=>{})}
  addEventListener("error",e=>{if(e.message&&!e.message.startsWith("ResizeObserver"))bug(e.message,(e.filename||"")+":"+(e.lineno||0))});
  addEventListener("unhandledrejection",e=>{const r=e.reason;if(r?.name==="AbortError"||r instanceof TypeError&&/fetch|network/i.test(r.message))return;bug(String(r?.message||r||""),(String(r?.stack||"").match(/\/([\w-]+\.js:\d+)/)||[])[1]||"")});
  return {open,show};
})();

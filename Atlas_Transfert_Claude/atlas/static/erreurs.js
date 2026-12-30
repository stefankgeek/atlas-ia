"use strict";
// Erreurs corrigées (v0.70.0) : la carte sous une réponse et la page des fiches et des exercices. Utilise app.js.
const mistakes=(()=>{
  const RESULT={"":["Pas encore essayé"," off"],seule:["Su sans la fiche",""],fiche:["Juste avec la fiche",""],echec:["Encore faux"," warn"],incertain:["Pas sûr"," off"]};
  const post=(path,body)=>api("/api/erreurs/"+path,body),day=t=>new Date(t*1000).toLocaleDateString("fr-FR",{day:"numeric",month:"long"});
  let data=null,timer=0;
  const metrics=rows=>{const grid=el("div","metric-grid");for(const [name,n] of rows){const m=el("div","metric");m.append(el("span","",name),el("strong","",String(n)));grid.append(m)}return grid};

  /** Champ pour écrire la bonne réponse, avec Retenir et Annuler. */
  function editor(question,right,save,cancel){
    const box=el("div","creation-card"),field=el("label","field","Bonne réponse"),area=el("textarea"),bar=el("div","button-row"),note=el("p","hint");
    area.rows=2;area.maxLength=6000;area.value=right;area.placeholder="Écris-la avec tes mots";field.append(area);note.setAttribute("role","status");
    const ok=button("Retenir",async()=>{if(!area.value.trim()){area.focus();return}ok.disabled=true;try{await save(area.value.trim())}catch(e){note.textContent=e.message;note.classList.add("warning-text");ok.disabled=false}},"primary");
    ok.title="Atlas en fait une fiche et un exercice";bar.append(ok,button("Annuler",cancel,"secondary"));
    box.append(el("p","","Question : « "+question+" »"),field,note,bar);setTimeout(()=>area.focus(),0);return box;
  }
  /** Sous une réponse : la correction est retenue, proposée, vérifiée ou oubliée. */
  function card(msg){
    const m=msg.metadata.erreur,where={chat:state.chat,message:msg.id};
    const redraw=n=>{msg.metadata.erreur={...m,...n};box.replaceWith(card(msg))};
    if(m.etat==="oubliée")return el("p","meta","Correction oubliée : Atlas n'a gardé ni fiche ni exercice.");
    const box=el("div","creation-card mistake-card"),note=el("p","hint"),bar=el("div","button-row");note.setAttribute("role","status");
    const act=(label,title,look,work)=>{const b=button(label,async()=>{b.disabled=true;try{redraw(await work())}catch(e){note.textContent=e.message;note.classList.add("warning-text");b.disabled=false}},look);b.title=title;return b};
    const change=button("Modifier",()=>{const e=editor(m.question,m.right,async right=>{const r=m.key?await post("edit",{key:m.key,right,...where}):await post("learn",{question:m.question,right,solo:m.solo,...where});msg.metadata.erreur={...m,...r,right};e.replaceWith(card(msg))},()=>e.replaceWith(box));box.replaceWith(e)},"secondary");
    change.title="Réécrire la bonne réponse";
    const offer=m.etat==="proposée";
    box.append(el("strong","",offer?"Retenir cette correction ?":m.etat==="vérifiée"?"Correction vérifiée":"Correction retenue"),el("p","","Question : « "+m.question+" »"),el("p","","Bonne réponse : « "+m.right+" »"));
    if(offer){
      note.textContent="Rien n'est gardé avant ton clic.";
      bar.append(act("Retenir","Atlas en fait une fiche et un exercice","primary",()=>post("learn",{question:m.question,right:m.right,solo:m.solo,...where})),change);
    }else{
      note.textContent=(m.solo===false?"Atlas a créé une fiche, relue si la question revient. Pas d'exercice : la question ne se comprend pas seule.":"Atlas a créé une fiche, relue si la question revient, et un exercice pour s'entraîner.")+(m.etat==="vérifiée"?" Elle servira aussi au prochain entraînement.":"");
      if(m.etat!=="vérifiée")bar.append(act("C'est vérifié","Tu es sûr de cette réponse : elle servira aussi à entraîner ton IA","primary",()=>post("approve",{key:m.key,...where})));
      bar.append(change,act("Oublier","Efface la fiche et l'exercice","secondary danger",()=>post("forget",{key:m.key,...where})));
    }
    box.append(note,bar);return box;
  }
  /** « Donner la bonne réponse », quand la personne a seulement dit que c'était faux. */
  function ask(msg,question){
    const solo=msg.metadata.erreur?.solo!==false,box=editor(question,"",async right=>{const r=await post("learn",{question,right,solo,chat:state.chat,message:msg.id});msg.metadata.erreur={...r,question,right,solo};box.replaceWith(card(msg))},()=>{const old=keepRight(msg);box.replaceWith(old)});return box;
  }

  function item(r){
    const box=el("article","brain-row"),txt=el("div"),bar=el("div","revision-actions"),[label,look]=r.off?["Éteinte"," off"]:!r.solo?["Fiche seule"," off"]:RESULT[r.result]||RESULT[""];
    const facts=[r.validated?"Vérifiée":"",r.used?"relue "+plural(r.used,"fois","fois"):"",r.relapses?"erreur revenue "+plural(r.relapses,"fois","fois"):"",r.solo&&!r.off?(r.due*1000<=Date.now()?"exercice en attente":"prochain exercice le "+day(r.due)):""].filter(Boolean).join(" · ");
    txt.append(el("strong","",r.question),el("p","","Bonne réponse : "+r.right.slice(0,400)),el("small","",facts));
    if(r.answer){const d=el("details","hint");d.append(el("summary","","Dernière réponse de ton IA, le "+day(r.tried)),el("p","",r.answer));txt.append(d)}
    const run=(name,title,look,work,done)=>{const b=button(name,async()=>{b.disabled=true;try{await work();await load();if(done)say(done)}catch(e){say(e.message,true);b.disabled=false}},look);b.title=title;return b};
    if(r.solo&&!r.off){const t=run("Essayer","Pose cette question à ton IA maintenant","",()=>post("start",{key:r.key}));t.disabled=data.running;bar.append(t)}
    bar.append(button("Modifier",()=>{const e=editor(r.question,r.right,async right=>{await post("edit",{key:r.key,right});await load();say("Correction modifiée. L'exercice repart du début.")},()=>e.replaceWith(box));box.replaceWith(e)}));
    if(!r.validated)bar.append(run("C'est vérifié","Tu es sûr de cette réponse : elle servira aussi à entraîner ton IA","",()=>post("approve",{key:r.key}),"Correction vérifiée. Elle servira aussi au prochain entraînement."));
    bar.append(run("Oublier","Efface la fiche, l'exercice et l'exemple d'entraînement","",async()=>{if(!confirm("Oublier cette correction ? La fiche et l'exercice sont effacés."))return;await post("forget",{key:r.key})}));
    txt.append(bar);box.append(txt,el("span","pill"+look,label));return box;
  }
  const say=(text,bad)=>{$("mistakes-message").textContent=text;$("mistakes-message").classList.toggle("warning-text",!!bad)};
  function list(){
    const q=$("mistakes-find").value.trim().toLowerCase(),rows=data.items.filter(r=>!q||(r.question+" "+r.right).toLowerCase().includes(q));
    $("mistakes-list").replaceChildren(...(rows.length?rows.map(item):[el("p","hint",data.total?"Aucune correction ne correspond à ta recherche.":"Aucune correction pour l'instant. Quand Atlas se trompe, écris-lui dans la discussion : « non, c'est … ».")]));
  }
  async function load(){
    clearTimeout(timer);const was=data?.running;data=await api("/api/erreurs");
    $("mistakes-state").textContent=data.running?"En cours":"Au repos";$("mistakes-state").classList.toggle("off",!data.running);
    $("mistakes-sum").replaceChildren(metrics([["Corrections",data.total],["Sues sans la fiche",data.seule],["Justes avec la fiche",data.fiche],["Encore fausses",data.echec],["Exercices en attente",data.due],["Erreurs revenues",data.relapses]]));
    $("mistakes-start").disabled=data.running||!data.items.some(r=>r.solo&&!r.off);$("mistakes-stop").disabled=!data.running;
    $("mistakes-learn").checked=data.config.learn;$("mistakes-enabled").checked=data.config.enabled;
    if(data.running)say(data.message);else if(data.problem)say("La révision s'est arrêtée : "+data.problem,true);else if(was)say("Révision terminée.");
    if(!$("mistakes-list").querySelector("textarea"))list();
    if(data.running&&$("mistakes-dialog").open)timer=setTimeout(()=>load().catch(()=>{}),2000);
  }
  async function open(){if(!$("mistakes-dialog").open)$("mistakes-dialog").showModal();say("");try{await load()}catch(e){say(e.message,true)}}
  const act=(path,body)=>async()=>{say("");try{await post(path,body?body():{});await load()}catch(e){say(e.message,true)}};
  $("mistakes-open").onclick=open;$("mistakes-find").oninput=()=>data&&list();$("mistakes-dialog").addEventListener("close",()=>clearTimeout(timer));
  $("mistakes-start").onclick=act("start");$("mistakes-stop").onclick=act("stop");
  $("mistakes-learn").onchange=act("config",()=>({learn:$("mistakes-learn").checked}));$("mistakes-enabled").onchange=act("config",()=>({enabled:$("mistakes-enabled").checked}));
  return {card,ask,open};
})();

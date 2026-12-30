"use strict";
// v0.44.0 : tous les boutons « Télécharger » d'Atlas passent ici. Atlas enregistre lui-même le fichier, tel quel ou compressé, dans le dossier choisi.
const FORMAT_NAMES={".7z":"7z",".zip":"ZIP",".rar":"RAR (WinRAR)"};
const ARCHIVE=/\.(zip|7z|rar|tar|t?gz|t?bz2|t?xz)$/i;
const blobText=blob=>new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(String(r.result).split(",")[1]||"");r.onerror=()=>no(Error("Fichier illisible."));r.readAsDataURL(blob)});

// Champs communs à la demande (« download ») et aux réglages (« downloads »).
function downloadFields(p){
  const f=n=>$(p+"-"+n);
  const sync=()=>{f("format").disabled=!f("compress").checked};
  f("normal").onchange=f("compress").onchange=sync;
  f("pick").onclick=async()=>{f("pick").disabled=true;try{const r=await plus("outils/dossier",{download:true});if(r.path)f("folder").value=r.path}catch(e){dialogError(e)}finally{f("pick").disabled=false}};
  return {
    fill(c){
      f("format").replaceChildren(...c.formats.map(x=>new Option(FORMAT_NAMES[x],x)));f("format").value=c.format;
      f("compress").checked=c.compress;f("normal").checked=!c.compress;f("folder").value=c.folder;f("folder").placeholder=c.default;
      f("format-hint").textContent=[c.formats.includes(".7z")?"7z donne le fichier le plus léger.":"Ce PC ne sait pas créer de 7z : ajoute 7-Zip avec « Tout installer ».",c.winzip?"ZIP s'ouvre avec ton WinZip et avec Windows.":"ZIP s'ouvre partout, sans WinZip.",
        c.formats.includes(".rar")?"":"RAR apparaît ici quand WinRAR est installé."].filter(Boolean).join(" ");
      sync();
    },
    read:()=>({compress:f("compress").checked,format:f("format").value,folder:f("folder").value.trim()})
  };
}
const askFields=downloadFields("download"),startFields=downloadFields("downloads");
let downloadJob=null;

// job : {name, size, blob} ou {name, size, names, project} ; bundle : le .zip réunit plusieurs fichiers.
async function runDownload(job){
  try{
    const c=await api("/api/downloads");if(job.zip)Object.assign(c,{compress:true,format:".zip"});      // un dossier complet part en .zip, sauf autre choix
    job.packed=!job.bundle&&(job.names?job.names.length===1:true)&&ARCHIVE.test(job.name);
    if(!c.ask){try{await saveDownload(job,c);return true}catch(e){job.error=e.message}}      // dossier débranché, par exemple : on redemande
    return await new Promise(done=>{downloadJob={...job,done};showDownload(c)});
  }catch(e){dialogError(e);return false}
}
function showDownload(c){
  const j=downloadJob,many=j.names?.length>1;
  askFields.fill(c);$("download-keep").checked=false;
  $("download-name-row").classList.toggle("hidden",!!j.names);$("download-name").value=j.bundle?j.name.replace(/\.zip$/i,""):j.name;
  document.querySelector("#download-form .download-format").classList.toggle("hidden",j.packed);
  $("download-keep").closest("label").classList.toggle("hidden",j.packed);
  if(j.packed)$("download-format-hint").textContent="Ce fichier est déjà une archive : il est enregistré tel quel.";
  else if(j.bundle)$("download-format-hint").textContent="Normal : les fichiers arrivent dans un nouveau dossier. "+$("download-format-hint").textContent;
  $("download-sub").textContent=(many?j.names.length+" fichiers":j.names?j.name:j.bundle?"Plusieurs fichiers":"Un fichier")+(j.size?" · "+(j.size>1048576?(j.size/1048576).toFixed(1).replace(".",",")+" Mo":Math.ceil(j.size/1024)+" Ko"):"");
  downloadError(j.error);$("download-dialog").showModal();$("download-go").focus();
}
function downloadError(text){$("download-error").textContent=text||"";$("download-error").classList.toggle("hidden",!text)}
async function saveDownload(job,c){
  const body={format:c.compress&&!job.packed?c.format:"",folder:c.folder};
  if(job.names)Object.assign(body,{names:job.names,project:job.project});
  else{job.data??=await blobText(job.blob);Object.assign(body,{name:job.name,data:job.data,bundle:!!job.bundle})}
  downloadDone(await api("/api/downloads/save",body));
}
function downloadDone(r){
  // Dans la fenêtre ouverte, sinon ses boutons ne répondraient pas.
  const box=el("div","toasts"),t=el("div","toast"),shut=()=>box.remove();box.popover="manual";box.setAttribute("role","status");document.querySelectorAll(".download-done").forEach(n=>n.remove());box.classList.add("download-done");
  t.append(el("strong","",r.names.length>1?r.names.length+" fichiers téléchargés":"Téléchargé : "+r.names[0]),el("p","",r.folder));
  const bar=el("div","button-row");bar.append(button("Ouvrir le dossier",()=>api("/api/downloads/open",{folder:r.folder}).then(shut,dialogError),"primary"),button("Fermer",shut,"secondary"));t.append(bar);box.append(t);
  ([...document.querySelectorAll("dialog[open]")].pop()||document.body).append(box);box.showPopover();setTimeout(shut,15000);
}
$("download-form").addEventListener("submit",async e=>{
  e.preventDefault();const j=downloadJob,go=$("download-go");if(!j||go.disabled)return;
  const c=askFields.read(),typed=$("download-name").value.trim();
  if(!j.names){
    if(!typed)return downloadError("Donne un nom au fichier.");
    const ext=(j.name.match(/\.[a-z0-9]+$/i)||[""])[0];j.name=j.bundle?typed+".zip":ext&&!/\.[a-z0-9]+$/i.test(typed)?typed+ext:typed;
  }
  go.disabled=true;go.textContent="Enregistrement…";downloadError("");
  try{
    if($("download-keep").checked&&!j.packed)await api("/api/downloads/config",{...c,ask:false});
    downloadJob=null;$("download-dialog").inert=true;
    try{await saveDownload(j,c)}catch(x){downloadJob=j;throw x}
    $("download-dialog").close();moveDone();j.done(true);
  }catch(x){downloadError(x.message)}finally{go.disabled=false;go.textContent="Télécharger";$("download-dialog").inert=false}
});
// Le message a été posé dans la fenêtre qui se ferme : le remettre dans celle d'en dessous.
function moveDone(){const box=$("download-dialog").querySelector(".download-done");if(!box)return;([...document.querySelectorAll("dialog[open]")].pop()||document.body).append(box);box.showPopover()}
$("download-dialog").addEventListener("cancel",e=>{if($("download-go").disabled)e.preventDefault()});
$("download-dialog").addEventListener("close",()=>{const j=downloadJob;downloadJob=null;j?.done(false)});

function downloadBlob(name,blob,more){return runDownload({name:String(name).replace(/[<>:"/\\|?*\x00-\x1f]/g,"_"),size:blob.size,blob,...more})}
function downloadFiles(names,size){return runDownload({name:names[0],names,size,project:currentProject()})}

// --- Mes fichiers : en choisir plusieurs
function workspacePick(files){
  const list=$("workspace-list"),go=$("workspace-download"),all=$("workspace-all"),sizes=new Map(files.map(f=>[f.name,f.size]));
  const picked=()=>[...list.querySelectorAll("input:checked")].map(c=>c.value);
  const sync=()=>{const n=picked().length;go.disabled=!n;go.textContent=n>1?"Télécharger les "+n+" fichiers":"Télécharger la sélection";all.checked=n>0&&n===files.length};
  $("workspace-tools").classList.toggle("hidden",files.length<2);
  list.onchange=sync;all.onchange=()=>{list.querySelectorAll("input[type=checkbox]").forEach(c=>c.checked=all.checked);sync()};
  go.onclick=()=>{const n=picked();downloadFiles(n,n.reduce((s,x)=>s+(sizes.get(x)||0),0))};sync();
}

// --- Paramètres, Téléchargements
{
  const say=(text,bad)=>{const n=$("downloads-state");n.textContent=text;n.classList.toggle("hidden",!text);n.classList.toggle("warning",!!bad)};
  const show=c=>{startFields.fill(c);$("downloads-ask").checked=c.ask};
  const save=async body=>{try{show(await api("/api/downloads/config",body));say("Enregistré.")}catch(e){say(e.message,true)}};
  $("downloads-open").onclick=async()=>{say("");try{show(await api("/api/downloads"));$("downloads-dialog").showModal()}catch(e){dialogError(e)}};
  $("downloads-form").addEventListener("submit",e=>{e.preventDefault();save({...startFields.read(),ask:$("downloads-ask").checked})});
  $("downloads-reset").onclick=()=>save({folder:""});
}

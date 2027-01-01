"use strict";
// v0.72.0 : dossiers complets dans la discussion. Joindre un dossier avec ses sous-dossiers, puis le reprendre entier en .zip.
const FOLDER_MAX={batch:6*1024*1024,rows:40};      // tailles : réglage de la personne, sizeLimits dans app.js
/** Trie un dossier : gardés, trop gros, et fichiers techniques ou secrets laissés de côté. files : [{path, file}] */
function joinPlan(files){
  const plan={keep:[],big:[],hidden:0,secret:0,size:0};
  for(const {path,file} of files){
    const parts=path.split("/"),name=parts[parts.length-1];
    if(/^\.env(\..+)?$/i.test(name)&&!/\.(example|sample|template)$/i.test(name)){plan.secret++;continue}
    if(parts.slice(1,-1).some(p=>/^(\.(?!github$).+|node_modules|__pycache__|venv|\$RECYCLE\.BIN|System Volume Information)$/i.test(p))||/^(~\$.*|thumbs\.db|desktop\.ini|\.ds_store)$/i.test(name)){plan.hidden++;continue}
    if(tooBig(file.size,"fichier")){plan.big.push(path);continue}
    plan.keep.push({path,file});plan.size+=file.size;
  }
  plan.keep.sort((a,b)=>a.path.localeCompare(b.path,"fr",{numeric:true}));
  return plan;
}
/** Fichiers d'un dossier déposé sur la fenêtre, sous-dossiers compris. */
async function entryFiles(entry,base=""){
  const path=base+entry.name;
  if(entry.isFile)return [{path,file:await new Promise((ok,no)=>entry.file(ok,no))}];
  if(base&&/^(node_modules|\.git|__pycache__|venv|\.venv)$/i.test(entry.name))return [];      // des milliers de fichiers inutiles : pas même parcourus
  const reader=entry.createReader(),out=[];
  for(;;){
    const rows=await new Promise((ok,no)=>reader.readEntries(ok,no));if(!rows.length)break;
    for(const r of rows){out.push(...await entryFiles(r,path+"/"));if(sizeLimits.nombre&&out.length>sizeLimits.nombre*3)throw Error("trop de fichiers. Choisis un sous-dossier")}
  }
  return out;
}
async function attachFolder(files){
  if(!files.length){showNotice("Ce dossier est vide.");return}
  const root=files[0].path.split("/")[0],plan=joinPlan(files),many=(n,one,more)=>n+" "+(n>1?more:one);
  const refuse=plan.keep.length?sizeLimits.nombre&&plan.keep.length>sizeLimits.nombre||tooBig(plan.size,"dossier")?"trop grand ("+plan.keep.length+" fichiers, "+fileSize(plan.size)+") pour ton réglage. Change-le dans « Configuration », « Taille des fichiers », ou choisis un sous-dossier":"":"aucun fichier à joindre";
  if(refuse){showNotice("Dossier « "+root+" » : "+refuse+".");return}
  if(state.attachments.length>=MAX_FILES){showNotice("10 fichiers ou dossiers maximum par message.");return}
  const item={name:root,kind:"Dossier",size:plan.size,count:plan.keep.length,loading:true,progress:"0 sur "+plan.keep.length};state.attachments.push(item);renderAttachments();showNotice("");
  const step=body=>api("/api/files/folder",body);let id="",done=0;const lost=[];
  try{
    id=(await step({step:"start",name:root})).id;
    let rows=[],size=0;
    const flush=async()=>{if(rows.length)await step({step:"add",id,files:rows});done+=rows.length;rows=[];size=0;item.progress=done+" sur "+plan.keep.length;renderAttachments()};
    for(const {path,file} of plan.keep){
      if(!state.attachments.includes(item)){await step({step:"cancel",id});return}           // retiré avant la fin
      if(rows.length&&(size+file.size>FOLDER_MAX.batch||rows.length>=FOLDER_MAX.rows))await flush();
      if(file.size>PARCEL){await flush();let p=null;try{p=await parcel(file,"dossier",t=>{item.progress=path.split("/").pop()+" : "+t;renderAttachments()});await step({step:"add",id,files:[{path,...p}]});done++}catch(e){dropParcel(p);if(/réglage|trop gros/i.test(e.message))throw e;lost.push(path)}continue}
      try{rows.push({path,data:file.size?await base64File(file):""});size+=file.size}catch{lost.push(path)}
    }
    await flush();item.progress="Lecture…";renderAttachments();
    const saved=await step({step:"finish",id,left:plan.big.length+plan.hidden+plan.secret+lost.length});
    Object.assign(item,saved,{loading:false});
    const said=[plan.big.length?many(plan.big.length,"fichier plus gros que ton réglage","fichiers plus gros que ton réglage")+" ("+plan.big.slice(0,3).join(", ")+(plan.big.length>3?"…":"")+")":"",lost.length?many(lost.length,"fichier illisible","fichiers illisibles")+" ("+lost.slice(0,3).join(", ")+")":"",
      plan.secret?many(plan.secret,"fichier de mots de passe (.env)","fichiers de mots de passe (.env)"):"",plan.hidden?many(plan.hidden,"fichier technique","fichiers techniques"):""].filter(Boolean);
    if(said.length)showNotice("Dossier « "+root+" » joint : "+many(saved.count,"fichier","fichiers")+". Laissés de côté : "+said.join(", ")+".");
  }catch(e){
    if(id)step({step:"cancel",id}).catch(()=>{});
    state.attachments=state.attachments.filter(a=>a!==item);showNotice("Dossier « "+root+" » : "+(e.message||"lecture impossible"));
  }
  renderAttachments();
}
/** Dossiers déposés sur la fenêtre, l'un après l'autre. */
async function attachEntries(entries){
  for(const e of entries){
    let files;try{files=await entryFiles(e)}catch(x){showNotice("Dossier « "+e.name+" » : "+(x.message||"lecture impossible")+".");continue}
    await attachFolder(files);
  }
}

// --- Reprendre le dossier complet, sous une réponse ---
const DOCUMENT=/\.(pdf|docx|odt|rtf|epub|xlsx|ods|pptx|odp)$/i;
// Beaucoup d'IA oublient « fichier: » : elles nomment le fichier dans le titre au-dessus du bloc, ou en commentaire sur sa première ligne.
const PATH_NAME=/(?:[\w@.()+-]+[\\/])*[\w@()+-][\w@.()+-]*\.[a-z][a-z0-9]{0,9}|(?:[\w@.()+-]+[\\/])*(?:Makefile|Dockerfile|LICENSE|\.gitignore)/i,PIECE=/(?<![a-zà-ÿ])(?:ajoute|remplace|modifie|change|ins[èe]re|extrait|lignes?|dans|utilisation|usage|lance|ex[ée]cute)/i;
const SHELL=/^(bash|sh|shell|zsh|console|terminal|cmd|bat|batch|powershell|ps1|text|txt|output|diff|patch|chart|graphique)$/i;
function guessName(before,lang,code){
  if(!code.trim()||!/^(markdown|md)$/i.test(lang)&&/[├└]──/.test(code))return "";
  const fits=n=>!SHELL.test(lang)||/\.(sh|bat|cmd|ps1|txt|diff|patch)$/i.test(n);
  const title=before.trim();
  if(title.length<160&&/^(#{1,6}\s|\*\*|`|[-*]\s|\d+[.)]\s|\p{Extended_Pictographic})/u.test(title)&&!PIECE.test(title.replace(/`[^`]*`/g,""))){
    const named=[...title.matchAll(/`([^`]+)`/g)].map(m=>m[1].trim()),plain=title.replace(/^[#\s*\d.):-]+|[*:\s]+$/g,"");
    const found=[...new Set(named.length?named:[plain])].filter(n=>PATH_NAME.exec(n)?.[0]===n);
    if(found.length===1&&fits(found[0]))return found[0];
  }
  const first=/^\s*(?:#|\/\/|--|;|\/\*|<!--)\s*(\S+)\s*(?:\*\/|-->)?\s*(?:\n|$)/.exec(code)?.[1]||"";
  return PATH_NAME.exec(first)?.[0]===first&&first&&fits(first)?first:"";
}
// Atlas referme lui-même un bloc coupé pour afficher sa remarque (suites.CUT) : le fichier n'est pas complet pour autant.
const CLOSED_CUT=/\[Bloc de code coupé avant la fin\.\]\s*$/;
/** Fichiers écrits par l'IA dans une réponse. Un bloc jamais bien refermé est un fichier coupé : il est signalé, pas gardé.
    archive : nom d'un .zip annoncé sans rien dedans. */
function writtenFiles(content){
  const lines=String(content).replace(/\r\n?/g,"\n").split("\n"),latest=new Map(),cut=new Set();let archive="",before="";
  for(let i=0;i<lines.length;){
    const f=readFence(lines,i);if(!f){if(lines[i].trim())before=lines[i];i++;continue}
    const clear=fileName(f.lang),name=clear||guessName(before,f.lang,f.code);i=f.next;before="";
    if(!name)continue;
    if(emptyArchive(name,f.code)){archive=name;continue}
    if(CLOSED_CUT.test(lines.slice(f.next).find(l=>l.trim())||"")||f.next>lines.length||!clear&&/\S/.test(lines[f.next-1].trim().replace(/^[`~]+/,""))){cut.add(name);continue}
    latest.delete(name);latest.set(name,{name,content:f.code,...(clear?{}:{loose:true})});cut.delete(name);
  }
  return {files:[...latest.values()],cut:[...cut],archive};
}
const emptyArchive=(name,content)=>/\.(zip|7z|rar|tar|tgz|tar\.\w+)$/i.test(name)&&!/^={3,}\s*.+?\s*={3,}\s*$/m.test(content);
/** Ce que cette réponse permet de reprendre : le dossier joint avec tous les changements depuis, ou les seuls fichiers de la réponse. */
function folderOffer(messages,msg){
  const at=messages.indexOf(msg),mine=writtenFiles(msg.content),fits=f=>f.name.includes("/")||f.name.includes("\\")||!DOCUMENT.test(f.name);
  let from=-1,base=null;
  for(let i=at-1;i>=0&&!base;i--)if(messages[i].role==="user"){base=(messages[i].metadata?.files||[]).filter(f=>f.kind==="Dossier"&&f.id).pop()||null;from=i}
  const gather=(start,keep)=>{
    const latest=new Map(),cut=new Set();
    for(const m of messages.slice(start,at+1))if(m.role==="assistant"){const w=writtenFiles(m.content);for(const f of w.files.filter(keep)){latest.delete(f.name);latest.set(f.name,f);cut.delete(f.name)}w.cut.forEach(n=>cut.add(n))}
    return {files:[...latest.values()],cut:[...cut],archive:mine.archive};
  };
  if(base&&(mine.files.some(fits)||mine.archive)){const all=gather(from,fits);return all.files.length?{base,...all}:null}
  if(mine.archive&&!mine.files.length){const all=gather(0,()=>true);return all.files.length?{base:null,earlier:true,...all}:null}      // « mets tout dans un zip » : les fichiers sont plus haut
  return mine.files.length>1||mine.archive&&mine.files.length?{base:null,...mine}:null;
}
/** Un .zip annoncé vide : ses boutons ne donneraient qu'une erreur. La carte le remplace, ou Atlas dit quoi demander. */
function mendArchives(body,found){
  for(const n of body.querySelectorAll(".file-block"))if(n.file&&emptyArchive(n.file.name,n.file.content)){
    n.replaceWith(el("p","folder-note",found?"« "+n.file.name+" » : Atlas a réuni les fichiers pour toi, juste en dessous.":"L'IA a annoncé « "+n.file.name+" » sans écrire ses fichiers. Demande-lui : « Écris chaque fichier en entier, avec son nom »."));
  }
}
function folderCard(msg){
  const o=folderOffer(state.messages,msg);if(!o)return null;
  const n=o.files.length,paths=o.files.map(f=>f.name.replace(/\\/g,"/")).sort((a,b)=>a.localeCompare(b,"fr",{numeric:true}));
  const top=paths[0].split("/")[0],root=o.base?o.base.name:paths.every(p=>p.startsWith(top+"/"))?top:o.archive?o.archive.split(/[\\/]/).pop().replace(/\.(tar\.\w+|\w+)$/i,""):exportName(msg);
  const card=el("section","folder-card"),said=el("p","folder-report hidden");said.setAttribute("role","status");
  const head=el("div","folder-head"),words=el("div");
  words.append(el("strong","",o.base?"Dossier complet « "+root+" »":n+(n>1?" fichiers":" fichier")+" dans « "+root+" »"),
    el("small","",o.base?(n>1?n+" fichiers écrits par Atlas remis":"1 fichier écrit par Atlas remis")+" à leur place. Tous les autres restent tels que tu les as joints.":(o.earlier?"Tous les fichiers écrits dans cette discussion, dans leur dernière version.":"Avec leurs dossiers et sous-dossiers.")));
  const get=iconButton("download","Télécharger le dossier (.zip)",()=>working(get,"Préparation…",async()=>{
    const files=await Promise.all(o.files.map(async f=>/\.html?$/i.test(f.name)?{...f,content:await atelier.kept(f.content)}:f));
    const r=await api("/api/files/archive",{name:root+".zip",files,project:currentProject(),...(o.base?{base:o.base.id}:{})});
    const rows=[o.base?r.changed.length+" modifié(s), "+r.added.length+" ajouté(s), "+r.count+" fichiers en tout.":"",r.added?.length?"Ajoutés : "+r.added.join(", ")+".":"",
      r.shorter?.length?"À vérifier, bien plus courts que l'original : "+r.shorter.join(", ")+".":"",r.refused.length?"Impossibles à créer : "+r.refused.join(" | "):""].filter(Boolean);
    said.replaceChildren(...rows.map(t=>el("span","",t)));said.classList.toggle("hidden",!rows.length);
    await downloadBlob(r.name,b64ToBlob(r.data),{bundle:true,zip:true});
  }),"primary");
  get.title="Une seule archive .zip, avec tous les dossiers et sous-dossiers. Tu choisis où l'enregistrer";
  head.append(icon("folder-open"),words,get);
  const list=el("details"),ul=el("ul");list.append(el("summary","",o.base?"Voir les fichiers écrits par Atlas":"Voir les fichiers"),ul);ul.append(...paths.slice(0,200).map(p=>el("li","",p)));
  card.append(head,list);if(o.cut.length)card.append(el("p","folder-cut","Fichier coupé avant la fin, pas mis dans le dossier : "+o.cut.join(", ")+". Demande à Atlas de le réécrire en entier."));card.append(said);
  return card;
}
$("attach-folder").addEventListener("change",()=>{const input=$("attach-folder"),files=[...input.files].map(file=>({file,path:file.webkitRelativePath||file.name}));input.value="";if(files.length)attachFolder(files)});

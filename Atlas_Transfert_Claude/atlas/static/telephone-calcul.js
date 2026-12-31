"use strict";
// Calcul dans la page du téléphone (v0.48.0), sans rien installer. Un seul fil, hors de l'affichage : la page reste fluide.
// Même réseau et même apprentissage (Adam, entropie croisée) que atlas/parc/appareil.py. Le PC refait la note de chaque résultat.
// v0.56.0 : la page fait aussi tourner une petite IA (llama.cpp en WebAssembly, par wllama), reçue du PC et gardée par le navigateur.
let on=false,power={},info={},stored="",brain=null,worked=0,mark=performance.now(),used=0,part=0,intense=false;
const crew=new Map();   // v0.82.0 : travaux en cours dans d'autres fils, en mode « Intensif »
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function api(data){
  const r=await fetch("/calcul",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)}),d=await r.json().catch(()=>({}));
  if(!r.ok)throw Error(d.error||"Le PC a refusé.");return d;
}
const tell=(state,more={})=>postMessage({state,...more});
/** Fils à utiliser : la part choisie sur le PC (v0.63.0), ou la moitié des cœurs. Au-delà de 4, un téléphone chauffe sans aller plus vite. */
const threadsFor=(part,cores)=>Math.max(1,Math.min(4,part?Math.round(cores*part/100):Math.floor(cores/2)));
/** Repos après un travail, en ms, pour ne pas dépasser cette part en moyenne quand un seul cœur en représente déjà plus. */
const restFor=(part,cores,threads,ms)=>{const used=100*threads/cores;return part&&used>part?Math.min(120000,ms*(used-part)/part):0};
/** Réseaux entraînés en même temps. Un seul d'habitude ; en « Intensif », branché, la part choisie des cœurs, ou tous sauf deux. */
const slotsFor=(part,cores,plugged,intense)=>intense&&plugged?Math.max(1,Math.min(8,cores,part?Math.round(cores*part/100):cores-2)):1;
/** Le navigateur ne donne pas la température : un téléphone qui chauffe se voit à sa vitesse, qui chute. Moins de fils alors, un de plus après cinq minutes stables. */
const heat={most:8,best:0,slow:0,at:0};
function watchHeat(speed,now,h=heat){
  h.best=Math.max(h.best*.999,speed);h.slow=speed<h.best*.6?h.slow+1:0;
  if(h.slow>=3){h.most=Math.max(1,h.most-1);h.slow=0;h.at=now;h.best=0}else if(h.most<8&&now-h.at>3e5){h.most++;h.at=now;h.best=0}
  return h.most;
}
async function pause(ms){for(const end=performance.now()+ms;on&&performance.now()<end;){await sleep(Math.min(4000,end-performance.now()));await api({action:"battement",...report()}).catch(()=>{})}}
/** Part de tout le processeur du téléphone que ce calcul occupe, mesurée depuis le dernier envoi. La page ne voit pas le reste. */
function share(){const now=performance.now();if(now-mark>1000){used=100*Math.min(1,worked/(now-mark)/(info.cores||1));worked=0;mark=now}return Math.round(used)}
const report=(task="",progress=0)=>({atlas:share(),battery:power,task,progress,brain:stored,threads:brain?.threads||1,share:false,cpu:null});
/** Deux nombres au hasard, reproductibles : même graine, même tirage. */
function random(seed){let a=seed>>>0;return()=>{a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
function shapes(p){
  const out=[[256,p.dim]];let size=p.longueur*p.dim;
  for(const n of[...p.couches,p.positions*p.classes]){out.push([n,size],[n,1]);size=n}
  return out;
}
const count=p=>shapes(p).reduce((s,[a,b])=>s+a*b,0);
function startWeights(p){
  const r=random(p.graine||0),out=new Float32Array(count(p));let at=0,size=0;
  shapes(p).forEach(([a,b],i)=>{if(i%2)size=b;const lim=1/Math.sqrt(size||1);for(let k=0;k<a*b;k++)out[at++]=i?(r()*2-1)*lim:Math.sqrt(-2*Math.log(r()||1e-9))*Math.cos(2*Math.PI*r())});
  return out;
}
const ACT={relu:z=>z>0?[z,1]:[0,0],tanh:z=>{const h=Math.tanh(z);return[h,1-h*h]},silu:z=>{const s=1/(1+Math.exp(-Math.max(-60,Math.min(60,z))));return[z*s,s+z*s*(1-s)]}};
async function train(p,rows,steps,weights,check){
  const f=ACT[p.f],n=count(p);
  if(!f||!rows.length||weights&&weights.length!==n)throw Error("Réseau demandé invalide.");
  const W=weights?Float32Array.from(weights):startWeights(p),G=new Float32Array(n),M=new Float32Array(n),V=new Float32Array(n),L=p.longueur,D=p.dim,P=p.positions,C=p.classes,batch=Math.min(p.lot,rows.length),rnd=random((p.graine||0)+1);
  const layers=[];let at=256*D,size=L*D;for(const m of[...p.couches,P*C]){layers.push({m,size,w:at,b:at+m*size,h:new Float32Array(m),d:new Float32Array(m),g:new Float32Array(m)});at+=m*size+m;size=m}
  const x0=new Float32Array(L*D),g0=new Float32Array(L*D),last=layers.length-1,losses=[];let seen=performance.now(),begin=seen;
  for(let step=1;step<=steps;step++){
    G.fill(0);let loss=0;
    for(let k=0;k<batch;k++){
      const [x,y]=rows[Math.floor(rnd()*rows.length)];
      for(let i=0;i<L;i++)for(let d=0;d<D;d++)x0[i*D+d]=W[x[i]*D+d];
      let h=x0;
      layers.forEach((q,li)=>{for(let j=0;j<q.m;j++){let z=W[q.b+j];const r=q.w+j*q.size;for(let i=0;i<q.size;i++)z+=W[r+i]*h[i];if(li===last)q.h[j]=z;else{const a=f(z);q.h[j]=a[0];q.d[j]=a[1]}}h=q.h});
      const out=layers[last];
      for(let c=0;c<P;c++){
        let top=-Infinity,sum=0;for(let j=0;j<C;j++)top=Math.max(top,out.h[c*C+j]);for(let j=0;j<C;j++)sum+=Math.exp(out.h[c*C+j]-top);
        for(let j=0;j<C;j++){const e=Math.exp(out.h[c*C+j]-top)/sum;if(j===y[c])loss-=Math.log(Math.max(e,1e-12));out.g[c*C+j]=(e-(j===y[c]?1:0))/(batch*P)}
      }
      for(let li=last;li>=0;li--){
        const q=layers[li],below=li?layers[li-1].h:x0,back=li?layers[li-1].g:g0;back.fill(0);
        for(let j=0;j<q.m;j++){const g=li===last?q.g[j]:q.g[j]*q.d[j];if(!g)continue;G[q.b+j]+=g;const r=q.w+j*q.size;for(let i=0;i<q.size;i++){G[r+i]+=g*below[i];back[i]+=g*W[r+i]}}
      }
      for(let i=0;i<L;i++)for(let d=0;d<D;d++)G[x[i]*D+d]+=g0[i*D+d];
    }
    losses.push(loss/(batch*P));if(!Number.isFinite(loss))throw Error("Ce réseau diverge.");
    const c1=1-.9**step,c2=1-.999**step;
    for(let i=0;i<n;i++){M[i]=.9*M[i]+.1*G[i];V[i]=.999*V[i]+.001*G[i]*G[i];W[i]-=p.lr*(M[i]/c1)/(Math.sqrt(V[i]/c2)+1e-8)}
    if(performance.now()-seen>4000||step===steps){seen=performance.now();worked+=seen-begin;await check(step/steps,step,W);begin=performance.now()}
  }
  const end=losses.slice(-20);return{weights:W,loss:end.reduce((a,b)=>a+b,0)/end.length,done:steps*batch};
}
const small=w=>Array.from(w,x=>Math.round(x*1e6)/1e6);
/** Le même travail dans un autre fil. Il donne des nouvelles toutes les 4 secondes, et s'arrête si le PC l'annule ou si la personne arrête. */
function apart(t){return new Promise((yes,no)=>{
  const w=new Worker("/telephone-calcul.js"),begin=performance.now(),size=count(t.data.plan)*Math.min(t.data.plan.lot,t.data.exemples.length);let saved=begin,last=begin,step0=0;
  const end=(f,x)=>{w.terminate();f(x)};
  w.onerror=()=>end(no,Error("Le calcul s'est arrêté sur ce téléphone."));
  w.onmessage=async e=>{
    const m=e.data;if(m.error)return end(no,Error(m.error));if(m.result)return end(yes,m.result);
    const now=performance.now();if(!on)return end(no,Error("arrêt"));worked+=now-last;if(m.step>step0)watchHeat(size*(m.step-step0)/(now-last),now);last=now;step0=m.step;
    tell("travaille",{progress:m.part,what:"J'entraîne "+(crew.size>1?crew.size+" petits réseaux":"un petit réseau")+" pour ton PC."});
    let point={};if(m.part<1&&!info.mobile&&now-saved>Math.max(1e4,m.weights.length/10)){saved=now;point={reprise:{id:t.id,pas:m.step,poids:small(m.weights)}}}
    try{if((await api({action:"battement",...report(t.id,m.part),...point})).cancel===t.id)end(no,Error("annulée"))}catch{}
  };
  w.postMessage({job:t.data});
})}
/** Côté fil : un seul travail, puis il se ferme. */
async function alone(d){
  try{const begin=performance.now(),r=await train(d.plan,d.exemples,d.pas||d.plan.pas,d.poids||null,async(part,step,weights)=>postMessage({part,step,weights}));
    postMessage({result:{poids:small(r.weights),perte:r.loss,exemples:r.done,secondes:Math.round((performance.now()-begin)/10)/100}})}catch(e){postMessage({error:e.message})}
}
async function measure(){
  const p={longueur:8,dim:8,couches:[64],f:"relu",positions:3,classes:10,lr:.003,lot:64,graine:1},rows=Array.from({length:256},(_,i)=>[Array.from({length:8},(_,j)=>(i*7+j*13)%256),[i%10,Math.floor(i/10)%10,Math.floor(i/100)]]),begin=performance.now();
  const r=await train(p,rows,60,null,async()=>{});const speed=Math.round(r.done/((performance.now()-begin)/1000));
  const block=new Uint8Array(1<<20);let n=0;const t=performance.now();if(crypto.subtle)while(performance.now()-t<800){await crypto.subtle.digest("SHA-256",block);n++}
  const ping=[];for(let i=0;i<6;i++){const a=performance.now();await api({action:"etat"});ping.push(performance.now()-a)}
  return{sha:Math.round(n/((performance.now()-t)/1000)*10)/10,reseau:speed,threads:1,numpy:false,reseau_pc:{latence:Math.round(ping.sort((a,b)=>a-b)[3]*10)/10}};
}
// ---- petite IA
const NAME=/^[\w.-]{1,40}$/,folder=async()=>(await navigator.storage.getDirectory()).getDirectoryHandle("ia",{create:true});
/** Nom de l'IA déjà complète dans ce navigateur, ou "". */
async function lookup(){try{for await(const[name,h]of(await folder()).entries())if(name.endsWith(".ok"))return name.slice(0,-3)}catch{}return""}
/** Donne des nouvelles au PC toutes les 4 secondes pendant un long travail. `stop` est appelé s'il l'annule ou si la personne arrête. */
function beating(t,part,stop){
  let busy=false;const timer=setInterval(async()=>{
    if(!on)return stop("arrêt");if(busy)return;busy=true;
    try{if((await api({action:"battement",...report(t.id,part())})).cancel===t.id)stop("annulée")}catch{}finally{busy=false}
  },4000);return()=>clearInterval(timer);
}
/** Reçoit l'IA du PC. Un envoi coupé reprend où il en était. */
async function receive(t){
  const{nom,taille}=t.data;if(!NAME.test(nom))throw Error("Nom d'IA invalide.");
  await forget();const dir=await folder();for await(const name of dir.keys())if(!name.startsWith(nom))await dir.removeEntry(name);
  const room=await navigator.storage.estimate?.();const file=await(await dir.getFileHandle(nom)
    .catch(()=>dir.getFileHandle(nom,{create:true}))).createSyncAccessHandle();
  let got=file.getSize(),seen=0;if(got>taille){file.truncate(0);got=0}
  const cut=new AbortController(),done=beating(t,()=>got/taille,why=>cut.abort(Error(why)));
  try{
    if(room?.quota&&room.quota-room.usage<taille-got)throw Error("Pas assez de place dans le navigateur de ce téléphone.");
    for(let tries=0;got<taille;){
      try{
        const r=await fetch("/ia/"+nom,{headers:got?{Range:"bytes="+got+"-"}:{},signal:cut.signal});if(!r.ok)throw Error("Le PC n'a pas envoyé l'IA.");
        if(got&&r.status!==206){file.truncate(0);got=0}
        const reader=r.body.getReader();for(;;){const{done:end,value}=await reader.read();if(end)break;file.write(value,{at:got});got+=value.length;tries=0;if(performance.now()-seen>700){seen=performance.now();tell("travaille",{progress:got/taille,what:"Je reçois une petite IA de ton PC, une seule fois."})}}
      }catch(e){if(cut.signal.aborted||++tries>5)throw e;await sleep(2000*tries)}
    }
    file.flush();
  }finally{done();file.close()}
  if(got!==taille)throw Error("IA reçue incomplète.");
  await dir.getFileHandle(nom+".ok",{create:true});navigator.storage.persist?.().catch(()=>{});stored=nom;return{ia:nom};
}
/** Libère la mémoire : une IA inutilisée deux minutes se décharge. */
async function forget(){const b=brain;brain=null;if(b){clearTimeout(b.timer);await b.engine.exit().catch(()=>{})}}
async function wake(){
  if(brain&&brain.threads!==threadsFor(part,info.cores||2)&&brain.multi)await forget();
  if(brain){clearTimeout(brain.timer);return brain}
  if(!stored)throw Error("Aucune IA sur ce téléphone.");
  const{Wllama,LoggerWithoutDebug}=await import("/wllama.js"),file=await(await(await folder()).getFileHandle(stored)).getFile(),threads=threadsFor(part,info.cores||2);
  const engine=new Wllama({default:new URL("/wllama.wasm",self.location.href).href},{logger:LoggerWithoutDebug,suppressNativeLog:true});
  try{await engine.loadModel([file],{n_ctx:4096,n_threads:threads,n_gpu_layers:0})}catch(e){await engine.exit().catch(()=>{});throw Error("La petite IA n'a pas pu se charger sur ce téléphone : "+(e.message||e))}
  return brain={engine,threads,multi:!!self.crossOriginIsolated,timer:0};
}
async function writeText(t){
  const d=t.data,max=Math.max(16,Math.min(1200,d.predict||300)),cut=new AbortController();let n=0,why="";
  const done=beating(t,()=>Math.min(.95,n/max),x=>{why=x;cut.abort()}),begin=performance.now();let threads=1;
  tell("travaille",{progress:0,what:"Ma petite IA lit et écrit pour ton PC."});
  try{
    const b=await wake();threads=b.threads;let text="",timing={};
    const flow=await b.engine.createChatCompletion({messages:[{role:"system",content:String(d.system||"")},{role:"user",content:String(d.user||"")}],max_tokens:max,temperature:.3,stream:true,abortSignal:cut.signal,
      chat_template_kwargs:{enable_thinking:false},...(d.json?{response_format:{type:"json_object"}}:{})});
    for await(const x of flow){timing=x.timings||timing;const c=x.choices?.[0]?.delta?.content;if(c){text+=c;n++;if(n%8===0)tell("travaille",{progress:Math.min(.95,n/max),what:"Ma petite IA lit et écrit pour ton PC."})}}
    if(why)throw Error(why);
    const r=x=>Math.round((x||0)*100)/100;return{texte:text,ia:stored,tokens:timing.predicted_n??n,vitesse:r(timing.predicted_per_second),lecture:r(timing.prompt_per_second)};
  }catch(e){if(!why)await forget();throw why?Error(why):e}
  finally{done();worked+=(performance.now()-begin)*threads;if(brain)brain.timer=setTimeout(forget,120000)}
}
async function perform(t){
  if(t.kind==="mesure")return measure();
  if(t.kind==="ia")return receive(t);
  if(t.kind==="texte")return writeText(t);
  if(t.kind!=="reseau")throw Error("Tâche impossible dans une page web.");
  let saved=performance.now();
  const begin=performance.now(),d=t.data,r=await train(d.plan,d.exemples,d.pas||d.plan.pas,d.poids||null,async(part,step,w)=>{
    if(!on)throw Error("arrêt");tell("travaille",{progress:part,what:"J'entraîne un petit réseau pour ton PC."});
    // v0.71.0 : point de reprise. Si ce téléphone s'en va, une autre machine continue d'ici. Jamais avec les données mobiles.
    let point={};if(part<1&&!info.mobile&&performance.now()-saved>Math.max(1e4,w.length/10)){saved=performance.now();point={reprise:{id:t.id,pas:step,poids:small(w)}}}
    const b=await api({action:"battement",...report(t.id,part),...point});if(b.cancel===t.id)throw Error("annulée");
  });
  return{poids:small(r.weights),perte:r.loss,exemples:r.done,secondes:Math.round((performance.now()-begin)/10)/100};
}
async function run(){
  let done=0,wait=1;stored=await lookup();
  while(on){
    try{
      const d=await api({action:"tache",info,...report()});wait=1;part=d.part||0;intense=d.intensif===true;if(!on)break;
      const slots=Math.min(heat.most,typeof Worker==="function"?slotsFor(part,info.cores||2,power.plugged===true,intense):1);
      if(d.blocked){await Promise.all(crew.values());tell("attend",{why:d.blocked});await sleep(20000);continue}
      if(!d.task){if(!crew.size)tell("prêt",{done});await sleep(1000*(d.rest||1));continue}
      const answer={action:"resultat",id:d.task.id},begin=performance.now(),stop=e=>on?{error:e.message}:{stopped:"arrêté sur le téléphone"};
      if(d.task.kind==="reseau"&&slots>1){
        crew.set(d.task.id,apart(d.task).then(result=>{done++;return{result}},stop).then(x=>api({...answer,...x})).catch(()=>{}).finally(()=>crew.delete(d.task.id)));
        while(on&&crew.size>=slots)await Promise.race(crew.values());continue;
      }
      if(crew.size){const quiet=beating(d.task,()=>0,()=>{});await Promise.all(crew.values());quiet()}
      tell("travaille",{progress:0});
      try{answer.result=await perform(d.task);done++}catch(e){Object.assign(answer,stop(e))}
      await api(answer);const rest=restFor(part,info.cores||2,d.task.kind==="texte"&&brain?.threads||1,performance.now()-begin);
      if(rest>500&&on){tell("attend",{why:"petite pause pour ne pas dépasser "+part+" % de sa puissance"});await pause(rest)}
    }catch(e){tell("coupé",{why:e.message});await sleep(1000*wait);wait=Math.min(60,wait*2)}
  }
  await Promise.all(crew.values());await forget();await api({action:"stop"}).catch(()=>{});tell("arrêté");
}
if(typeof postMessage==="function"&&typeof document==="undefined")onmessage=e=>{const d=e.data;if(d.job)return alone(d.job);if(d.power)power=d.power;if(d.info)info=d.info;if("on"in d){const before=on;on=d.on;if(on&&!before)run()}};
if(typeof module!=="undefined")module.exports={train,count,startWeights,threadsFor,restFor,slotsFor,watchHeat};

"use strict";
// Calcul dans la page du téléphone (v0.48.0), sans rien installer. Un seul fil, hors de l'affichage : la page reste fluide.
// Même réseau et même apprentissage (Adam, entropie croisée) que atlas/parc/appareil.py. Le PC refait la note de chaque résultat.
let on=false,power={},info={},worked=0,mark=performance.now(),used=0;
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function api(data){
  const r=await fetch("/calcul",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)}),d=await r.json().catch(()=>({}));
  if(!r.ok)throw Error(d.error||"Le PC a refusé.");return d;
}
const tell=(state,more={})=>postMessage({state,...more});
/** Part de tout le processeur du téléphone que ce calcul occupe, mesurée depuis le dernier envoi. La page ne voit pas le reste. */
function share(){const now=performance.now();if(now-mark>1000){used=100*Math.min(1,worked/(now-mark))/(info.cores||1);worked=0;mark=now}return Math.round(used)}
const report=(task="",progress=0)=>({atlas:share(),battery:power,task,progress,threads:1,share:false,cpu:null});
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
    if(performance.now()-seen>4000||step===steps){seen=performance.now();worked+=seen-begin;await check(step/steps);begin=performance.now()}
  }
  const end=losses.slice(-20);return{weights:W,loss:end.reduce((a,b)=>a+b,0)/end.length,done:steps*batch};
}
async function measure(){
  const p={longueur:8,dim:8,couches:[64],f:"relu",positions:3,classes:10,lr:.003,lot:64,graine:1},rows=Array.from({length:256},(_,i)=>[Array.from({length:8},(_,j)=>(i*7+j*13)%256),[i%10,Math.floor(i/10)%10,Math.floor(i/100)]]),begin=performance.now();
  const r=await train(p,rows,60,null,async()=>{});const speed=Math.round(r.done/((performance.now()-begin)/1000));
  const block=new Uint8Array(1<<20);let n=0;const t=performance.now();if(crypto.subtle)while(performance.now()-t<800){await crypto.subtle.digest("SHA-256",block);n++}
  const ping=[];for(let i=0;i<6;i++){const a=performance.now();await api({action:"etat"});ping.push(performance.now()-a)}
  return{sha:Math.round(n/((performance.now()-t)/1000)*10)/10,reseau:speed,threads:1,numpy:false,reseau_pc:{latence:Math.round(ping.sort((a,b)=>a-b)[3]*10)/10}};
}
async function perform(t){
  if(t.kind==="mesure")return measure();
  if(t.kind!=="reseau")throw Error("Tâche impossible dans une page web.");
  const begin=performance.now(),d=t.data,r=await train(d.plan,d.exemples,d.pas||d.plan.pas,d.poids||null,async part=>{
    if(!on)throw Error("arrêt");tell("travaille",{progress:part});const b=await api({action:"battement",...report(t.id,part)});if(b.cancel===t.id)throw Error("annulée");
  });
  return{poids:Array.from(r.weights,w=>Math.round(w*1e6)/1e6),perte:r.loss,exemples:r.done,secondes:Math.round((performance.now()-begin)/10)/100};
}
async function run(){
  let done=0,wait=1;
  while(on){
    try{
      const d=await api({action:"tache",info,...report()});wait=1;if(!on)break;
      if(d.blocked){tell("attend",{why:d.blocked});await sleep(20000);continue}
      if(!d.task){tell("prêt",{done});await sleep(1000*(d.rest||1));continue}
      tell("travaille",{progress:0});const answer={action:"resultat",id:d.task.id};
      try{answer.result=await perform(d.task);done++}catch(e){if(on)answer.error=e.message;else answer.stopped="arrêté sur le téléphone"}
      await api(answer);
    }catch(e){tell("coupé",{why:e.message});await sleep(1000*wait);wait=Math.min(60,wait*2)}
  }
  await api({action:"stop"}).catch(()=>{});tell("arrêté");
}
if(typeof postMessage==="function"&&typeof document==="undefined")onmessage=e=>{const d=e.data;if(d.power)power=d.power;if(d.info)info=d.info;if("on"in d){const before=on;on=d.on;if(on&&!before)run()}};
if(typeof module!=="undefined")module.exports={train,count,startWeights};

"use strict";
// Veilleur (v0.86.0) : à part de la fenêtre, il note dans « Journaux » quand elle ne répond plus. Il continue même si l'écran est figé.
const EVERY=2000,FROZEN=15000;
let token="",seen=0,visible=false,where="",told=false,last=Date.now();
onmessage=e=>{const d=e.data;if(d.token)token=d.token;seen=Date.now();visible=!!d.visible;where=d.where||"";told=false};
setInterval(()=>{
  const now=Date.now(),slept=now-last>EVERY*3;last=now;
  if(slept){seen=now;return}                       // le PC dormait : ce n'est pas un blocage
  if(!token||!visible||told||now-seen<FROZEN)return;
  told=true;
  fetch("/api/plus/journaux/ecran",{method:"POST",headers:{"X-Local-Token":token,"Content-Type":"application/json"},body:JSON.stringify({kind:"fige",seconds:Math.round((now-seen)/1000),where})}).catch(()=>{});
},EVERY);

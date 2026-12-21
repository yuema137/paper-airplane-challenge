(()=>{
/* Copied verbatim from paper-airplane-challenge/docs/player.js (lines 1-85).
 * Removed: baked `const rows=[...]` JSON data, multi-design `window.flightTracks`
 * lookup, and multi-flight UI (back link, trial selector, compare/pickFlights,
 * fold/recipe links, #planes switcher).
 * Added: thin `window.loadSingleFlight` / live-streaming adapter
 * (`beginLiveFlight`, `appendLiveSamples`, `finishLiveFlight`), lazy WebGL
 * init when the result section is unhidden, paused-at-t=0 live path drawing,
 * and no-autoplay Play overlay with REPLAY_HOLD_MS pause at t=0 on Replay.
 */
const el=id=>document.getElementById(id),args=new URLSearchParams(location.search);
let rows=[],apiTrack=null,picks=[];
const signed=x=>(x>=0?'+':'')+Number(x).toFixed(2)+'°';
const errorText=d=>'Roll '+signed(d.roll_deg)+' · Nose '+signed(d.nose_deg)+' · Throw '+signed(d.throw_deg);
let viewer=null,near=null,visibility=null;
let focus=0,tracks=[],t=0,end=0,playing=false,last=0,raf=0,outputs=[];
let liveMode=false,holding=false,holdTimer=0;
const REPLAY_HOLD_MS=1000;
const AT_END_EPS=1e-4;
const atEnd=()=>end>0&&t>=end-AT_END_EPS;
const times=el('timebar'),play=el('play'),overlay=el('world-play-overlay'),overlayLabel=el('world-play-label');
let showWorld=true,showClose=false,eventsBound=false;
function initPlayer(){
 if(viewer&&near)return;
 viewer=window.createFlightView(el('world'),{view:'side',follow:true,viewHeight:2});
 near=window.makeCloseView(el('closeup'));
 visibility=new IntersectionObserver(entries=>{
  for(const item of entries)if(item.target===el('world'))showWorld=item.isIntersecting;else showClose=item.isIntersecting;
  if(tracks.length&&(showWorld||showClose))paint();
 });
 visibility.observe(el('world'));visibility.observe(el('closeup'));
}
function position(tr){
 let lo=0,hi=tr.t.length-1;
 while(hi-lo>1){const mid=(lo+hi)>>1;if(tr.t[mid]<t)lo=mid;else hi=mid}
 const denom=tr.t[hi]-tr.t[lo];
 const f=denom>0?Math.min(1,(t-tr.t[lo])/denom):0;
 return tr.pos[lo].map((v,k)=>v+f*(tr.pos[hi][k]-v));
}
function paint(){
 if(!tracks.length)return;
 if(showWorld&&viewer)viewer.setTime(t);if(showClose&&near)near.update(tracks[focus],Math.min(t,tracks[focus].t.at(-1)),playing);
 times.value=t;el('stamp').textContent=t.toFixed(2)+' / '+end.toFixed(2)+' s';
 tracks.forEach((tr,j)=>{
  const [x,y,z]=position(tr);
  outputs[j].textContent='X '+x.toFixed(2)+' · Y '+(-y).toFixed(2)+' · Height '+(-z).toFixed(2)+' m'+(!liveMode&&atEnd()?' · Landed':'');
 });
 const active=playing||holding;
 play.disabled=liveMode;el('replay').disabled=liveMode;times.disabled=liveMode;
 play.textContent=liveMode?'Computing…':active?'Pause':atEnd()?'Replay':'Play';
 if(overlay){overlay.hidden=liveMode||active||!viewer;overlay.disabled=liveMode;if(overlayLabel)overlayLabel.textContent=atEnd()?'Replay flight':'Play replay';overlay.setAttribute('aria-label',atEnd()?'Replay flight':'Play flight replay');}
}
function clearHold(){if(holdTimer){clearTimeout(holdTimer);holdTimer=0}holding=false}
function pause(){clearHold();cancelAnimationFrame(raf);playing=false}
function tick(now){
 if(!playing||liveMode)return;
 if(now-last<32){raf=requestAnimationFrame(tick);return}
 const next=t+Math.max(0,now-last)*Number(el('speed').value)/1000;
 last=now;
 t=Math.min(end,next);
 if(atEnd()){t=end;pause();}
 paint();
 if(playing)raf=requestAnimationFrame(tick);
}
function start(){if(liveMode)return;pause();playing=true;last=performance.now();paint();raf=requestAnimationFrame(tick)}
function startWithHold(){
 if(liveMode)return;
 pause();t=0;holding=true;paint();
 holdTimer=setTimeout(()=>{holdTimer=0;if(!holding||liveMode||!tracks.length)return;holding=false;start()},REPLAY_HOLD_MS);
}
function select(j){
 focus=j;viewer.setFocus?.(j);const r=rows[picks[j].index];
 el('errors').textContent=r.draws?.[picks[j].trial]?'Trial '+(picks[j].trial+1)+' · '+errorText(r.draws[picks[j].trial]):'';
 el('nearTitle').textContent=r.name+' · Close-up';
 paint();
}
function load(next,j=0){
 pause();picks=next;t=0;outputs=[el('live-coords')];
 tracks=picks.map(({index,trial,color})=>{
  const r=rows[index],tr=apiTrack;
  return {...tr,draw:r.draws?.[trial],color};
 });
 end=times.max=Math.max(...tracks.map(r=>r.t.at(-1)));
 showWorld=true;showClose=true;
 viewer.load(tracks);select(j);
 el('status').textContent=liveMode?'Computing live… The path grows as frames arrive; press Play once the flight finishes.':'Time starts at release. Each plane stops at first ground contact. X is forward, Y is left. Roll, nose and throw are the release errors for each trial.';
}
function bindEvents(){
 if(eventsBound)return;eventsBound=true;
 play.onclick=()=>{if(liveMode)return;if(playing||holding){pause();paint()}else if(atEnd())startWithHold();else start()};
 if(overlay)overlay.onclick=()=>{if(liveMode||playing||holding)return;if(atEnd())startWithHold();else start()};
 el('replay').onclick=()=>{if(liveMode)return;const active=playing||holding;pause();t=0;if(active)startWithHold();else paint()};
 times.oninput=()=>{if(liveMode)return;pause();t=Number(times.value);paint()};
 el('framing').onchange=()=>{viewer.setFollow(el('framing').value==='follow');paint()};
 document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>{document.querySelectorAll('[data-view]').forEach(a=>a.setAttribute('aria-pressed',String(a===b)));viewer.setView(b.dataset.view);paint()});
 document.addEventListener('visibilitychange',()=>{if(document.hidden){pause();paint()}});
 window.addEventListener('pagehide',e=>{pause();if(!e.persisted){visibility?.disconnect();near?.dispose();viewer?.dispose()}});
 window.addEventListener('pageshow',e=>{if(e.persisted)paint()});
}
function appendDelta(delta){
 if(!apiTrack||!delta||!Array.isArray(delta.t)||!delta.t.length)return 0;
 const startIdx=Number.isFinite(delta.start)?delta.start:apiTrack.t.length;
 const offset=Math.max(0,apiTrack.t.length-startIdx);
 let added=0;
 for(let i=offset;i<delta.t.length;i++){
  const ti=delta.t[i];
  if(apiTrack.t.length&&ti<apiTrack.t[apiTrack.t.length-1])continue;
  apiTrack.t.push(ti);
  apiTrack.pos.push(delta.pos[i]);
  apiTrack.quat.push(delta.quat[i]);
  added++;
 }
 return added;
}
function beginLiveFlight(payload){
 try{
  const st=payload&&payload.liveStatic;
  if(!st||!st.vertices?.length||!st.faces?.length)return false;
  const draw=st.draw||null;
  liveMode=true;pause();
  rows=[{
   key:st.row_key||st.key||'live-preview',
   name:payload.name||'Paper Airplane',
   speed:payload.speed??null,
   distances:[0],
   durations:[0],
   draws:draw?[draw]:[null],
  }];
  apiTrack={...st,t:[],pos:[],quat:[]};
  appendDelta(payload.live);
  if(!apiTrack.t.length)return false;
  picks=[{index:0,trial:0,color:'#e67c35'}];
  bindEvents();
  initPlayer();
  el('framing').value='follow';
  viewer.setFollow(true);
  load(picks);
  return true;
 }catch(err){
  liveMode=false;
  el('status').textContent='Could not show live flight preview. Your flight is still computing.';
  console.error(err);
  return false;
 }
}
function appendLiveSamples(delta){
 if(!liveMode||!apiTrack||!viewer)return 0;
 const added=appendDelta(delta);
 if(!added)return 0;
 t=0;
 end=times.max=apiTrack.t.at(-1);
 if(viewer.updateTrack){
  viewer.updateTrack(0,tracks[0],false,0);
 }else{
  tracks[0]={...apiTrack,draw:rows[0].draws?.[0],color:'#e67c35'};
  viewer.load(tracks);
 }
 paint();
 return added;
}
function finishLiveFlight(payload){
 try{
  const tr=payload&&payload.track;
  if(!tr||!tr.t?.length||!tr.pos?.length||!tr.quat?.length||!tr.vertices?.length||!tr.faces?.length){
   liveMode=false;pause();
   return false;
  }
  const draw=tr.draw||null;
  liveMode=false;pause();t=0;
  rows=[{
   key:tr.row_key||tr.key||'preview',
   name:payload.name||'Paper Airplane',
   speed:payload.speed??null,
   distances:[Number(payload.distance_m??tr.distance??0)],
   durations:[Number(tr.t.at(-1)||0)],
   draws:draw?[draw]:[null],
  }];
  apiTrack=tr;
  picks=[{index:0,trial:0,color:'#e67c35'}];
  outputs=[el('live-coords')];
  tracks=[{...tr,draw:draw||undefined,color:'#e67c35'}];
  end=times.max=Math.max(...tracks.map(r=>r.t.at(-1)));
  if(viewer&&viewer.updateTrack){
   viewer.updateTrack(0,tracks[0],true,0);
  }else{
   viewer.load(tracks);
  }
  el('framing').value='follow';
  viewer.setFollow(true);
  select(0);
  el('status').textContent='Time starts at release. Each plane stops at first ground contact. X is forward, Y is left. Roll, nose and throw are the release errors for each trial.';
  return true;
 }catch(err){
  liveMode=false;pause();
  el('status').textContent='Could not finalize 3D playback.';
  console.error(err);
  return false;
 }
}
function loadSingleFlight(payload){
 try{
  liveMode=false;pause();
  const tr=payload&&payload.track;
  if(!tr||!tr.t?.length||!tr.pos?.length||!tr.quat?.length||!tr.vertices?.length||!tr.faces?.length){
   el('status').textContent='This result did not include a playable 3D track.';
   el('world').textContent=el('status').textContent;
   if(overlay)overlay.hidden=true;
   return false;
  }
  const draw=tr.draw||null;
  rows=[{
   key:tr.row_key||tr.key||'preview',
   name:payload.name||'Paper Airplane',
   speed:payload.speed??null,
   distances:[Number(payload.distance_m??tr.distance??0)],
   durations:[Number(tr.t.at(-1)||0)],
   draws:draw?[draw]:[null],
  }];
  apiTrack=tr;
  picks=[{index:0,trial:0,color:'#e67c35'}];
  bindEvents();
  initPlayer();
  el('framing').value='follow';
  viewer.setFollow(true);
  load(picks);
  if(args.get('framing')==='all'){el('framing').value='all';viewer.setFollow(false);paint()}
  if(args.get('view')==='top')document.querySelector('[data-view="top"]').click();
  const at=Number(args.get('at'));
  if(Number.isFinite(at)&&at>0){t=Math.min(at,end);paint()}
  return true;
 }catch(err){
  el('status').textContent='Could not start 3D playback. Return to the standard replay or try a WebGL browser.';
  el('world').textContent=el('status').textContent;
  if(overlay)overlay.hidden=true;
  throw err;
 }
}
function stopLive(){liveMode=false;pause();paint();}
window.loadSingleFlight=loadSingleFlight;
window.__playerDebug=()=>({t,end,liveMode,playing,holding});
window.createSingleTrackPlayer=()=>({
 loadTrack:(track,opts)=>loadSingleFlight({track,name:opts?.name,speed:opts?.speed,distance_m:opts?.distance_m}),
 beginLive:(liveStatic,live,opts)=>beginLiveFlight({liveStatic,live,name:opts?.name,speed:opts?.speed}),
 appendLive:appendLiveSamples,
 finishLive:(track,opts)=>finishLiveFlight({track,name:opts?.name,speed:opts?.speed,distance_m:opts?.distance_m}),
 isLive:()=>liveMode,
 stopLive,
 pause,
 resize:()=>{if(viewer)viewer.resize()},
 dispose:()=>{liveMode=false;pause();visibility?.disconnect();near?.dispose();viewer?.dispose();viewer=null;near=null},
});
})();

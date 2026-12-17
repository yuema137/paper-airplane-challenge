/* Flight close view, reusing inspect_plane.js mesh, lighting, camera and gestures.
 * Load fold_inspect.js first for window.THREE.
 * makeCloseView(container) -> {update(trial, seconds, playing), dispose()}.
 * trial: {t:[seconds], quat:[[qx,qy,qz,qw] body-to-NED],
 *         vertices:[[x,y,z] body x-forward/y-right/z-down], faces:[[indices]],
 *         color?:"#hex"}. The mesh uses the paper midsurface, not collision points.
 * Position is deliberately omitted in this local inspection view.
 */
(function(global){
'use strict';
global.makeCloseView=function(container){
 const T=global.THREE;
 if(!T)throw new Error('Load the Three.js paper inspector before creating a close view.');
 if(!container)throw new Error('A close-view container is required.');
 let disposed=false,playing=false,active=null,activeColor=null,resources=[],radius=.15,width=1,height=1;
 const root=document.createElement('div');root.className='flight-close-canvas';
 root.style.cssText='position:relative;width:100%;height:100%;min-height:180px;overflow:hidden;border-radius:14px;background:#edf2f5;';container.appendChild(root);
 const renderer=new T.WebGLRenderer({antialias:true,alpha:false});
 renderer.setPixelRatio(Math.min(global.devicePixelRatio||1,1.5));
 if('outputColorSpace'in renderer&&T.SRGBColorSpace)renderer.outputColorSpace=T.SRGBColorSpace;
 renderer.setClearColor(0xedf2f5,1);
 const canvas=renderer.domElement;canvas.style.cssText='display:block;width:100%;height:100%;touch-action:none;cursor:grab;outline:none;';canvas.tabIndex=0;canvas.setAttribute('role','img');
 canvas.setAttribute('aria-label','Paper airplane close view. Pause, then drag to rotate and scroll or pinch to zoom. Arrow keys rotate, plus and minus zoom, and Home resets the view.');root.appendChild(canvas);
 const scene=new T.Scene();scene.add(new T.HemisphereLight(0xffffff,0x9baab4,2.2));
 const light=new T.DirectionalLight(0xfff4e7,2);light.position.set(-1,-2,3);scene.add(light);
 const fill=new T.DirectionalLight(0xf0f5ff,.65);fill.position.set(1,2,.4);scene.add(fill);
 const pose=new T.Group();scene.add(pose);
 const camera=new T.OrthographicCamera(-1,1,1,-1,.00001,100);camera.up.set(0,0,1);
 const initial={yaw:-2.15,pitch:.48};let yaw=initial.yaw,pitch=initial.pitch,zoom=1;
 const keep=r=>(resources.push(r),r),pointers=new Map();let gesture=null;
 function clearMesh(){for(const child of [...pose.children])pose.remove(child);for(const r of resources)r.dispose();resources=[];}
 function build(trial){
  if(!trial.vertices?.length||!trial.faces?.length)throw new Error('Paper surface vertices and faces are required.');
  const vertices=trial.vertices.map(v=>new T.Vector3(v[0],-v[1],-v[2]));
  const box=new T.Box3().setFromPoints(vertices),center=box.getCenter(new T.Vector3());
  radius=Math.max(box.getSize(new T.Vector3()).length()/2,.001);vertices.forEach(v=>v.sub(center));
  clearMesh();
  const positions=[],colors=[],edgeMap=new Map(),unique=new Set(),base={h:.07,s:.64,l:.55};
  if(typeof trial.color==='string'&&/^#[0-9a-f]{6}$/i.test(trial.color))new T.Color(trial.color).getHSL(base);
  const key=v=>[v.x,v.y,v.z].map(x=>Math.round(x*1e8)).join(',');
  function edge(a,b,normal){const ka=key(a),kb=key(b),id=ka<kb?ka+'|'+kb:kb+'|'+ka;let e=edgeMap.get(id);if(!e)edgeMap.set(id,e={a,b,normals:[]});e.normals.push(normal);}
  for(const face of trial.faces)for(let k=1;k+1<face.length;k++){
   const a=vertices[face[0]],b=vertices[face[k]],c=vertices[face[k+1]];if(!a||!b||!c)continue;
   const id=[key(a),key(b),key(c)].sort().join('|');if(unique.has(id))continue;unique.add(id);
   const normal=new T.Vector3().subVectors(b,a).cross(new T.Vector3().subVectors(c,a));if(normal.lengthSq()<1e-24)continue;normal.normalize();
   // Oppositely wound layers represent the same visible plane. Use an
   // orientation-independent tint so their raster depth order cannot flash.
   const color=new T.Color().setHSL(base.h+.012*Math.abs(normal.y),base.s,Math.max(.25,Math.min(.8,base.l+.065*Math.abs(normal.z)+.035*Math.abs(normal.y))));
   for(const v of [a,b,c]){positions.push(v.x,v.y,v.z);colors.push(color.r,color.g,color.b);}
   edge(a,b,normal);edge(b,c,normal);edge(c,a,normal);
  }
  if(!positions.length)throw new Error('The saved paper surface contains no visible triangles.');
  const geometry=keep(new T.BufferGeometry());geometry.setAttribute('position',new T.Float32BufferAttribute(positions,3));geometry.setAttribute('color',new T.Float32BufferAttribute(colors,3));geometry.computeVertexNormals();
  pose.add(new T.Mesh(geometry,keep(new T.MeshStandardMaterial({vertexColors:true,side:T.DoubleSide,roughness:.93,metalness:0,flatShading:true,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1}))));
  const segments=[];for(const e of edgeMap.values()){const fold=e.normals.some(n=>Math.abs(n.dot(e.normals[0]))<.9998);if(e.normals.length===1||fold)segments.push(e.a.x,e.a.y,e.a.z,e.b.x,e.b.y,e.b.z);}
  const lines=keep(new T.BufferGeometry());lines.setAttribute('position',new T.Float32BufferAttribute(segments,3));
  pose.add(new T.LineSegments(lines,keep(new T.LineBasicMaterial({color:new T.Color().setHSL(base.h,.35,.29),transparent:true,opacity:.8,depthTest:true,depthWrite:false}))));
  yaw=initial.yaw;pitch=initial.pitch;zoom=1;pointers.clear();gesture=null;
  camera.near=radius*.01;camera.far=radius*100;
 }
 function render(){
  if(disposed)return;const distance=radius*5;
  camera.position.set(distance*Math.cos(pitch)*Math.cos(yaw),distance*Math.cos(pitch)*Math.sin(yaw),distance*Math.sin(pitch));camera.lookAt(0,0,0);
  const half=radius*1.18/zoom*Math.max(1,height/width);camera.left=-half*width/height;camera.right=half*width/height;camera.top=half;camera.bottom=-half;camera.updateProjectionMatrix();renderer.render(scene,camera);
 }
 function resize(){if(disposed)return;width=Math.max(1,root.clientWidth);height=Math.max(1,root.clientHeight);renderer.setSize(width,height,false);render();}
 function scale(factor){zoom=Math.max(.3,Math.min(8,zoom*factor));render();}
 function reset(){yaw=initial.yaw;pitch=initial.pitch;zoom=1;render();}
 function state(){const p=[...pointers.values()];return p.length>1?{x:(p[0].x+p[1].x)/2,y:(p[0].y+p[1].y)/2,distance:Math.hypot(p[1].x-p[0].x,p[1].y-p[0].y)}:p.length?{...p[0],distance:0}:null;}
 canvas.onpointerdown=e=>{if(playing)return;e.preventDefault();canvas.focus({preventScroll:true});canvas.setPointerCapture(e.pointerId);pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});gesture=state();canvas.style.cursor='grabbing';};
 canvas.onpointermove=e=>{if(playing||!pointers.has(e.pointerId))return;pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});const next=state();if(gesture&&next){if(next.distance&&gesture.distance)zoom=Math.max(.3,Math.min(8,zoom*next.distance/gesture.distance));else if(!next.distance&&!gesture.distance){yaw-=(next.x-gesture.x)*.008;pitch=Math.max(-1.5706,Math.min(1.5706,pitch+(next.y-gesture.y)*.008));}}gesture=next;render();};
 const release=e=>{pointers.delete(e.pointerId);gesture=state();if(!pointers.size)canvas.style.cursor=playing?'default':'grab';};
 canvas.onpointerup=release;canvas.onpointercancel=release;canvas.onlostpointercapture=release;
 const wheel=e=>{if(playing||document.activeElement!==canvas)return;e.preventDefault();scale(Math.exp(-Math.max(-100,Math.min(100,e.deltaY))*.0025));};canvas.addEventListener('wheel',wheel,{passive:false});
 canvas.onkeydown=e=>{if(playing||!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','+','=','-','Home'].includes(e.key))return;e.preventDefault();if(e.key==='Home')reset();else if(e.key==='+'||e.key==='=')scale(1.2);else if(e.key==='-')scale(1/1.2);else{if(e.key==='ArrowLeft')yaw-=.12;if(e.key==='ArrowRight')yaw+=.12;if(e.key==='ArrowUp')pitch=Math.min(1.5706,pitch+.12);if(e.key==='ArrowDown')pitch=Math.max(-1.5706,pitch-.12);render();}};
 const observer=new ResizeObserver(resize);observer.observe(root);resize();
 const qa=new T.Quaternion(),qb=new T.Quaternion();
 function update(trial,t,isPlaying){
  canvas.style.touchAction=isPlaying?"pan-y":"none";if(disposed)return false;if(!trial?.t?.length||!trial.quat?.length)return false;
  if(trial!==active||trial.color!==activeColor){build(trial);active=trial;activeColor=trial.color;}
  playing=!!isPlaying;canvas.style.cursor=playing?'default':pointers.size?'grabbing':'grab';if(playing){pointers.clear();gesture=null;}
  const times=trial.t,n=times.length,seconds=Number.isFinite(t)?t:times[0];let lo=0,hi=n-1;
  while(lo<hi){const mid=(lo+hi)>>1;if(times[mid]<seconds)lo=mid+1;else hi=mid;}
  const j=lo,i=Math.max(0,j-1),weight=j===i?0:Math.max(0,Math.min(1,(seconds-times[i])/(times[j]-times[i]||1)));
  const a=trial.quat[i],b=trial.quat[j];if(!a||!b)throw new Error('Flight times and saved attitudes must have matching lengths.');
  qa.set(a[0],-a[1],-a[2],a[3]).normalize();qb.set(b[0],-b[1],-b[2],b[3]).normalize();pose.quaternion.copy(qa).slerp(qb,weight);render();return true;
 }
 function dispose(){if(disposed)return;disposed=true;observer.disconnect();pointers.clear();canvas.removeEventListener('wheel',wheel);canvas.onpointerdown=canvas.onpointermove=canvas.onpointerup=canvas.onpointercancel=canvas.onlostpointercapture=canvas.onkeydown=null;clearMesh();renderer.dispose();renderer.forceContextLoss();root.remove();}
 return {update,dispose};
};
})(typeof window!=='undefined'?window:globalThis);

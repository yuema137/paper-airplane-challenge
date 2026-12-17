/* Fold diagrams reused from paper-a4/fold_diagram.js.
 * Geometry, view ranking, old creases and curved arrows retain the original
 * implementation. Presentation labels are English; SVG IDs are unique per draw.
 * Input g is one fold_guides.steps() record. op.kind is hinge_rotate, trim,
 * or whole_sheet_rigid_pose. Returns an HTML string, with no DOM side effects.
 * Call drawFoldGuide(g, op) or FoldDraw.draw(g, op).
 */
(function(global){
'use strict';
let sequence=0;
// Project the real material polygons, in metres, into a matched pair of views.
function drawFoldGuide(g,op,options={}){
 const uid="fold-guide-"+(++sequence);
 const sub=(a,b)=>a.map((x,i)=>x-b[i]),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0);
 const cross=([a,b,c],[x,y,z])=>[b*z-c*y,c*x-a*z,a*y-b*x];
 const norm=v=>Math.hypot(...v),unit=v=>v.map(x=>x/(norm(v)||1));
 const faces=g.before.concat(g.after),points=faces.flat();
 // Keep the long edge upright on an unfolded A4. Change view only if a fold
 // would be edge-on. The two illustrations share orientation and scale.
 const views=[[0,0,1],[0,1,0],[1,0,0],[0,.68,1],[0,-.68,1],[.8,0,1],[-.8,0,1],[1,1,.5]].map(unit);
 const area=f=>f.reduce((v,p,i)=>cross(p,f[(i+1)%f.length]).map((x,j)=>v[j]+x),[0,0,0]);
 const score=n=>[g.before,g.after,g.moving].reduce((s,polys,j)=>{
   const a=polys.map(area);return s+(j===2?.65:1)*a.reduce((v,b)=>v+Math.abs(dot(n,b)),0)/(a.reduce((v,b)=>v+norm(b),0)||1e-12)
 },0);
 const delta=g.arrow?.length===2?sub(g.arrow[1],g.arrow[0]):null;
 const ranked=t=>score(t)-(delta&&norm(cross(t,unit(delta)))<.35?1.9:0);
 const n=views.sort((a,b)=>ranked(b)-ranked(a))[0],u=unit(cross(n,Math.abs(n[0])>.98?[0,1,0]:[1,0,0])),v=cross(u,n);
 const xy=p=>[dot(p,u),dot(p,v)],ps=points.map(xy);
 const bounds=[0,1].map(i=>[Math.min(...ps.map(p=>p[i])),Math.max(...ps.map(p=>p[i]))]);
 const scale=Math.min(310/(bounds[0][1]-bounds[0][0]||1e-8),286/(bounds[1][1]-bounds[1][0]||1e-8));
 const project=p=>xy(p).map((x,i)=>+( (i?165:190)+scale*(x-(bounds[i][0]+bounds[i][1])/2)).toFixed(2));
 const path=f=>f.map(project).join(' ');
 const lines=(segments,c,w,dash='')=>segments.map(s=>'<polyline points="'+path(s)+'" stroke="'+c+'" stroke-width="'+w+'" stroke-dasharray="'+dash+'" fill="none"/>').join('');
 const cut=op.kind==='trim',pose=op.kind==='whole_sheet_rigid_pose';
 const panel=(after)=>{
 const polygons=after?g.after:g.before;
 const edges=new Map(),seen=new Set();
 for(const f of polygons) {
 const fid=f.map(pt=>pt.map(t=>t.toFixed(7)).join(',')).sort().join('|');
 if(seen.has(fid))continue;seen.add(fid);
 f.forEach((p,i)=>{
 const q=f[(i+1)%f.length],key=[p,q].map(r=>r.map(x=>x.toFixed(7)).join(',')).sort().join('|');
 if(edges.has(key))edges.get(key).count++;else edges.set(key,{count:1,p,q})});}
 let art=polygons.map(f=>'<polygon points="'+path(f)+'" fill="#cae5fb" stroke="#cae5fb" stroke-width=".7"/>').join('');
 if(!after)art+=g.moving.map(f=>'<polygon points="'+path(f)+'" fill="'+(cut?'url(#'+uid+'-trim-stripe)':'#65ade7')+'"/>').join('');
 art+=lines([...edges.values()].filter(r=>r.count===1).map(r=>[r.p,r.q]),'#214d73',1.7);
 const old=after?g.afterCreases:g.creases;
 art+=lines(old,'#f6fcff',3.2)+lines(old,'#175480',2.15,'5 4');
 if(!after&&!pose){
 art+=lines(g.axis,'white',4.3)+lines(g.axis,'#c0461d',2.6,'8 4');
 if(!cut&&g.arrow?.length===2){
 const [a,b]=g.arrow.map(project);
 if(g.axis.length===1){
 const [c,d]=g.axis[0].map(project),h=sub(d,c);
 const delta=sub(a,c),factor=dot(delta,h)/dot(h,h);
 if(norm(h)>15&&Math.abs(factor-Math.round(factor))<.001&&g.moving.some(poly=>poly.some(p=>{
 const diff=sub(project(p),a);return norm(sub(diff,h.map(z=>z*(factor<.5?1:-1))))<.1}))){
 for(let i=0;i<2;i++){const off=h[i]*(.5-factor);a[i]+=off;b[i]+=off;}
 }}
 const span=norm(sub(b,a));
 if(span>0&&span<26)for(let i=0;i<2;i++)a[i]=b[i]+(a[i]-b[i])*26/span;
 const [x,y]=sub(b,a),l=Math.hypot(x,y);
 if(l>5){
 const bend=Math.min(64,Math.max(22,l*.36)),mx=(a[0]+b[0])/2,my=(a[1]+b[1])/2;
 const k=(mx-190)*(-y)+(my-165)*x>0?-1:1;
 const ctrl=[mx-k*y/l*bend,my+k*x/l*bend].map((z,i)=>Math.min(i?319:368,Math.max(12,z)));
 const d='M'+a+' Q'+ctrl+' '+b;
 art+='<path d="'+d+'" stroke="white" stroke-width="6" fill="none"/><path d="'+d+'" stroke="#103d63" stroke-width="3.2" marker-end="url(#'+uid+'-guide-tip)" fill="none"/><circle cx="'+a[0]+'" cy="'+a[1]+'" r="4" fill="#103d63" stroke="white"/>';
 }}
 }
 return '<figure><figcaption>'+(after?(cut?'After cutting':pose?'After repositioning':'After folding'):(cut?'Cut away the hatched paper':pose?'Before repositioning':'Move the dark blue paper'))+'</figcaption><svg role="img" aria-label="'+(after?'Paper after this step':'Paper and fold lines before this step')+'" viewBox="0 0 380 330">'+(!after?'<defs><pattern id="'+uid+'-trim-stripe" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(40)"><rect width="8" height="8" fill="#fde6d7"/><path d="M0 0V8" stroke="#d57746" stroke-width="3"/></pattern><marker id="'+uid+'-guide-tip" markerUnits="userSpaceOnUse" markerWidth="18" markerHeight="16" refX="15" refY="8" orient="auto"><path d="M1 1L16 8 1 15 4 8Z" fill="#103d63" stroke="#fff" stroke-width="1"/></marker></defs>':'')+art+'</svg></figure>';
 };
 return '<div class="fold-pair">'+panel(false)+panel(true)+'</div><div class="fold-key">'+(pose?'':'<span style="color:#ad421e">┄ Current '+(cut?'cut line':'fold line')+'</span>')+'<span style="color:#275d8b">┄ Existing creases</span></div>';
};

global.drawFoldGuide=drawFoldGuide;
global.FoldDraw=Object.freeze({draw:drawFoldGuide,version:"original-fold-guide-en-v1",css:'.fold-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.fold-pair figure{margin:0;min-width:0}.fold-pair figcaption{font-size:14px;line-height:1.45;color:#23465e;margin:0 0 8px}.fold-pair svg{display:block;width:100%;height:auto;background:#fff;border:1px solid #dbe6ed;border-radius:12px}.fold-key{display:flex;flex-wrap:wrap;gap:12px;margin-top:10px;font-size:13px;line-height:1.4}@media(max-width:440px){.fold-pair{gap:10px}.fold-pair figcaption{font-size:12px}}'});
})(typeof window!=="undefined"?window:globalThis);

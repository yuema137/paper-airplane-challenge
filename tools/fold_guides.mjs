/** Export the exact illustrated gallery steps as printable A4 PDF guides.
 * Requires Google Chrome. Usage: node tools/fold_guides.mjs [output-directory]
 * Temporary HTML, Chrome profiles and logs remain outside the repository.
 */
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import vm from 'node:vm';
import {fileURLToPath} from 'node:url';
import {spawn} from 'node:child_process';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const output=path.resolve(process.argv[2]||path.join(root,'assets/guides'));
const temp=fs.mkdtempSync(path.join(os.tmpdir(),'airplane-fold-guides-'));
const source=fs.readFileSync(path.join(root,'docs/folds.html'),'utf8');
const models=JSON.parse(source.split('const models=')[1].split(', $=id=>')[0]);
const sandbox={};vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(root,'docs/fold_draw.js'),'utf8'),sandbox);
const chrome=process.env.CHROME_BIN||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
fs.mkdirSync(output,{recursive:true});
const css=`@page{size:A4;margin:14mm}*{box-sizing:border-box}body{margin:0;font:12px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#193e50;-webkit-print-color-adjust:exact;print-color-adjust:exact}.sheet{height:268mm;position:relative;break-after:page}.sheet:last-child{break-after:auto}header{height:24mm;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #ccdddF;margin-bottom:5mm}header img{width:40mm;height:23mm;object-fit:contain}h1{font-size:23px;line-height:1.1;margin:0 0 2mm;letter-spacing:-.4px}.subtitle{font-size:10px;color:#537080}.step{height:113mm;padding:3mm 0 5mm}.step+.step{border-top:1px solid #dde7eb}h2{font-size:14px;line-height:1.35;margin:0 0 3mm;font-weight:600;min-height:11mm}.num{color:#a95027;font-size:11px;font-weight:750;letter-spacing:.6px;display:block;margin-bottom:1mm}.fold-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5mm}.fold-pair figure{margin:0;min-width:0}.fold-pair figcaption{font-size:10px;line-height:1.4;color:#46637a;margin:0 0 2mm}.fold-pair svg{display:block;width:100%;height:75mm;background:white;border:1px solid #dce6ed;border-radius:8px}.fold-key{display:flex;gap:5mm;margin-top:2mm;font-size:9px;line-height:1.35}footer{position:absolute;bottom:0;left:0;right:0;border-top:1px solid #ccdddf;padding-top:2mm;color:#557080;font-size:8px;display:flex;justify-content:space-between;gap:8mm}a{color:#12665d;text-decoration:none}.source{overflow-wrap:anywhere;max-width:150mm}.single .step{height:180mm}.single .fold-pair svg{height:112mm}.finish{margin-top:8mm;padding:5mm 6mm;border:1px solid #d7e5df;border-radius:8px;background:#f3f8f5;font-size:12px}.finish a{font-weight:600}`;
async function make(id,model){
 const pages=[];const count=Math.ceil(model.steps.length/2);
 const cover=fs.readFileSync(path.join(root,'docs/covers',id+'.svg'),'utf8');
 const image='data:image/svg+xml;base64,'+Buffer.from(cover).toString('base64');
 for(let i=0;i<model.steps.length;i+=2){
  const steps=model.steps.slice(i,i+2);const page=Math.floor(i/2)+1;
  const cards=steps.map((s,j)=>`<article class="step"><h2><span class="num">STEP ${i+j+1} / ${model.steps.length}</span>${esc(s.instruction)}</h2>${sandbox.drawFoldGuide(s,{kind:s.operation_kind})}</article>`).join('');
  pages.push(`<section class="sheet ${steps.length===1?'single':''}"><header><div><h1>${esc(model.name)}</h1><div class="subtitle">One A4 sheet · 210 × 297 mm · Illustrated folding guide</div></div><img src="${image}" alt="Finished plane"></header>${cards}<footer><span class="source">Adapted from <a href="${esc(model.source_url)}">${esc(model.source_url)}</a><br>Exact benchmark configuration · <a href="https://yuema137.github.io/paper-airplane-challenge/folds.html#${id}">Interactive guide and 3D view</a></span><span>${page} / ${count}</span></footer></section>`);
 }
 const html=path.join(temp,id+'.html');fs.writeFileSync(html,`<!doctype html><html lang="en"><head><meta charset="utf-8"><title>${esc(model.name)} - Folding guide</title><style>${css}</style></head><body>${pages.join('')}</body></html>`);
 const pdf=path.join(output,id+'.pdf');
 await new Promise((resolve,reject)=>{const p=spawn(chrome,['--headless=new','--disable-gpu','--disable-extensions','--no-pdf-header-footer','--run-all-compositor-stages-before-draw','--user-data-dir='+path.join(temp,'profile-'+id),'--print-to-pdf='+pdf,'file://'+html],{stdio:['ignore','ignore','pipe']});let log='';p.stderr.on('data',c=>log+=c);p.on('error',reject);p.on('close',code=>{fs.writeFileSync(path.join(temp,id+'.log'),log);code===0&&fs.existsSync(pdf)?resolve():reject(new Error(id+' PDF failed: '+log.slice(-800)))});});
 console.log(id+'.pdf',count+' pages',fs.statSync(pdf).size+' bytes');
}
const entries=Object.entries(models);
for(let i=0;i<entries.length;i+=3)await Promise.all(entries.slice(i,i+3).map(([id,model])=>make(id,model)));
console.log('Temporary HTML and logs:',temp);

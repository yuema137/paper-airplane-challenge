/* Local flight selection UI. Data and replay remain owned by the caller. */
(() => {
  'use strict';
  const palette = ['#e67c35', '#287ca5', '#42876b', '#9271aa'];
  const trials=[0,1,2,3,4];
  const labels=trials.map(i=>'Trial '+(i+1));
  const signed=x=>(x>=0?'+':'')+Number(x).toFixed(2)+'°';
  const errors=d=>'Roll '+signed(d.roll_deg)+' · Nose '+signed(d.nose_deg)+' · Throw '+signed(d.throw_deg);
  function element(tag, text, attrs = {}) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    for (const [key, value] of Object.entries(attrs)) {
      if (key === 'class') node.className = value;
      else node.setAttribute(key, String(value));
    }
    return node;
  }
  function option(value, text) { return element('option', text, {value}); }
  const finite = value => value !== null && value !== undefined && value !== '' && typeof value !== 'boolean' && Number.isFinite(Number(value));
  const number = value => finite(value) ? Number(value) : null;
  const format = value => number(value) === null ? 'Not available' : Number(value).toFixed(2);

  window.pickFlights = function pickFlights(rows, selected, apply) {
    if (!Array.isArray(rows) || typeof apply !== 'function') throw new TypeError('Expected flight rows and an Apply callback.');
    document.getElementById('flight-picker-modal')?.close();
    const previousFocus = document.activeElement;
    const picked = new Map();
    const slot=(index,trial)=>index+rows.length*trial;
    for (const item of Array.isArray(selected) ? selected : []) {
      if (picked.size === 4) break;
      if (!Number.isInteger(item?.index) || item.index < 0 || item.index >= rows.length || !trials.includes(item.trial)) continue;
      picked.set(slot(item.index,item.trial), {index: item.index, trial: item.trial, color: /^#[0-9a-f]{6}$/i.test(item.color) ? item.color : palette[picked.size]});
    }
    const data = trials.flatMap(trial=>rows.map((row,index)=>({
      index,trial,id:slot(index,trial),name:row.name,speed:row.speed,angle:row.elevation,
      orientation:row.orientation,pitch:row.pitch,draw:row.draws[trial],distance:row.distances[trial],duration:row.durations[trial]
    })));
    const dialog = element('dialog', undefined, {id: 'flight-picker-modal', 'aria-labelledby': 'flight-picker-title'});
    const style = element('style', `
#flight-picker-modal{width:min(1080px,calc(100vw - 28px));max-height:calc(100dvh - 28px);padding:0;border:1px solid #cddcd8;border-radius:18px;background:#f7faf8;color:#253d43;font:15px/1.5 system-ui,sans-serif;overflow:auto;box-shadow:0 24px 80px #153d4333}#flight-picker-modal::backdrop{background:#17333780}#flight-picker-modal *{box-sizing:border-box}#flight-picker-modal .fp-head,#flight-picker-modal .fp-foot{padding:18px 22px;background:#fff}#flight-picker-modal .fp-head{position:sticky;top:0;z-index:3;border-bottom:1px solid #dbe5e1}#flight-picker-modal h2{margin:0;font-size:25px;line-height:1.25}#flight-picker-modal p{margin:6px 0 0}#flight-picker-modal .fp-muted{color:#536b73}#flight-picker-modal .fp-topline{display:flex;justify-content:space-between;align-items:flex-start;gap:16px}#flight-picker-modal button,#flight-picker-modal input,#flight-picker-modal select{font:inherit}#flight-picker-modal button,#flight-picker-modal select{cursor:pointer}#flight-picker-modal button{min-height:42px;border:1px solid #c2d4ce;border-radius:9px;background:white;padding:8px 14px;color:#264b4d}#flight-picker-modal button:disabled{opacity:.5;cursor:default}#flight-picker-modal :focus-visible{outline:3px solid #b46d1e;outline-offset:3px}#flight-picker-modal .fp-body{padding:18px 22px}#flight-picker-modal .fp-filters{display:grid;grid-template-columns:2fr repeat(3,minmax(0,1fr));gap:12px;margin-bottom:14px}#flight-picker-modal label{display:block;font-size:13px;font-weight:650}#flight-picker-modal input[type=search],#flight-picker-modal select{width:100%;min-height:42px;padding:8px 10px;border:1px solid #bdcfca;border-radius:8px;background:white;color:inherit;margin-top:4px}#flight-picker-modal .fp-sortline{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:12px 0}#flight-picker-modal .fp-sortline label{display:flex;align-items:center;gap:10px;white-space:nowrap}#flight-picker-modal .fp-sortline select{margin:0;max-width:210px}#flight-picker-modal .fp-results{display:grid;gap:8px;max-height:320px;overflow-y:auto;padding:3px}#flight-picker-modal .fp-flight{display:flex;align-items:center;gap:12px;padding:12px;background:white;border:1px solid #d5e1dd;border-radius:10px}#flight-picker-modal .fp-flight:has(input:checked){border-color:#528d7f;background:#edf5f0}#flight-picker-modal .fp-flight input{width:20px;height:20px;flex:none;accent-color:#276c60}#flight-picker-modal .fp-flight label{font-size:15px;cursor:pointer;flex:1;overflow-wrap:anywhere}#flight-picker-modal .fp-conditions{display:block;font-size:13px;font-weight:400;color:#536b73;margin-top:3px}#flight-picker-modal .fp-selection{margin-top:22px}#flight-picker-modal h3{font-size:17px;margin:0 0 10px}#flight-picker-modal .fp-selected{display:grid;grid-template-columns:minmax(0,1fr) 140px 48px 44px;gap:10px;align-items:center;margin:8px 0;padding:12px;background:#fff;border:1px solid #d5e1dd;border-radius:10px}#flight-picker-modal .fp-selected strong{overflow-wrap:anywhere}#flight-picker-modal .fp-selected select{margin:0}#flight-picker-modal input[type=color]{width:44px;height:42px;border:1px solid #bdcfca;border-radius:8px;padding:3px;background:white;cursor:pointer}#flight-picker-modal .fp-foot{display:flex;justify-content:space-between;align-items:center;gap:16px;position:sticky;bottom:0;border-top:1px solid #dbe5e1}#flight-picker-modal .fp-actions{display:flex;gap:10px;flex-wrap:wrap}#flight-picker-modal .fp-apply{background:#226b60;color:white;border-color:#226b60}#flight-picker-modal .fp-message{font-size:13px;color:#536b73}#flight-picker-modal .fp-empty{padding:22px;border:1px dashed #bdd0c7;border-radius:10px;color:#536b73}#flight-picker-modal .fp-filters{grid-template-columns:repeat(5,minmax(0,1fr))}#flight-picker-modal .fp-results{overscroll-behavior: auto}@media(max-width:760px){#flight-picker-modal .fp-head,#flight-picker-modal .fp-body,#flight-picker-modal .fp-foot{padding:14px}#flight-picker-modal .fp-filters{grid-template-columns:1fr 1fr}#flight-picker-modal .fp-filters>label:first-child{grid-column:1/-1}#flight-picker-modal .fp-sortline{align-items:flex-start;flex-direction:column}#flight-picker-modal .fp-selected{grid-template-columns:minmax(0,1fr) 44px 42px}#flight-picker-modal .fp-selected>div:first-child{grid-column:1/-1}#flight-picker-modal .fp-selected select{min-width:0}#flight-picker-modal .fp-foot{align-items:flex-start;flex-direction:column}#flight-picker-modal .fp-actions{width:100%}#flight-picker-modal .fp-actions button{flex:1}#flight-picker-modal .fp-results{max-height:250px}}
`);
    const header = element('header', undefined, {class: 'fp-head'});
    const top = element('div', undefined, {class: 'fp-topline'});
    top.append(element('h2', 'Choose flights to watch', {id: 'flight-picker-title'}));
    const close = element('button', 'Close', {type: 'button', 'aria-label': 'Close flight selection'});
    close.onclick = () => dialog.close(); top.append(close);
    header.append(top, element('p', 'Choose 1–4 flights. Try the five releases of the same throw, or compare designs.', {class: 'fp-muted'}));
    const body = element('div', undefined, {class: 'fp-body'});
    const filters = element('div', undefined, {class: 'fp-filters'});
    const search = element('input', undefined, {type: 'search', placeholder: 'Search aircraft', 'aria-label': 'Search aircraft'});
    const model = element('select', undefined, {'aria-label': 'Aircraft model'});
    const speed = element('select', undefined, {'aria-label': 'Release speed'});
    const angle = element('select', undefined, {'aria-label': 'Velocity elevation'});
    function field(label, control) { const wrapper = element('label', label); wrapper.append(control); return wrapper; }
    model.append(option('', 'All aircraft'));
    [...new Set(data.map(row => row.name))].sort((a,b) => a.localeCompare(b)).forEach(name => model.append(option(name, name)));
    function numericOptions(control, values, unit, all) { control.append(option('', all)); [...new Set(values.filter(value => value !== null))].sort((a,b) => a-b).forEach(value => control.append(option(String(value), `${value}${unit}`))); }
    numericOptions(speed, data.map(row => row.speed), ' m/s', 'All speeds');
    numericOptions(angle, data.map(row => row.angle), '°', 'All throw angles');
    filters.append(field('Aircraft',model),field('Speed',speed),field('Throw angle',angle));
    const sortline = element('div', undefined, {class: 'fp-sortline'});
    const count = element('span', '', {class: 'fp-muted', 'aria-live': 'polite'});
    const sort = element('select', undefined, {'aria-label': 'Sort flights'});
    [['distance','Farthest'],['duration','Longest time'],['name','Aircraft A–Z'],['speed','Lowest speed'],['angle','Lowest angle']].forEach(([value,text]) => sort.append(option(value,text)));
    const tilt=element('select',undefined,{'aria-label':'Filter by trial'});
    tilt.append(option('', 'All trials'));
    labels.forEach((t,i)=>tilt.append(option(String(i),t)));
    filters.append(field('Trial',tilt));
    sortline.append(count,field('Sort',sort));
    const results = element('div', undefined, {class: 'fp-results', role: 'group', 'aria-label': 'Available flights'});
    const selection = element('section', undefined, {class: 'fp-selection', 'aria-label': 'Selected flights'});
    const footer = element('footer', undefined, {class: 'fp-foot'});
    const message = element('span', '', {class: 'fp-message', role: 'status'});
    const actions = element('div', undefined, {class: 'fp-actions'});
    const cancel = element('button', 'Cancel', {type: 'button'});cancel.onclick=()=>dialog.close();
    const applyButton = element('button', '', {type: 'button', class: 'fp-apply'});
    applyButton.onclick=()=>{if(!picked.size)return;const next=[...picked.values()].map(item=>({...item}));apply(next);dialog.close();};
    actions.append(cancel,applyButton);footer.append(message,actions);
    const more=element('details',undefined,{class:'fp-more'});
    more.open=matchMedia('(min-width:761px)').matches;
    more.append(element('summary','Filter by aircraft, speed, angle or trial'));
    more.append(filters);
    const quick=element('div',undefined,{class:'fp-quick'});
    quick.append(search, more);
    style.textContent+=`
    #flight-picker-modal .fp-quick input{width:100%;margin:0}
    #flight-picker-modal .fp-more summary{cursor:pointer;padding:10px 0;font-weight:600;color:#23645d}
    #flight-picker-modal .fp-filters{grid-template-columns:repeat(4,minmax(0,1fr))}
    #flight-picker-modal .fp-filters>label:first-child{grid-column:auto}
    #flight-picker-modal .fp-selected{grid-template-columns:minmax(0,1fr) auto 46px 43px}
    #flight-picker-modal .fp-head{display:block;max-width:none;width:100%}
    #flight-picker-modal .fp-head .fp-muted{font-weight:400;font-size:14px}
    @media(max-width:760px){
    #flight-picker-modal .fp-filters{grid-template-columns:1fr 1fr}
    #flight-picker-modal .fp-sortline{align-items:center;flex-direction:row;font-size:13px;margin:6px 0}
    #flight-picker-modal .fp-sortline select{max-width:130px}
    #flight-picker-modal .fp-message,#flight-picker-modal .fp-head p{display:none}
    #flight-picker-modal .fp-head h2{font-size:19px}
    #flight-picker-modal .fp-results{max-height:31dvh}
    #flight-picker-modal .fp-selected{grid-template-columns:minmax(0,1fr) 45px 42px;gap:5px}
    #flight-picker-modal .fp-head,#flight-picker-modal .fp-foot{padding:9px 14px}
    }`;
    body.append(quick,sortline,results,selection);dialog.append(style,header,body,footer);
    function colorForNext() {
      const rgb=c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16));
      const used=[...picked.values()].map(item=>rgb(item.color));
      const distances=palette.map(color=>Math.min(...used.map(u=>Math.hypot(...rgb(color).map((v,i)=>v-u[i])))));
      return palette[distances.indexOf(Math.max(...distances))];
    }
    function refreshSelection() {
      selection.replaceChildren(element('h3', `Selected flights (${picked.size}/4)`));
      if(!picked.size)selection.append(element('p','Select a flight above to start.',{class:'fp-muted'}));
      for(const item of picked.values()) {
        const row=data[slot(item.index,item.trial)];
        const card=element('div',undefined,{class:'fp-selected'});
        const info=element('div');info.append(element('strong',row.name),element('span',`${row.speed??'—'} m/s · Throw ${row.angle??'—'}°`,{class:'fp-conditions'}));
        const trial=element('span',labels[item.trial]+' · '+errors(row.draw),{class:'fp-conditions'});
        const color=element('input',undefined,{type:'color',value:item.color,'aria-label':`Flight color for ${row.name}`});color.oninput=()=>{item.color=color.value;};
        const remove=element('button','×',{type:'button','aria-label':`Remove ${row.name}`});remove.onclick=()=>{picked.delete(row.id);refresh();};
        card.append(info,trial,color,remove);selection.append(card);
      }
      applyButton.textContent=picked.size===1?'Watch this flight':`Compare ${picked.size} flights`;
      applyButton.disabled=picked.size===0;
      message.textContent=picked.size===4?'Four selected. Remove one to choose another.':picked.size?'Selections stay when you change filters.':'Choose at least one flight.';
    }
    function refresh() {
      const query=search.value.trim().toLocaleLowerCase();
      const visible=data.filter(row=>(!tilt.value||row.trial===Number(tilt.value))&&(!query||row.name.toLocaleLowerCase().includes(query))&&(!model.value||row.name===model.value)&&(!speed.value||row.speed===Number(speed.value))&&(!angle.value||row.angle===Number(angle.value)));
      visible.sort((a,b)=>{
        if(sort.value==='name')return a.name.localeCompare(b.name)||a.index-b.index;
        const key=sort.value;const av=a[key],bv=b[key];if(av===null)return bv===null?a.index-b.index:1;if(bv===null)return -1;
        return ((key==='distance'||key==='duration')?bv-av:av-bv)||a.index-b.index;
      });
      count.textContent=`${visible.length} of ${data.length} flights`;
      results.replaceChildren();
      if(!visible.length)results.append(element('p','No matching flights. Change the search or filters.',{class:'fp-empty'}));
      for(const row of visible){
        const card=element('div',undefined,{class:'fp-flight'});
        const check=element('input',undefined,{type:'checkbox',id:`fp-choice-${row.id}`});check.checked=picked.has(row.id);check.disabled=!check.checked&&picked.size>=4;
        const label=element('label',row.name,{for:check.id});
        label.append(element('span',`${row.speed??'—'} m/s · Throw ${row.angle??'—'}° · Nose ${row.pitch}°${row.orientation||""} · ${labels[row.trial]} · ${errors(row.draw)} · ${format(row.distance)} m · ${format(row.duration)} s`,{class:'fp-conditions'}));
        check.onchange=()=>{if(check.checked&&picked.size<4)picked.set(row.id,{index:row.index,trial:row.trial,color:colorForNext()});else picked.delete(row.id);refresh();};
        card.append(check,label);results.append(card);
      }
      refreshSelection();
    }
    for(const control of [search,model,speed,angle,tilt,sort])control.addEventListener(control===search?'input':'change',refresh);
    dialog.addEventListener('close',()=>{dialog.remove();if(previousFocus?.isConnected)previousFocus.focus();},{once:true});
    document.body.append(dialog);refresh();dialog.showModal();if(matchMedia("(pointer:fine)").matches)search.focus({preventScroll:true});
    return dialog;
  };
})();

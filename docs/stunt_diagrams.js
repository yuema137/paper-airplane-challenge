/* Decorative flight-goal illustrations. Coordinates are schematic, not replays. */
(function () {
  'use strict';
  let serial = 0;
  const C = { ink: '#496875', trail: '#567f91', faint: '#94aeb6', orange: '#ce7b47', edge: '#a35633', light: '#efbb8a', grass: '#bcc9a7', teal: '#679488', goal: '#d29a62' };
  const path = (d, extra = '') => `<path d="${d}" fill="none" stroke="${C.trail}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" ${extra}/>`;
  const text = (x, y, value, extra = '') => `<text x="${x}" y="${y}" fill="${C.ink}" font-family="system-ui, sans-serif" font-size="10" font-weight="600" ${extra}>${value}</text>`;
  const plane = (x, y, angle = 0, scale = 1, extra = '') => `<g transform="translate(${x} ${y}) rotate(${angle}) scale(${scale})" ${extra}><path d="M-13-8 16 0-12 8-5 0Z" fill="${C.orange}" stroke="${C.edge}" stroke-width=".8" stroke-linejoin="round"/><path d="M-13-8 16 0-5 0Z" fill="${C.light}"/><path d="M-5 0 16 0-12 8Z" fill="#d58b57"/><path d="M-5 0 16 0" stroke="${C.edge}" stroke-width=".75"/></g>`;
  const tick = (x, y, height = 5) => `<path d="M${x} ${y - height / 2}v${height}" stroke="${C.faint}" stroke-width="1"/>`;
  const distance = (x1, x2, y, label) => `<path d="M${x1} ${y}H${x2}" stroke="${C.faint}" stroke-width="1"/>${tick(x1,y,7)}${tick(x2,y,7)}${text((x1+x2)/2,y-5,label,'text-anchor="middle"')}`;
  const start = (x, y) => `<circle cx="${x}" cy="${y}" r="3" fill="#f6f5e9" stroke="${C.teal}" stroke-width="1.5"/>`;
  const cloud = (x,y,s) => `<g transform="translate(${x} ${y}) scale(${s})" fill="#fffdf7" opacity=".72"><ellipse rx="20" ry="6"/><ellipse cx="-6" cy="-4" rx="10" ry="7"/><ellipse cx="7" cy="-5" rx="11" ry="8"/></g>`;
  function landscape(id, top) {
    if (top) return `<rect width="300" height="125" fill="#eaf0e5"/><path d="M0 105Q90 76 190 101T300 89V125H0Z" fill="#d9e3cd"/><path d="M0 19Q79 34 158 12T300 15" fill="none" stroke="#f4f5eb" stroke-width="20" opacity=".6"/><g fill="#b6c7a8" opacity=".65"><circle cx="18" cy="18" r="2"/><circle cx="281" cy="106" r="2"/><circle cx="270" cy="19" r="1.6"/><circle cx="24" cy="111" r="1.6"/></g>`;
    return `<rect width="300" height="125" fill="url(#${id}-sky)"/>${cloud(54,23,.8)}${cloud(255,30,.62)}<path d="M0 90 39 65 62 77 110 49 158 80 196 61 240 82 270 66 300 85V125H0Z" fill="#c8d4cd" opacity=".72"/><path d="M0 94Q52 74 111 91T225 87T300 94V125H0Z" fill="#aebfac"/><path d="M0 102Q79 88 145 101T300 99V125H0Z" fill="#c4cfad"/><path d="M0 117Q65 104 130 114T300 110V125H0Z" fill="#b7c6a0"/><path d="M12 111l2-3m4 4 1-3m263 3 2-3m-7 4 1-3" stroke="#8fa882" stroke-width=".8" stroke-linecap="round" opacity=".65"/>`;
  }
  const target = (x,y,r=17) => `<g transform="translate(${x} ${y})"><circle r="${r}" fill="#f9f4e8" stroke="#9db5a0" stroke-width="1"/><circle r="${r*.63}" fill="#cedcc6"/><circle r="${r*.29}" fill="#e5b382"/><circle r="2" fill="#b96d41"/></g>`;
  const hoop = (x,y,r,number) => `<path d="M${x} ${y+r}V102" stroke="#8ba296" stroke-width="2"/><path d="M${x-6} 103h12" stroke="#8ba296" stroke-width="2" stroke-linecap="round"/><ellipse cx="${x}" cy="${y}" rx="${r*.38}" ry="${r}" fill="none" stroke="#b8824c" stroke-width="3"/>${number ? text(x,y+r+17,number,'text-anchor="middle"') : ''}`;
  function artwork(name, id) {
    const arrow = `marker-end="url(#${id}-arrow)"`;
    const dashed = 'stroke-dasharray="4 4"';
    const top = ['Target landing','Boomerang','Horizontal orbit','S-shaped flight','Straight flight'].includes(name);
    let body = '';
    switch (name) {
      case 'Distance':
        body = start(28,78)+path('M32 76C94 35 182 38 266 88',dashed)+plane(259,83,26,.8)+distance(29,273,111,'10 m+'); break;
      case 'Hang time':
        body = start(27,83)+path('M31 80C89 31 178 31 271 86',dashed)+plane(151,46,2,.85)+`<g transform="translate(245 32)"><circle r="16" fill="#faf7ed" stroke="#8aa7ad" stroke-width="1.5"/><path d="M0-10V0l7 4" fill="none" stroke="${C.trail}" stroke-width="1.7" stroke-linecap="round"/><path d="M-2-20h4" stroke="#8aa7ad" stroke-width="2"/></g>`+text(245,61,'5 s+','text-anchor="middle"'); break;
      case 'Gentle throw':
        body = `<path d="M20 97 32 85 43 81 55 83M31 85l-2-8 4-5 4 7 13-1" fill="none" stroke="#b68c70" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>`+path('M62 76C123 39 198 47 271 91',dashed)+plane(131,57,-7,.82)+text(38,61,'≤5 m/s')+distance(61,274,111,'3 m+'); break;
      case 'Target landing':
        body = target(246,64,20)+start(31,65)+path('M36 64C97 47 174 47 237 62',dashed)+plane(237,62,10,.75)+distance(31,246,108,'10 m')+text(245,30,'within 0.5 m','text-anchor="middle"'); break;
      case 'Clear the fence and land':
        body = `<path d="M209 103h70" stroke="#eff0d2" stroke-width="10" stroke-linecap="round"/><path d="M211 101h66" stroke="#8fae90" stroke-width="1.2" stroke-dasharray="3 4"/><g stroke="#a98d70" stroke-width="2" stroke-linecap="round"><path d="M148 103V57m10 46V57m10 46V57m-25 10h30m-30 17h30"/></g>`+start(27,82)+path('M32 78C100 11 169 18 234 96',dashed)+plane(232,91,43,.74)+text(130,79,'1 m','text-anchor="end"')+text(158,116,'5 m','text-anchor="middle"')+text(243,119,'landing lane','text-anchor="middle"'); break;
      case 'Single hoop':
        body = hoop(164,58,26)+start(27,77)+path('M31 75C108 41 188 44 273 77',dashed)+`<path d="M164 32a9.9 26 0 0 1 0 52" fill="none" stroke="#c28d56" stroke-width="3"/>`+plane(224,60,13,.76)+text(145,21,'r = 0.35 m')+distance(29,164,114,'5 m'); break;
      case 'Thread three hoops':
        body = hoop(92,60,20,'1')+hoop(163,60,20,'2')+hoop(234,60,20,'3')+start(24,67)+path('M28 66C104 52 192 52 276 65',dashed)+plane(273,64,7,.7); break;
      case 'Vertical loop':
        body = start(26,88)+path('M30 87C76 92 111 85 134 68C169 45 184 24 158 20C124 13 108 51 127 74C152 103 190 88 209 67Q236 43 274 62',arrow)+plane(256,54,10,.78); break;
      case 'Single arch':
        body = `<rect x="119" y="40" width="66" height="14" rx="7" fill="#e9e8cb" opacity=".85"/><path d="M128 47h40" stroke="#adad83" stroke-width="1" stroke-dasharray="3 3"/>`+start(28,91)+path('M32 89Q150 3 272 91',dashed)+plane(214,62,23,.78)+text(151,30,'2.25–2.75 m','text-anchor="middle"')+distance(30,274,113,'5 m+'); break;
      case 'Boomerang':
        body = `<circle cx="37" cy="79" r="13" fill="#f9f4e6" stroke="#92ad9a" stroke-dasharray="2 3"/>`+start(37,79)+path('M43 74C105 6 231 3 254 50C281 107 137 112 50 83',arrow)+plane(74,90,-165,.76)+text(39,51,'0.3 m','text-anchor="middle"')+distance(37,253,116,'out 3 m+'); break;
      case 'Full roll':
        body = start(26,70)+path('M30 69Q153 54 276 68',dashed)+`<g transform="translate(151 61)"><ellipse rx="29" ry="22" fill="#f6f4e7" fill-opacity=".8"/><path d="M-24 11A27 22 0 1 1 22 13" fill="none" stroke="#849fa5" stroke-width="1.7" marker-end="url(#${id}-arrow)"/></g>`+plane(151,61,0,.9)+plane(74,66,0,.5,'opacity=".45"')+plane(235,65,0,.5,'opacity=".45"')+text(151,100,'roll 360°','text-anchor="middle"'); break;
      case 'Horizontal orbit':
        body = `<circle cx="150" cy="62" r="42" fill="#e1e9d7"/>`+path('M151 20C96 20 94 104 150 104C205 104 208 20 151 20',arrow)+plane(194,64,-90,.8)+text(150,66,'360°','text-anchor="middle"'); break;
      case 'Inverted flight':
        body = start(26,66)+path('M30 65Q153 50 276 63',dashed)+`<g transform="translate(156 57) scale(1 -1)">${plane(0,0,0,.95)}</g><path d="M91 84v5h131v-5" fill="none" stroke="${C.faint}" stroke-width="1.1"/>`+text(157,104,'inverted ≥0.5 s','text-anchor="middle"'); break;
      case 'S-shaped flight':
        body = start(24,87)+path('M29 85C67 94 79 22 124 33C172 44 167 106 214 89Q246 78 273 37',arrow)+plane(254,59,-50,.76)+text(90,24,'45°+')+text(183,110,'45°+'); break;
      case 'Wave':
        body = start(22,64)+path('M26 64C43 20 66 20 83 64S126 108 143 64S186 20 203 64S246 108 275 64',arrow)+plane(269,71,-37,.74); break;
      case 'Soft landing':
        body = start(26,53)+path('M30 53C102 53 150 76 204 91S250 97 273 97',dashed)+plane(257,93,7,.74)+text(248,77,'≤3 m/s','text-anchor="middle"')+distance(28,274,115,'5 m+'); break;
      case 'Low flight':
        body = `<rect x="116" y="76" width="160" height="18" rx="8" fill="#edf0d1" opacity=".95"/><path d="M120 77h151m-151 17h151" stroke="#9ab38e" stroke-width=".8" stroke-dasharray="3 3"/>`+start(25,57)+path('M29 55Q72 37 111 84C161 85 218 86 275 84',dashed)+plane(246,84,-1,.73)+text(195,66,'0.2–0.5 m high','text-anchor="middle"')+distance(120,273,113,'1 m continuously'); break;
      case 'Straight flight':
        body = `<rect x="27" y="49" width="248" height="28" rx="5" fill="#fbf8e9"/><path d="M28 49h247M28 77h247" stroke="#99b2a5" stroke-width="1" stroke-dasharray="3 3"/><path d="M29 63h245" stroke="#b1c2b7" stroke-width="1" stroke-dasharray="2 4"/>`+start(29,63)+path('M34 63Q150 57 271 63',dashed)+plane(249,62,1,.8)+text(150,34,'within ±0.1 m','text-anchor="middle"')+distance(29,274,106,'10 m+'); break;
      default: return '';
    }
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 125" width="300" height="125" aria-hidden="true" focusable="false" style="display:block;width:100%;height:auto;border-radius:12px;overflow:hidden"><defs><linearGradient id="${id}-sky" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#f7f4e9"/><stop offset=".7" stop-color="#dcecf2"/><stop offset="1" stop-color="#e9efdf"/></linearGradient><marker id="${id}-arrow" viewBox="0 0 8 8" refX="6" refY="4" markerWidth="4" markerHeight="4" orient="auto-start-reverse"><path d="M1 1 7 4 1 7" fill="none" stroke="${C.trail}" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>${landscape(id,top)}${body}</svg>`;
  }
  window.stuntDiagram = function (name) {
    return artwork(name, `stunt-diagram-${++serial}`);
  };
}());

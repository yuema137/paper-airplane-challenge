/* Nineteen self-contained paper-flight achievement medals. No external assets. */
(function () {
  'use strict';
  let serial = 0;
  const gold = '#e9c478', pale = '#fff3d5', ink = '#69502f';
  const esc = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const line = (d, colour = gold, width = 2.7, extra = '') => `<path d="${d}" fill="none" stroke="${colour}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round" ${extra}/>`;
  const dot = (x, y, r = 2, colour = pale) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${colour}"/>`;
  const plane = (x, y, size = 1, angle = 0) => `<g transform="translate(${x} ${y}) rotate(${angle}) scale(${size})"><path d="M12 0-9-8-4 0-9 8Z" fill="${pale}" stroke="${ink}" stroke-width="1.25" stroke-linejoin="round"/><path d="M12 0-4 0-9 8Z" fill="${gold}"/><path d="M12 0-4 0" fill="none" stroke="${ink}" stroke-opacity=".65" stroke-width="1.1"/></g>`;
  const arrow = (x, y, angle = 0, colour = gold) => `<path d="M-5-4 0 0-5 4" transform="translate(${x} ${y}) rotate(${angle})" fill="none" stroke="${colour}" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>`;
  const cloud = (x, y, s = 1) => `<path d="M-12 3c-5-1-5-8 1-9 1-8 14-9 17-2 8-1 12 11 3 12Z" transform="translate(${x} ${y}) scale(${s})" fill="${pale}" opacity=".8"/>`;
  const icons = {
    'Distance': () => line('M23 57Q42 43 68 29', gold, 3.2) + line('M25 62 25 57M39 57 37 52M53 49 50 44', pale, 2) + dot(23,57,3.1) + plane(63,32,1.03,-27),
    'Hang time': () => `<path d="M34 23H62M34 62H62" stroke="${gold}" stroke-width="4" stroke-linecap="round"/><path d="M37 26C37 37 42 38 48 43 54 38 59 37 59 26M37 59C37 49 42 48 48 43 54 48 59 49 59 59" fill="none" stroke="${pale}" stroke-width="2.7"/><path d="M40 29H56C55 34 52 36 48 39 44 36 41 34 40 29ZM40 58Q48 47 56 58Z" fill="${gold}"/>` + dot(48,46,1.4) + line('M26 30 22 34M70 30 74 34', pale, 2),
    'Gentle throw': () => `<path d="M24 54 33 48Q37 46 42 49L49 51Q52 48 56 49L68 45Q73 45 71 49L59 58Q55 61 48 60L34 57 28 62Z" fill="${pale}" stroke="${ink}" stroke-width="1.2"/>` + line('M39 52 49 54Q53 54 55 51', ink, 1.8) + plane(48,31,.88,-12) + line('M30 35Q33 29 38 27M28 29 31 26', gold, 2),
    'Target landing': () => `<circle cx="45" cy="45" r="21" fill="none" stroke="${gold}" stroke-width="2.7"/><circle cx="45" cy="45" r="13" fill="none" stroke="${pale}" stroke-width="2.5"/><circle cx="45" cy="45" r="5" fill="${gold}"/>` + line('M46 44 66 25', pale, 2.7) + plane(63,28,.8,135),
    'Clear the fence and land': () => `<path d="M25 64V45L28 41 31 45V64M37 64V45L40 41 43 45V64M49 64V45L52 41 55 45V64" fill="${gold}" stroke="${ink}" stroke-width=".9"/>` + line('M26 52H55', pale, 2.4) + line('M25 37Q45 15 66 38L70 51', pale, 2.6) + plane(57,28,.8,24) + dot(69,59,3),
    'Single hoop': () => `<ellipse cx="49" cy="43" rx="16" ry="24" transform="rotate(21 49 43)" fill="none" stroke="${ink}" stroke-width="6"/><ellipse cx="49" cy="43" rx="16" ry="24" transform="rotate(21 49 43)" fill="none" stroke="${gold}" stroke-width="4"/>` + line('M24 52 40 46', pale, 2.2, 'stroke-dasharray="3 4"') + plane(51,42,1.09,-16) + `<path d="M53 66Q69 56 65 40" fill="none" stroke="${gold}" stroke-width="4" stroke-linecap="round"/>`,
    'Thread three hoops': () => `<g fill="none" stroke="${gold}" stroke-width="3"><ellipse cx="29" cy="54" rx="8" ry="13" transform="rotate(20 29 54)"/><ellipse cx="47" cy="43" rx="9" ry="16" transform="rotate(20 47 43)"/><ellipse cx="66" cy="31" rx="10" ry="19" transform="rotate(20 66 31)"/></g>` + line('M23 59 65 32', pale, 1.8, 'stroke-dasharray="2.5 4"') + plane(61,34,.79,-30),
    'Vertical loop': () => line('M29 58C18 43 30 21 47 21 67 21 76 43 64 57 55 67 39 66 34 54', gold, 3.4) + arrow(34,54,-115) + plane(67,39,.93,79) + line('M25 69H71', pale, 1.8) + dot(48,43,2),
    'Single arch': () => line('M24 61Q26 22 48 23T72 61', gold, 3.4) + line('M23 65H73', pale, 2) + dot(48,23,3.5) + plane(63,36,.86,43) + line('M47 31V55', pale, 1.6, 'stroke-dasharray="2 4"'),
    'Boomerang': () => line('M29 57C46 65 71 53 69 34 67 18 43 17 35 30', gold, 3.5) + arrow(35,30,122) + `<path d="m27 48 6 9-6 9-6-9Z" fill="${pale}"/>` + plane(67,43,.95,-81) + line('M27 32V39M23.5 35.5H30.5', pale, 1.8),
    'Full roll': () => `<ellipse cx="48" cy="43" rx="25" ry="17" fill="none" stroke="${gold}" stroke-width="3.1" stroke-dasharray="104 22" transform="rotate(-20 48 43)"/>` + arrow(69,30,60) + plane(48,43,1.25,-90) + line('M22 56 25 59M71 25 74 28', pale, 1.8),
    'Horizontal orbit': () => `<ellipse cx="48" cy="47" rx="26" ry="14" fill="none" stroke="${gold}" stroke-width="3.2"/><ellipse cx="48" cy="47" rx="14" ry="6" fill="none" stroke="${pale}" stroke-opacity=".3" stroke-width="1.5"/>` + line('M48 39V54M41 47H55', pale, 1.6) + plane(61,36,.92,23) + arrow(24,53,-126),
    'Inverted flight': () => `<path d="M22 37 48 47 74 37 66 51 48 58 30 51Z" fill="${pale}" stroke="${ink}" stroke-width="1.3" stroke-linejoin="round"/><path d="M48 47 74 37 66 51 48 58Z" fill="${gold}"/><path d="M48 47V58" stroke="${ink}" stroke-width="1.3"/>` + line('M34 29Q48 15 63 29', gold, 2.5) + arrow(63,29,55) + line('M33 65H63', pale, 1.7, 'stroke-dasharray="3 4"'),
    'S-shaped flight': () => line('M29 61C9 42 66 49 65 30 64 16 44 17 37 27', gold, 3.7) + plane(57,22,.82,-27) + dot(29,61,3) + line('M24 44H30M66 48H72', pale, 1.8),
    'Wave': () => line('M21 47C27 24 35 24 41 47S56 69 62 46 72 26 76 33', gold, 3.5) + plane(67,30,.82,-20) + line('M24 62H73', pale, 1.6, 'stroke-dasharray="2 5"'),
    'Soft landing': () => plane(49,31,.97,9) + line('M28 62H69', gold, 3) + line('M33 53Q48 62 64 53M37 46Q48 52 59 46', pale, 2.3) + `<path d="M26 37Q18 49 27 54Q31 45 26 37Z" fill="${gold}"/>` + line('M25 52 28 60', pale, 1.7),
    'Low flight': () => plane(49,35,1.14,0) + line('M23 58H74', gold, 3) + line('M28 63H36M43 63H51M58 63H66', pale, 1.6) + line('M70 39V52', pale, 2.2) + arrow(70,39,-90) + arrow(70,52,90) + line('M24 34H31M24 40H35', gold, 1.8),
    'Straight flight': () => line('M29 66 37 21M67 66 59 21', gold, 2.6) + line('M48 64V56M48 46V40M48 27V22', pale, 2.4) + plane(48,42,1.15,-90) + line('M25 65H32M64 65H71', pale, 2)
  };
  const palettes = {
    'Distance':['#466d87','#244456','#7fabbc'],
    'Hang time':['#756590','#463c60','#b6a4ca'],
    'Gentle throw':['#758f77','#3f6350','#bbd0ae'],
    'Target landing':['#a06767','#663d48','#d9a7a2'],
    'Clear the fence and land':['#6d8677','#3b5e52','#afc6ae'],
    'Single hoop':['#4a8e91','#2b5967','#a9cecb'],
    'Thread three hoops':['#5d7e9b','#384a70','#a3bed0'],
    'Vertical loop':['#a87955','#704a3d','#ddbb94'],
    'Single arch':['#9a7a85','#694e69','#d8b5bf'],
    'Boomerang':['#99805c','#66513d','#d8c19a'],
    'Full roll':['#8a7295','#574363','#c9b1ce'],
    'Horizontal orbit':['#61898a','#355962','#aacbc4'],
    'Inverted flight':['#7d829e','#484b70','#c0bfd4'],
    'S-shaped flight':['#668a7d','#385d58','#b0cbb9'],
    'Wave':['#5e8baf','#365c7c','#b7d0e3'],
    'Soft landing':['#a38373','#6d554d','#d8bfac'],
    'Low flight':['#85905f','#535e3d','#ccd3a0'],
    'Straight flight':['#627a98','#3a4b6c','#b7c7d8']
  };
  window.stuntMedal = function stuntMedal(name) {
    const known = Object.prototype.hasOwnProperty.call(icons, name);
    const key = known ? name : 'Distance';
    const [top, bottom, ribbon] = palettes[key];
    const id = 'stunt-medal-' + (++serial);
    const label = esc(known ? name : 'Paper flight achievement');
    return `<svg xmlns="http://www.w3.org/2000/svg" class="stunt-medal" width="64" height="64" viewBox="0 0 96 96" role="img" aria-label="${label}" style="display:block;flex:none;max-width:100%;overflow:visible"><title>${label}</title><defs><linearGradient id="${id}-gold" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#fff0bb"/><stop offset=".38" stop-color="#eac57b"/><stop offset=".7" stop-color="#bc8c46"/><stop offset="1" stop-color="#f1d697"/></linearGradient><linearGradient id="${id}-enamel" x1="0" y1="0" x2=".8" y2="1"><stop stop-color="${top}"/><stop offset="1" stop-color="${bottom}"/></linearGradient><linearGradient id="${id}-shine" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fff" stop-opacity=".15"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient></defs><ellipse cx="48" cy="87" rx="25" ry="3" fill="#3e3940" opacity=".08"/><path d="M27 60 20 85 32 80 40 89 47 67M49 67 56 89 64 80 76 85 69 60" fill="${ribbon}" stroke="${bottom}" stroke-width="1.5" stroke-linejoin="round"/><path d="M31 66 26 80M65 66 70 80" fill="none" stroke="${pale}" stroke-opacity=".5" stroke-width="2"/><circle cx="48" cy="43" r="35.5" fill="#5f4934" opacity=".17" transform="translate(0 2)"/><circle cx="48" cy="43" r="35.5" fill="url(#${id}-gold)" stroke="#a77d42" stroke-width="1"/><circle cx="48" cy="43" r="31.7" fill="url(#${id}-enamel)" stroke="#795b36" stroke-width="1.2"/><circle cx="48" cy="43" r="29.9" fill="none" stroke="${pale}" stroke-opacity=".24" stroke-width=".8"/><path d="M20 33A30 30 0 0 1 72 23Q48 21 20 49Z" fill="url(#${id}-shine)"/>${icons[key]()}<path d="M30 75 48 69 66 75 61 81 48 77 35 81Z" fill="url(#${id}-gold)" stroke="#a77d42" stroke-width=".7"/><path d="m48 71 1.2 2.5 2.8.4-2 1.9.5 2.7-2.5-1.3-2.5 1.3.5-2.7-2-1.9 2.8-.4Z" fill="${bottom}"/></svg>`;
  };
}());

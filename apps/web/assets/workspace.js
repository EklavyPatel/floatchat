const paths = {
  book:'M12 6C9 4 6 4 2 5v14c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1v14',
  db:'M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0v12c0 4 16 4 16 0V6M4 12c0 4 16 4 16 0',
  filters:'M3 7h4m4 0h10M3 17h10m4 0h4M7 7a2 2 0 1 0 4 0 2 2 0 1 0-4 0m6 10a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
  calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M3 10h18M8 3v4m8-4v4',
  globe:'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0h20M12 2q-9 10 0 20 9-10 0-20',
  map:'M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2zM9 3v16m6-14v16',
  expand:'M3 9V4h5m8 0h5v5M3 15v5h5m8 0h5v-5',
  shrink:'M8 4v5H3m18 0h-5V4M3 15h5v5m8 0v-5h5',
  home:'M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10',
  square:'M4 5h3m4 0h3m4 0h2v2m0 4v3m0 3v2h-3m-4 0h-3m-4 0H4v-3m0-4V9',
  polygon:'M10 4L4 9l3 10h11l3-10-7-5M10 4a2 2 0 1 0 4 0 2 2 0 1 0-4 0M2 9a2 2 0 1 0 4 0 2 2 0 1 0-4 0M16 19a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
  target:'M4 12a8 8 0 1 0 16 0 8 8 0 1 0-16 0M12 2v5m0 10v5M2 12h5m10 0h5M11 12h2',
  pin:'M20 10q0 5-8 12-8-7-8-12a8 8 0 1 1 16 0M9 10a3 3 0 1 1 6 0 3 3 0 1 1-6 0',
  region:'M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10',
  research:'M8 3h8m-6 0v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3M8 14h8',
  profile:'M4 3v18h17M8 6l5 5 5-2 2 7',
  compare:'M3 17l6-7 4 4 8-9M3 8l4-4m9 13 4 4',
  time:'M4 6h16M4 12h6m4 0h6M4 18h16M8 4v4m8 8v4',
  table:'M3 4h18v16H3zM3 9h18M3 14h18M10 9v11',
  sources:'M6 2h8l5 5v15H5V2zM14 3v5h5M9 12h6m-6 4h6',
  export:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
  sparkle:'M10 4q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9ZM19 2v6m-3-3h6',
  arrow:'M12 20V4m-7 7 7-7 7 7',
  panel:'M3 4h18v16H3zM9 4v16',
  fit:'M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5M9 12a3 3 0 1 0 6 0 3 3 0 1 0-6 0',
};
function icon(name){
  const s=document.createElementNS('http://www.w3.org/2000/svg','svg');
  s.setAttribute('class','ui-icon');
  s.setAttribute('viewBox','0 0 24 24');
  s.setAttribute('aria-hidden','true');
  const p=document.createElementNS(s.namespaceURI,'path');
  p.setAttribute('d',paths[name]);s.append(p);
  return s;
}
const byId=id=>document.getElementById(id);
for(const [id,name] of Object.entries({
  help:'book','sources-top':'db','filters-toggle':'filters','archive-months':'calendar',
  'draw-rect':'square','draw-poly':'polygon','find-nearest':'target',coordinates:'pin',
  'globe-view':'globe','flat-view':'map',explain:'sparkle',export:'export',
}))byId(id).prepend(icon(name));
for(const b of document.querySelectorAll('#tabs button'))b.prepend(icon(b.dataset.tab));
for(const [id,name] of Object.entries({fit:'fit',extent:'home','world-view':'globe',send:'arrow',expand:'panel',collapse:'panel'})){
  byId(id).replaceChildren(icon(name));
}
document.querySelector('.conversation-icon').replaceChildren(icon('sparkle'));
const focus=byId('focus-map');
function updateFocus(){
  const active=document.body.classList.contains('map-focus');
  focus.setAttribute('aria-pressed',String(active));
  for(const el of document.querySelectorAll('.topbar,#mobile-nav,#conversation,#selection-strip,#drawer-handle,#results'))el.inert=active;
  focus.title=active?'Exit expanded map':'Expand map';
  focus.setAttribute('aria-label',focus.title);
  focus.replaceChildren(icon(active?'shrink':'expand'));
}
focus.onclick=()=>document.body.classList.toggle('map-focus');
new MutationObserver(updateFocus).observe(document.body,{attributes:true,attributeFilter:['class']});
updateFocus();
document.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&!byId('dialog').open)document.body.classList.remove('map-focus');
});
byId('inspector').addEventListener('click',e=>{
  if(e.target.closest('button')&&e.target.textContent!=='Close')document.body.classList.remove('map-focus');
});
// A family of offset wave crests drawn locally, independent of observation data.
const swell=byId('swell');
const waves=Array.from({length:52},(_,i)=>{
  const t=i/51;
  return `<path d="M-20 ${62+t*47} C${72+28*t} ${90-58*t} ${85+110*t} ${-86+284*t} ${217+36*t} ${63+18*t} S${325+25*t} ${28-115*t} 408 ${20+56*t}" opacity="${.16+.57*Math.sin(Math.PI*t)}"/>`;
});
swell.innerHTML=`<svg viewBox="0 -48 380 202" preserveAspectRatio="none">
  <defs><linearGradient id="spectrum"><stop stop-color="#4186ff"/><stop offset=".48" stop-color="#0da5db"/><stop offset="1" stop-color="#10d3bc"/></linearGradient></defs>
  <g stroke="url(#spectrum)" fill="none" stroke-width=".95">${waves.join('')}</g></svg>`;

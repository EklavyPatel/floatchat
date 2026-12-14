import {globeProjection,globeLayer} from './globe.js';
import {storyData} from './story-data.js';

const el=id=>document.getElementById(id);
const story=el('story'), launch=el('show-story'), slider=el('story-range');
const offline=!launch;
let layer,mode='TEMP',timer;
function position(){
  if(!story.open)return;
  const w=el('story-planet').offsetWidth,h=w;
  if(!w)return;
  const focal=1.22*w, distance=Math.hypot(focal/(w*.446),1);
  const projection=globeProjection(w,h,{lon:77,lat:12},focal*Math.PI/180/(distance-1));
  layer?.draw(projection);
  const [x,y]=projection.project(storyData.position);
  el('cast-pin').style.left=x+'px';
  el('cast-pin').style.top=y+'px';
}
function openStory(){
  if(!story.open)story.showModal();
  if(!layer){
    layer=globeLayer(el('story-earth'),state=>{
      story.classList.toggle('no-gl',state!=='ready');
      if(state==='ready')position();
    });
  }
  position();
}
function stop(){
  clearInterval(timer);timer=null;
  el('story-play').textContent=+slider.value===19?'↺ Replay':'▶ Play';
}
const fmt=x=>x.toFixed(3);
function display(){
  const {unit,count,medians,profiles}=storyData.series[mode],i=+slider.value;
  const depth=i*25+'–'+(i+1)*25+' m';
  const diff=medians[1][i]-medians[0][i];
  el('story-depth').textContent=depth;
  slider.setAttribute('aria-valuetext',depth);
  el('story-delta').textContent=(diff>0?'+':'')+fmt(diff)+' '+unit;
  el('story-evidence').textContent=count+' accepted readings to 500 m · WMO '+storyData.wmo;
  const all=medians.flat(),min=Math.min(...all),max=Math.max(...all);
  const point=(v,k)=>[44+(v-min)/(max-min)*342,32+k*15];
  const lines=medians.map((m,g)=>{
    el('month-'+g).textContent=fmt(m[i])+' '+unit;
    el('casts-'+g).textContent=profiles[g][i]+' profiles';
    return m.map((v,k)=>{
      const [x,y]=point(v,k);
      return '<circle cx="'+x+'" cy="'+y+'" r="'+(k===i?6:3.2)+'" fill="'+(g?'#ffbc7d':'#61e8e3')+'"/>';
    }).join('');
  });
  const y=32+i*15;
  el('story-plot').innerHTML='<rect x="32" width="370" y="'+(y-7)+'" height="14" rx="6" fill="#94cce3" opacity=".16"/>'+
    [0,100,200,300,400,500].map(d=>'<text x="0" y="'+(29+d*.6)+'">'+d+'</text><path d="M32 '+(25+d*.6)+'h370" stroke="#abcde1" opacity=".17"/>').join('')+
    lines.join('')+'<text x="36" y="349">'+fmt(min)+'</text><text x="217" text-anchor="middle" y="349">'+unit+'</text><text x="398" y="349" text-anchor="end">'+fmt(max)+'</text>';
  el('story-plot').setAttribute('aria-label','Depth increases downwards. '+depth+', February '+fmt(medians[0][i])+', July '+fmt(medians[1][i])+' '+unit);
}
function toggleDive(on){
  stop();story.classList.toggle('diving',on);
  el('story-home').hidden=on;el('story-dive').hidden=!on;
  story.scrollTop=0;
  if(on){display();slider.focus({preventScroll:true});}
  else {position();el('story-start').focus({preventScroll:true});}
}
el('story-play').onclick=()=>{
  if(timer){stop();return;}
  if(+slider.value===19)slider.value=0;
  display();el('story-play').textContent='Ⅱ Pause';
  timer=setInterval(()=>{
    slider.stepUp();display();
    if(+slider.value===19)stop();
  },1100);
};
slider.oninput=()=>{stop();display();};
for(const button of story.querySelectorAll('[data-series]'))button.onclick=()=>{
  mode=button.dataset.series;
  for(const b of story.querySelectorAll('[data-series]'))b.setAttribute('aria-pressed',String(b===button));
  display();
};
el('story-start').onclick=()=>toggleDive(true);
el('story-back').onclick=()=>toggleDive(false);
el('story-origin').textContent='Argo GDAC · '+storyData.sources.join(', ')+' · '+storyData.revision;
function enter(){
  if(offline){window.location.href='https://floatchat-ocean-nine.vercel.app/#workspace';return;}
  story.close();
}
for(const b of story.querySelectorAll('[data-enter]'))b.onclick=enter;
story.oncancel=e=>{
  if(story.classList.contains('diving')){e.preventDefault();toggleDive(false);}
  else if(offline)e.preventDefault();
};
story.onclose=()=>{
  stop();
  story.classList.remove('diving');
  el('story-home').hidden=false;el('story-dive').hidden=true;
  try{sessionStorage.setItem('fc-entered','1');}catch{}
  launch?.focus({preventScroll:true});
};
document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();});
window.addEventListener('resize',position);
if(launch)launch.onclick=openStory;
let seen=false;
try{seen=!!sessionStorage.getItem('fc-entered');}catch{}
if(offline||location.hash==='#story'||(!seen&&!location.hash))openStory();
if(offline)el('story-status').textContent='Saved comparison · offline';

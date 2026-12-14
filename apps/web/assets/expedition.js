import {temperatureJump} from './readings.js?v=8';
import {diveCamera} from './dive.js';

const $=id=>document.getElementById(id);
const names={TEMP:'Temperature',PSAL:'Salinity',PRES:'Pressure',DOXY:'Oxygen',CHLA:'Chlorophyll'};
const hindi={TEMP:'तापमान',PSAL:'लवणता',PRES:'दबाव',DOXY:'ऑक्सीजन',CHLA:'क्लोरोफिल'};
const pretty=n=>Number(n.toFixed(3)).toString();
const speakable=()=>Boolean(window.speechSynthesis && window.SpeechSynthesisUtterance);
function speech(text,lang){
  if(!speakable())return;
  speechSynthesis.cancel();
  const utterance=new SpeechSynthesisUtterance(text);
  utterance.lang=lang;
  utterance.onerror=e=>{if(!['interrupted','canceled'].includes(e.error))$('audio-notice').textContent='Speech unavailable. Check installed voices.';};
  speechSynthesis.speak(utterance);
}
export function summaryHindi(a){
  const parts=a.groups.map(g=>{
    const b=g.bins[0];
    return g.label+' · '+(b?b.min+' से '+b.max+' मीटर पर '+hindi[a.filters.variable]+' का माध्यक '+pretty(b.median)+' '+a.units[0]+' है।':'कोई माप उपलब्ध नहीं है।');
  });
  return parts.join(' ')+' कुल '+a.counts.profiles+' प्रोफ़ाइल और '+a.counts.floats+' फ़्लोट। सीमित माप से किसी बदलाव का कारण सिद्ध नहीं होता।';
}
export function voiceInput(){
  const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
  const mic=$('mic'),status=$('voice-feedback');
  if(!Recognition){mic.hidden=true;return;}
  let current;
  mic.onclick=()=>{
    if(current){current.stop();return;}
    const input=new Recognition();
    input.lang=$('language').value;
    input.onstart=()=>{mic.textContent='Stop';status.textContent='Listening…';};
    input.onresult=e=>{$('question').value=e.results[0][0].transcript;status.textContent='Review before sending.';};
    input.onerror=()=>{status.textContent='Voice input unavailable. Type your question.';};
    input.onend=()=>{mic.textContent='Voice';current=null;if(status.textContent==='Listening…')status.textContent='';};
    try{input.start();current=input;}catch{input.onerror();}
  };
}
export function expedition({api,active,track,hasAI}){
  const modal=$('expedition');
  const text=(id,value)=>{$(id).textContent=value;};
  const spinner=$('dive-state'),picker=$('cast'),parameter=$('cast-type'),slider=$('dive-slider');
  let a,profiles,hit,rows=[],camera,terrain,full=false,index=0,timer,request=0,report;
  const snap=()=>a.snapshot.revision;
  const stop=()=>{clearInterval(timer);timer=null;text('descend','▶  Dive');};
  function select(i){
    if(!rows.length)return;
    index=Math.min(rows.length-1,Math.max(0,i));
    const row=rows[index];
    slider.value=index;
    slider.setAttribute('aria-valuetext',pretty(row.depth_m)+' metres, '+pretty(row.value)+' '+row.unit);
    text('depth-now',pretty(row.depth_m)+' m');
    text('readout',pretty(row.value)+' '+row.unit);
    text('depth-note',pretty(row.pressure_dbar)+' dbar  ·  Level '+row.level+'  ·  QC '+row.qc);
    text('sample-index',(index+1)+' / '+rows.length);
    for(const code of Object.keys(names)){
      const pair=hit.rows.find(x=>x.level===row.level&&x.variable===code&&x.pressure_dbar===row.pressure_dbar);
      text('metric-'+code,pair?pretty(pair.value)+' '+pair.unit:'No sample');
    }
    camera.set({rows,index,terrain,full});
  }
  function variable(){
    stop();
    const old=rows[index]?.depth_m??0;
    rows=hit.rows.filter(r=>r.variable===parameter.value).sort((a,b)=>a.depth_m-b.depth_m);
    const jump=temperatureJump(rows);
    $('review-jump').hidden=!jump;
    text('review-jump',jump?.textContent||'');
    slider.max=rows.length-1;
    $('descend').disabled=slider.disabled=rows.length<2;
    text('bottom-sample',Math.round(rows.at(-1).depth_m)+' m');
    text('dive-key',names[parameter.value]+'  ·  Low → High');
    // Start at the first paired underwater level on opening a profile.
    if(jump&&old===0&&rows[0].depth_m===0&&rows[1]?.depth_m>0){select(1);return;}
    select(rows.reduce((n,r,i)=>Math.abs(r.depth_m-old)<Math.abs(rows[n].depth_m-old)?i:n,0));
  }
  function setExtent(){
    text('extent-dive',full?'Focus on cast':'Show seabed');
    $('extent-dive').setAttribute('aria-pressed',String(full));
    text('dive-foot',full?'NOAA ETOPO1 relief · 0.2° samples · vertical scale exaggerated':'Dots are samples. Sideways offset shows value, not float drift.');
  }
  async function load(){
    const seq=++request;
    stop();full=false;rows=[];hit=null;
    $('dive-live').hidden=true;spinner.hidden=false;
    spinner.textContent='Opening the full depth profile…';
    const p=profiles[picker.selectedIndex];
    try{
      const [profile,reference]=await Promise.all([
        api('/api/v1/profiles/'+p.id+'?qc='+a.filters.qc+'&snapshot='+snap()),
        api('/assets/noaa.json').catch(()=>({}))]);
      if(seq!==request)return;
      if(!profile.rows.length)throw Error('No readings passed quality control.');
      hit=profile;
      terrain=reference[p.id];
      if(terrain && (Math.abs(terrain.origin[0]+1-p.lat)>.011||Math.abs(terrain.origin[1]+1-p.lon)>.011))terrain=null;
      const sst=terrain?.sst?.date===p.time.slice(0,10)?terrain.sst:null;
      text('sea-temp',sst?sst.value+' °C · daily blend at '+sst.lat+'°, '+sst.lon+'°':'No matched daily grid in this archive');
      const floor=terrain?.grid[60];
      text('sea-floor',floor<0?(-floor).toLocaleString()+' m below sea level · nearest grid node':'No underwater grid match');
      $('extent-dive').hidden=!(floor<0);
      setExtent();
      text('dive-location',p.lat.toFixed(3)+'° lat   /   '+p.lon.toFixed(3)+'° lon   ·   cycle '+p.cycle);
      text('cast-file',p.source_file.split('/').pop());
      const url=hit.source?.url;
      $('cast-file').hidden=!url?.startsWith('https://');
      if(!$('cast-file').hidden)$('cast-file').href=url;
      parameter.replaceChildren(...hit.variables.map(code=>new Option(names[code],code)));
      parameter.value=hit.variables.includes(a.filters.variable)?a.filters.variable:hit.variables[0];
      spinner.hidden=true;$('dive-live').hidden=false;
      variable();
    }catch(e){if(seq===request)spinner.textContent=e.message;}
  }
  function displayBrief(){
    if(!report)return;
    const student=$('simple-mode').checked,hi=$('brief-language').value==='hi-IN';
    const h=report.history;
    text('findings',hi?summaryHindi(a):report.finding);
    text('mechanism',hi?'गहराई और स्थान के साथ समुद्री परिस्थितियाँ बदल सकती हैं। यहाँ केवल दर्ज किए गए माप दिखाए गए हैं।':report.context);
    text('limits',report.caution);
    text('method-note',student?'Each profile gets one vote in a depth band. The middle of those values is the median. A float can report many profiles.':
      'Median of profile medians · '+a.filters.bin_m+' m bins · '+a.filters.qc+' QC · '+a.depth_engine+' · '+snap());
    text('screen-title',({insufficient:'Insufficient baseline',review:'Review this observation',within:'Below review threshold'})[h.status]);
    text('screen-value',h.date+' · WMO '+h.wmo+' · '+h.low+'–'+h.high+' m · '+pretty(h.target)+' '+a.units[0]);
    text('screen-info',Object.keys(h.years).length+' earlier years · '+h.floats+' floats · same calendar month within 150 km. '+
      (h.status==='insufficient'?'Screening needs five years, three floats and nonzero variation.':'Historical median '+pretty(h.baseline)+' · difference '+pretty(h.delta)+' '+a.units[0]+' · robust score '+pretty(h.score)+'.'));
    text('annual-values',Object.entries(h.years).map(([y,v])=>y+' · '+pretty(v)+' '+a.units[0]).join('   /   '));
    $('research-notes').hidden=student;
    $('listen').disabled=!speakable();
  }
  function view(science){
    $('dive-panel').hidden=science;$('brief-panel').hidden=!science;
    $('dive-tab').setAttribute('aria-pressed',String(!science));
    $('brief-tab').setAttribute('aria-pressed',String(science));
    stop();
    if(science&&!$('brief-chart').hasAttribute('src'))$('brief-chart').src='/api/v1/analyses/'+a.id+'/export?format=png';
    if(!science&&!hit)load();
    modal.scrollTop=0;
    if(!science&&window.speechSynthesis)speechSynthesis.cancel();
  }
  let noteRequest=0;
  async function researchNote(){
    const job=++noteRequest;
    const current=a;
    $('request-note').disabled=true;
    $('report-pdf').removeAttribute('href');
    text('report-pdf','Preparing PDF…');
    $('ready-note').hidden=false;
    text('note-result','Checking depth bands and evidence…');
    text('ready-note','Preparing the research note…');
    try{
      const note=await api('/api/v1/analyses/'+a.id+'/insight',{body:{}});
      if(job!==noteRequest||current!==a)return;
      text('note-result',note.provider+' · '+note.observation+' '+note.next_step);
      const verified=note.provider==='Gemini';
      text('ready-note',verified?'Gemini note included in Research PDF. See Ocean scientist.':'Data-only PDF ready. Gemini is unavailable.');
      text('request-note',verified?'✓ Included in research PDF':'Retry Gemini');
      $('request-note').disabled=verified;
    }catch{
      if(job!==noteRequest)return;
      text('note-result','Note unavailable. The calculated report is still available.');
      text('ready-note','Data-only report ready.');
      $('request-note').disabled=false;
    }finally{
      if(job===noteRequest){
        $('report-pdf').href='/api/v1/analyses/'+a.id+'/export?format=pdf';
        text('report-pdf','↓ Research PDF');
      }
    }
  }
  $('request-note').onclick=researchNote;
  async function open(science=false,id,prepare=false){
    a=active();
    if(!a?.counts.rows||a.units.length!==1)return;
    profiles=[...a.profiles].sort((a,b)=>a.time.localeCompare(b.time));
    hit=report=null;
    picker.replaceChildren(...profiles.map(p=>new Option(p.time.slice(0,10)+' · '+p.wmo+' / '+p.cycle,p.id)));
    picker.value=profiles.find(p=>p.id===id)?.id||profiles[0].id;
    $('brief-language').value=$('language').value;
    $('brief-live').hidden=true;$('brief-state').hidden=false;
    text('brief-state','Checking historical observations…');
    text('brief-counts',a.counts.rows.toLocaleString()+' readings   /   '+a.counts.profiles+' profiles   /   '+a.counts.floats+' float'+(a.counts.floats===1?'':'s'));
    text('group-key',a.groups.map((g,i)=>'AB'[i]+'   '+g.label+'  ·  '+g.profiles+' profiles').join('     /     '));
    $('brief-chart').removeAttribute('src');
    $('report-pdf').href='/api/v1/analyses/'+a.id+'/export?format=pdf';
    const current=a;
    noteRequest++;
    $('ai-note').hidden=!hasAI();
    $('ready-note').hidden=true;
    $('request-note').disabled=false;
    text('request-note','✦ Add Gemini research note');
    text('note-result','');
    text('report-pdf','↓ Research PDF');
    modal.showModal();
    if(prepare&&hasAI())researchNote();
    camera=diveCamera($('deep-scene'),i=>{stop();select(i);});
    view(science);
    try{
      const result=await api('/api/v1/analyses/'+a.id+'/briefing');
      if(a!==current||!modal.open)return;
      report=result;
      $('brief-state').hidden=true;$('brief-live').hidden=false;
      displayBrief();
    }catch(e){if(a===current)text('brief-state',e.message);}
  }
  function presentation(on){
    modal.classList.toggle('present',on);
    $('present-x').setAttribute('aria-pressed',String(on));
    text('present-x',on?'Exit show':'Present');
  }
  $('present-x').onclick=()=>presentation(!modal.classList.contains('present'));
  $('dive-launch').onclick=()=>open(false);
  $('scientist').onclick=()=>open(true);
  $('exit-dive').onclick=()=>modal.close();
  $('dive-tab').onclick=()=>view(false);
  $('brief-tab').onclick=()=>view(true);
  $('simple-mode').onchange=$('brief-language').onchange=displayBrief;
  $('listen').onclick=()=>{
    if(speechSynthesis.speaking){speechSynthesis.cancel();return;}
    speech($('findings').innerText+' '+$('mechanism').innerText,$('brief-language').value);
  };
  $('cast-track').onclick=()=>{if(hit){modal.close();track(hit.profile.wmo);}};
  $('inspect-screen').onclick=()=>{picker.value=report.history.profile;hit=null;view(false);};
  $('extent-dive').onclick=()=>{full=!full;setExtent();select(index);};
  $('reset-dive').onclick=()=>camera.reset();
  $('near-dive').onclick=()=>camera.zoom(.15);
  $('far-dive').onclick=()=>camera.zoom(-.15);
  $('deep-scene').onkeydown=e=>{
    if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();camera.turn(e.key==='ArrowLeft'?-.18:.18);}
  };
  $('descend').onclick=()=>{
    if(timer){stop();return;}
    if(index===rows.length-1)select(0);
    text('descend','Ⅱ  Pause');
    timer=setInterval(()=>{
      select(index+Math.max(1,Math.ceil(rows.length/150)));
      if(index===rows.length-1)stop();
    },Math.max(90,Math.min(950,11000/rows.length)));
  };
  picker.onchange=load;parameter.onchange=variable;
  slider.oninput=()=>{stop();select(slider.valueAsNumber);};
  modal.addEventListener('close',()=>{
    request++;stop();presentation(false);camera.close();if(window.speechSynthesis)speechSynthesis.cancel();
  });
  return open;
}

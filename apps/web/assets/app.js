import {expedition} from './expedition.js?v=3';
import {voiceInput,command,localized,languages} from './languages.js';
let openExpedition,trackTimer;
import {count,shortDate,reading,note,profileGuide,compareGuide,timeGuide,sourcesGuide,temperatureJump} from './readings.js?v=8';
import {researchLab} from './research.js?v=3';
import {oceanMap,rectangle} from './map.js?v=8';
import {colors,fmt,sectionChart,timeChart} from './charts.js?v=7';
import {region3d} from './region3d.js?v=3';

const $=id=>document.getElementById(id);
const API='/api/v1';
const state={catalog:null,active:null,previous:null,initial:null,alternatives:[],pending:[],mode:'',points:[],
  selection:null,track:null,profile:null,tab:'compare',table:{offset:0,sort:'time',descending:false},
  evidence:null,evidenceIds:new Set(),series:[],axis:'depth_m',metric:'median',runner:null,seq:0};
let map;
let coast=[];
let renderNumber=0;
let inspectorNumber=0;

function make(tag,content='',className='') {
  const node=document.createElement(tag);
  node.textContent=content;
  if(className) node.className=className;
  return node;
}
function btn(title,action,className='secondary') {
  const b=make('button',title,className);b.type='button';b.onclick=action;return b;
}
function link(label,url,className='') {
  const l=make('a',label,className);
  try{
    const target=new URL(url,location.href);
    if(target.origin===location.origin||target.protocol==='https:') l.href=target.href;
  }catch{}
  if(l.origin!==location.origin){l.target='_blank';l.rel='noopener';}
  return l;
}
async function api(path,{body,method,signal}={}) {
  const response=await fetch(path,{method:method||(body?'POST':'GET'),signal,
    headers:body?{'Content-Type':'application/json'}:undefined,body:body?JSON.stringify(body):undefined});
  if(!response.ok){const err=await response.json().catch(()=>({}));throw Object.assign(new Error(err.message||`Request failed (${response.status}).`),{status:response.status});}
  return response.status===204?null:response.json();
}
function addMessage(text,kind='assistant',meta='',actions=[]) {
  const node=make('div','','message '+kind);
  node.append(make('p',text));
  if(meta) node.append(make('small',meta));
  for(const [title,action] of actions) node.append(btn(title,action));
  $('messages').append(node);
  const body=$('conversation-body');body.scrollTop=body.scrollHeight;
  return node;
}
function alert(text=''){$('analysis-status').textContent=text;}
function setMobile(view){
  $('workspace').dataset.mobile=view;
  document.querySelectorAll('[data-mobile]').forEach(b=>{if(b.tagName==='BUTTON') b.setAttribute('aria-pressed',String(b.dataset.mobile===view));});
  if(view==='data') switchTab('sources');
  if(view==='ask'&&innerWidth<=720)$('conversation').scrollIntoView({block:'start'});
}
function requestStatus(text) {
  state.runner?.abort();
  state.runner=new AbortController();
  const gen=++state.seq;
  alert(text);
  $('cancel').hidden=false;
  $('send').disabled=false;
  return [gen,state.runner.signal];
}
function finish(gen) {
  if(gen!==state.seq) return;
  $('cancel').hidden=true;
  state.runner=null;
}
const day=(value,by)=>new Date(Date.parse(value+'T00:00:00Z')+by*86400000).toISOString().slice(0,10);
const periodic=(p)=>p.label||`${p.start} – ${day(p.end_exclusive,-1)}`;
const modes={R:'Real-time raw',A:'Real-time adjusted',D:'Delayed adjusted'};
const areaGeometry=ring=>({type:'Polygon',coordinates:[ring]});
const urlOptions=scope=>{const pairs=Object.entries(scope||{}).filter(([,v])=>v!==undefined&&v!==null);return new URLSearchParams(pairs);};
const endpoint=(segment='',scope=null)=>`${API}/analyses/${state.active.id}${segment}?${urlOptions(scope)}`;
function currentFilters(){return structuredClone(state.active?.filters||state.catalog?.default);}
function variableName(key){return state.catalog?.variables[key]?.name||key;}
function hasRegion(filters){return Boolean(filters.area||filters.point||filters.periods.some(p=>p.area));}
function projectionChanged(view,available){
  const globe=view==='globe'&&available;
  $('map-wrap').dataset.projection=globe?'globe':'map';
  $('globe-view').disabled=!available;
  $('globe-view').title=available?'Satellite imagery on a rotating globe':'3D satellite imagery is unavailable in this browser';
  $('globe-view').setAttribute('aria-pressed',String(globe));
  $('flat-view').setAttribute('aria-pressed',String(!globe));
  $('world-view').hidden=!globe;
  $('map').setAttribute('aria-label',globe?'3D satellite globe with reported Argo positions. Use arrow keys to rotate.':
    'Ocean map with reported Argo positions. Use arrow keys to pan.');
  const attribution=$('map-attribution');
  attribution.textContent=globe?'NASA Blue Marble · historical imagery':'Natural Earth · coastline';
  attribution.href=globe?'https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/':'https://www.naturalearthdata.com/';
}
function cameraChanged(lon,lat){
  const coordinate=(degrees,positive,negative)=>`${Math.abs(degrees).toFixed(1)}° ${degrees<0?negative:positive}`;
  $('camera-position').textContent=`${coordinate(lat,'N','S')}  ${coordinate(lon,'E','W')}`;
}
function updateMap() {
  if(!map) return;
  const active=state.active, filters=active?.filters;
  const points=new Map(state.points.map(p=>[p.id,p]));
  for(const p of active?.profiles||[]) points.set(p.id,p);
  map.update({points:[...points.values()],area:filters?.periods?.[0]?.area||filters?.area,areaB:filters?.periods?.[1]?.area,
    point:state.selection||filters?.point,radius:filters?.radius_km,track:state.track,selected:state.track?.cursor||state.profile?.profile.id,
    pending:state.pending,mode:state.mode,evidence:state.evidenceIds});
}
function chips() {
  const f=state.active?.filters;
  const items=f?[variableName(f.variable),...f.periods.map(periodic),`${f.depth_min}–${f.depth_max} m · derived`,
    f.qc==='strict'?'QC 1':'Delayed only · QC 1']: [];
  if(f?.point) items.push(`${f.radius_km} km radius`);
  if(f?.wmo) items.push(`WMO ${f.wmo}`);
  $('applied').replaceChildren(...items.map(s=>make('span',s,'chip')));
  if(f?.area||f?.point)$('applied').append(btn('Clear selection',()=>$('clear-area').click(),'chip chip-action'));
  if(state.draft) $('applied').append(make('span','Draft changes','chip draft'));
}
function setFieldValues(f) {
  if(!f) return;
  const [a,b]=f.periods;
  for(const [field,value] of Object.entries({variable:f.variable,start:a.start,end:day(a.end_exclusive,-1),
    shallow:f.depth_min,deep:f.depth_max,qc:f.qc||'strict',wmo:f.wmo||'', 'start-b':b?.start||a.start,
    'end-b':day(b?.end_exclusive||a.end_exclusive,-1),'area-b':''})) $(field).value=value;
  $('compare-enabled').checked=Boolean(b);
  toggleComparison();
  state.draft=false;
}
function toggleComparison(){
  document.querySelectorAll('.period-b').forEach(x=>x.hidden=!$('compare-enabled').checked);
}
function formFilters() {
  const f=currentFilters();
  const a={start:$('start').value,end_exclusive:day($('end').value,1)};
  const b=$('compare-enabled').checked?{start:$('start-b').value,end_exclusive:day($('end-b').value,1)}:null;
  if(b&&$('area-b').value){
    b.area=areaGeometry(rectangle(...state.catalog.regions[$('area-b').value]));
    b.label=$('area-b').value+' · '+b.start;
  }
  Object.assign(f,{variable:$('variable').value,periods:b?[a,b]:[a],depth_min:Number($('shallow').value),
    depth_max:Number($('deep').value),qc:$('qc').value,wmo:$('wmo').value||null,profile_ids:[],view:b?'compare':'profile'});
  return f;
}
function setAnalysis(result,{record=true,keepTab=false,initial=false,preferRegion=false,lab}={}) {
  if(record&&state.active?.id!==result.id){
    state.previous=state.active;
    state.previousTab=state.tab;
  }
  clearInterval(trackTimer);
  const western=state.active?.profiles.some(p=>p.lon<0);
  state.active=result;
  $('dive-launch').disabled=$('scientist').disabled=!result.counts.rows||result.units.length!==1;
  $('mission').disabled=false;
  $('start-tour').disabled=!result.counts.rows||result.units.length!==1;
  state.lab=lab||{};
  state.table={offset:0,sort:'time',descending:false};
  state.evidence=null;
  state.evidenceIds=new Set();
  state.series=[];
  state.metric='median';
  state.profile=null;
  state.track=null;
  $('inspector').hidden=true;
  if(initial)state.initial=result;
  if(!keepTab)state.tab=preferRegion&&hasRegion(result.filters)?'region':result.filters.view;
  setFieldValues(result.filters);
  const snap=result.snapshot;
  const keys=document.querySelectorAll('.map-key span');
  keys[1].hidden=result.groups.length<2;
  result.groups.forEach((g,i)=>{
    keys[i].lastChild.textContent=g.label.length<=24?g.label:'Group '+(i?'B':'A');
    keys[i].title=g.label;
  });
  $('coverage').textContent=`${count(snap.floats,'float')} · ${count(snap.profiles,'profile')} in archive`;
  $('export').disabled=false;
  $('restore').hidden=!state.previous;
  $('warnings').replaceChildren(...result.warnings.map(m=>make('p',m)));
  alert();
  chips();updateMap();switchTab(state.tab);
  if(result.profiles.length&&(result.profiles.every(p=>p.lon<0)||western&&result.profiles.every(p=>p.lon>=0))){
    map.fit(result.profiles.map(p=>[p.lon,p.lat]));
  }
}
async function search(filters,options={}) {
  const [gen,signal]=requestStatus('Querying verified observations…');
  try{
    const result=await api(API+'/search',{body:filters,signal});
    if(gen!==state.seq) return;
    state.alternatives=[];
    $('alternatives').hidden=true;
    setAnalysis(result,options);
    if(innerWidth<=720&&options.mobile!==false)setMobile('results');
    if(options.preferRegion)document.body.classList.remove('map-focus');
    if(options.preferRegion&&result.counts.rows&&state.tab==='region')$('results').scrollIntoView({block:'nearest'});
  }catch(err){if(gen===state.seq&&err.name!=='AbortError'){
    if(options.initial)throw err;
    document.body.classList.remove('map-focus');
    alert(err.message);
  }}
  finally{finish(gen);}
}

async function chat(message,opts={}) {
  let question=message.trim();
  if(!question)return;
  if(!opts.silent)addMessage(question,'user');
  $('question').value='';
  const ai=state.catalog?.provider==='Gemini';
  const dive=/\b(dive|underwater|ocean x-ray)\b/i.test(question);
  const pdf=/\b(pdf|report)\b/i.test(question);
  const explain=/^(why |interpret this|explain these results|what changed|explain this chart)/i.test(question);
  const local=command(question);
  if(local.lang&&state.active){
    $('language').value=local.lang;
    $('language').onchange();
    const t=languages[local.lang];
    if(local.explain&&!$('scientist').disabled){
      const selected=state.active;
      addMessage(localized(selected,local.lang),'assistant','Argo · '+selected.snapshot.revision,[[t.detail,()=>{
        if(selected!==state.active)setAnalysis(selected);
        openExpedition(true);
      }]]);
      return;
    }
    if(!local.variable&&!ai){addMessage(t.terms.join(' · ')+' · '+t.explain[0]);return;}
    if(local.variable)question='Now show '+local.variable+' for the same area';
  }
  if((dive||pdf)&&state.active&&!$('scientist').disabled&&/^(?:take me underwater|dive|open ocean x-ray|(?:generate |make |download )?(?:a |the )?(?:research )?(?:report|pdf))(?: for (?:this|these) (?:chart|results))?[.!]?$/i.test(question)){
    addMessage('Opening the current profile and research tools. Use Research PDF to save the report.');
    openExpedition(!dive,undefined,pdf);return;
  }
  if(!ai&&state.active&&!$('scientist').disabled&&explain&&!/^explain this chart/i.test(question)){
    const a=state.active;
    const note=addMessage('Checking the current analysis…');
    try{
      const b=await api(API+'/analyses/'+a.id+'/briefing');
      note.remove();
      if(state.active!==a)return;
      const reply=addMessage('Current selection · '+a.groups.map((g,i)=>'AB'[i]+' = '+g.label).join(' / ')+'. '+b.finding+' '+b.context+' '+b.caution,
        'assistant','Calculated from Argo · '+a.snapshot.revision,[['Check the evidence',()=>{if(state.active!==a)setAnalysis(a);openExpedition(true);}]]);
      reply.append(link('Argo dataset ↗',a.doi));
    }catch(e){note.textContent=e.message;}
    return;
  }
  if(!dive&&state.active&&/\b(soil|sediments?|seabed|seafloor|sea floor|clay|silt)\b/i.test(question)){
    addMessage('Argo profiles sample seawater. For marine soil, explore a separate drill core at Site U1456 in the Arabian Sea. Its layers describe that site only.', 'assistant','IODP Expedition 355',[['Explore the core',()=>openLab(2)]]);
    openLab(2);
    return;
  }
  const pending=addMessage(ai?'Checking your question against Argo data…':'Interpreting the question…');
  const [gen,signal]=requestStatus('Interpreting question and checking coverage…');
  const context=currentFilters();
  const useContext=explain||state.active?.id!==state.initial?.id||/\b(here|now|same|this chart)\b/i.test(question);
  try{
    const result=await api(API+'/chat',{body:{message:question,analysis_id:useContext?state.active?.id:null,
      context:useContext?context:null,point:state.selection,confirm_region:Boolean(opts.confirm),
      keep_region:Boolean(opts.keep)},signal});
    if(gen!==state.seq){pending.remove();return;}
    pending.remove();
    const meta=[result.fixture?'Synthetic fixture':null,result.provider==='limited'?'Offline planner':result.provider,result.transport].filter(Boolean).join(' · ');
    const options=[];
    if(result.confirm_region) {
      state.pending=result.proposed_area?.coordinates?.[0]||[];
      mapState('Proposed area. Confirm in the conversation.');
      options.push(['Apply proposed area',()=>{resetDrawing();chat(question,{confirm:true,silent:true});}],
        ['Keep current area',()=>{resetDrawing();chat(question,{keep:true,silent:true});}]);
    }
    if(result.status==='clarify'&&!result.confirm_region) {
      for(const option of result.options||[]) {
        if(/^\d{4}$/.test(option))options.push([option,()=>chat(question+' '+option)]);
        if(option==='Choose a map point')options.push([option,()=>drawing('nearest')]);
        if(option==='Enter coordinates')options.push([option,coordinateDialog]);
      }
    }
    if(result.status==='no_data'&&state.initial)options.push(['Use the covered demo periods',()=>search(state.initial.filters)]);
    if(result.status==='explain'&&state.active&&!$('scientist').disabled){
      const active=state.active;
      options.push(['Inspect evidence',()=>{if(active!==state.active)setAnalysis(active);openExpedition(true);}]);
    }
    const summary=localized(result.analysis,$('language').value);
    const reply=addMessage(summary?summary+'\n'+result.message:result.message,'assistant',meta,options);
    if(result.status==='explain'&&result.sources?.length){
      const source=result.sources[0];
      reply.append(link(source.title,source.url));
    }
    if(result.analysis){
      state.alternatives=result.alternatives||[];
      const a=result.analysis;
      const spatial=hasRegion(a.filters);
      const preferRegion=spatial&&!['time','table'].includes(a.filters.view)&&(state.tab==='region'||opts.confirm||
        (a.filters.view!=='time'&&/\b(here|same area|this area|this region|arabian sea|equator|bay of bengal|3d|cutaway|slice)\b/i.test(question)));
      setAnalysis(a,{preferRegion});
      if(a.counts.rows&&a.units.length===1){
        const sample=make('div','','chat-data');
        const shared=a.groups[0].bins.find(b=>a.groups.every(g=>g.bins.some(v=>v.bin===b.bin)));
        if(shared){
          sample.append(make('strong',`Median at ${shared.min}–${shared.max} m`));
          for(const g of a.groups){
            const b=g.bins.find(v=>v.bin===shared.bin);
            const line=make('div');
            line.append(make('span',g.label),make('strong',reading(b.median,a.units[0])));
            sample.append(line);
          }
          if(a.groups.some(g=>g.bins.some(v=>v.bin===shared.bin&&v.sparse)))
            sample.append(make('small','Limited sampling at this depth'));
        }
        sample.append(btn('Explore this result →',()=>{
          if(state.active?.id!==a.id)setAnalysis(a,{preferRegion});
          setMobile('results');switchTab(preferRegion?'region':a.filters.view);
          $('results').scrollIntoView({block:'start'});
        }));
        sample.append(btn('Dive into profile',()=>{if(a!==state.active)setAnalysis(a);openExpedition(false);}),
          btn('Research PDF',()=>{if(a!==state.active)setAnalysis(a);openExpedition(true,undefined,true);}));
        reply.append(sample);
        $('conversation-body').scrollTop=$('conversation-body').scrollHeight;
      }
      const alternatives=$('alternatives');
      alternatives.hidden=!state.alternatives.length;
      alternatives.replaceChildren(...[result.analysis,...state.alternatives].map(a=>
        btn(variableName(a.filters.variable)+' · '+a.counts.profiles+' profiles',()=>setAnalysis(a))));
      if(innerWidth<=720)setMobile('results');
      if((dive||pdf)&&a.counts.rows&&a.units.length===1)openExpedition(!dive,undefined,pdf);
      if(preferRegion&&a.counts.rows)$('results').scrollIntoView({block:'nearest'});
    }else if(result.nearest){
      showNearest(result.nearest);
    }else alert();
    $('provider').textContent=result.provider==='limited'?'Limited mode · offline planner':result.provider;
  }catch(err){
    pending.remove();
    if(gen===state.seq&&err.name!=='AbortError'){
      addMessage(err.message);
      alert(err.message);
    }
  }finally{finish(gen);}
}
function mapState(note='') {
  updateMap();
  const open=state.mode||state.pending.length||note;
  $('map-action').hidden=!open;
  $('map-instruction').textContent=note||(state.mode==='rect'?'Drag a rectangle on the map.':
    state.mode==='poly'?'Click vertices. Drag a vertex to edit.':
    state.mode==='nearest'?'Choose a point to find nearby reported positions.':'Pending outline');
  const fixed=state.pending.length>=4&&state.pending[0].join()===state.pending.at(-1).join();
  $('apply-area').hidden=!fixed;
  $('finish-poly').hidden=state.mode!=='poly'||fixed||state.pending.length<3;
  $('clear-area').hidden=!state.active?.filters.area;
  $('cancel-area').hidden=!open;
  for(const [id,mode] of [['draw-rect','rect'],['draw-poly','poly'],['find-nearest','nearest']])$(id).setAttribute('aria-pressed',String(state.mode===mode));
}
function resetDrawing(){state.mode='';state.pending=[];mapState();}
function drawing(mode) {
  if(state.mode===mode){resetDrawing();return;}
  state.mode=mode;
  state.pending=mode==='poly'&&state.active?.filters.area?structuredClone(state.active.filters.area.coordinates[0]):[];
  mapState();
}
function mapAdd(point) {
  if(state.pending.length>=4&&state.pending[0].join()===state.pending.at(-1).join())return;
  if(state.pending.length>=64){mapState('Use up to 64 vertices.');return;}
  state.pending.push(point);mapState();
}
function mapEdit(ring){state.pending=ring;mapState();}
async function inspect(p,keep=false) {
  const key=++inspectorNumber;
  const el=$('inspector');
  el.hidden=false;
  el.replaceChildren(make('p','Loading profile source…'));
  try{
    const snapshot=state.active?.snapshot.revision||state.catalog.snapshot.revision;
    const hit=await api(`${API}/profiles/${p.id}?${urlOptions({snapshot,qc:state.active?.filters.qc||'strict'})}`);
    if(key!==inspectorNumber)return;
    state.profile=hit;
    const profile=hit.profile;
    const source=profile.source_url?link('Open original NetCDF',profile.source_url):make('span',profile.source_file);
    el.replaceChildren(make('h3',`WMO ${profile.wmo} · cycle ${profile.cycle}`),
      make('p',`${profile.time.slice(0,16).replace('T',' ')} UTC · ${fmt(profile.lat,3)}°, ${fmt(profile.lon,3)}°`),
      make('p',`${modes[profile.mode]||profile.mode} · Position QC ${profile.position_qc} · Time QC ${profile.time_qc}`),
      make('p',hit.sampling_range.length?`${hit.sampling_range.map(v=>fmt(v,0)).join('–')} m · ${hit.variables.join(', ')}`:'No accepted readings'),
      source,make('br'),
      ...(state.active?.profiles.some(item=>item.id===profile.id)?[btn('Research lab',()=>{el.hidden=true;openLab(0,profile.id);})]:[]),
      ...(state.active?.profiles.some(item=>item.id===profile.id)&&!$('dive-launch').disabled?[btn('Dive here',()=>openExpedition(false,profile.id))]:[]),
      btn('Plot profile',()=>plotProfile(hit)),btn('Compare',()=>compareProfile(hit)),
      btn('View rows',()=>viewProfileRows(hit)),btn('Float track',()=>loadTrack(profile.wmo)),
      btn('Close',()=>{inspectorNumber++;state.profile=null;el.hidden=true;updateMap();}));
    if(hit.source?.archive)el.append(make('br'),link('Archived source bytes',hit.source.archive));
    if(!keep)updateMap();
  }catch(e){if(key===inspectorNumber)el.replaceChildren(make('p',e.message),btn('Close',()=>el.hidden=true));}
}
function plotProfile(profile) {
  state.series=[profile];state.axis='depth_m';switchTab('profile');
}
function compareProfile(profile) {
  if(!state.series.length){state.series=[profile];alert('First profile selected. Open another observation and choose Compare.');return;}
  if(state.series[0].profile.id===profile.profile.id){alert('Select a different observation to compare.');return;}
  state.series=[state.series[0],profile];alert();switchTab('profile');
}
async function viewProfileRows(profile) {
  const f=currentFilters();
  const p=profile.profile;
  Object.assign(f,{periods:[{start:p.time.slice(0,10),end_exclusive:day(p.time.slice(0,10),1)}],
    view:'table',profile_ids:[p.id],wmo:null,area:null,point:null,radius_km:null});
  if(!profile.variables.includes(f.variable)&&profile.variables.length)f.variable=profile.variables[0];
  await search(f);
}
async function replayTrack(wmo){
  const a=state.active;
  clearInterval(trackTimer);
  setMobile('results');
  $('inspector').hidden=true;
  await loadTrack(wmo);
  const track=state.track;
  if(!track||track.wmo!==wmo||a!==state.active)return;
  const all=track.segments.flat();
  if(all.length<2){alert('One reported position. A track needs two or more.');return;}
  let k=0;
  const advance=()=>{
    if(a!==state.active||!state.track||state.track.wmo!==wmo){clearInterval(trackTimer);return;}
    let left=k+1;
    const segments=track.segments.map(segment=>{
      const shown=segment.slice(0,Math.max(0,left));left-=segment.length;return shown;
    }).filter(s=>s.length);
    state.track={...track,segments,cursor:all[k].id};
    alert('WMO '+wmo+' · '+all[k].time.slice(0,10)+' · '+(k+1)+' of '+all.length+' reported positions · Gaps over 45 days are split.');
    updateMap();
    if(++k>=all.length)clearInterval(trackTimer);
  };
  trackTimer=setInterval(advance,Math.max(95,Math.min(950,12000/all.length)));advance();
}
async function loadTrack(wmo) {
  const active=state.active;
  try{
    const track=await api(`${API}/floats/${wmo}/track?${urlOptions({snapshot:state.active.snapshot.revision})}`);
    if(state.active!==active)return;
    state.track=track;
    alert(track.last?`${track.label}. Last observation ${track.last.slice(0,10)} UTC.`:'No accepted positions for that float.');
    updateMap();
    if(track.segments.length)map.fit(track.segments.flat().map(p=>[p.lon,p.lat]));
  }catch(err){alert(err.message);}
}
function showNearest(result) {
  const rows=result.positions.map(p=>btn(`WMO ${p.wmo} · ${fmt(p.distance_km,1)} km · ${p.age_days} days old`,()=>{
    $('dialog').close();map.fit([[p.lon,p.lat],result.point]);inspect(p);
  },'export-option'));
  dialog('Nearest reported floats',make('p',result.label+` · ${result.cutoff}`),...rows);
}
async function near(point) {
  resetDrawing();state.selection=point;updateMap();
  try{
    const result=await api(API+'/nearest?'+urlOptions({lon:point[0],lat:point[1],snapshot:state.active.snapshot.revision}));
    showNearest(result);
  }catch(err){alert(err.message);}
}
function cluster(list) {
  dialog(`${list.length} reported profiles`,
    btn('Zoom to cluster',()=>{$('dialog').close();map.fit(list.map(p=>[p.lon,p.lat]));}),
    ...list.slice(0,30).map(p=>btn(`WMO ${p.wmo} · cycle ${p.cycle} · ${p.time.slice(0,10)}`,()=>{$('dialog').close();inspect(p);},'export-option')));
}
function dialog(title,...content){
  $('dialog-title').textContent=title;
  $('dialog-body').replaceChildren(...content);
  if(!$('dialog').open)$('dialog').showModal();
}
function coordinateDialog(){
  const form=make('form'), presets=make('select');
  presets.setAttribute('aria-label','Named area');
  presets.append(new Option('Choose a named area',''),...Object.keys(state.catalog.regions).map(n=>new Option(n,n)));
  const inputs={};
  for(const [key,label,value] of [['west','West longitude',52],['south','South latitude',8],['east','East longitude',76],
    ['north','North latitude',25]]){
    const l=make('label',label),input=make('input');input.type='number';input.step='any';input.value=value;
    input.min=key==='west'||key==='east'?-180:-90;input.max=-Number(input.min);input.required=true;
    l.append(input);form.append(l);inputs[key]=input;
  }
  presets.onchange=()=>{if(presets.value)state.catalog.regions[presets.value].forEach((v,i)=>Object.values(inputs)[i].value=v);};
  const run=btn('Preview bounds',()=>{});run.type='submit';form.append(run);
  form.onsubmit=e=>{
    e.preventDefault();
    const [w,s,east,n]=Object.values(inputs).map(i=>Number(i.value));
    if(w>=east||s>=n){formError.textContent='East and north must exceed west and south.';return;}
    $('dialog').close();state.mode='';state.pending=rectangle(w,s,east,n);mapState('Review the new bounds, then apply.');
    map.fit(state.pending);
  };
  const formError=make('p');
  const locationForm=make('form');
  const pointFields=[];
  for(const [label,value,range] of [['Longitude',66,180],['Latitude',16,90],['Radius · km',300,3000]]){
    const l=make('label',label),inp=make('input');
    inp.type='number';inp.value=value;inp.step='any';inp.required=true;inp.min=range===3000?1:-range;inp.max=range;
    l.append(inp);locationForm.append(l);pointFields.push(inp);
  }
  locationForm.onsubmit=e=>{
    e.preventDefault();$('dialog').close();
    const [lon,lat,radius]=pointFields.map(f=>Number(f.value));
    state.selection=[lon,lat];
    search({...currentFilters(),area:null,periods:currentFilters().periods.map(p=>({...p,area:null})),point:[lon,lat],radius_km:radius},
      {preferRegion:true});
  };
  const within=btn('Search radius',()=>{},'primary');within.type='submit';
  locationForm.append(within,btn('Nearest to point',()=>{if(locationForm.reportValidity())near(pointFields.slice(0,2).map(f=>Number(f.value)));}));
  dialog('Select by coordinates',presets,form,formError,make('h3','Point and radius'),locationForm);
}
function scope() {
  const e=state.evidence||{};
  return {profile_id:state.table.profile_id,bin:e.bin,group:e.group,utc_day:e.cell?.date};
}
function resetScope() {
  state.evidence=null;state.evidenceIds=new Set();state.table.profile_id=null;state.table.offset=0;
  updateMap();
}
async function chooseBin(bin,group,cell) {
  state.evidence={bin,group,cell};
  state.table.profile_id=null;
  state.table.offset=0;
  state.evidenceIds=new Set();
  await renderActive();
}
function legend(items) {
  const box=make('div','','legend');
  items.forEach((label,i)=>{const mark=make('b');mark.style.background=colors[i%2];box.append(mark,make('span',label));});
  return box;
}
function panelChart() {
  const content=make('div','','results-inner');
  const chart=make('div','','chart'),side=make('aside','','evidence');
  side.setAttribute('aria-label','Chart evidence');
  content.append(chart,side);
  $('result-body').replaceChildren(content);
  return [chart,side];
}
async function fillEvidence(side,gen) {
  if(!state.evidence){
    side.replaceChildren(make('h3','Contributing profiles'),
      make('p','Select a chart point or depth bin to trace measurements back to their source.'));
    return;
  }
  const e=state.evidence;
  side.replaceChildren(make('h3','Depth bin evidence'),make('p','Resolving contributors…'));
  try {
    const evidence=await api(endpoint('/evidence',{bin:e.bin,group:e.group,utc_day:e.cell?.date,offset:e.offset||0,limit:8}));
    if(gen!==renderNumber)return;
    if(e.cell&&(evidence.total!==e.cell.profiles||evidence.profiles.some(p=>!p.time.startsWith(e.cell.date)))){
      resetScope();
      side.replaceChildren(make('p','Restart the FloatChat server to see evidence for an individual day.'));
      return;
    }
    state.evidenceIds=new Set(evidence.profiles.map(p=>p.profile_id));updateMap();
    const lo=state.active.filters.depth_min+state.active.filters.bin_m*e.bin;
    const hi=Math.min(state.active.filters.depth_max,lo+state.active.filters.bin_m);
    side.replaceChildren(make('h3',`${lo}–${hi} m · ${count(evidence.total,'profile')}`),
      ...(e.cell?[note(shortDate(e.cell.date)+' UTC','Daily median '+reading(e.cell.value,e.cell.unit))]:[]),
      make('p',count(evidence.count_floats,'float')+' · '+count(evidence.count_rows,'measurement')),
      ...evidence.profiles.map(p=>btn(`WMO ${p.wmo} · ${p.time.slice(0,10)} · ${p.count} rows`,
        ()=>{inspect({...p,id:p.profile_id});},'ev-button')));
    if(evidence.total>8)side.append(
      btn('Previous evidence',()=>{e.offset=Math.max(0,(e.offset||0)-8);renderActive();}),
      btn('Next evidence',()=>{if((e.offset||0)+8<evidence.total){e.offset=(e.offset||0)+8;renderActive();}}));
    side.append(btn('View these rows',()=>switchTab('table'),'ev-button'),
      btn('Clear depth highlight',()=>{resetScope();renderActive();},'ev-button'));
  }catch(err){if(gen===renderNumber)side.replaceChildren(make('p',err.message));}
}
function renderCompare(gen) {
  const [chart,side]=panelChart();
  const r=state.active,f=r.filters,unit=r.units[0]||'';
  if(!unit||r.units.length!==1){chart.append(make('p','Choose a selection with one compatible variable and unit.','prose'));return;}
  const guide=compareGuide(r,state.evidence?.bin,i=>chooseBin(i));
  chart.parentElement.classList.add('comparison');
  side.before(guide);
  const comparison=r.groups.map(g=>({label:g.label,points:g.bins.filter(b=>b.median!==null).map(b=>({
    x:b.median,y:(b.min+b.max)/2,q1:b.q1,q3:b.q3,min:b.min,max:b.max,bin:b.bin,count:b.profile_count,sparse:b.sparse,
  }))}));
  const difference=r.difference.map(b=>({x:b.value,y:(b.min+b.max)/2,min:b.min,max:b.max,bin:b.bin,
    label:`B minus A · ${fmt(b.value)} ${unit} · ${b.min}–${b.max} m`}));
  const tools=make('div','','chart-tools');
  if(r.groups.length>1) {
    if(!difference.length)tools.append(make('span','The groups have no shared depth range with enough samples to show B minus A.'));
    else tools.append(btn(state.metric==='difference'?'Show group medians':'Show B − A',()=>{
      state.metric=state.metric==='difference'?'median':'difference';renderActive();
    }));

  }
  if(state.metric==='difference'&&difference.length)chart.append(
    sectionChart([{label:'B − A',points:difference}],{xLabel:`B minus A (${unit})`,yLabel:'Derived depth (m)',
      lo:f.depth_min,hi:f.depth_max,unit},p=>chooseBin(p.bin)));
  else if(state.metric!=='difference')chart.append(
    sectionChart(comparison,{xLabel:`${variableName(f.variable)} (${unit})`,yLabel:'Derived depth (m)',
      lo:f.depth_min,hi:f.depth_max,unit,highlight:state.evidence},(p,i)=>chooseBin(p.bin,i)),
    legend(r.groups.map(g=>`${g.label} · ${g.profiles} profiles`)));
  chart.append(tools);
  if(state.evidence)fillEvidence(side,gen);else side.hidden=true;
}
async function renderProfiles(gen) {
  const [chart,side]=panelChart();
  const r=state.active, f=r.filters;
  try{
    let series=state.series;
    if(!series.length&&r.profiles.length) {
      const p=r.profiles[0];
      const d=await api(`${API}/profiles/${p.id}?${urlOptions({variable:f.variable,qc:f.qc,snapshot:r.snapshot.revision})}`);
      if(gen!==renderNumber)return;
      series=[d];
    }
    const candidates=series.map(s=>({label:`WMO ${s.profile.wmo} · ${s.profile.time.slice(0,10)}`,profile:s.profile,
      rows:s.rows.filter(row=>row.variable===f.variable&&row.depth_m>=f.depth_min&&row.depth_m<=f.depth_max)}));
    const units=new Set(candidates.flatMap(s=>s.rows.map(row=>row.unit)));
    if(units.size!==1){
      chart.append(make('p',units.size?'The selected profiles use incompatible units.':'No readings at this depth for the active variable.','prose'));
      return;
    }
    const unit=[...units][0],pressure=state.axis==='pressure_dbar';
    const yLabel=pressure?'Pressure (dbar)':'Derived depth (m)';
    const plotted=candidates.map(s=>({label:s.label,points:s.rows.slice(0,1800).map(row=>({
      x:row.value,y:row[state.axis],id:s.profile.id,row,
      label:`${s.label} · ${fmt(row.value)} ${unit} · ${fmt(row[state.axis])} ${pressure?'dbar':'m'}`,
    }))}));
    const pointInfo=make('div'),picker=make('select');
    picker.setAttribute('aria-label','Select a profile reading');
    const points=plotted.flatMap(s=>s.points);
    points.forEach((p,i)=>picker.add(new Option((plotted.length>1?p.label.split(' · ').slice(0,2).join(' · ')+' · ':'')+reading(p.row.depth_m,'m')+' · '+reading(p.x,unit),i)));
    function showPoint(p){
      const r=p.row;
      picker.value=points.indexOf(p);
      pointInfo.replaceChildren(note(fmt(r.value,5)+' '+r.unit+' at '+reading(r.depth_m,'m'),
        reading(r.pressure_dbar,'dbar')+' · '+modes[r.mode]+' · Quality flag '+r.qc+' (good) · Source level '+r.level));
      chart.querySelectorAll('svg [role=button]').forEach((mark,i)=>mark.classList.toggle('picked-reading',i===picker.selectedIndex));
    }
    picker.onchange=()=>showPoint(points[picker.selectedIndex]);
    pointInfo.setAttribute('aria-live','polite');
    chart.append(profileGuide(candidates,unit,pressure));
    if(candidates.some(c=>c.rows.length>1800))chart.append(make('p','The graph shows the first 1,800 readings per profile. The summary uses all readings.'));
    chart.append(sectionChart(plotted,{xLabel:`${variableName(f.variable)} (${unit})`,yLabel,lo:pressure?0:f.depth_min,
      hi:pressure?Math.max(1,...plotted.flatMap(s=>s.points.map(p=>p.y)))*1.02:f.depth_max,unit},showPoint),legend(plotted.map(s=>s.label)),
      btn(pressure?'Use depth axis':'Use pressure axis',()=>{state.axis=pressure?'depth_m':'pressure_dbar';renderActive();}));
    showPoint(points[0]);
    side.replaceChildren(make('h3','Reading details'),picker,pointInfo,make('p',
      'Choose a float below for its source file. The line breaks when samples are more than 70 '+(pressure?'dbar':'m')+' apart.'));
    candidates.forEach(s=>side.append(btn(s.label,()=>inspect(s.profile),'ev-button')));
  }catch(err){if(gen===renderNumber)chart.append(make('p',err.message));}
}
function timeControls(cells,result,plot){
  const box=make('div','','time-controls'),dates=[...new Set(cells.map(c=>c.date))].sort();
  const depths=make('select'),slider=make('input'),value=make('output');
  const {depth_min,depth_max,bin_m}=result.filters;
  const lookup=new Map(cells.map(c=>[c.date+'/'+c.bin,c]));
  depths.setAttribute('aria-label','Playback depth band');
  for(const b of [...new Set(cells.map(c=>c.bin))].sort((a,b)=>a-b)){
    const low=depth_min+b*bin_m;
    depths.add(new Option(low+'–'+Math.min(depth_max,low+bin_m)+' m',b));
  }
  slider.type='range';slider.min=0;slider.max=dates.length-1;
  slider.setAttribute('aria-label','Observation date');
  const selected=state.evidence?.cell;
  slider.value=Math.max(0,dates.indexOf(selected?.date));
  if(selected&&lookup.has(selected.date+'/'+selected.bin))depths.value=selected.bin;
  let timer,cell;
  const inspect=btn('View readings',()=>{if(cell)chooseBin(cell.bin,undefined,cell);});
  const play=btn('Play dates',()=>{
    if(timer)return stop();
    if(slider.valueAsNumber===dates.length-1){slider.value=0;show();}
    play.textContent='Pause';
    timer=setInterval(()=>{
      if(!box.isConnected)return stop();
      slider.stepUp();show();
      if(slider.valueAsNumber===dates.length-1)stop();
    },1400);
  });
  function stop(){clearInterval(timer);timer=null;play.textContent='Play dates';}
  function show(){
    const date=dates[slider.valueAsNumber];
    cell=lookup.get(date+'/'+depths.value);
    value.textContent=shortDate(date)+' · '+(cell?'Median '+reading(cell.value,result.units[0]):'No sample at this depth');
    slider.setAttribute('aria-valuetext',date);
    inspect.disabled=!cell;
    plot.querySelectorAll('[data-day]').forEach(mark=>mark.classList.toggle('current-day',mark.dataset.day===date));
  }
  play.disabled=slider.disabled=dates.length<2;
  slider.oninput=depths.onchange=()=>{stop();show();};
  box.append(make('strong','Time Machine'),depths,play,slider,value,inspect,
    make('small','One step per sampled date. Gaps in time vary.'));
  show();
  return box;
}

async function renderTime(gen) {
  const [chart,side]=panelChart();
  const r=state.active;
  if(r.units.length!==1){chart.append(make('p','Select observations with a single unit.','prose'));return;}
  try{
    const payload=await api(endpoint('/time'));
    if(gen!==renderNumber)return;
    if(!payload.cells.length){chart.append(note('No daily readings','Try a wider date range.'));return;}
    chart.parentElement.classList.add('comparison');
    side.before(timeGuide(payload.cells,r.units[0],r.filters));
    const plot=timeChart(payload.cells,r.filters,r.units[0],(first,last)=>{
      const f=currentFilters();
      f.periods=[{start:first,end_exclusive:day(last,1)}];f.view='time';search(f);
    },cell=>chooseBin(cell.bin,undefined,cell));
    chart.append(timeControls(payload.cells,r,plot),plot);
    side.append(make('h3','Time and depth'),make('p','Purple shows lower values and yellow shows higher values. Select a colored cell for its date and readings. Drag horizontally to select a new date interval.'));
    if(state.evidence)fillEvidence(side,gen);
  }catch(err){if(gen===renderNumber)chart.append(make('p',err.message));}
}
async function renderTable(gen) {
  const target=$('result-body');
  const limit=12;
  try{
    const t=state.table;
    const data=await api(endpoint('/rows',{...scope(),sort:t.sort,descending:t.descending,offset:t.offset,limit}));
    if(gen!==renderNumber)return;
    const wrap=make('div','','table-wrap'),table=make('table'),head=make('thead'),body=make('tbody');
    const title=make('tr');
    const name=variableName(state.active.filters.variable);
    for(const [label,key] of [['Float ID','wmo'],['Date and time · UTC','time'],['Depth · m','depth_m'],[name,'value'],
      ['Pressure · dbar','pressure_dbar'],['Quality'],['Processing'],['File profile / level']]){
      const th=make('th');
      if(key===t.sort)th.setAttribute('aria-sort',t.descending?'descending':'ascending');
      if(key)th.append(btn(label+(key===t.sort?(t.descending?' ↓':' ↑'):''),()=>{
        t.descending=t.sort===key?!t.descending:false;t.sort=key;t.offset=0;renderActive();
      }));
      else th.textContent=label;
      title.append(th);
    }
    head.append(title);
    for(const r of data.rows){
      const tr=make('tr'),id=make('td');
      id.append(btn(r.wmo,()=>{state.evidenceIds=new Set([r.profile_id]);inspect({...r,id:r.profile_id});}));
      tr.append(id,make('td',shortDate(r.time)+' · '+r.time.slice(11,16)),make('td',fmt(r.depth_m,2)),
        make('td',fmt(r.value,5)+' '+r.unit,'reading-value'),make('td',fmt(r.pressure_dbar)),
        make('td',r.qc==='1'?'Passed (1)':r.qc),make('td',(modes[r.mode]||r.mode)+' ('+r.mode+')'),make('td',r.source_index+' / '+r.level));
      body.append(tr);
    }
    table.append(head,body);wrap.append(table);
    const a=btn('Previous',()=>{t.offset=Math.max(0,t.offset-limit);renderActive();});
    const b=btn('Next',()=>{t.offset+=limit;renderActive();});
    a.disabled=!t.offset;b.disabled=t.offset+limit>=data.total;
    const controls=make('div','','table-controls');
    controls.append(a,b,make('span',data.total?`${t.offset+1}–${t.offset+data.rows.length} of ${data.total} rows`:'0 matching rows'));
    if(Object.values(scope()).some(v=>v!==null&&v!==undefined))controls.append(btn('Show all rows',()=>{resetScope();renderActive();}));
    const row=data.rows[0];
    const guide=row?note('How to read the first row on this page',
      `On ${shortDate(row.time)}, float ${row.wmo} reported ${name.toLowerCase()} of ${fmt(row.value,5)} ${row.unit} at a depth of ${reading(row.depth_m,'m')}. Select a column heading to sort or a float ID to inspect its profile.`):
      note('No readings match this selection','Clear the selection or change your filters.');
    const warning=temperatureJump(data.rows);
    if(warning)guide.append(warning);
    const glossary=make('details','','reading-details');
    glossary.append(make('summary','What do the columns mean?'),make('p','UTC is the time standard used here. Depth is calculated from sea pressure (decibars) and latitude. Practical salinity uses the dimensionless PSS-78 scale. Passed (1) means this reading passed the quality check. Raw values come directly from the source. Adjusted values include corrections. The last column gives the profile and sample indices in the original file.'));
    target.replaceChildren(guide,glossary,wrap,controls);
  }catch(err){if(gen===renderNumber)target.replaceChildren(make('p',err.message,'prose'));}
}
async function renderSources(gen) {
  const target=$('result-body');
  try{
    const meta=await api(endpoint('/methods'));
    if(gen!==renderNumber)return;
    const content=make('div','','prose');
    const privacy=make('details','','reading-details');
    privacy.append(make('summary','Where does my data go?'),
      make('p','The hosted app serves the interface from Vercel. Render queries a temporary SQLite database. The project bundles sample files, and cloud imports store NetCDF files in private Supabase Storage with a PostgreSQL catalog.'),
      make('p','The conversation is visible in this browser tab. The server saves filters and analysis summaries for session access, which expires after one hour. New analysis clears the current session. Files you download stay on your device.'),
      make('p','When enabled, the AI provider receives questions and selected context such as filters, evidence or a chart. Voice input can send audio to your browser’s speech service. Avoid entering private information. External services have their own retention policies.'));
    content.append(sourcesGuide(meta),privacy,make('h3','How the readings were checked'),
      make('p','Location, time, pressure and the measured variable must all have quality flag 1 (good). '+
        (meta.filters.qc==='delayed'?'Only delayed-mode observations are included.':'Real-time mode R uses raw readings. Modes A and D use adjusted values.')),
      make('p','Depth is calculated using water pressure and latitude. For each depth range we take the middle reading in each profile, then the middle of those profile values.'));
    const exclusions=Object.entries(meta.exclusions).filter(([,n])=>n>0);
    if(exclusions.length){
      const excluded=make('ul');
      for(const [reason,n] of exclusions)excluded.append(make('li',n.toLocaleString()+' · '+reason));
      content.append(make('h3','What was left out'),excluded);
    }
    if(!meta.synthetic_fixture)content.append(link('Cite this dataset · Argo GDAC',meta.doi));
    if(meta.sources.length){
      const list=make('ul');
      meta.sources.forEach(s=>{
        const li=make('li');li.append(s.url?link(s.path,s.url):make('span',s.path));
        if(s.archive)li.append(make('span',' · '),link('Archive',s.archive));
        list.append(li);
      });
      content.append(make('h3','Contributing source files'),list);
    }
    const details=make('details','','reading-details');details.append(make('summary','Technical methods, filters and snapshot ID'),
      make('p','Snapshot '+meta.snapshot.revision+' · '+[meta.qc,meta.depth,meta.bins,meta.time].join(' ')),
      make('pre',JSON.stringify({filters:meta.filters,exclusions:meta.exclusions},null,2)));
    content.append(details,btn('Import analysis recipe',recipeDialog,'secondary scope-button'));
    target.replaceChildren(content);
  }catch(err){if(gen===renderNumber)target.replaceChildren(make('p',err.message,'prose'));}
}
function openLab(view,id){
  state.lab.view=view;
  if(id)state.lab.id=id;
  setMobile('results');
  switchTab('research');
  $('results').scrollIntoView({block:'start'});
}
function profileTools(a,render){
  const snapshot=a.snapshot.revision,qc=a.filters.qc;
  return {
    find:({parameter,offset,query,bgcOnly,signal})=>api(API+(bgcOnly?'/bgc?':'/find?')+
      urlOptions({snapshot,qc,parameter:parameter||undefined,offset,q:query||undefined}),{signal}),
    async open(p,variable){
      const [gen,signal]=requestStatus('Opening the selected profile…');
      try{
        const start=p.time.slice(0,10);
        const result=await api(API+'/search',{signal,body:{
          snapshot,qc,variable,profile_ids:[p.id],wmo:p.wmo,view:'profile',
          periods:[{start,end_exclusive:day(start,1)}],depth_min:0,depth_max:12000,bin_m:25
        }});
        if(gen!==state.seq||render!==renderNumber)return;
        if(!result.counts.rows)throw Error('This sample is unavailable in the current snapshot.');
        state.selection=null;resetDrawing();
        state.alternatives=[];$('alternatives').hidden=true;
        setAnalysis(result,{keepTab:true,lab:{3:state.lab[3],4:state.lab[4],view:0,id:p.id,level:p.level,pressure:p.pressure,depth:p.depth}});
        map.fit([[p.lon,p.lat]]);
        setMobile('results');
      }finally{if(gen===state.seq){finish(gen);alert();}}
    }
  };
}
async function renderActive() {
  if(!state.active)return;
  const gen=++renderNumber;
  $('result-body').replaceChildren(make('p','Loading results…','prose'));
  if(state.tab==='research'){
    const a=state.active;
    $('result-body').replaceChildren(researchLab(a,id=>api(API+'/profiles/'+id+'?'+urlOptions({
      snapshot:a.snapshot.revision,qc:a.filters.qc
    })),state.lab,profileTools(a,gen)));
    return;
  }
  if(state.tab==='sources'){await renderSources(gen);return;}
  if(state.tab==='table'){await renderTable(gen);return;}
  if(!state.active.counts.rows&&!state.series.length){
    const box=make('div','','prose');
    box.append(make('h3','No observations for these filters'),make('p','The applied filters are preserved. Use a verified coverage example or adjust the area, dates or depth.'));
    if(['DOXY','NITRATE','PH_IN_SITU_TOTAL','BBP700','CHLA'].includes(state.active.filters.variable))
      box.append(btn('Find BGC data in this archive',()=>openLab(3),'secondary scope-button'));
    if(state.initial&&state.initial.id!==state.active.id)box.append(btn('Use demo coverage',()=>search(state.initial.filters),'secondary scope-button'));
    $('result-body').replaceChildren(box);
    return;
  }
  if(state.tab==='region'){
    const analysis=state.active;
    $('result-body').replaceChildren(region3d({
      analysis,coast,variableName:variableName(analysis.filters.variable),
      loadRows:({bin,group,signal})=>api(`${API}/analyses/${analysis.id}/rows?${urlOptions({bin,group,limit:250,sort:'depth_m'})}`,{signal}),
      inspectProfile:profile=>{
        state.evidenceIds=new Set([profile.id]);
        map.fit([[profile.lon,profile.lat]]);
        inspect(profile);
        $('map-wrap').scrollIntoView({block:'nearest'});
      },
    }));
  }
  else if(state.tab==='profile')await renderProfiles(gen);
  else if(state.tab==='compare')renderCompare(gen);
  else if(state.tab==='time')await renderTime(gen);
}
function switchTab(tab) {
  if(tourIndex!==-1)stopTour();
  state.tab=tab;
  for(const id of ['export','explain'])$(id).hidden=tab==='research'||(id==='explain'&&!state.active?.counts.rows);
  if(state.active){
    const a=state.active,c=a.counts;
    $('result-title').textContent=tab==='research'?'Ocean research lab':variableName(a.filters.variable);
    $('result-summary').textContent=tab==='research'?'Water profiles from your filters · Independent Arabian Sea sediment case study':
      `${c.rows.toLocaleString()} readings · ${count(c.profiles,'profile')} · ${count(c.floats,'float')}`+(a.units.length===1?' · '+a.units[0]:'');
  }
  $('warnings').hidden=tab==='research';
  document.querySelectorAll('[role=tab]').forEach(btn=>btn.setAttribute('aria-selected',String(btn.dataset.tab===tab)));
  return renderActive();
}
function exportDialog() {
  const active=state.active;
  if(!active)return;
  const options={pdf:'Research report PDF · full analysis',csv:'CSV with methods (ZIP)',tsv:'ASCII TSV with methods (ZIP)',netcdf:'NetCDF subset',
    summary:'Comparison bins with methods (ZIP)',png:'Chart PNG',recipe:'Analysis recipe JSON'};
  if(!active.counts.rows||active.units.length!==1)delete options.pdf;
  const label=make('label','Export scope'),scopeSelect=make('select');
  scopeSelect.append(new Option('Entire active analysis','all'));
  if(Object.values(scope()).some(v=>v!==null&&v!==undefined))scopeSelect.append(new Option('Selected evidence rows','scope'));
  label.append(scopeSelect);
  const actions=Object.entries(options).map(([format,name])=>btn(name,async()=>{
    const url=endpoint('/export',{format,...(scopeSelect.value==='scope'&&['csv','tsv','netcdf'].includes(format)?scope():{})});
    const status=$('export-progress');
    status.textContent='Preparing download…';
    try{
      const res=await fetch(url);
      if(!res.ok){const error=await res.json();throw new Error(error.message);}
      const obj=URL.createObjectURL(await res.blob()),a=make('a');
      a.href=obj;a.download=(res.headers.get('Content-Disposition')||'').match(/filename="([^"]+)"/)?.[1]||'floatchat';
      document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(obj),1500);
      status.textContent='Download ready.';
    }catch(err){status.textContent=err.message||'Download failed.';}
  },'export-option'));
  const progress=make('p');progress.id='export-progress';progress.setAttribute('role','status');
  const copy=btn('Copy recipe JSON',async()=>{
    try{
      await navigator.clipboard.writeText(JSON.stringify({snapshot:active.snapshot.revision,method:active.method,
        filters:active.filters},null,2));progress.textContent='Recipe copied.';
    }catch{progress.textContent='Use the Analysis recipe JSON download.';}
  },'export-option');
  dialog('Export observations',label,progress,...actions,copy);
}
function recipeDialog(){
  const form=make('form'),label=make('label','Choose a FloatChat recipe JSON file');
  const file=make('input');file.type='file';file.accept='.json,application/json';file.required=true;label.append(file);
  const run=btn('Import and execute',()=>{},'primary');run.type='submit';const status=make('p');
  form.append(label,run);form.onsubmit=async e=>{
    e.preventDefault();
    try{
      if(file.files[0].size>150000)throw new Error('Recipe exceeds 150 KB.');
      const recipe=JSON.parse(await file.files[0].text());
      const result=await api(API+'/recipes',{body:recipe});
      $('dialog').close();setAnalysis(result);
    }catch(err){status.textContent=err.message;}
  };
  dialog('Import recipe',form,status);
}
let tourIndex=-1;
const tour=[
  ['compare','Read the comparison','Choose a depth range. Check the profile and float counts before comparing the medians.'],
  ['region','Explore a horizontal slice','Drag the scene to rotate it. Move the depth slider and select a reading to see the float that recorded it.'],
  ['research','Follow a single float','Move the sample slider to compare temperature, salinity and pressure at the same depth.'],
  ['research','Look beneath the seabed','Explore three layers from a separate Arabian Sea drilling site. The sediment evidence comes from the site report.'],
  ['sources','Verify the result','Check the quality rules and source files for your water observations. Export a copy to reproduce the analysis.']
];
function stopTour(){
  tourIndex=-1;
  $('walkthrough').hidden=true;
}
function tourStep(i){
  if(!state.active)return;
  if($('dialog').open)$('dialog').close();
  if(i>=tour.length){stopTour();return;}
  const [tab,title,description]=tour[i];
  setMobile('results');
  if(tab==='research')state.lab.view=i===3?2:0;
  switchTab(tab);
  tourIndex=i;
  const back=btn('Back',()=>tourStep(i-1));
  back.disabled=!i;
  const copy=make('div');
  copy.append(make('small',`GUIDED TOUR   /   0${i+1} OF 0${tour.length}`),make('strong',title),make('p',description));
  const stop=btn('×',stopTour,'ghost icon');
  stop.setAttribute('aria-label','End tour');
  const bar=$('walkthrough');
  bar.replaceChildren(copy,back,btn(i===tour.length-1?'Finish':'Next step →',()=>tourStep(i+1),'primary'),stop);
  bar.hidden=false;
  $('results').scrollIntoView({block:'start'});
}

function guide() {
  const launch=btn('Start guided tour',()=>tourStep(0),'primary');
  launch.disabled=$('start-tour').disabled;
  dialog('How to read the observations',launch,
    make('p','Argo floats periodically surface and report vertical profiles. Opening an observation reveals its WMO ID, cycle, UTC time and source file.'),
    make('p','Drag the satellite globe to rotate, or use 2D Map for a flat coastline reference. Draw an area or enter coordinates to open a 3D Region, then adjust the horizontal depth slice to inspect accepted readings.'), 
    make('p','Pressure is measured in dbar. Depth is derived with TEOS-10 from pressure and latitude. Temperature is in situ. Practical salinity uses PSS-78.'),
    make('p','Strict QC keeps flag 1 for position, time, pressure and the variable. Real-time core readings use raw values; adjusted and delayed modes use adjusted values.'),
    make('p','Depth-bin curves show medians of profile medians. Open a bin to inspect contributors. A hollow marker indicates sparse coverage; a blank bin indicates no accepted readings.'),
    link('Argo guidance on profile files','https://argo.ucsd.edu/data/how-to-use-argo-files/'),
    link('TEOS-10 depth method','https://www.teos-10.org/pubs/gsw/html/gsw_z_from_p.html'));
}
function resizer() {
  const handle=$('drawer-handle'),box=$('map-wrap');
  let active;
  const size=value=>{
    const clamped=Math.max(250,Math.min(780,value));box.style.height=`${clamped}px`;handle.setAttribute('aria-valuenow',Math.round(clamped));
  };
  handle.onpointerdown=e=>{active=[e.clientY,box.offsetHeight];handle.setPointerCapture(e.pointerId);};
  handle.onpointermove=e=>{if(active)size(active[1]+e.clientY-active[0]);};
  handle.onpointerup=()=>{active=null;};
  handle.onpointercancel=()=>{active=null;};
  handle.onkeydown=e=>{
    if(['ArrowDown','ArrowUp'].includes(e.key)){e.preventDefault();size(box.offsetHeight+(e.key==='ArrowDown'?24:-24));}
  };
}
function wire(){
  openExpedition=expedition({api,active:()=>state.active,track:replayTrack,hasAI:()=>state.catalog?.provider==='Gemini'});
  $('mission').onclick=()=>chat(state.catalog.prompts[0]+'. Explain the difference, take me underwater and prepare a research PDF.');
  voiceInput();
  $('language').onchange=()=>{
    const lang=$('language').value,t=languages[lang];
    $('question').placeholder=t?t.terms[0]+' · '+t.terms[1]+' · '+t.explain[0]:'Ask about the ocean data…';
    $('question').lang=lang;
  };
  $('language').onchange();
  $('filters-toggle').onclick=()=>{
    const show=$('filters-drawer').hidden;
    $('filters-drawer').hidden=!show;$('filters-toggle').setAttribute('aria-expanded',String(show));
  };
  $('filters').oninput=()=>{state.draft=true;toggleComparison();chips();};
  $('filters').onsubmit=e=>{e.preventDefault();try{search(formFilters(),{preferRegion:state.tab==='region'});$('filters-toggle').click();}catch(err){alert('Choose valid UTC start and end dates.');}};
  $('ask').onsubmit=e=>{e.preventDefault();chat($('question').value);};
  $('question').onkeydown=e=>{
    if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('ask').requestSubmit();}
  };
  $('question').onfocus=()=>{if(innerWidth<=720)setTimeout(()=>$('question').scrollIntoView({block:'nearest'}),120);};
  $('cancel').onclick=()=>{state.runner?.abort();state.runner=null;state.seq++;$('cancel').hidden=true;alert('Request canceled. The previous result is still available.');};
  $('collapse').onclick=()=>{$('workspace').classList.add('collapsed');$('expand').hidden=false;};
  $('expand').onclick=()=>{$('workspace').classList.remove('collapsed');$('expand').hidden=true;};
  $('start-tour').onclick=()=>tourStep(0);
  $('help').onclick=guide;
  $('sources-top').onclick=()=>{setMobile('data');$('results').scrollIntoView({block:'nearest'});};
  $('reset').onclick=async()=>{
    if(!state.catalog)return;
    state.runner?.abort();state.seq++;
    await api(API+'/session',{method:'DELETE'}).catch(()=>{});
    $('messages').replaceChildren();state.previous=null;state.active=null;state.selection=null;resetDrawing();map.reset();
    search(state.catalog.default,{record:false,initial:true});
  };
  $('restore').onclick=()=>{
    if(!state.previous)return;
    const tab=state.previousTab;
    setAnalysis(state.previous,{preferRegion:tab==='region'});
  };
  $('explain').onclick=()=>{setMobile('ask');chat('Explain this chart');};
  $('export').onclick=exportDialog;
  $('dialog-close').onclick=()=>$('dialog').close();
  $('draw-rect').onclick=()=>drawing('rect');$('draw-poly').onclick=()=>drawing('poly');
  $('find-nearest').onclick=()=>drawing('nearest');$('coordinates').onclick=coordinateDialog;
  $('globe-view').onclick=()=>map.setView('globe');
  $('flat-view').onclick=()=>map.setView('flat');
  $('world-view').onclick=()=>map.world();
  $('zoom-in').onclick=()=>map.zoom(.7);$('zoom-out').onclick=()=>map.zoom(1.42);
  $('extent').onclick=()=>{state.track=null;updateMap();map.reset();};
  $('fit').onclick=()=>map.fit(state.active?.profiles.map(p=>[p.lon,p.lat])||[]);
  $('apply-area').onclick=()=>{
    const area=areaGeometry(state.pending);
    const f=currentFilters();
    const periods=f.periods.map(({area:oldArea,...period})=>period);
    resetDrawing();state.selection=null;
    search({...f,periods,area,point:null,radius_km:null,profile_ids:[]},{preferRegion:true});
  };
  $('finish-poly').onclick=()=>{if(state.pending.length>=3){state.pending.push([...state.pending[0]]);mapState();}};
  $('cancel-area').onclick=resetDrawing;
  $('clear-area').onclick=()=>{
    const f=currentFilters();resetDrawing();state.selection=null;
    search({...f,area:null,point:null,radius_km:null,periods:f.periods.map(p=>({...p,area:null}))});
  };
  const tabs=[...document.querySelectorAll('#tabs button')];
  for(const [index,b] of tabs.entries()) {
    b.id='view-'+b.dataset.tab;
    b.setAttribute('aria-controls','result-body');
    b.onclick=()=>switchTab(b.dataset.tab);
    b.onkeydown=event=>{
      const next={ArrowRight:(index+1)%tabs.length,ArrowLeft:(index+tabs.length-1)%tabs.length,
        Home:0,End:tabs.length-1}[event.key];
      if(next===undefined)return;
      event.preventDefault();
      tabs[next].focus();
      switchTab(tabs[next].dataset.tab);
    };
  }
  for(const b of document.querySelectorAll('#mobile-nav button'))b.onclick=()=>setMobile(b.dataset.mobile);
  resizer();
}
function monthPeriod(month){
  const [year,m]=month.split('-').map(Number);
  return {start:month+'-01',end_exclusive:new Date(Date.UTC(year,m,1)).toISOString().slice(0,10),
    label:new Date(month+'-01T00:00:00Z').toLocaleDateString('en',{month:'long',year:'numeric',timeZone:'UTC'})};
}
function archiveTools(catalog,overview){
  const months=new Map();
  for(const point of overview.positions){
    const key=point.time.slice(0,7);
    months.set(key,(months.get(key)||0)+1);
  }
  const keys=[...months.keys()].sort().reverse(),latest=keys[0];
  const browse=$('archive-months'),recent=$('archive-latest');
  const describe=info=>{
    const status=info.sync||{};
    const updated=info.snapshot.revision!==catalog.snapshot.revision;
    $('archive-new').hidden=!updated;
    const text=updated?'New observations or corrections available':
      status.state==='failed'?'Last update failed · saved data available':
      status.state==='checking'?(Date.now()-Date.parse(status.started)<3600000?'Checking GDAC for new data…':'Last update incomplete · saved data available'):
      status.state==='ok'&&status.revision===catalog.snapshot.revision?'GDAC checked '+shortDate(status.checked):
      catalog.snapshot.fixture?'Test dataset':'Saved observations';
    $('archive-status').textContent=text;
  };
  describe(catalog);
  $('archive-new').onclick=()=>location.reload();
  let checking=false;
  async function poll(){
    if(checking||document.hidden)return;
    checking=true;
    try{describe(await api(API+'/catalog'));}
    catch{$('archive-status').textContent='Update status unavailable';}
    finally{checking=false;}
  }
  setInterval(poll,60000);
  document.addEventListener('visibilitychange',poll);
  if(!latest)return;
  function show(month,second){
    if($('dialog').open)$('dialog').close();
    const periods=[month,second].filter(Boolean).map(monthPeriod);
    state.selection=null;resetDrawing();
    const f=currentFilters();
    search({...f,periods,area:null,point:null,radius_km:null,wmo:null,profile_ids:[],
      snapshot:catalog.snapshot.revision,view:second?'compare':'time'});
  }
  browse.disabled=recent.disabled=false;
  browse.onclick=()=>{
    const first=make('select'),second=make('select');
    first.setAttribute('aria-label','Observation month');
    second.setAttribute('aria-label','Comparison month');
    second.add(new Option('One month only',''));
    for(const key of keys){
      const label=monthPeriod(key).label+' · '+count(months.get(key),'profile');
      first.add(new Option(label,key));second.add(new Option(label,key));
    }
    const year=make('select'),grid=make('div','','month-grid');
    year.setAttribute('aria-label','Archive year');
    for(let y=Number(latest.slice(0,4));y>=Number(keys.at(-1).slice(0,4));y--)year.add(new Option(y,y));
    function draw(){
      grid.replaceChildren();
      for(let i=1;i<=12;i++){
        const key=year.value+'-'+String(i).padStart(2,'0');
        const b=btn(monthPeriod(key).label.slice(0,3),()=>{first.value=key;draw();});
        b.append(make('small',months.has(key)?count(months.get(key),'profile'):'No data'));
        b.disabled=!months.has(key);b.setAttribute('aria-pressed',String(first.value===key));grid.append(b);
      }
      for(const o of second.options)o.disabled=o.value===first.value;
      if(second.value===first.value)second.value='';
    }
    first.onchange=()=>{year.value=first.value.slice(0,4);draw();};
    year.onchange=draw;draw();
    const f=currentFilters();
    const coverage=make('p',`Counts include profiles with accepted times and positions across the archive. Some months have no data. Individual measurements must also pass quality checks.`);
    dialog('Observation history',coverage,year,grid,make('strong','Explore this month'),first,make('strong','Compare with'),second,
      make('p',`Uses all archived locations and floats. Keeps ${variableName(f.variable).toLowerCase()}, ${f.depth_min}–${f.depth_max} m and your quality settings.`),
      btn('Explore observations',()=>show(first.value,second.value),'primary'));
  };
  recent.textContent='Latest · '+monthPeriod(latest).label;
  recent.title='Show the newest archived month across all locations and floats';
  recent.onclick=()=>show(latest);
}

async function loadCatalog(){
  for(let attempt=0;attempt<3;attempt++){
    try{return await api(API+'/catalog',{signal:AbortSignal.timeout(57000)});}
    catch(error){
      if(attempt===2||error.status&&![502,503,504].includes(error.status))throw error;
      $('story-status').textContent='Reconnecting · saved story available';
      await new Promise(resolve=>setTimeout(resolve,1500*(attempt+1)));
    }
  }
}
async function boot(){
  const loading=loadCatalog().then(value=>({value}),error=>({error}));
  coast=await fetch('/assets/land.json').then(r=>r.json()).catch(()=>[]);
  map=oceanMap($('map'),$('globe-imagery'),coast,{inspect,cluster,edit:mapEdit,add:mapAdd,nearest:near,
    projection:projectionChanged,camera:cameraChanged});
  wire();
  const loaded=await loading;
  if(loaded.error)throw loaded.error;
  const catalog=loaded.value;
  const positions=api(API+'/positions?'+urlOptions({snapshot:catalog.snapshot.revision}));
  state.catalog=catalog;
  const s=catalog.snapshot;
  $('dataset-title').textContent=s.fixture?'Synthetic fixture':'Argo GDAC archive';
  $('freshness').textContent=`${s.dates[0].slice(0,10)} to ${s.dates[1].slice(0,10)} · imported ${s.published.slice(0,10)}`;
  $('mode-badge').hidden=!s.fixture;$('mode-badge').textContent='Synthetic fixture';
  $('provider').textContent=catalog.provider==='limited'?'Limited mode · offline planner':catalog.provider+' · Argo data';
  if(catalog.provider==='Gemini'){
    $('ai-notice').textContent='Gemini processes questions and chart context. Avoid private data.';
    $('provider').classList.add('connected-model');
  }
  $('variable').append(...Object.entries(catalog.variables).map(([key,v])=>new Option(v.name+(v.available?'':' · unavailable'),key)));
  $('area-b').append(...Object.keys(catalog.regions).map(name=>new Option(name,name)));

  $('suggestions').replaceChildren(...catalog.prompts.map((question,i)=>{
    const button=btn('',()=>chat(question),'');
    button.setAttribute('aria-label',question);
    button.title=question;
    const text=make('span');
    text.append(make('strong',['Compare temperatures','Explore salinity','Track changes with depth'][i]||question),
      make('small',[catalog.default.periods.map(periodic).join(' vs '),'Same area and dates','Temperature over time'][i]||''));
    button.append(make('span','','prompt-icon'),text,make('span','↗','prompt-arrow'));
    return button;
  }));
  setFieldValues(catalog.default);
  const [overview]=await Promise.all([positions,search(catalog.default,{record:false,initial:true,mobile:false})]);
  state.points=overview.positions;
  $('float-options').append(...[...new Set(state.points.map(p=>p.wmo))].sort().map(wmo=>new Option(wmo,wmo)));
  const sites=['Bermuda','Hawaii'];
  if(sites.every(name=>{
    const bounds=catalog.regions[name];
    if(!bounds)return false;
    const [w,s,e,n]=bounds;
    return state.points.some(p=>p.time.startsWith('2023-07')&&p.lon>=w&&p.lon<=e&&p.lat>=s&&p.lat<=n);
  })){
    $('ocean-pair').hidden=false;
    $('ocean-pair').onclick=async()=>{
      const area=name=>areaGeometry(rectangle(...catalog.regions[name]));
      const period=monthPeriod('2023-07');
      const [a,b]=sites;
      resetDrawing();state.selection=null;
      await search({variable:'TEMP',area:area(a),snapshot:catalog.snapshot.revision,
        periods:[{...period,label:a+' · July 2023'},{...period,area:area(b),label:b+' · July 2023'}],
        depth_min:0,depth_max:500,bin_m:25,view:'compare'});

    };
  }
  updateMap();
  archiveTools(catalog,overview);
  const lookup=$('profile-search');
  lookup.disabled=false;
  lookup.onclick=()=>{document.body.classList.remove('map-focus');openLab(4);};
  document.addEventListener('keydown',event=>{
    if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'&&!document.querySelector('dialog[open]')){
      event.preventDefault();lookup.click();
    }
  });
  if(location.hash==='#search')lookup.click();
  const watch=$('watch-launch');
  watch.disabled=false;
  let module;
  const launchWatch=async name=>{
    try{
      module??=await import('./watch.js');
      module.openWatch({state,coast,api,setAnalysis,addMessage,setMobile,openExpedition,search,chat,lookup:()=>lookup.click()},name);
    }catch{alert('Research tools could not load. Check your connection.');}
  };
  watch.onclick=()=>launchWatch();
  $('start-research').disabled=false;
  $('start-research').onclick=()=>{$('story').close();launchWatch('Start here');};
  const section={'#watch':'OceanWatch','#upload':'Upload','#surface':'Surface','#start':'Start here','#projects':'Projects'}[location.hash];
  if(section)launchWatch(section);
  if(location.hash==='#bgc')openLab(3);
}
await boot();

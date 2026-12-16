const $=id=>document.getElementById(id);
const modal=$('ocean-watch'),body=$('ow-content'),status=$('ow-state');
const node=(kind,text='',cls='')=>Object.assign(document.createElement(kind),{textContent:text,className:cls});
const para=text=>node('p',text);
const title=text=>node('h2',text);
const panel=(...children)=>{const section=node('section','','ow-panel');section.append(...children);return section;};
const fmt=n=>Number(n.toFixed(4)).toString();
function button(text,fn,cls=''){
  const b=node('button',text,cls);
  b.type='button';
  b.onclick=async()=>{
    b.disabled=true;status.textContent='';
    try{await fn();}catch(e){status.textContent=e.message;status.scrollIntoView({block:'nearest'});}
    finally{b.disabled=false;}
  };
  return b;
}
function select(options,value){
  const input=node('select');
  for(const item of options)input.add(new Option(...(Array.isArray(item)?item:[item,item])));
  if(value!==undefined)input.value=value;
  return input;
}
function field(label,input){
  const l=node('label',label);l.append(input);return l;
}
function num(value,step=25){
  const i=node('input');i.type='number';i.value=value;i.step=step;return i;
}
function details(name,children){
  const d=node('details');d.append(node('summary',name),...children);return d;
}
const svg=(name,attrs)=>{
  const el=document.createElementNS('http://www.w3.org/2000/svg',name);
  for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
  return el;
};
let app,tab,task,selected,projectId,focusDemo=false;
function identity(){
  let key=localStorage.getItem('fc-research-key');
  if(!key){
    key=Array.from(crypto.getRandomValues(new Uint8Array(32)),v=>v.toString(16).padStart(2,'0')).join('');
    localStorage.setItem('fc-research-key',key);
  }
  return key;
}
async function request(path,data,method){
  const scoped=/^(projects|preferences|rules)(?:[/?]|$)/.test(path)&&path!=='rules/parse';
  if(scoped&&accountToken&&temporarySession)path+=(path.includes('?')?'&':'?')+'storage=temporary';
  const credentials=scoped?(accountToken?{Authorization:'Bearer '+accountToken}:{'x-research-key':identity()}):{};
  const r=await fetch('/api/v1/'+path,{redirect:'error',method:method||(data?'POST':'GET'),headers:{
    ...credentials,'content-type':'application/json'},body:data?JSON.stringify(data):undefined,signal:task.signal});
  const result=await r.json();
  if(!r.ok)throw Error(result.message||'Request failed');
  return result;
}
function graph(points,unit,click){
  const root=node('div','','ow-chart');
  if(!points.length){root.append(para('No matching observations.'));return root;}
  const canvas=svg('svg',{viewBox:'0 0 500 130',role:'group','aria-label':'Values through time, '+unit});
  const values=points.map(p=>p.value),times=points.map(p=>Date.parse(p.date));
  const min=Math.min(...values),max=Math.max(...values),start=Math.min(...times),end=Math.max(...times);
  root.append(node('small',fmt(min)+' to '+fmt(max)+' '+unit+' · '+new Date(start).toISOString().slice(0,7)+' – '+new Date(end).toISOString().slice(0,7)));
  points.forEach((p,i)=>{
    const x=12+476*(times[i]-start)/Math.max(1,end-start),y=115-96*(p.value-min)/(max-min||1);
    const dot=svg('circle',{cx:x,cy:y,r:p.target?7:4,fill:p.target?'#ffc16e':'#73efdb'});
    const label=(p.caption||p.date.slice(0,10))+' · '+fmt(p.value)+' '+unit;
    const t=svg('title',{});t.textContent=label;dot.append(t);
    if(click)interactive(dot,label,()=>click(p));
    canvas.append(dot);
  });
  root.append(canvas);return root;
}
function interactive(el,label,fn){
  el.setAttribute('role','button');el.setAttribute('aria-label',label);el.setAttribute('tabindex','0');
  el.onclick=fn;el.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();fn();}};
}
function map(events,choose){
  const root=node('div','','ow-chart');
  const view=svg('svg',{viewBox:'0 0 720 360',role:'group','aria-label':'Reported float positions'});
  const pos=([x,y])=>[360+x*2,180-y*2];
  for(const lat of [60,30,0,-30,-60])view.append(svg('path',{d:'M0 '+(180-lat*2)+'h720',stroke:'#33546b'}));
  for(const ring of app.coast)view.append(svg('polygon',{points:ring.map(p=>pos(p).join(',')).join(' '),fill:'#41637a'}));
  for(const e of events){
    const [x,y]=pos([e.lon,e.lat]);
    const mark=svg('circle',{cx:x,cy:y,r:6,fill:({review:'#ffc577',high:'#ff806f'})[e.band.status]||'#6ee8cd'});
    interactive(mark,e.measured.slice(0,10)+' WMO '+e.wmo+' '+e.band.status,()=>choose(e));view.append(mark);
  }
  root.append(view,node('small','Current page · amber review / coral high / teal other · Natural Earth'));
  return root;
}
function parameters(value){
  return select(Object.entries(app.state.catalog.variables).filter(([k])=>k!=='PRES').map(([k,v])=>[v.name+' · '+v.unit,k]),value);
}
function regions(value,custom=false){
  return select([...(custom?[['Current drawn area','custom']]:[['All regions','']]),...Object.keys(app.state.catalog.regions)],value);
}
function metrics(pairs){
  const row=node('div','','ow-metrics');
  for(const [key,val] of pairs){
    const item=node('small',key);item.prepend(node('strong',val));row.append(item);
  }
  return row;
}
function dashboard(health=false){
  const param=parameters(focusDemo?'TEMP':prefs.parameter||'TEMP'),area=regions(prefs.region||''),low=num(0),high=num(500);
  const preset=focusDemo;
  focusDemo=false;
  if(preset){area.value='Arabian Sea';low.value=475;high.value=500;}
  const severity=select([['Review + high','flags'],['High only','high'],['Review only','review'],['All observations','all']],health?'all':'flags');
  const controls=node('div','','ow-form'),results=node('div');
  let generation=0;
  async function refresh(offset=0){
    const seq=++generation;
    if(![low,high].every(x=>x.value!==''&&+x.value%25===0))throw Error('Depth edges use 25 m increments.');
    results.replaceChildren(para('Checking seasonal evidence…'));
    const q=new URLSearchParams({parameter:param.value,severity:severity.value,low:low.value,high:high.value,offset});
    if(area.value)q.set('region',area.value);
    const data=await request('watch?'+q);
    if(data.revision!==app.state.catalog.snapshot.revision)throw Error('The archive changed. Reload for the latest revision.');
    if(seq!==generation)return;selected=null;
    const unit=app.state.catalog.variables[data.parameter].unit;
    const list=node('div','','ow-list'),right=panel(),left=node('div'),grid=node('div','','ow-grid');
    let evidenceId=0;
    async function choose(event){
      const current=++evidenceId;selected=null;
      try{
        right.replaceChildren(para('Loading source profile…'));
        const url='watch/'+event.profile+'/'+event.parameter;
        const profile=await request(url+'?revision='+event.revision);
        if(current!==evidenceId)return;
        const band=select(profile.bands.map(b=>[b.low+'–'+b.high+' m · '+b.status,String(b.low)]),String(event.band.low));
        const detail=node('div');
        function inspect(){
          const b=profile.bands[band.selectedIndex];
          selected={revision:event.revision,profile:event.profile,parameter:event.parameter,low:b.low,high:b.high};
          const unit=profile.unit;
          const years=Object.entries(b.years);
          detail.replaceChildren(metrics([['Profile median',fmt(b.value)+' '+unit],['Readings in band',b.count],['Earlier years',years.length],['Floats',b.floats.length]]));
          if(b.score!==undefined){
            detail.append(para('Historical median '+fmt(b.baseline)+' · departure '+fmt(b.delta)+' '+unit+' · robust score '+fmt(b.score)+'.'),
              graph([...years.map(([year,value])=>({date:year+event.measured.slice(4,7)+'-01',caption:year+' · monthly matched median',value})),{date:event.measured,value:b.value,target:true}],unit),
              para('Orange is the target. Dropping one year at a time gives medians from '+b.sensitivity.map(fmt).join(' to ')+' '+unit+'. This range measures sensitivity, not a confidence interval.'),
              details('Matched historical profiles',b.contributors.map(p=>para(p.date.slice(0,10)+' · WMO '+p.wmo+' · '+fmt(p.value)+' '+unit+' · '+p.source))));
          }else detail.append(para('Insufficient baseline. At least five earlier years, three floats and measurable spread are required.'));
          const explanation=para('');
          detail.append(para('WMO '+event.wmo+' · '+event.source+' · '+event.revision),
            button('Investigate in Ocean X-Ray',async()=>{
              const day=event.measured.slice(0,10);
              const end=new Date(Date.parse(day)+86400000).toISOString().slice(0,10);
              const result=await request('search',{snapshot:event.revision,variable:event.parameter,profile_ids:[event.profile],
                periods:[{start:day,end_exclusive:end}],depth_min:b.low,depth_max:b.high});
              if(!result.counts.rows)throw Error('Selected sample is unavailable.');
              modal.close();app.setAnalysis(result);
              app.addMessage('OceanWatch · '+day+' · '+b.low+'–'+b.high+' m · '+b.status+'. Ask about this observation.','assistant',event.source);
              app.setMobile('ask');app.openExpedition(false,event.profile,false,b.low);
            },'action'),button('Explain evidence',async()=>{
              explanation.textContent='Checking verified evidence…';
              const x=await request(url+'/explain?revision='+event.revision+'&low='+b.low,{});
              explanation.textContent=x.provider+' · '+x.text;
            }),explanation,button('Save to a project',()=>show('Projects')));
          const adjacent=profile.bands.findIndex(v=>v.low===b.high);
          const others=Object.keys(profile.related||{}).filter(k=>profile.related[k].includes(b.low));
          if(adjacent!==-1||others.length)detail.append(node('h3','Suggested investigations'));
          if(adjacent!==-1)detail.append(button('Inspect the next 25 m',()=>{band.selectedIndex=adjacent;inspect();}));
          for(const code of others)detail.append(button('Same depth · '+app.state.catalog.variables[code].name,
            ()=>choose({...event,parameter:code,band:b})));
        }
        right.replaceChildren(node('h3',app.state.catalog.variables[profile.parameter].name+' · '+event.measured.slice(0,10)),
          para('Measured '+event.measured.slice(0,16).replace('T',' ')+' UTC · cycle '+profile.cycle+' · '+profile.scheme),
          para('First indexed '+event.received.slice(0,10)+' · '+event.arrival+' · '+event.lat.toFixed(3)+'°, '+event.lon.toFixed(3)+'°'),
          field('Depth band',band),detail);
        band.onchange=inspect;inspect();
      }catch(e){right.replaceChildren(para(e.message));}
    }
    for(const event of data.events)list.append(button(event.measured.slice(0,16).replace("T"," ")+" UTC"+' · '+event.wmo+' · '+event.band.low+' m · '+event.band.status,()=>choose(event)));
    left.append(map(data.events,choose),node('h3','Profile timeline · '+data.total+' profiles'),list);
    if(offset)left.append(button('Previous',()=>refresh(offset-50)));
    if(data.total>offset+50)left.append(button('Next',()=>refresh(offset+50)));
    const target=preset&&offset===0?data.events.find(e=>e.wmo==='2902269'&&e.measured.startsWith('2019-07-22')):null;
    if(data.events.length)choose(target||data.events[0]);
    else right.append(para('No results for this filter. A missing baseline is not evidence of normal conditions.'),button('View all observations',()=>{severity.value='all';return refresh();}));
    grid.append(left,right);
    const monitoring=metrics([['Profiles in range',data.profiles],['Bands assessed',data.assessed],['Bands flagged · all severities',data.flagged],['Active floats · 30 days, global',data.active30]]);
    results.replaceChildren(monitoring,
      para('Latest archive measurement '+data.latest.slice(0,10)+' · published '+data.published.slice(0,10)+' UTC'),
      para('In this window, the last update added '+data.newly_received+' profiles. '+data.recent_arrivals+' were measured within 30 days of publication. '+data.new_flags+' newly indexed bands were flagged for review.'));
    if(health){
      const s=app.state.catalog.snapshot,info=app.state.catalog.sync;
      results.append(node('h3','Monthly sample medians · '+param.selectedOptions[0].text),
        graph(data.monthly.map(p=>({value:p.value,date:p.month+'-01'})),unit),
        details('Monthly values and profile counts',data.monthly.map(m=>para(m.month+' · '+fmt(m.value)+' '+unit+' · '+m.n+' profiles'))),
        para('Median across profiles of each profile’s occupied band medians. Changes in sampling can change the curve. No global health score or fitted trend.'),
        metrics([['Indexed floats',s.floats],['Profiles',s.profiles],['Measurements',s.measurements]]),
        para('Latest measurement '+data.latest+' · snapshot published '+data.published+' · '+data.revision),
        para('Sync '+(info.state||'unreported')+' · attempted '+(info.started||'unknown')+' · succeeded '+(info.last_success||'unknown')),
        details('Regional coverage · overlapping windows',Object.entries(data.coverage).map(([k,v])=>para(k+' · '+v.profiles+' profiles · '+v.floats+' floats'))),
        details('Profiles with usable data to 500 m',Object.entries(app.state.catalog.variables).map(([k,v])=>para(v.name+' · '+(s.variables[k]||0)))),
        para(s.selection+' · Argo GDAC · DOI 10.17882/42182'));
    }
    results.append(details('Method and limitations',[para('Strict QC 1. Each band includes its lower edge and excludes the upper edge. References come from the same month within 150 km in earlier years. Use the median of yearly profile medians and divide departure by 1.4826 × median absolute deviation. Review starts at |score| 3.5, high at 5. One row per profile shows the strongest match. Multiple tests are uncorrected. No causal or event diagnosis.')]),grid);
  }
  controls.append(field('Parameter',param),field('Region',area),field('From (m)',low),field('To (m)',high),field('Show',severity),button('Apply',()=>refresh(),'action'));
  body.append(title(health?'Ocean health & coverage':'Seasonal departures'),controls,results);
  return refresh();
}
async function rulePage(){
  const message=node('textarea');
  message.value='Notify me whenever the temperature between 50 and 100 metres in the Arabian Sea exceeds its seasonal baseline by 2°C.';
  const parameter=parameters(prefs.parameter||'TEMP'),region=regions(prefs.region||'Arabian Sea',true),low=num(50),high=num(100);
  const metric=select([['Absolute value','value'],['Seasonal departure','delta'],['Robust score','score']],'delta');
  const direction=select(['above','below']),threshold=num(2,'any'),frequency=select(['hourly','daily','weekly'],'daily');
  const severity=select(['info','review','high'],'review'),channel=select(accountToken?['in-app']:['in-app','email','telegram']);
  const form=node('div','','ow-form'),inputs={parameter,region,low,high,metric,direction,threshold,frequency,severity,channel};
  let edit=null,boundary,paused=false;
  const save=button('Create rule',async()=>{
    if([low,high,threshold].some(x=>x.value===''||!x.validity.valid))throw Error('Enter a threshold and valid depth edges in 25 m steps.');
    const data=Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,v.value]));
    if(region.value==='custom'){
      data.region=null;data.boundary=boundary||app.state.active?.filters.area;
      if(!data.boundary)throw Error('Draw an area first.');
    }
    data.paused=paused;
    await request('rules'+(edit?'?id='+edit:''),data);
    await show('Alerts');
  },'action');
  function fill(r){
    edit=r.id;boundary=r.boundary;paused=r.paused;
    for(const [key,input] of Object.entries(inputs))input.value=r[key]??'custom';
    save.textContent=edit?'Save changes':'Create rule';
    modal.scrollTop=0;
  }
  for(const [k,input] of Object.entries(inputs))form.append(field(({low:'From (m)',high:'To (m)',frequency:'Cooldown'})[k]||k[0].toUpperCase()+k.slice(1),input));
  const response=await request('rules');
  body.append(title('Research alerts'),temporarySession?
    para('Temporary account rules reset on redeploy. Scheduled monitoring needs account storage.'):accountToken?
    para('Your account inbox updates after the archive refresh. Cooldown limits repeats and does not set the refresh schedule.'):
    panel(para('Guest rules are temporary. Sign in from Projects for scheduled monitoring across devices.'),button('Open Projects',()=>show('Projects'))),field('Describe a rule',message),button('Preview rule',async()=>fill(await request('rules/parse',{message:message.value}))),
    form,para('Applies to each full 25 m band. Thresholds use the parameter unit or a signed robust score. Match newly indexed profiles measured in the last 30 days.'),save,
    node('h3',accountToken?'My monitoring rules':'Saved rules · guest'));
  for(const r of response.rules){
    const {id,...rule}=r;
    body.append(panel(para([r.region||'Custom area',r.parameter,r.low+'–'+r.high+' m',r.metric,r.direction,r.threshold,r.frequency,r.channel,r.severity].join(' · ')),
      button('Edit',()=>fill(r)),button(r.paused?'Resume':'Pause',async()=>{
        await request('rules?id='+id,{...rule,paused:!rule.paused});await show('Alerts');
      }),button('Delete',async()=>{if(confirm('Delete this monitoring rule?')){await request('rules/'+id,null,'DELETE');await show('Alerts');}})));
  }
  body.append(node('h3','Inbox · '+response.history.length+' recent notifications'));
  for(const r of response.history){
    const e=r.event,b=e.bands[0];
    body.append(panel(para(r.rule.severity+' · '+e.measured.slice(0,10)+' · '+e.parameter+' '+fmt(b.value)+' '+e.unit+' · WMO '+e.wmo),
      para('Received '+e.received.slice(0,10)+' · '+e.source+' · '+b.low+'–'+b.high+' m · '+r.delivery+' · '+new Date(r.created*1000).toLocaleString())));
  }
}

const pages={'OceanWatch':()=>dashboard(),'Health':()=>dashboard(true),'Alerts':rulePage};
async function show(name){
  task?.abort();task=new AbortController();const running=task;
  $('ow-account').textContent=accountToken?'My account':'Guest · Projects';
  $('ow-account').onclick=()=>show('Projects');
  $('ow-docs').dataset.docs=({'OceanWatch':'watch','Start here':'start'})[name]||name.toLowerCase();
  tab=name;body.replaceChildren();modal.scrollTop=0;status.textContent='Reading the archive…';
  $('ow-tabs').replaceChildren(...Object.keys(pages).map(key=>{
    const b=button(key,()=>show(key));b.setAttribute('aria-pressed',String(key===name));return b;
  }));
  try{await pages[name]();if(task===running)status.textContent='';}
  catch(e){if(!running.signal.aborted)status.textContent=e.message;}
}
export function openWatch(context,initial='OceanWatch'){
  app=context;modal.showModal();
  $('ow-close').onclick=()=>modal.close();
  modal.onclose=()=>task?.abort();
  show(initial);
}

function link(label,url){
  const a=node('a',label);a.href=url;a.target='_blank';a.rel='noopener';return a;
}
function download(name,data){
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
  a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}
function investigate(){
  const objective=node('textarea'),progress=node('div');
  objective.value='Investigate whether the Arabian Sea has experienced unusual subsurface warming';
  const run=button('Run investigation',async()=>{
    const running=task;
    progress.replaceChildren(para('1. Checking the question and selected dates…'));
    const context=app.state.active.filters;
    const result=await request('investigate',{objective:objective.value,context});
    if(running.signal.aborted)return;
    const a=result.analysis;
    const path='/api/v1/analyses/'+a.id+'/export?format=';
    const img=node('img');img.alt='Profile medians by depth';img.src=path+'png';img.style.width='100%';
    const grid=node('div','','ow-grid');
    grid.append(panel(...result.steps.map(s=>para('✓ '+s)),node('h3',result.finding),
      para(result.eligible+' bands assessed · '+result.flags+' review flags on the latest selected profile.'),
      para(result.limitations),para('Suggested check · '+result.suggestion),
      button('View in workspace',()=>{modal.close();app.setAnalysis(a);app.setMobile('results');},'action'),
      button('Save to project',()=>{app.setAnalysis(a);return show('Projects');})),
      panel(img,link('Research PDF',path+'pdf'),para('Archive '+a.snapshot.revision+' · '+a.sources.length+' source files'),
        link('Reproducible recipe',path+'recipe'),details('Verified filters',[node('pre',JSON.stringify(a.filters,null,2))])));
    progress.replaceChildren(grid);
  },'action');
  body.append(title('Research investigation'),para('One validated query, a historical screen and an export. Unspecified dates and geography follow the active filters. Subsurface starts at 25 m by default.'),
    para(app.state.active.groups.map(g=>g.label).join(' / ')),field('Question',objective),run,button('Cancel',()=>{
      task.abort();task=new AbortController();progress.replaceChildren(para('Stopped waiting for this investigation.'));
    }),progress);
}
async function projects(){
  body.append(title('Private research projects'));
  const account=node('div');
  body.append(account);
  if(accountToken){
    account.append(button('Sign out of account',signOut));
    if(temporarySession){
      account.prepend(para('Temporary account session · Export before leaving. Projects and rules can reset on redeploy and will not transfer to cloud storage.'));
    }else{
      applyPreferences(await request('preferences'));
      account.prepend(personalSettings());
    }
  }else{
    account.append(para('Guest mode · You can use every research tool without signing in. Export your projects before leaving. Guest data can reset on redeploy.'));
    const slot=para('Checking account availability…');
    account.append(slot);
    accountTools().then(el=>slot.replaceWith(el)).catch(()=>slot.textContent='Account service unavailable. Guest projects still work.');
  }
  const projects=await request('projects'),newTitle=node('input'),token=node('input'),entries=node('div');
  newTitle.maxLength=96;token.maxLength=64;
  newTitle.placeholder='Project title';token.placeholder='One-time invitation';
  const choose=select(projects.map(p=>[p.title,p.id]),projectId||projects[0]?.id);
  if(choose.selectedIndex===-1&&projects.length)choose.selectedIndex=0;
  const actions=node('div','','ow-form');
  body.append(actions);
  actions.append(
    field('New project',newTitle),button('Create',async()=>{
      if(!newTitle.value.trim())throw Error('Give your project a title.');
      projectId=(await request('projects',{title:newTitle.value.trim()})).id;await show('Projects');
    },'action'),field('Invitation',token),button('Accept invitation',async()=>{
      projectId=(await request('projects/join',{token:token.value.trim()})).id;await show('Projects');
    }));
  body.append(para(accountToken?'Use a code from another signed-in researcher.':'Guest invitations work between guest browsers. Clearing site storage removes access.'));
  if(!projects.length)return;
  body.append(field('Project',choose),entries);
  async function load(){
    projectId=choose.value;
    const id=choose.value,path='projects/'+id;
    entries.replaceChildren(para('Opening project…'));
    const record=await request(path);
    if(id!==choose.value)return;
    entries.replaceChildren(node('h3',record.title+' · '+record.role));
    if(record.role==='owner'){
      const role=select(['viewer','editor']),answer=node('input');answer.readOnly=true;
      entries.append(details('Manage access',[field('Access for 30 days',role),button('Create one-time invitation',async()=>{
        answer.value=(await request(path+'/invite?role='+role.value,{})).token;answer.select();
      }),field('Private code · expires in 24 h',answer),button('Revoke all access',async()=>{
        if(confirm('Revoke every collaborator and unused invitation?')){await request(path+'/members',null,'DELETE');await load();}
      })]));
    }
    if(record.role!=='viewer'){
      const note=node('textarea'),transcript=node('input'),bookmark=node('input');
      transcript.type=bookmark.type='checkbox';bookmark.checked=!!selected;bookmark.disabled=!selected;
      entries.append(field('Note about the current map and chart',note),field('Include conversation',transcript),
        field(selected?'Include selected watch band · '+selected.low+' m':'No watch selection',bookmark),
        button('Save current investigation',async()=>{
          await request(path,{note:note.value,conversation:transcript.checked?$('messages').innerText.slice(0,8000):'',
            view:app.state.tab,analysis_id:app.state.active?.id,bookmark:bookmark.checked?selected:null});
          await load();
        },'action'));
    }
    entries.append(button('Export project JSON',()=>download('research-project.json',record)));
    if(record.role==='owner')entries.append(button('Delete project',async()=>{
      if(!confirm('Permanently delete this project, all entries and shared access?'))return;
      await request(path,null,'DELETE');projectId=null;await show('Projects');
    }));
    for(const item of record.entries){
      const row=panel(node('h3',item.note||item.view),para(new Date(item.created*1000).toLocaleString()+' · '+(item.revision||'')));
      if(item.conversation)row.append(details('Conversation',[node('pre',item.conversation)]));
      const changed=item.revision&&item.revision!==app.state.catalog.snapshot.revision;
      if(changed)row.append(para('The archive has changed. Running these filters again can produce different results.'));
      if(item.recipe)row.append(button(changed?'Run filters on latest archive':'Reopen saved filters',async()=>{
        const a=await request('search',{...item.recipe,snapshot:app.state.catalog.snapshot.revision});modal.close();app.setAnalysis(a);
        const target=Array.from(document.querySelectorAll('#tabs button')).find(b=>b.dataset.tab===item.view);
        if(target)target.click();$('fit').click();
      }));
      if(item.bookmark)row.append(button(changed?'Find bookmarked profile in latest archive':'Reopen bookmarked depth',async()=>{
        const b=item.bookmark;
        const profile=await request('watch/'+encodeURIComponent(b.profile)+'/'+encodeURIComponent(b.parameter)+'?revision='+encodeURIComponent(app.state.catalog.snapshot.revision));
        if(!profile.bands.some(band=>band.low===b.low&&band.high===b.high))throw Error('This depth is unavailable in the active archive.');
        const day=profile.measured.slice(0,10);
        const result=await request('search',{profile_ids:[profile.profile],snapshot:profile.revision,variable:profile.parameter,depth_min:b.low,depth_max:b.high,
          periods:[{start:day,end_exclusive:new Date(Date.parse(day)+86400000).toISOString().slice(0,10)}]});
        modal.close();app.setAnalysis(result);app.openExpedition(false,b.profile,false,b.low);
      }));
      entries.append(row);
    }
  }
  choose.onchange=()=>load().catch(e=>status.textContent=e.message);
  await load();
}
async function events(){
  const year=2019;
  body.append(title('El Niño · 2019 advisory window'),
    para('NOAA announced El Niño conditions in February and a return to neutral in August. Explore nearby calendar windows in the Arabian Sea. These dates refer to announcements. Argo samples here cannot attribute local changes to Pacific conditions.'),
    link('NOAA · February 2019','https://www.climate.gov/news-features/blogs/enso/february-2019-enso-update-el-ni%C3%B1o-conditions-are-here'),
    document.createTextNode(' / '),link('NOAA · August 2019','https://www.climate.gov/news-features/blogs/enso/august-2019-el-ni%C3%B1o-update-stick-fork-it'));
  const row=node('div');
  for(const [label,start,end] of [['Before','2018-08','2019-02'],['During','2019-02','2019-08'],['After','2019-08','2020-02']]){
    row.append(button(label+' · '+start,async()=>{
      const [w,s,e,n]=app.state.catalog.regions['Arabian Sea'];
      const a=await request('search',{variable:'TEMP',view:'time',area:{type:'Polygon',coordinates:[[[w,s],[e,s],[e,n],[w,n],[w,s]]]},
        periods:[{start:start+'-01',end_exclusive:end+'-01'}]});
      modal.close();app.setAnalysis(a);app.setMobile('results');
    }));
  }
  body.append(row,node('h3','NOAA OISST and Argo · matching days in '+year),
    para('OISST is a daily 0.25° satellite and in-water analysis of surface temperature. Argo values below are individual in situ readings at a derived depth. Differences in position, time and depth limit comparisons.'),
    link('NOAA OISST 2.1 metadata and terms','https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21Agg_LonPM180.html'));
  const cached=await app.api('/assets/noaa.json');
  const matches=app.state.points.filter(p=>cached[p.id]?.sst?.date===p.time.slice(0,10));
  if(!matches.length)body.append(para('No collocated reference records in the active archive.'));
  for(const p of matches){
    const s=cached[p.id].sst;
    body.append(button(p.time.slice(0,10)+' · surface '+s.value+' °C · inspect profile',async()=>{
      const a=await request('search',{variable:'TEMP',profile_ids:[p.id],periods:[{start:s.date,end_exclusive:new Date(Date.parse(s.date)+86400000).toISOString().slice(0,10)}]});
      modal.close();app.setAnalysis(a);app.openExpedition(false,p.id);
    }));
  }
}
function demonstration(){
  body.append(title('Historical demonstration'),para('Results depend on the current archive. This is an archival investigation of the Arabian Sea in 2019. No real-time alert is implied.'));
  if(!app.state.points.some(p=>p.id==='4bd3aa2e852b558878d0e890')){
    body.append(para('This archive differs from the verified pilot. Use the archived PDF and recipe, or load the pilot locally.'));return;
  }
  const steps=[
    ['Explore the world',()=>{modal.close();$('world-view').click();}],
    ['Compare February and July 2019',()=>{modal.close();app.setMobile('ask');return app.chat(app.state.catalog.prompts[0]);}],
    ['Inspect the active profile',()=>{modal.close();app.openExpedition(false);}],
    ['Check OceanWatch · July 22, 475–500 m',()=>{focusDemo=true;return show('OceanWatch');}],
    ['Preview a seasonal rule',()=>show('Alerts')],
    ['Investigate February vs July at subsurface depths',async()=>{
      const f=app.state.catalog.default;
      const study=await request('search',f);
      app.setAnalysis(study);await show('Investigate');
    }],
    ['Check methods and source records',()=>{modal.close();$('sources-top').click();}],
    ['Generate the research PDF',()=>{modal.close();app.openExpedition(true);}]
  ];
  steps.forEach(([label,fn],i)=>body.append(panel(button((i+1)+'  ·  '+label,fn))));
}
Object.assign(pages,{Projects:projects,Investigate:investigate,Events:events,Demo:demonstration});

let accountToken='',prefs={},guestLanguage='',temporarySession=false;
function applyPreferences(saved){
  prefs=saved;
  if(saved.language){
    $('language').value=saved.language;
    $('language').onchange();
  }
}
function personalSettings(){
  const name=node('input'),language=$('language').cloneNode(true);
  name.maxLength=60;name.value=prefs.name;name.placeholder='Optional';
  language.removeAttribute('id');language.removeAttribute('aria-label');language.value=prefs.language;
  const region=regions(prefs.region),param=parameters(prefs.parameter),form=node('div','','ow-form');
  const saved=para('');saved.setAttribute('role','status');
  const heading=node('h3',prefs.name?'Welcome, '+prefs.name:'Your research account');
  form.append(field('Display name',name),field('Question language',language),field('OceanWatch region',region),
    field('Measurement',param),button('Save defaults',async()=>{
      const result=await request('preferences',{name:name.value.trim(),language:language.value,region:region.value,parameter:param.value});
      applyPreferences(result);
      heading.textContent=prefs.name?'Welcome, '+prefs.name:'Your research account';
      saved.textContent='Saved. OceanWatch and Health will open with your defaults.';
    },'action'));
  return panel(heading,para('Projects, preferences and monitoring rules follow your account. Reloading ends this tab’s session.'),
    details('Personalize your workspace',[form,saved]),button('My monitoring rules',()=>show('Alerts')));
}
async function accountTools(){
  const config=await request('account');
  if(!config.url)return para('Guest access only on this installation. Keep your browser key and export your findings.');
  if(config.ready&&tab==='Projects'&&!accountToken)$('ow-account').textContent='Guest · Sign in';
  if(!config.ready&&!config.temporary)return para('Account storage is unavailable. You can continue as a guest.');
  const email=node('input'),password=node('input'),message=para('');
  email.type='email';password.type='password';
  email.autocomplete='email';password.autocomplete='current-password';
  message.setAttribute('role','status');
  async function authorize(signup){
    if(!email.value||!email.validity.valid||!password.value)throw Error('Enter your email and password.');
    const endpoint=signup?'signup':'token?grant_type=password';
    message.textContent='Contacting Supabase…';
    try{
      const r=await fetch(config.url+'/auth/v1/'+endpoint,{
        method:'POST',headers:{apikey:config.key,'Content-Type':'application/json'},
        body:JSON.stringify({email:email.value.trim(),password:password.value}),signal:task.signal,redirect:'error'
      });
      const data=await r.json();
      if(!r.ok){message.textContent='Unable to sign in. Check email confirmation, password or account settings.';return;}
      if(!data.access_token){message.textContent='Check your inbox for a confirmation link, then sign in.';return;}
      if(task.signal.aborted||!message.isConnected)return;
      guestLanguage=$('language').value;
      temporarySession=!!config.temporary;
      accountToken=data.access_token;
      projectId=null;await show('Projects');
    }finally{password.value='';}
  }
  const form=node('div','','ow-form');
  form.append(field('Email',email),field('Password',password),button('Sign in',()=>authorize(false),'action'),
    button('Create account',()=>authorize(true)));
  const box=details(config.temporary?'Sign in · temporary storage':'Sign in or create an account',[para(config.temporary?
    'Cloud storage is pending activation. Signed-in work can reset on redeploy. Export before leaving. Scheduled alerts are unavailable.':
    'Save projects and monitor new readings across devices. Guest work stays separate. Supabase handles passwords. Confirm your email before signing in.'),form,message]);
  box.classList.add('ow-panel');
  return box;
}
async function signOut(){
  const token=accountToken;
  accountToken='';temporarySession=false;projectId=null;selected=null;
  applyPreferences({language:guestLanguage});prefs={};
  body.replaceChildren();
  try{
    const c=await request('account');
    const response=await fetch(c.url+'/auth/v1/logout?scope=local',{method:'POST',
      headers:{apikey:c.key,Authorization:'Bearer '+token},redirect:'error',signal:AbortSignal.timeout(6000)});
    if(!response.ok)throw Error();
  }catch{
    await show('Projects');status.textContent='Signed out here. Remote session revocation could not be confirmed.';return;
  }
  await show('Projects');
}

async function surface(){
  const depth=select([0,25,50,100,200,500].map(n=>[n+' m',String(n)]),'100');
  const results=node('div','','ow-pairs');
  body.append(title('From the surface to depth'),para('Compare a daily NOAA OISST 0.25° grid cell with a same-day Argo reading within 25 km. OISST blends satellite and in-water observations. The difference also reflects time and location.'),
    field('Target depth',depth),para('Historical pairs only · nearest QC 1 level within 10 m or 5% of the target, whichever is larger.'),
    link('NOAA OISST 2.1 data and methods','https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21Agg_LonPM180.html'),results);
  let seq=0;
  async function refresh(){
    const id=++seq,snapshot=app.state.catalog.snapshot.revision;
    results.replaceChildren(para('Matching profiles…'));
    const data=await request('surface-pairs?depth='+depth.value+'&snapshot='+encodeURIComponent(snapshot));
    if(id!==seq)return;
    results.replaceChildren();
    if(!data.pairs.length)results.append(para('No matching historical pairs for this depth.'));
    for(const p of data.pairs){
      const s=p.grid;
      results.append(panel(node('h3',s.date+' · float '+p.wmo),
        metrics([['Surface °C',s.value.toFixed(2)],[p.depth.toFixed(1)+' m · °C',p.argo.toFixed(2)],['Argo − surface °C',(p.difference>0?'+':'')+p.difference.toFixed(2)]]),
        para('Grid centre '+s.lat+'°, '+s.lon+'° · '+p.distance_km.toFixed(1)+' km from float'),
        details('Source file',[para(p.file)]),button('Dive to '+p.depth.toFixed(1)+' m',async()=>{
          const a=await request('search',{snapshot,variable:'TEMP',profile_ids:[p.id],depth_max:550,
            periods:[{start:s.date,end_exclusive:new Date(Date.parse(s.date)+86400000).toISOString().slice(0,10)}]});
          modal.close();app.setAnalysis(a);app.openExpedition(false,p.id,false,p.depth);
        })));
    }
  }
  depth.onchange=()=>refresh().catch(e=>results.replaceChildren(para(e.message)));
  await refresh();
}

function upload(){
  const input=node('input'),out=node('div');
  input.type='file';input.accept='.csv,text/csv';
  input.onchange=()=>out.replaceChildren();
  const vars=app.state.catalog.variables;
  body.append(title('Inspect a CSV profile'),para('Send one UTF-8 profile to this server for an in-memory summary. It stays separate from Argo, OceanWatch and AI. Remove sensitive fields before sending.'),
    details('Format and supported units',[node('pre','depth_m,variable,value,unit,qc'),
      para('Use one measurement per row. If supplied, QC flags must be 1. For BGC, supplied modes must be A or D and value_field must be adjusted. Without flags the readings are unverified.'),
      ...Object.entries(vars).map(([k,v])=>para(k+' · '+v.name+' · '+v.unit))]),
    field('Choose CSV · up to 130 KB and 3,000 rows',input),button('Inspect profile',async()=>{
      const f=input.files[0];out.replaceChildren();
      if(!f||f.size>130000||!f.name.toLowerCase().endsWith('.csv'))throw Error('Choose a CSV up to 130 KB.');
      const csv_text=new TextDecoder('utf-8',{fatal:true}).decode(await f.arrayBuffer());
      const data=await request('inspect-csv',{csv_text});
      if(input.files[0]!==f)return;
      out.append(para('Unverified upload · '+data.accepted+' rows included · '+data.excluded+' excluded'));
      for(const g of data.groups){
        const samples=g.samples,values=samples.map(r=>r[1]),lo=Math.min(...values),hi=Math.max(...values);
        const root=node('div','','ow-chart'),max=samples.at(-1)[0];
        const chart=svg('svg',{viewBox:'0 0 500 180',role:'img','aria-label':vars[g.code].name+' by depth, increasing downwards'});
        for(const [d,v] of samples){
          const dot=svg('circle',{cx:10+480*(v-lo)/(hi-lo||1),cy:8+164*d/(max||1),r:3,fill:'#73efdb'});
          const label=svg('title',{});label.textContent=fmt(d)+' m · '+fmt(v)+' '+g.unit;dot.append(label);chart.append(dot);
        }
        root.append(node('small',fmt(lo)+' → '+fmt(hi)+' '+g.unit+' · depth 0 ↓ '+fmt(max)+' m'),chart);
        out.append(panel(node('h3',vars[g.code].name+' · '+samples.length+' readings'),para('Median of rows '+fmt(g.median)+' '+g.unit),root,
          details('Depth and value',[node('pre',samples.map(([d,v])=>d+' m   '+v+' '+g.unit).join('\n'))])));
      }
    },'action'),out);
}
function start(){
  body.append(title('Choose a starting point'),para('Each profile is a float’s measurements at one place and time. Start with a measured profile or explore a seasonal comparison.'));
  const grid=node('div','','ow-pairs');
  for(const [name,description,fn] of [
    ['Find a measurement','Search by float, region or parameter. Try “oxygen” to see only profiles with usable readings.',()=>{modal.close();app.lookup();}],
    ['Compare ocean layers','Match historical surface temperatures with readings below the surface.',()=>show('Surface')],
    ['Explore OceanWatch','Check how individual profiles compare with earlier years in the same month.',()=>show('OceanWatch')],
    ['Save a project','Keep notes and charts as a guest or sign in to return on another device.',()=>show('Projects')],
    ['Take the guided tour','Follow a 2019 Arabian Sea investigation through to the research report.',()=>show('Demo')]
  ])grid.append(panel(button(name,fn,'action'),para(description)));
  body.append(grid);
}
Object.assign(pages,{Surface:surface,Upload:upload,'Start here':start});

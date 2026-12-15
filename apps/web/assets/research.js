import {svg} from './map.js?v=8';
import {fmt} from './charts.js?v=7';

const coreSource='https://publications.iodp.org/proceedings/355/103/355_103.html';
const layers=[
  [0,121.36,'Fossil-rich ooze','Tiny fossil shells form much of this soft mud. Clay, silt and sand occur between the fossil-rich beds.','#abd0ba'],
  [121.36,361.49,'Sand, silt and clay','Sand becomes common here. Finer layers include clay containing microscopic fossils. Grain size varies through this interval.','#e6b578'],
  [361.49,419.38,'Claystone and chalk','Some sediment has hardened into rock. The recovered material includes sandstone, claystone and chalk made from microscopic fossils.','#c2b5eb']
];
const metrics=[
  ['TEMP','Temperature','°C','How warm the water was at this depth.'],
  ['PSAL','Practical salinity','PSS-78','A conductivity-based measure of saltiness. Higher values mean saltier water. This scale is dimensionless.'],
  ['PRES','Sea pressure','dbar','The weight of water above the sensor produces pressure. Depth is calculated from pressure and latitude.'],
  ['DOXY','Dissolved oxygen','','Oxygen in the water that marine organisms can use.'],
  ['NITRATE','Nitrate','','A dissolved nutrient.'],
  ['PH_IN_SITU_TOTAL','pH','','In situ total scale.'],
  ['BBP700','Backscatter','','Particle scattering at 700 nm.'],
  ['CHLA','Chlorophyll-a','','A pigment that helps phytoplankton absorb light.']
];
function el(tag,text='',cls=''){
  const node=document.createElement(tag);
  node.className=cls;node.textContent=text;return node;
}
function button(text,action){
  const b=el('button',text);b.type='button';b.onclick=action;return b;
}
function source(text,url){
  const a=el('a',text+' ↗');a.href=url;a.target='_blank';a.rel='noopener';return a;
}
function label(x,y,text,anchor='start',fill='#accad7'){
  return svg('text',{x,y,fill,'text-anchor':anchor,'font-size':12},text);
}
function coreView(){
  const panel=el('div','','lab-grid');
  const chart=svg('svg',{viewBox:'0 0 410 320',role:'img','aria-label':'Sediment intervals in metres below the seabed in Hole U1456A'});
  const detail=el('div','','lab-detail'),choices=el('div','','lab-options');
  const y=m=>48+m*.59;
  chart.append(label(16,19,'Below seabed (m)'),label(395,19,'Hole U1456A','end'));
  const groups=[];
  function select(i){
    const [top,bottom,title,description]=layers[i];
    groups.forEach((g,j)=>{
      g.setAttribute('opacity',i===j?1:.53);
      choices.children[j].setAttribute('aria-pressed',String(i===j));
    });
    detail.replaceChildren(el('small','ARABIAN SEA   /   IODP EXPEDITION 355'),el('h3',title),
      el('strong',top+'–'+bottom+' m below the seabed'),el('p',description),choices,
      el('p','This drill site in the Laxmi Basin is a separate case study. The layers apply only to this hole. Colors and textures illustrate the reported materials.'),
      source('Site report · Lithostratigraphy',coreSource));
  }
  layers.forEach(([top,bottom,title,,color],i)=>{
    const a=y(top),b=y(bottom),g=svg('g',{cursor:'pointer'});
    const shape=(points,fill)=>svg('polygon',{points,fill});
    g.append(shape(`99,${a} 236,${a} 236,${b} 99,${b}`,color),
      shape(`236,${a} 283,${a-15} 283,${b-15} 236,${b}`,color),
      shape(`236,${a} 283,${a-15} 283,${b-15} 236,${b}`,'#02132555'));
    if(!i)g.append(shape('99,48 146,33 283,33 236,48','#d4e8d9'));
    for(let j=0;j<(b-a)*.95;j++){
      const x=104+j*53%128,yy=a+3+(j*31%(b-a-6));
      g.append(svg('ellipse',{cx:x,cy:yy,rx:[2,1,4][i],ry:1,fill:'#213b4259'}));
    }
    g.onclick=()=>select(i);
    g.append(label(296,(a+b)/2,'Unit '+['I','II','III'][i],'start',color));
    chart.append(g,label(85,a+4,top,'end'));
    groups.push(g);choices.append(button('Unit '+['I','II','III'][i],()=>select(i)));
  });
  chart.append(label(85,y(419.38)+4,'419.38','end'));
  select(0);panel.append(chart,detail);return panel;
}

// One sample requires the same source level and accepted pressure within a single cast.
export function waterLevels(rows,filters){
  const levels=new Map();
  for(const r of rows){
    if(r.depth_m<filters.depth_min||r.depth_m>filters.depth_max)continue;
    const id=JSON.stringify([r.profile_id,r.level,r.pressure_dbar]);
    if(!levels.has(id))levels.set(id,{depth:r.depth_m,level:r.level,pressure:r.pressure_dbar});
    levels.get(id)[r.variable]=r;
  }
  return [...levels.values()].sort((a,b)=>a.depth-b.depth);
}
function plot(levels,ts,select,parameter){
  const chart=svg('svg',{viewBox:'0 0 520 290',role:'img','aria-label':ts?'Temperature against salinity, colored by depth':'Water temperature and salinity at measured levels'});
  const lo=levels[0].depth,hi=levels.at(-1).depth;
  const dy=d=>48+206*(d-lo)/(hi-lo||1);

  const extent=key=>{
    const data=levels.filter(l=>l[key]).map(l=>l[key].value);
    if(!data.length)return null;
    const min=Math.min(...data),max=Math.max(...data),pad=(max-min)*.06||.1;
    return [min-pad,max+pad];
  };
  const t=extent('TEMP'),s=extent('PSAL');
  const marks=[];
  function axis(range,left,width,title,color){
    chart.append(label(left,17,title,'start',color));
    if(!range){chart.append(label(left,150,'No samples'));return;}
    for(let j=0;j<=2;j++){
      const x=left+width*j/2;
      chart.append(label(x,36,fmt(range[0]+(range[1]-range[0])*j/2,title.startsWith('Backscatter')?6:3),'middle'),
        svg('line',{x1:x,x2:x,y1:48,y2:254,stroke:'#284454'}));
    }
    return v=>left+width*(v-range[0])/(range[1]-range[0]);
  }
  const key=ts?null:bgc.find(([code])=>code===parameter&&levels.some(l=>l[code]))?.[0];
  const measure=key&&levels.find(l=>l[key])[key];
  const bx=key&&axis(extent(key),80,403,parameterName(key)+' · '+measure.unit,'#66e1ca');
  if(key)chart.setAttribute('aria-label',parameterName(key)+' by measured level');
  const tx=ts||key?null:axis(t,80,167,'Temperature · °C','#ffb581');
  const sx=key?null:axis(s,ts?80:320,ts?403:163,'Practical salinity · PSS-78','#66e1ca');
  for(let i=0;i<=(hi===lo&&!ts?0:4);i++){
    const y=48+206*i/4;
    chart.append(label(50,y+4,fmt(ts?t[1]-(t[1]-t[0])*i/4:lo+(hi-lo)*i/4,1),'end'),
      svg('line',{x1:56,x2:500,y1:y,y2:y,stroke:'#294757'}));
  }
  chart.append(label(50,18,ts?'°C':'m ↓','end'),label(80,280,ts?'Shallow → deep':'Derived depth increases downward'));
  if(ts)for(let i=0;i<=30;i++)chart.append(svg('rect',{x:236+i*4,y:272,width:4,height:8,fill:`hsl(${164+i*2.6} 88% 70%)`}));
  function dot(x,y,color,i){
    const point=svg('circle',{cx:x,cy:y,r:3.7,fill:color,cursor:'pointer'});
    point.append(svg('title',{},fmt(levels[i].depth)+' m'));
    point.onclick=()=>select(i);chart.append(point);marks.push([point,i]);
  }
  levels.forEach((l,i)=>{
    if(key){
      if(l[key])dot(bx(l[key].value),dy(l.depth),'#66e1ca',i);
    }else if(ts){
      if(l.TEMP&&l.PSAL)dot(sx(l.PSAL.value),48+206*(t[1]-l.TEMP.value)/(t[1]-t[0]),`hsl(${164+78*(l.depth-lo)/(hi-lo||1)} 88% 70%)`,i);
    }else{
      if(l.TEMP)dot(tx(l.TEMP.value),dy(l.depth),'#ffb581',i);
      if(l.PSAL)dot(sx(l.PSAL.value),dy(l.depth),'#66e1ca',i);
    }
  });
  const line=svg('line',{x1:55,x2:500,stroke:'#fff','stroke-dasharray':'4 5','pointer-events':'none'});
  if(!ts)chart.append(line);
  chart.highlight=index=>{
    line.setAttribute('y1',dy(levels[index].depth));line.setAttribute('y2',dy(levels[index].depth));
    for(const [circle,i] of marks){
      circle.setAttribute('stroke',i===index?'white':'none');circle.setAttribute('r',i===index?6:3.7);
      if(i===index)chart.append(circle);
    }
  };
  return chart;
}

function download(data,levels){
  const p=data.profile,rows=levels.flatMap(l=>metrics.map(([key])=>l[key]).filter(Boolean));
  const fields=['level','depth_m','pressure_dbar','pressure_qc','variable','value','unit','qc','mode','value_field','error'];
  const table=[['snapshot','profile_id','wmo','cycle','utc','lat','lon','file',...fields],
    ...rows.map(r=>[data.snapshot.revision,p.id,p.wmo,p.cycle,p.time,p.lat,p.lon,p.source_file,...fields.map(k=>r[k])])];
  const csv=table.map(row=>row.map(v=>'"'+String(v??'').replaceAll('"','""')+'"').join(',')).join('\r\n');
  const url=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));
  const a=el('a');a.href=url;a.download='water-'+p.id+'.csv';a.click();
  setTimeout(()=>URL.revokeObjectURL(url),5000);
}
function waterView(data,filters,ts,selection,find){
  const {variable}=filters;
  const all=waterLevels(data.rows,filters);
  const levels=ts?all.filter(l=>l.TEMP&&l.PSAL):all;
  if(!levels.length)return el('p',ts?'No temperature and salinity pairs at the same level and pressure. Try Water column or choose another profile.':'No accepted samples in this depth range.');
  const panel=el('div','','lab-grid'),left=el('div'),right=el('div','','lab-detail');
  const slider=el('input'),output=el('output'),values=el('div','','lab-values');
  slider.type='range';slider.min=0;slider.max=levels.length-1;slider.disabled=levels.length===1;
  slider.setAttribute('aria-label','Water sample depth');
  slider.oninput=()=>select(Number(slider.value));
  const chart=plot(levels,ts,select,variable);
  const info=el('details'),p=data.profile;
  info.append(el('summary','What do these numbers mean?'));
  for(const [,name,,help] of metrics)info.append(el('p',name+' — '+help));
  function select(index){
    const l=levels[index];
    selection.depth=l.depth;
    slider.value=index;slider.setAttribute('aria-valuetext',fmt(l.depth)+' metres');
    output.textContent=fmt(l.depth)+' m · sample '+(index+1)+' of '+levels.length;
    chart.highlight?.(index);
    values.replaceChildren();
    for(const [key,name,unit] of metrics){
      const row=l[key];
      const box=el('div');
      box.append(el('span',name));
      if(row)box.append(el('strong',fmt(row.value,key==='BBP700'?7:3)+' '+(unit||row.unit)));
      else{
        const nearby=levels.reduce((best,v,i)=>v[key]&&(best<0||Math.abs(v.depth-l.depth)<Math.abs(levels[best].depth-l.depth))?i:best,-1);
        if(nearby>=0){
          const jump=button('Go to '+fmt(levels[nearby].depth)+' m',()=>{select(nearby);slider.focus();});
          jump.setAttribute('aria-label',name+' at '+fmt(levels[nearby].depth)+' m');
          box.append(el('small','No value at this level'),jump);
        }else{
          box.append(el('small',data.variables.includes(key)?'Outside this view':'No accepted sample in this profile'));
          if(bgc.some(([code])=>code===key)){
            const locate=button('Find data',()=>find(key));
            locate.setAttribute('aria-label','Find '+name+' data');
            box.append(locate);
          }
        }
      }
      if(row)box.append(el('small',`QC ${row.qc} · ${row.mode==='R'?'real-time raw':row.mode==='D'?'delayed adjusted':'adjusted (A)'}`));
      values.append(box);
    }
  }
  const picker=el('div','','lab-depth');
  picker.append(el('span','Derived depth'),output);
  left.append(chart,picker,slider,el('p',ts?'Each dot pairs temperature and salinity at the same sampling level and pressure. Select a dot to see its depth.':'Select a dot or move the slider between sampled levels. Blank areas have no accepted readings. Depth increases downward from the surface.'));
  const pairs=levels.filter(l=>l.TEMP&&l.PSAL);
  if(pairs.length>=2&&pairs.at(-1).depth>pairs[0].depth){
    const top=pairs[0],bottom=pairs.at(-1);
    const dt=bottom.TEMP.value-top.TEMP.value,ds=bottom.PSAL.value-top.PSAL.value;
    const summary=el('div','','lab-insight');
    summary.append(el('strong',`From ${fmt(top.depth)} to ${fmt(bottom.depth)} m`),
      el('p',`The deeper sample was ${Math.abs(dt)<.005?'about as warm':fmt(Math.abs(dt))+' °C '+(dt<0?'cooler':'warmer')}. Practical salinity ${Math.abs(ds)<.0005?'was nearly unchanged':(ds<0?'decreased':'increased')+' by '+fmt(Math.abs(ds),3)}. This compares the two endpoints of one profile.`));
    left.append(summary);
  }
  right.append(el('small',`${p.time.slice(0,16).replace('T',' ')} UTC · ${fmt(p.lat,3)}° lat · ${fmt(p.lon,3)}° lon`),values,info,
    el('p','Missing readings can reflect sensor coverage or quality filtering. The CSV includes all accepted variables in this profile and depth range.'),
    button('Download profile CSV',()=>download(data,all)));
  if(p.source_url?.startsWith('https://'))right.append(source('Original NetCDF',p.source_url));
  panel.append(left,right);
  const target=selection.depth??levels.find(l=>l[variable])?.depth??levels[0].depth;
  const exact=levels.findIndex(l=>l.level===selection.level&&l.pressure===selection.pressure);
  delete selection.level;delete selection.pressure;
  select(exact>=0?exact:levels.reduce((best,l,i)=>Math.abs(l.depth-target)<Math.abs(levels[best].depth-target)?i:best,0));
  return panel;
}
const bgc=metrics.slice(3);
const parameterName=code=>metrics.find(([k])=>k===code)?.[1]||code;
function profileFinder(analysis,tools,initial,bgcOnly,memory){
  const root=el('div','','lab-finder'),choice=el('select'),list=el('div','','lab-matches');
  const status=el('p'),form=el('form','','lab-search'),input=el('input'),submit=el('button','Search');
  form.setAttribute('role','search');
  input.type='search';input.maxLength=120;input.autocomplete='off';
  input.placeholder=bgcOnly?'Oxygen, Arctic, 5904395…':'Temperature, pH, Arabian Sea, float ID…';
  input.setAttribute('aria-label','Search ocean observations');
  status.setAttribute('role','status');
  choice.setAttribute('aria-label',bgcOnly?'Biogeochemical parameter':'Parameter filter');
  choice.add(new Option(bgcOnly?'Any BGC parameter':'All parameters',''));
  for(const [key,name] of bgcOnly?bgc:metrics)choice.add(new Option(name,key));
  choice.value=initial||memory.parameter||'';
  input.value=initial?'':memory.query||'';
  const clear=button('Clear',()=>{input.value=choice.value='';find();input.focus();});
  const examples=el('div','','lab-examples');
  examples.append(el('span','Try'));
  for(const term of bgcOnly?['pH','Oxygen Arctic','5904395']:['pH South Pacific','Salinity July 2019','5904395']){
    examples.append(button(term,()=>{choice.value='';input.value=term;find();input.focus();}));
  }
  form.append(input,choice,submit,clear);
  root.append(el('h3',bgcOnly?'Find biogeochemical data':'Search the ocean archive'),
    el('p','Combine a measurement, region, float ID or date · '+(analysis.filters.qc==='delayed'?'delayed mode only':'strict QC')+
    '. Results span the archive. Each card shows one sampled depth. Opening it updates the map and filters.'),form,examples,status,list);
  let request=0,timer,controller;
  function cancel(){
    clearTimeout(timer);controller?.abort();request++;
  }
  async function find(offset=0){
    cancel();
    const id=request;
    controller=new AbortController();
    const query=input.value.trim(),parameter=choice.value;
    Object.assign(memory,{query,parameter});
    list.replaceChildren();status.textContent='Checking accepted samples…';
    try{
      const result=await tools.find({parameter,offset,query,bgcOnly,signal:controller.signal});
      if(id!==request)return;
      status.textContent=result.total?(result.fixture?'Test fixture · ':'')+result.total+' matching profile'+(result.total===1?'':'s')+
        (result.total>20?' · showing '+(offset+1)+'–'+(offset+result.profiles.length):''):
        'No matching samples in this archive under the selected QC policy. Try fewer keywords or another region.';
      for(const p of result.profiles){
        const card=el('article');
        const open=button('Open at '+fmt(p.depth)+' m',async()=>{
          open.disabled=true;
          try{
            const variable=result.parameter||['DOXY','TEMP','PSAL'].find(k=>p.variables.includes(k))||p.variables[0];
            await tools.open(p,variable);
          }catch(err){if(id===request)status.textContent=err.message;}
          finally{open.disabled=false;}
        });
        open.setAttribute('aria-label',open.textContent+' · WMO '+p.wmo);
        card.append(el('strong',(p.region||fmt(p.lat)+'°, '+fmt(p.lon)+'°')+' · '+p.time.slice(0,10)),
          el('small','WMO '+p.wmo+' · cycle '+p.cycle),el('p',p.variables.map(parameterName).join(' · ')),open);
        list.append(card);
      }
      function page(to){find(to);input.focus();}
      if(offset)list.append(button('Previous profiles',()=>page(offset-20)));
      if(offset+result.profiles.length<result.total)list.append(button('More profiles',()=>page(offset+20)));
    }catch(error){
      if(id===request){status.textContent=error.message;list.append(button('Retry',()=>find(offset)));}
    }
  }
  form.onsubmit=e=>{e.preventDefault();find();};
  input.oninput=()=>{
    cancel();list.replaceChildren();status.textContent='Searching…';
    timer=setTimeout(()=>{if(root.isConnected)find();},280);
  };
  choice.onchange=()=>find();
  find();
  requestAnimationFrame(()=>{if(root.isConnected)input.focus({preventScroll:true});});
  return root;
}

export function researchLab(analysis,load,selection,tools){
  const root=el('section','','research-lab'),menu=el('div','','lab-options'),body=el('div'),picker=el('select');
  root.setAttribute('aria-label','Ocean research lab');
  const profiles=analysis.profiles;
  const header=el('div','','lab-header');
  header.append(menu,picker);
  root.append(header,body);
  picker.setAttribute('aria-label','Research profile');
  for(const p of profiles)picker.add(new Option(`${p.time.slice(0,10)} · WMO ${p.wmo} · cycle ${p.cycle}`,p.id));
  if(profiles.some(p=>p.id===selection.id))picker.value=selection.id;
  let seq=0,cached;
  async function show(view,parameter){
    const gen=++seq;
    selection.view=view;
    [...menu.children].forEach((b,i)=>b.setAttribute('aria-pressed',String(i===view)));
    picker.hidden=view>=2||!profiles.length;
    if(view===3||view===4){
      const memory=selection[view]??={};
      body.replaceChildren(profileFinder(analysis,tools,parameter,view===3,memory));return;
    }
    if(view===2){body.replaceChildren(coreView());return;}
    if(!profiles.length){body.replaceChildren(el('p','No matching water profiles. Adjust your filters or explore the independent seabed case study.'));return;}
    selection.id=picker.value;
    body.replaceChildren(el('p','Reading the selected profile…'));
    try{
      const data=cached?.profile.id===picker.value?cached:await load(picker.value);
      if(seq!==gen)return;
      cached=data;
      body.replaceChildren(waterView(data,analysis.filters,view===1,selection,key=>show(3,key)));
    }catch(error){
      if(gen===seq)body.replaceChildren(el('p',error.message),button('Try again',()=>show(view)));
    }
  }
  ['Water column','Temperature × salt','Seabed core','Find BGC data','Search all'].forEach((name,i)=>menu.append(button(name,()=>show(i))));
  picker.onchange=()=>show(selection.view);
  show(selection.view??0);
  return root;
}

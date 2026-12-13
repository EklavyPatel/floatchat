import {fmt} from './charts.js?v=7';

function node(tag,text='',cls=''){
  const el=document.createElement(tag);
  el.textContent=text;
  el.className=cls;
  return el;
}
export const count=(n,noun)=>n.toLocaleString()+' '+noun+(n===1?'':'s');
export const shortDate=iso=>new Date(iso).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
export const reading=(v,u)=>fmt(v,u==='PSS-78'?3:2)+' '+u;
export function note(title,body){
  const panel=node('div','','reading-note');
  panel.append(node('strong',title),node('p',body));
  return panel;
}
function stat(label,value,caption){
  const card=node('div','','reading-stat');
  card.append(node('span',label),node('strong',value),node('small',caption));
  return card;
}
export function profileGuide(series,unit,pressure){
  const area=node('div');
  for(const item of series){
    const rows=item.rows;
    if(!rows.length){area.append(note(item.label,'No accepted readings in this range.'));continue;}
    const first=rows[0],last=rows.at(-1);
    const part=note(item.label+' · '+count(rows.length,'reading'),
      'Read downward for '+(pressure?'increasing water pressure':'deeper water')+'. Points farther right have higher values. Select a point for its exact reading.');
    const grid=node('div','','reading-stats');
    const location=r=>pressure?reading(r.pressure_dbar,'dbar'):reading(r.depth_m,'m');
    grid.append(stat('Shallowest sample',reading(first.value,unit),location(first)));
    if(rows.length>1){
      grid.append(stat('Deepest sample',reading(last.value,unit),location(last)));
      const change=last.value-first.value;
      grid.append(stat('Deep minus shallow',(change>0?'+':'')+reading(change,unit),'Endpoint difference'));
    }
    part.append(grid);
    const warning=temperatureJump(rows);
    if(warning)part.append(warning);
    area.append(part);
  }
  return area;
}
export function compareGuide(r,selected,choose){
  const f=r.filters,unit=r.units[0],groups=r.groups;
  const ranges=new Map(groups.flatMap(g=>g.bins.map(b=>[b.bin,b])));
  const bins=[...ranges.keys()].sort((a,b)=>a-b);
  const common=bins.find(i=>groups.every(g=>g.bins.some(b=>b.bin===i)));
  const index=ranges.has(selected)?selected:common??bins[0];
  const area=note(groups.length===2?'How do the two groups compare?':'What is typical at each depth?',
    'Each dot shows the middle value (median) across profiles. Each profile gets one vote. The horizontal bar spans the middle 50%. Hollow dots have limited coverage.');
  const selector=node('select');
  selector.setAttribute('aria-label','Compare depth range');
  for(const i of bins){
    const b=ranges.get(i);selector.add(new Option(b.min+'–'+b.max+' m',i));
  }
  selector.value=index;selector.onchange=()=>choose(Number(selector.value));
  const grid=node('div','','reading-stats');
  const control=node('label','Depth range ');control.append(selector);grid.append(control);
  let sparse=false;
  groups.forEach((g,i)=>{
    const b=g.bins.find(b=>b.bin===index);
    sparse||=b?.sparse;
    grid.append(stat((i?'B · ':'A · ')+g.label,b?reading(b.median,unit):'No readings',
      b?count(b.profile_count,'profile')+' · '+count(b.float_count,'float'):'No median'));
  });
  const diff=r.difference.find(b=>b.bin===index);
  if(diff)grid.append(stat('B minus A',(diff.value>0?'+':'')+reading(diff.value,unit),'Difference in medians'));
  area.append(grid);
  if(sparse)area.append(node('p',`Limited coverage. Each group needs at least ${count(f.sparse_profiles,'profile')} from ${count(f.sparse_floats,'float')} in this range to display B minus A.`,'coverage-tip'));
  return area;
}
export function timeGuide(cells,unit,f){
  const dates=new Set(cells.map(c=>c.date));
  const area=note(count(dates.size,'sampled day')+' · '+count(cells.length,'depth and date combination'),
    'Read left to right through time and down for depth. Each color shows a daily median across profiles. Empty space means no accepted observations or dates outside your filters.');
  const grid=node('div','','reading-stats');
  for(const [title,sign] of [['Lowest daily median',-1],['Highest daily median',1]]){
    const cell=cells.reduce((a,b)=>sign*(b.value-a.value)>0?b:a);
    const low=f.depth_min+cell.bin*f.bin_m;
    grid.append(stat(title,reading(cell.value,unit),shortDate(cell.date)+' · '+low+'–'+Math.min(f.depth_max,low+f.bin_m)+' m'));
  }
  area.append(grid);
  return area;
}
export function sourcesGuide(meta){
  const c=meta.counts;
  const panel=note(meta.synthetic_fixture?'Synthetic test data':'From float to chart',
    meta.synthetic_fixture?'These artificial readings are for testing.':'A float records a sequence of readings at different depths. That sequence is one profile. Your filters determine which readings appear here.');
  const grid=node('div','','reading-stats');
  grid.append(stat('1 · Instruments',count(c.floats,'float'),'Unique float IDs'),
    stat('2 · Profiles',count(c.profiles,'profile'),'With usable readings'),
    stat('3 · Included',count(c.rows,'reading'),'Passed the filters'));
  panel.append(grid);
  return panel;
}

// A display-only prompt to inspect unusually large near-neighbor changes.
// Never alter the source flag, selection, statistics or export.
export function temperatureJump(rows){
  const prev=new Map();
  for(const row of [...rows].sort((a,b)=>a.depth_m-b.depth_m)){
    if(row.variable!=='TEMP')continue;
    const other=prev.get(row.profile_id);
    prev.set(row.profile_id,row);
    if(other&&row.depth_m-other.depth_m<=5&&Math.abs(row.value-other.value)>=10){
      return node('p',`Check the source before interpreting this change. The same profile reports ${reading(other.value,'°C')} at ${reading(other.depth_m,'m')} and ${reading(row.value,'°C')} at ${reading(row.depth_m,'m')}. Both passed the source quality check. This review hint flags changes of at least 10 °C within 5 m.`,'coverage-tip');
    }
  }
}

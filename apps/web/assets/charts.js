import {svg} from './map.js?v=8';

export const colors=['var(--series-a, #08776a)','var(--series-b, #ba602c)'];
export const fmt=(value,places=2)=>Number(value).toLocaleString('en-US',{maximumFractionDigits:places,useGrouping:false});

function axis(root,w,h,xlabel,ylabel,xTicks,yTicks,xmap,ymap) {
  const theme={fill:'#45616a','font-size':11};
  for(const [x,label] of xTicks) {
    const xx=xmap(x);
    root.append(svg('line',{x1:xx,x2:xx,y1:34,y2:h-30,stroke:'var(--grid, #e9f0f0)'}),
      svg('text',{x:xx,y:26,...theme,'text-anchor':'middle'},label));
  }
  for(const [y,label] of yTicks) {
    const yy=ymap(y);
    root.append(svg('line',{x1:61,x2:w-17,y1:yy,y2:yy,stroke:'var(--grid, #dde8e8)'}),
      svg('text',{x:54,y:yy+4,...theme,'text-anchor':'end'},label));
  }
  root.append(svg('text',{x:(w+48)/2,y:12,...theme,'font-size':12,'text-anchor':'middle','font-weight':700},xlabel),
    svg('text',{x:12,y:(h+12)/2,...theme,transform:`rotate(-90 12 ${(h+12)/2})`,'text-anchor':'middle'},ylabel));
}

function wire(mark,text,action) {
  mark.setAttribute('tabindex','0');
  mark.setAttribute('role','button');
  mark.setAttribute('aria-label',text);
  mark.style.cursor='pointer';
  mark.append(svg('title',{},text));
  mark.onclick=action;
  mark.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();action();}};
}

export function sectionChart(series, options, activate) {
  const {xLabel,yLabel,lo,hi,highlight}=options;
  const w=690,h=263;
  const root=svg('svg',{viewBox:`0 0 ${w} ${h}`,role:'group','aria-label':`${xLabel} by ${yLabel}`});
  const all=series.flatMap(s=>s.points).filter(p=>p.x!==null);
  if(!all.length) return root;
  let low=Math.min(...all.map(p=>p.q1??p.x)),high=Math.max(...all.map(p=>p.q3??p.x));
  const margin=(high-low)*.065||.3;
  low-=margin;high+=margin;
  const xx=v=>61+(v-low)/(high-low)*(w-78);
  const yy=v=>37+(v-lo)/Math.max(hi-lo,1)*(h-67);
  const xt=Array.from({length:6},(_,i)=>{const x=low+i*(high-low)/5;return [x,fmt(x)];});
  const yt=Array.from({length:6},(_,i)=>{const y=lo+i*(hi-lo)/5;return [y,fmt(y,0)];});
  axis(root,w,h,xLabel,yLabel,xt,yt,xx,yy);
  for(const [i,s] of series.entries()) {
    const c=colors[i%2];
    let previous;
    for(const p of s.points) {
      const x=xx(p.x),y=yy(p.y);
      if(p.q1!==undefined&&p.q1!==null&&p.q3!==null){
        root.append(svg('line',{x1:xx(p.q1),x2:xx(p.q3),y1:y,y2:y,stroke:c,'stroke-opacity':.25,'stroke-width':5}));
      }
      if(previous&&(p.bin===undefined ? p.y-previous.y<=70 : p.bin===previous.bin+1)) {
        root.append(svg('line',{x1:xx(previous.x),x2:x,y1:yy(previous.y),y2:y,stroke:c,'stroke-width':2,
          'stroke-dasharray':p.sparse||previous.sparse?'2 4':i%2?'7 4':'none'}));
      }
      const group=svg('g');
      const text=p.label||`${s.label} · ${fmt(p.x)} ${options.unit} · ${p.min}–${p.max} m · ${p.count} profiles${p.sparse?' · sparse':''}`;
      if(highlight?.bin===p.bin&&highlight?.group===i) group.append(svg('circle',{cx:x,cy:y,r:9,fill:'var(--halo, #e1ecea)'}));
      group.append(svg('circle',{cx:x,cy:y,r:p.sparse?3.4:3.9,fill:p.sparse?'var(--panel)':c,stroke:c,'stroke-width':1.5}),
        svg('circle',{cx:x,cy:y,r:8,fill:'transparent'}));
      wire(group,text,()=>activate(p,i));
      root.append(group);
      previous=p;
    }
  }
  return root;
}

export function timeChart(cells,filters,unit,refine,inspect) {
  const w=690,h=263, root=svg('svg',{viewBox:`0 0 ${w} ${h}`,role:'group','aria-label':'Depth by UTC observation date'});
  if(!cells.length) return root;
  const parse=d=>Date.parse(d+'T00:00:00Z'), d0=Math.min(...filters.periods.map(p=>parse(p.start)));
  const d1=Math.max(...filters.periods.map(p=>parse(p.end_exclusive)));
  const values=cells.map(c=>c.value),min=Math.min(...values),max=Math.max(...values);
  const colors=['#440154','#414487','#2a788e','#22a884','#7ad151','#fde725'];
  const x=v=>61+(v-d0)/(d1-d0)*(w-78),y=v=>37+(v-filters.depth_min)/(filters.depth_max-filters.depth_min)*(h-67);
  const days=(d1-d0)/86400000;
  const xt=Array.from({length:Math.min(5,days)},(_,i)=>{const date=d0+Math.floor(i*(days-1)/Math.max(1,Math.min(4,days-1)))*86400000;return [date,new Date(date).toISOString().slice(0,10)];});
  const yt=Array.from({length:5},(_,i)=>{const d=filters.depth_min+i*(filters.depth_max-filters.depth_min)/4;return [d,fmt(d)];});
  axis(root,w,h,`Observation date (UTC) · Median in ${unit}`,'Derived depth (m)',xt,yt,x,y);
  for(const c of cells) {
    const low=filters.depth_min+c.bin*filters.bin_m;
    const dy=y(Math.min(filters.depth_max,low+filters.bin_m))-y(low);
    const dx=Math.max(.7,x(d0+86400000)-61);
    const v=Math.min(5,Math.floor((c.value-min)/(max-min||1)*6));
    const mark=svg('rect',{x:x(parse(c.date)),y:y(low),width:dx,height:Math.max(2,dy-.7),fill:colors[v]});
    mark.dataset.day=c.date;
    wire(mark,`${c.date} · ${low} m bin · ${fmt(c.value)} ${unit} · ${c.profiles} profiles`,()=>inspect(c));
    root.append(mark);
  }
  for(const [i,c] of colors.entries()) root.append(svg('rect',{x:430+i*21,y:h-18,width:21,height:7,fill:c}));
  root.append(svg('text',{x:422,y:h-11,'text-anchor':'end','font-size':10,fill:'#365663'},fmt(min)),
    svg('text',{x:561,y:h-11,'font-size':10,fill:'#365663'},fmt(max)));
  let drag;
  const translate=e=>{
    const box=root.getBoundingClientRect();
    return Math.max(61,Math.min(w-17,(e.clientX-box.left)/box.width*w));
  };
  const band=svg('rect',{y:37,height:h-67,fill:'#67bbab','fill-opacity':.28,'pointer-events':'none'});
  root.append(band);
  root.addEventListener('pointerdown',e=>{drag=translate(e);});
  root.addEventListener('pointermove',e=>{
    if(drag===undefined) return;
    const pos=translate(e);
    band.setAttribute('x',Math.min(pos,drag));
    band.setAttribute('width',Math.abs(drag-pos));
  });
  root.addEventListener('pointerleave',()=>{drag=undefined;band.setAttribute('width',0);});
  root.addEventListener('pointerup',e=>{
    if(drag===undefined) return;
    const from=drag,to=translate(e),dateAt=px=>new Date(d0+(px-61)/(w-78)*(d1-d0)).toISOString().slice(0,10);
    drag=undefined;band.setAttribute('width',0);
    if(Math.abs(from-to)>8) refine(dateAt(Math.min(from,to)),dateAt(Math.max(from,to)));
  });
  return root;
}

const el=id=>document.getElementById(id);
const fmt=n=>n.toFixed(3);
export function showHistory(report,unit){
  const bands=report.bands||[report.history], picker=el('band-check');
  const eligible=bands.filter(b=>b.status!=='insufficient').length;
  const flags=bands.filter(b=>b.status==='review').length;
  el('band-summary').textContent=eligible+' of '+bands.length+' depth bands assessed · '+flags+' to review';
  picker.replaceChildren(...bands.map((b,i)=>new Option(b.low+'–'+b.high+' m · '+({review:'Review',within:'Assessed',insufficient:'Limited history'})[b.status],i)));
  picker.onchange=()=>{
    const h=bands[picker.selectedIndex];
    const pairs=Object.entries(h.years);
    el('screen-title').textContent=({insufficient:'Insufficient baseline',review:'Review this observation',within:'Below review threshold'})[h.status];
    el('screen-title').dataset.status=h.status;
    el('screen-value').textContent=h.date+' · WMO '+h.wmo+' · '+h.low+'–'+h.high+' m · '+fmt(h.target)+' '+unit;
    el('screen-info').textContent=pairs.length+' earlier years · '+h.floats+' floats · same calendar month within 150 km. '+
      (h.status==='insufficient'?'Screening needs five years, three floats and nonzero variation.':'Historical median '+fmt(h.baseline)+' · difference '+(h.delta>0?'+':'')+fmt(h.delta)+' '+unit+' · robust score '+h.score.toFixed(2)+'.');
    el('annual-values').textContent=pairs.map(([y,v])=>y+' · '+fmt(v)+' '+unit).join('   /   ');
    const graph=el('annual-plot');
    graph.replaceChildren();
    if(!pairs.length)return;
    const points=[...pairs,[h.date.slice(0,4),h.target]];
    const values=points.map(p=>p[1]),min=Math.min(...values),span=Math.max(...values)-min;
    const start=Number(points[0][0]),end=Number(points.at(-1)[0]);
    const y=v=>span?100-80*(v-min)/span:60;
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('viewBox','0 0 350 130');
    svg.setAttribute('aria-hidden','true');
    function draw(tag,attrs,label){
      const node=document.createElementNS(svg.namespaceURI,tag);
      for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v);
      if(label)node.textContent=label;
      svg.append(node);
      return node;
    }
    if(h.baseline!=null)draw('line',{x1:18,x2:332,y1:y(h.baseline),y2:y(h.baseline),stroke:'#99b7cc','stroke-dasharray':'4 4'});
    for(const [year,value] of points){
      const x=20+310*(year-start)/(end-start),target=Number(year)===end;
      const dot=draw('circle',{cx:x,cy:y(value),r:target?5:3.8,fill:target?'#ffbf75':'#5ce2ce'});
      const title=document.createElementNS(svg.namespaceURI,'title');
      title.textContent=year+' · '+fmt(value)+' '+unit;
      dot.append(title);
      if(target||Number(year)===start)draw('text',{x,y:121,fill:'#d6e9f2','font-size':11,'text-anchor':'middle'},year);
    }
    const caption=document.createElement('summary');
    caption.textContent='Annual medians · '+unit+' / orange = selected profile'+(h.baseline!=null?' / dashed = baseline':'');
    const data=document.createElement('details');
    data.append(caption,...points.map(([year,value])=>{
      const row=document.createElement('div');
      row.textContent=year+'   '+fmt(value)+' '+unit+(Number(year)===end?' · selected profile':'');
      return row;
    }));
    graph.append(svg,data);
  };
  picker.onchange();
}

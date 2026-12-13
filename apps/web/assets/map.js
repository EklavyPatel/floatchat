import {globeLayer,globeProjection,worldExtent,wrapLongitude} from './globe.js?v=3';

export const NS = 'http://www.w3.org/2000/svg';
export function svg(tag, attrs = {}, content = '') {
  const node = document.createElementNS(NS, tag);
  for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, val);
  if (content!=='') node.textContent = content;
  return node;
}
export function rectangle(w, s, e, n) {
  return [[w,s], [e,s], [e,n], [w,n], [w,s]];
}
const COLORS = ['#69e1c7', '#ffae73'];
const LABELS = [[65,-10,'I N D I A N   O C E A N','sea'],[62,18,'ARABIAN SEA','sea'],
  [89,15,'BAY OF BENGAL','sea'],[43,5,'Somalia','land'],[78,22,'India','land'],
  [81,7,'Sri Lanka','land'],[47,-19,'Madagascar','land'],[105,-8,'Java','land'],
  [114,-30,'Australia','land'],[97,30,'Asia','land'],[44,23,'Arabian Peninsula','land']];

const HOME = {lon:76,lat:4,degrees:121};
const clampLat = lat => Math.max(-84, Math.min(84,lat));
const RAD = Math.PI / 180;

function radiusRing([lon,lat], km) {
  const origin=lat*RAD, angle=km/6371.0088;
  return Array.from({length:65},(_,i)=>{
    const bearing=i*Math.PI/32;
    const target=Math.asin(Math.sin(origin)*Math.cos(angle)+Math.cos(origin)*Math.sin(angle)*Math.cos(bearing));
    const dx=Math.atan2(Math.sin(bearing)*Math.sin(angle)*Math.cos(origin),Math.cos(angle)-Math.sin(origin)*Math.sin(target));
    return [wrapLongitude(lon+dx/RAD),target/RAD];
  });
}

export function oceanMap(element, canvas, coast, callbacks) {
  let state = {};
  const camera = {...HOME};
  let width=1000, height=400, gesture, cursor, projection, frame, pinch;
  const touches=new Map();
  let view='globe', available=false;
  const layer3d = globeLayer(canvas,status=>{
    available=status==='ready';
    requestAnimationFrame(()=>{
      redraw();
      callbacks.projection?.(view,available);
    });
  });
  const isGlobe = () => view==='globe'&&available;
  const scale = () => Math.min(width / camera.degrees, height / (camera.degrees * .48));
  const point = ([lon,lat]) => isGlobe()?projection.project([lon,lat]):
    [width/2 + wrapLongitude(lon-camera.lon)*scale(),height/2-(lat-camera.lat)*scale()];
  const coords = (x,y) => isGlobe()?projection.unproject(x,y):
    [wrapLongitude(camera.lon+(x-width/2)/scale()),camera.lat-(y-height/2)/scale()];
  const locate = event => {
    const box=element.getBoundingClientRect();
    return [event.clientX-box.left,event.clientY-box.top];
  };
  function path(ring,close=false,sample=isGlobe()) {
    let d='', drawing=false, full=true, last;
    function append(p) {
      const projected=point(p);
      if(!projected){ drawing=false;full=false;last=null;return; }
      // Do not connect opposite edges of the flat map across its longitude seam.
      if(last&&Math.abs(last[0]-projected[0])>180*scale()){drawing=false;full=false;}
      d+=(drawing?' L':' M')+projected.map(x=>x.toFixed(1)).join(',');
      drawing=true;
      last=projected;
    }
    ring.forEach((p,i)=>{
      if(sample&&i){
        const a=ring[i-1],dx=wrapLongitude(p[0]-a[0]),dy=p[1]-a[1];
        const intervals=Math.ceil(Math.max(Math.abs(dx),Math.abs(dy))/3);
        for(let j=1;j<intervals;j++)append([wrapLongitude(a[0]+dx*j/intervals),a[1]+dy*j/intervals]);
      }
      append(p);
    });
    return close&&full&&d?d+' Z':d;
  }
  function region(polygon,fill,stroke,outlined=false) {
    const d=path(polygon,true);
    return svg('path',{d,fill:d.endsWith(' Z')?fill:'none',stroke,
      'stroke-width':outlined?2:1.6,'stroke-dasharray':outlined?'5 4':'none','pointer-events':'none'});
  }
  const label = (x,y,text,attrs) => svg('text',{x,y,...attrs},text);
  const activate = (node, text, click) => {
    node.setAttribute('tabindex','0');
    node.setAttribute('role','button');
    node.setAttribute('aria-label',text);
    node.style.cursor='pointer';
    node.addEventListener('click', click);
    node.addEventListener('keydown',e=>{if (e.key==='Enter'||e.key===' ') {e.preventDefault();click();}});
  };

  function draw() {
    element.setAttribute('viewBox',`0 0 ${width} ${height}`);
    element.classList.toggle('drawing',Boolean(state.mode));
    const globe=isGlobe();
    projection=globe?globeProjection(width,height,camera,scale()):null;
    canvas.hidden=!globe;
    if(globe)layer3d.draw(projection);
    const layer=svg('g');
    if(!globe){
      const grd=svg('defs');
      const g=svg('linearGradient',{id:'sea-fill',x1:'0',y1:'0',x2:'1',y2:'1'});
      g.append(svg('stop',{offset:'0','stop-color':'#143c51'}),svg('stop',{offset:'1','stop-color':'#10283a'}));
      grd.append(g);
      layer.append(grd,svg('rect',{width,height,fill:'url(#sea-fill)'}));
    }
    const step=camera.degrees>160?30:camera.degrees>45?15:camera.degrees>15?5:camera.degrees>4?2:1;
    if(globe){
      const spacing=Math.max(5,step);
      for(let lon=-180;lon<180;lon+=spacing){
        if(camera.degrees<20&&Math.abs(wrapLongitude(lon-camera.lon))*Math.cos(camera.lat*RAD)>camera.degrees)continue;
        const meridian=Array.from({length:61},(_,i)=>[lon,-90+i*3]);
        const d=path(meridian);
        if(d)layer.append(svg('path',{d,class:'globe-grid'}));
      }
      for(let lat=-90+spacing;lat<90;lat+=spacing){
        if(camera.degrees<20&&Math.abs(lat-camera.lat)>camera.degrees)continue;
        const parallel=Array.from({length:121},(_,i)=>[-180+i*3,lat]);
        const d=path(parallel);
        if(d)layer.append(svg('path',{d,class:'globe-grid'+(lat===0?' equator':'')}));
      }
    }else{
      for(let lon=-180;lon<180;lon+=step){
        const x=point([lon,0])[0];
        if(x<6||x>width-12)continue;
        layer.append(svg('line',{x1:x,x2:x,y1:0,y2:height,class:'globe-grid'}));
        layer.append(label(x+3,height-29,`${Math.abs(lon)}°${lon<0?'W':'E'}`,{fill:'#a8c5d3','font-size':9}));
      }
      for(let lat=-90+step;lat<90;lat+=step){
        const y=point([0,lat])[1];
        if(y<47||y>height-15)continue;
        layer.append(svg('line',{x1:0,x2:width,y1:y,y2:y,class:'globe-grid'+(lat===0?' equator':'')}));
      }
      for(const ring of coast){
        const d=path(ring,true);
        // The map's local coastline polygons can cross the wrap seam. Paint only continuous rings.
        layer.append(svg('path',{d,fill:d.endsWith(' Z')?'#c0d2d5':'none',stroke:'#8daeb4','stroke-width':.65}));
      }
    }
    for(const [lon,lat,name,type] of LABELS){
      if(width<550&&camera.degrees>75&&!['India','Australia','Somalia','I N D I A N   O C E A N'].includes(name))continue;
      const pos=point([lon,lat]);
      if(!pos)continue;
      const [x,y]=pos;
      if(x<16||x>width-16||y<52||y>height-19)continue;
      layer.append(label(x,y,name,{fill:globe?'#d7edf5':type==='sea'?'#a8cad7':'#344c55',
        'font-size':name.includes('O C E')?12:9,'font-weight':650,'text-anchor':'middle',
        class:globe?'globe-label':'','pointer-events':'none'}));
    }
    const ring=state.area?.coordinates[0];
    const ringB=state.areaB?.coordinates[0];
    if(ring)layer.append(region(ring,'#44dab829','#72f1d3'));
    if(ringB)layer.append(region(ringB,'#ec8d5431','#ffad76'));
    if(state.point){
      const p=point(state.point);
      if(p)layer.append(svg('circle',{cx:p[0],cy:p[1],r:7,fill:'none',stroke:'#ffe08e','stroke-width':2}));
      if(state.radius)layer.append(region(radiusRing(state.point,state.radius),'#ffe08e18','#ffe08e',true));
    }
    for(const segment of state.track?.segments || []){
      layer.append(svg('path',{d:path(segment.map(p=>[p.lon,p.lat])),fill:'none',stroke:'#ffe6a8',
        'stroke-width':2,'stroke-dasharray':'5 3','pointer-events':'none'}));
    }
    const cells=new Map();
    const selected=[];
    for(const p of state.points||[]) {
      const position=point([p.lon,p.lat]);
      if(!position)continue;
      const [x,y]=position;
      if(x<0||y<0||x>width||y>height)continue;
      if(p.id===state.selected||state.evidence?.has(p.id)) {selected.push(p);continue;}
      const membership=p.groups?.length?'matched':'other';
      const key=camera.degrees<8?p.id:`${membership}/${Math.floor(x/23)}/${Math.floor(y/23)}`;
      if(!cells.has(key)) cells.set(key,[]);
      cells.get(key).push(p);
    }
    const plotPoint = (p, active=false) => {
      const [x,y]=point([p.lon,p.lat]);
      const group=svg('g');
      if(active) group.append(svg('circle',{cx:x,cy:y,r:9,fill:'none',stroke:'#fff3bf','stroke-width':2}));
      const isMatched=Boolean(p.groups?.length);
      group.append(svg('circle',{cx:x,cy:y,r:isMatched?4.6:3.1,fill:isMatched?COLORS[p.groups[0]]:'#82a6b8',
        opacity:isMatched?1:.8,stroke:'#10283a','stroke-width':1.1}));
      group.append(svg('circle',{cx:x,cy:y,r:8,fill:'transparent'}),svg('title',{},`WMO ${p.wmo} · ${p.time.slice(0,10)}`));
      activate(group,`Profile ${p.wmo}, cycle ${p.cycle}, ${p.time.slice(0,10)}`,()=>callbacks.inspect(p));
      layer.append(group);
    };
    const matched=list=>list.some(p=>p.groups?.length);
    const clusters=[...cells.values()].sort((a,b)=>Number(matched(a))-Number(matched(b)));
    for(const list of clusters) {
      if(list.length===1||state.mode) {list.forEach(p=>plotPoint(p));continue;}
      const [x,y]=point([list[0].lon,list[0].lat]);
      const found=list.find(p=>p.groups?.length);
      const groups=new Set(list.flatMap(p=>p.groups||[]));
      const group=svg('g',{class:found?'map-cluster matched':'map-cluster'});
      group.append(svg('circle',{cx:x,cy:y,r:found?16:13,fill:found?COLORS[found.groups[0]]:'#a0cbff','fill-opacity':.16,'pointer-events':'none'}),
        svg('circle',{cx:x,cy:y,r:found?12:10,fill:found?COLORS[found.groups[0]]:'#102d48',
        'fill-opacity':found?.95:.85,stroke:groups.size>1?COLORS[1]:found?'#133241':'#86bded','stroke-width':groups.size>1?3:1.6}),
        label(x,y+3.4,list.length,{fill:found?'#112639':'#e2f2ff','font-size':9,'font-weight':800,'text-anchor':'middle'}));
      activate(group,`Cluster of ${list.length} profiles`,()=>callbacks.cluster(list));
      layer.append(group);
    }
    selected.forEach(p=>plotPoint(p,true));
    let pending=state.pending;
    if(gesture?.kind==='rect'&&cursor){
      const a=coords(...gesture.origin),b=coords(...cursor);
      if(a&&b)pending=rectangle(Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[0],b[0]),Math.max(a[1],b[1]));
    }
    if(pending?.length) {
      const closed=pending.length>3&&pending[0][0]===pending.at(-1)[0]&&pending[0][1]===pending.at(-1)[1];
      const hover=cursor&&coords(...cursor);
      const draft=state.mode==='poly'&&!closed&&hover?[...pending,hover]:pending;
      layer.append(closed?region(draft,'#ffd98528','#ffdda2',true):
        svg('path',{d:path(draft),fill:'none',stroke:'#ffdda2','stroke-width':2,'stroke-dasharray':'5 4','pointer-events':'none'}));
      if(state.mode==='poly') for(const [i,p] of pending.entries()) {
        if(closed&&i===pending.length-1) break;
        const pos=point(p);
        if(!pos)continue;
        layer.append(svg('circle',{cx:pos[0],cy:pos[1],r:5,fill:'#ffdda2',stroke:'#152d3c','stroke-width':1,
          'data-vertex':i}));
      }
    }
    element.replaceChildren(layer);
    callbacks.camera?.(camera.lon,camera.lat);
  }

  function clampPosition(p) {
    return [Math.max(-180,Math.min(180,p[0])),Math.max(-90,Math.min(90,p[1]))].map(v=>Number(v.toFixed(5)));
  }
  function redraw() {
    if(frame)return;
    frame=requestAnimationFrame(()=>{frame=null;draw();});
  }
  const mapSize = new ResizeObserver(([entry]) => {
    width=Math.max(1,entry.contentRect.width);height=Math.max(1,entry.contentRect.height);redraw();
  });
  mapSize.observe(element);
  const touchDistance=()=>{
    const [a,b]=touches.values();
    return Math.max(1,Math.hypot(a[0]-b[0],a[1]-b[1]));
  };
  element.addEventListener('pointerdown',e=>{
    if(e.button!==0)return;
    const start=locate(e);
    if(e.pointerType==='touch'&&!state.mode&&(touches.size||!e.target.closest('[role=button]'))){
      touches.set(e.pointerId,start);
      if(touches.size>=2){
        pinch={distance:touchDistance(),degrees:camera.degrees};
        gesture=null;
        element.setPointerCapture(e.pointerId);
        return;
      }
    }
    if(e.target.closest('[role=button]')&&!state.mode)return;
    gesture={kind:state.mode||'pan',origin:start,
      camera:[camera.lon,camera.lat],vertex:e.target.getAttribute('data-vertex')};
    if(state.mode==='poly'&&gesture.vertex!==null) gesture.kind='edit';
    element.setPointerCapture(e.pointerId);
  });
  element.addEventListener('pointermove',e=>{
    cursor=locate(e);
    if(touches.has(e.pointerId))touches.set(e.pointerId,cursor);
    if(pinch&&touches.size>=2){
      setZoom(pinch.degrees*pinch.distance/touchDistance());
      return;
    }
    if(gesture?.kind==='pan') {
      const [x,y]=gesture.origin;
      camera.lon=wrapLongitude(gesture.camera[0]-(cursor[0]-x)/scale());
      camera.lat=clampLat(gesture.camera[1]+(cursor[1]-y)/scale());
      redraw();
    } else if(gesture?.kind==='edit') {
      const location=coords(...cursor);
      if(!location)return;
      const p=clampPosition(location);
      const vs=[...state.pending];
      const i=Number(gesture.vertex);
      if(i===0&&vs[0][0]===vs.at(-1)[0]&&vs[0][1]===vs.at(-1)[1]) vs[vs.length-1]=p;
      vs[i]=p;
      callbacks.edit(vs);
    } else if(state.mode==='poly'||gesture?.kind==='rect') redraw();
  });
  function releaseTouch(event){
    touches.delete(event.pointerId);
    if(touches.size<2)pinch=null;
  }
  element.addEventListener('pointerup',e=>{
    releaseTouch(e);
    if(!gesture)return;
    const active=gesture;
    gesture=undefined;
    const start=active.origin,end=locate(e),location=coords(...end);
    if(active.kind==='pan'||!location){redraw();return;}
    const p=clampPosition(location);
    if(active.kind==='rect'&&Math.hypot(end[0]-start[0],end[1]-start[1])>7) {
      const origin=coords(...start);
      if(!origin){redraw();return;}
      const a=clampPosition(origin);
      callbacks.edit(rectangle(Math.min(p[0],a[0]),Math.min(p[1],a[1]),Math.max(p[0],a[0]),Math.max(p[1],a[1])));
    } else if(active.kind==='poly') callbacks.add(p);
    else if(active.kind==='nearest') callbacks.nearest(p);
    redraw();
  });
  element.addEventListener('pointercancel',event=>{releaseTouch(event);gesture=null;redraw();});
  function setZoom(degrees){
    camera.degrees=Math.min(Math.max(360,worldExtent(width,height)*1.45),Math.max(.22,degrees));
    redraw();
  }
  function zoom(f){setZoom(camera.degrees*f);}
  element.addEventListener('wheel',event=>{
    if(!event.ctrlKey)return;
    event.preventDefault();
    zoom(event.deltaY>0?1.16:.86);
  },{passive:false});
  element.addEventListener('keydown',event=>{
    if(event.target!==element)return;
    const moves={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]};
    if(moves[event.key]){
      const [x,y]=moves[event.key],step=Math.max(.12,camera.degrees/18);
      camera.lon=wrapLongitude(camera.lon+x*step);
      camera.lat=clampLat(camera.lat+y*step);
      redraw();
    }else if(event.key==='+'||event.key==='=')zoom(.76);
    else if(event.key==='-')zoom(1.32);
    else if(event.key==='Home'){Object.assign(camera,HOME);redraw();}
    else return;
    event.preventDefault();
  });
  return {
    update(next){state=next;redraw();},
    setView(next){
      if(next==='globe'&&!available)return false;
      view=next;
      callbacks.projection?.(view,available);
      redraw();
      return true;
    },
    zoom,
    world(){
      Object.assign(camera,HOME,{degrees:worldExtent(width,height)});
      redraw();
    },
    reset(){Object.assign(camera,HOME);redraw();},
    fit(points){
      if(!points.length) return;
      const xx=points.map(p=>p[0]),yy=points.map(p=>p[1]),w=Math.min(...xx),e=Math.max(...xx);
      const s=Math.min(...yy),n=Math.max(...yy);
      Object.assign(camera,{lon:(w+e)/2,lat:(s+n)/2,
        degrees:Math.max(.4,(e-w)*1.4,(n-s)*1.55*width/height,(n-s)*1.55/.42)});
      redraw();
    },
  };
}

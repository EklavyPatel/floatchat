import {svg} from './map.js?v=8';

const DEG = Math.PI / 180;
const DEFAULT_YAW = -32 * DEG;
const DEFAULT_PITCH = 36 * DEG;
const WORLD_DEPTH = 1.08;
const NICE_NUMBER = new Intl.NumberFormat('en', {maximumFractionDigits: 1});
const VALUE_NUMBER = new Intl.NumberFormat('en', {maximumFractionDigits: 3});
const COLORMAP = [[84,166,255],[75,225,214],[253,211,128],[253,116,108]];
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

function el(tag, className = '', text = '') {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

function control(label, action) {
  const button = el('button', 'r3d-button', label);
  button.type = 'button';
  button.addEventListener('click', action);
  return button;
}

function profileCoordinates(profile) {
  return Number.isFinite(profile.lon) && Number.isFinite(profile.lat) ? [profile.lon, profile.lat] : null;
}

function geodesicRing([lon, lat], radiusKm) {
  const distance = radiusKm / 6371.0088;
  const phi = lat * DEG;
  return Array.from({length: 73}, (_, step) => {
    const bearing = step * 5 * DEG;
    const pointLat = Math.asin(Math.sin(phi) * Math.cos(distance) + Math.cos(phi) * Math.sin(distance) * Math.cos(bearing));
    const pointLon = lon * DEG + Math.atan2(
      Math.sin(bearing) * Math.sin(distance) * Math.cos(phi),
      Math.cos(distance) - Math.sin(phi) * Math.sin(pointLat)
    );
    return [pointLon / DEG, pointLat / DEG];
  });
}

function viewGeometry(filters, group, profiles) {
  const outline = filters.periods?.[group]?.area?.coordinates?.[0] ?? filters.area?.coordinates?.[0] ?? [];
  const radius = filters.point && filters.radius_km ? geodesicRing(filters.point, filters.radius_km) : [];
  const boundaryPoints = [...outline, ...radius];
  const locations = boundaryPoints.length ? boundaryPoints : profiles.map(profileCoordinates).filter(Boolean);
  if (!locations.length) return null;

  const anchor = locations[0][0];
  const wrap = lon => anchor + ((lon - anchor + 540) % 360) - 180;
  const xs = locations.map(([lon]) => wrap(lon));
  const ys = locations.map(([, lat]) => lat);
  const minX = Math.min(...xs), maxX = Math.max(...xs);
  const minY = Math.min(...ys), maxY = Math.max(...ys);
  const centerX = (minX + maxX) / 2;
  const centerY = (minY + maxY) / 2;
  const cosLatitude = Math.max(.02, Math.cos(centerY * DEG));
  const geoWidth = (maxX - minX) * cosLatitude;
  const geoHeight = maxY - minY;
  const minSpan = boundaryPoints.length ? .012 : .26;
  const scale = Math.max(geoWidth, geoHeight, minSpan) / 2;
  const width = Math.max(geoWidth * 1.075, minSpan) / scale;
  const height = Math.max(geoHeight * 1.075, minSpan) / scale;
  return {
    scope: outline.length && radius.length ? 'Area and radius' : outline.length ? 'Selected area' : radius.length ? 'Search radius' : 'Profile extent',
    outline, radius, width, height, wrapGap: 180 * cosLatitude / scale,
    toWorld: ([lon,lat]) => [(wrap(lon) - centerX) * cosLatitude / scale, (lat - centerY) / scale],
    center: [((centerX + 540) % 360) - 180, centerY],
  };
}

function clipLine(a, b, halfWidth, halfHeight) {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  let start = 0, end = 1;
  for (const [p,q] of [[-dx,a[0]+halfWidth],[dx,halfWidth-a[0]],[-dy,a[1]+halfHeight],[dy,halfHeight-a[1]]]) {
    if (p === 0) {
      if (q < 0) return null;
      continue;
    }
    const t = q / p;
    if (p < 0) start = Math.max(start, t);
    else end = Math.min(end, t);
    if (start > end) return null;
  }
  return [[a[0] + start*dx, a[1] + start*dy], [a[0] + end*dx, a[1] + end*dy]];
}

function visibleCoast(rings, geometry) {
  const lines = [];
  for (const ring of rings) {
    for (let i=1; i<ring.length; i++) {
      if (Math.abs(ring[i][0] - ring[i-1][0]) > 180) continue;
      const a = geometry.toWorld(ring[i-1]), b = geometry.toWorld(ring[i]);
      const line = clipLine(a,b,geometry.width/2,geometry.height/2);
      if (line && Math.abs(a[0] - b[0]) <= geometry.wrapGap) lines.push(line);
    }
  }
  return lines;
}

function projectCamera(bounds, yaw, pitch, width, height) {
  const ca = Math.cos(yaw), sa = Math.sin(yaw);
  const cb = Math.cos(pitch), sb = Math.sin(pitch);
  function tilt(x,y,z) {
    const north = x*sa + y*ca;
    return [x*ca - y*sa, -(north*sb + z*cb), -north*cb + z*sb];
  }
  const fitted = bounds.flatMap(([x,y]) => [tilt(x,y,0),tilt(x,y,-WORLD_DEPTH)]);
  const xs = fitted.map(p=>p[0]), ys = fitted.map(p=>p[1]);
  const xMin = Math.min(...xs), xMax = Math.max(...xs);
  const yMin = Math.min(...ys), yMax = Math.max(...ys);
  const pad = width < 430 ? 30 : 54;
  const scale = Math.min((width-2*pad)/(xMax-xMin || 1),(height-74)/(yMax-yMin || 1));
  const centerX = (xMin+xMax)/2, centerY = (yMin+yMax)/2;
  return (x,y,z)=>{
    const [sx,sy,distance] = tilt(x,y,z);
    return [width/2 + (sx-centerX)*scale, height/2 + (sy-centerY)*scale, distance];
  };
}

function measurementColor(value, min, max) {
  const scale = clamp(max === min ? .5 : (value-min)/(max-min),0,1) * (COLORMAP.length-1);
  const index = Math.min(Math.floor(scale),COLORMAP.length-2);
  const [a,b] = COLORMAP.slice(index,index+2);
  return `rgb(${a.map((channel,i)=>Math.round(channel + (b[i]-channel)*(scale-index))).join(' ')})`;
}

function bearingLabel(value, positive, negative) {
  return `${NICE_NUMBER.format(Math.abs(value))}°${value < 0 ? negative : positive}`;
}

/**
 * Mount the local 3D cutaway for one API analysis.
 * loadRows({ bin, group, signal }) resolves to the analysis rows page { rows, total }.
 * inspectProfile(profile) opens the existing profile inspector.
 * coast is an optional array of WGS84 longitude/latitude rings.
 */
export function region3d({analysis, coast = [], variableName, loadRows, inspectProfile}) {
  const {filters, groups, profiles} = analysis;
  const root = el('section','r3d');
  root.setAttribute('aria-label','3D regional cutaway');
  const depthMin = filters.depth_min, depthMax = filters.depth_max, step = filters.bin_m;
  const binCount = Math.ceil((depthMax-depthMin)/step);
  const range = bin => [depthMin + bin*step, Math.min(depthMin + (bin+1)*step,depthMax)];
  const depthZ = depth => -WORLD_DEPTH*(depth-depthMin)/(depthMax-depthMin);
  let group = 0, bin = groups[0]?.bins?.[0]?.bin ?? 0;
  let geometry, coastline = [], groupProfiles = [];
  let rows = [], total = 0, selected, request, drag;
  let yaw = DEFAULT_YAW, pitch = DEFAULT_PITCH;

  const header = el('header','r3d-header');
  const context = el('div','r3d-context');
  const heading = el('h3','','Regional cutaway');
  const subtitle = el('p','r3d-subtitle');
  context.append(heading,subtitle);
  const cameraControls = el('div','r3d-camera');
  const top = control('Top view',()=>{
    pitch=Math.PI/2;
    yaw=0;
    draw();
  });
  const reset = control('Reset angle',()=>{
    pitch=DEFAULT_PITCH;
    yaw=DEFAULT_YAW;
    draw();
  });
  cameraControls.append(top,reset);
  header.append(context,cameraControls);

  const filterRow = el('div','r3d-filters');
  const depth = el('label','r3d-depth');
  const depthCaption = el('span','r3d-depth-label','Depth slice');
  const output = el('output','r3d-depth-output');
  depthCaption.append(output);
  const slider = el('input');
  slider.type='range';
  slider.min='0';
  slider.max=String(binCount-1);
  slider.step='1';
  slider.value=String(bin);
  slider.disabled=binCount<=1;
  slider.setAttribute('aria-label','Depth slice');
  const endpoints = el('span','r3d-endpoints');
  endpoints.append(el('span','',`${NICE_NUMBER.format(depthMin)} m`),el('span','',`${NICE_NUMBER.format(depthMax)} m`));
  depth.append(depthCaption,slider,endpoints);
  filterRow.append(depth);
  if (groups.length > 1) {
    const groupLabel = el('label','r3d-group','Compare period');
    const select = el('select');
    for (const [i,item] of groups.entries()) {
      const option = el('option','',item.label || `Group ${i+1}`);
      option.value=String(i);
      select.append(option);
    }
    select.onchange=()=>{
      group=Number(select.value);
      rebuildGeometry();
      refreshSlice();
    };
    groupLabel.append(select);
    filterRow.append(groupLabel);
  }

  const content = el('div','r3d-content');
  const viewport = el('div','r3d-viewport');
  const scene = svg('svg',{
    class:'r3d-scene',viewBox:'0 0 640 350',tabindex:0,role:'group',
    'aria-label':'3D region plot. Drag or use the arrow keys to rotate. Use Home to reset.',
  });
  const hint = el('p','r3d-viewport-hint','Drag to orbit · ↑ ↓ ← → with focus');
  viewport.append(scene,hint);
  const aside = el('aside','r3d-evidence');
  const evidenceTitle = el('h4','r3d-evidence-title','Slice evidence');
  const status = el('p','r3d-status');
  status.setAttribute('aria-live','polite');
  const legend = el('div','r3d-legend');
  const markers = el('div','r3d-contributors');
  const details = el('div','r3d-selected');
  details.setAttribute('aria-live','polite');
  aside.append(evidenceTitle,status,legend,details,markers);
  content.append(viewport,aside);
  const methods = el('p','r3d-methods',
    'Dots show sampled readings at their derived depths. The plane marks the selected depth slice. Vertical distance is exaggerated.');
  root.append(header,filterRow,content,methods);

  function rebuildGeometry() {
    const belongs = profile => !profile.groups || profile.groups.includes(group);
    groupProfiles = profiles.filter(belongs);
    geometry = viewGeometry(filters,group,groupProfiles.length ? groupProfiles : profiles);
    coastline = geometry && depthMin === 0 ? visibleCoast(coast,geometry) : [];
    subtitle.textContent=geometry
      ? `${geometry.scope} · ${bearingLabel(geometry.center[1],'N','S')}, ${bearingLabel(geometry.center[0],'E','W')}`
      : 'No matching location for this analysis';
  }

  function draw() {
    scene.replaceChildren();
    const width = viewport.clientWidth || 640;
    const height = viewport.clientHeight || 350;
    scene.setAttribute('viewBox',`0 0 ${width} ${height}`);
    top.setAttribute('aria-pressed',String(pitch > 89*DEG));
    if (!geometry) {
      scene.append(svg('text',{x:width/2,y:height/2,fill:'#a5c3d6','text-anchor':'middle'},
        'Select an area or run a search to view the cutaway.'));
      return;
    }
    const x=geometry.width/2, y=geometry.height/2;
    const corners=[[-x,-y],[x,-y],[x,y],[-x,y]];
    const project=projectCamera(corners,yaw,pitch,width,height);
    const precise=points=>points.map(p=>p.slice(0,2).map(n=>n.toFixed(2)).join(',')).join(' ');
    function polygon(coords,z,attrs={}) {
      return svg('polygon',{points:precise(coords.map(p=>project(...p,z))),...attrs});
    }
    function axisLine(a,b,attrs={}) {
      const p=project(...a), q=project(...b);
      return svg('line',{x1:p[0],y1:p[1],x2:q[0],y2:q[1],...attrs});
    }
    const classed=(name)=>({class:name});
    const contextLayer=svg('g',{'pointer-events':'none'});
    const walls=corners.map((a,i)=>{
      const b=corners[(i+1)%corners.length];
      const quad=[project(...a,0),project(...b,0),project(...b,-WORLD_DEPTH),project(...a,-WORLD_DEPTH)];
      return {quad,distance:quad.reduce((sum,v)=>sum+v[2],0)/4};
    }).sort((a,b)=>a.distance-b.distance);
    for (const wall of walls.slice(0,2)) contextLayer.append(svg('polygon',{
      points:precise(wall.quad),class:'r3d-wall',
    }));
    for (let i=1;i<=4;i++) contextLayer.append(polygon(corners,-i*WORLD_DEPTH/4,classed('r3d-level')));
    contextLayer.append(polygon(corners,0,classed('r3d-surface')));
    for (let i=1;i<8;i++) {
      const east=-x+i*2*x/8, north=-y+i*2*y/8;
      contextLayer.append(
        axisLine([east,-y,0],[east,y,0],classed('r3d-grid')),
        axisLine([-x,north,0],[x,north,0],classed('r3d-grid'))
      );
    }
    if (coastline.length) {
      const segments=coastline.map(([a,b])=>{
        const p=project(...a,0),q=project(...b,0);
        return `M${p[0].toFixed(1)},${p[1].toFixed(1)} L${q[0].toFixed(1)},${q[1].toFixed(1)}`;
      });
      contextLayer.append(svg('path',{d:segments.join(' '),class:'r3d-coast'}));
    }
    if (geometry.outline.length) {
      contextLayer.append(polygon(geometry.outline.map(geometry.toWorld),0,classed('r3d-outline')));
    }
    if (geometry.radius.length) {
      contextLayer.append(polygon(geometry.radius.map(geometry.toWorld),0,classed('r3d-outline r3d-radius')));
    }
    const [low,high]=range(bin);
    const slice=depthZ((low+high)/2);
    contextLayer.append(polygon(corners,slice,classed('r3d-slice')));
    for (const profile of groupProfiles) {
      const p=profileCoordinates(profile);
      if (!p) continue;
      const [gx,gy]=geometry.toWorld(p);
      contextLayer.append(axisLine([gx,gy,0],[gx,gy,slice],classed('r3d-cast')));
      const [px,py]=project(gx,gy,0);
      contextLayer.append(svg('circle',{cx:px,cy:py,r:2.35,class:'r3d-cast-dot'}));
    }
    const corner=[...corners].sort((a,b)=>project(...a,0)[0]-project(...b,0)[0])[0];
    contextLayer.append(axisLine([...corner,0],[...corner,-WORLD_DEPTH],classed('r3d-depth-axis')));
    const labelLeft = project(...corner,0)[0] > 46;
    for (let i=0;i<=4;i++) {
      if (pitch>74*DEG && i>0) break;
      const [px,py]=project(...corner,-i*WORLD_DEPTH/4);
      const label=i===0&&depthMin===0?'Surface':`${NICE_NUMBER.format(depthMin+(depthMax-depthMin)*i/4)} m`;
      contextLayer.append(svg('text',{
        x:px+(labelLeft?-7:7),y:py+3,class:'r3d-axis-label','text-anchor':labelLeft?'end':'start',
      },label));
    }
    const northA=project(0,0,0), northB=project(0,1,0);
    const angle=Math.atan2(northB[1]-northA[1],northB[0]-northA[0]);
    const compass=[width-39,41];
    contextLayer.append(svg('circle',{cx:compass[0],cy:compass[1],r:17,class:'r3d-compass'}));
    contextLayer.append(svg('path',{d:'M 11 0 L -6 -4 L -3 0 L -6 4 Z',class:'r3d-north-arrow',
      transform:`translate(${compass[0]} ${compass[1]}) rotate(${angle/DEG})`}));
    contextLayer.append(svg('text',{x:compass[0],y:compass[1]-21,'text-anchor':'middle',class:'r3d-axis-label'},'N'));
    scene.append(contextLayer);

    const values=rows.map(row=>row.value), min=Math.min(...values), max=Math.max(...values);
    const uniform=new Set(rows.map(row=>row.unit)).size===1;
    const points=rows.flatMap(row=>{
      const pos=profileCoordinates(row);
      return Number.isFinite(row.depth_m)&&pos ? [{row,point:project(...geometry.toWorld(pos),depthZ(row.depth_m))}] : [];
    });
    points.sort((a,b)=>a.point[2]-b.point[2]);
    for (const {row,point:[px,py]} of points) {
      const mark=svg('circle',{
        cx:px,cy:py,r:row===selected?6:4.8,class:row===selected?'r3d-point r3d-point-active':'r3d-point',
        fill:uniform&&Number.isFinite(row.value)?measurementColor(row.value,min,max):'#63dfd7',
        'data-sample':String(row.profile_id),
      });
      mark.append(svg('title',{},`${VALUE_NUMBER.format(row.value)} ${row.unit} · ${NICE_NUMBER.format(row.depth_m)} m · Float ${row.wmo}`));
      mark.addEventListener('click',()=>chooseReading(row));
      scene.append(mark);
    }
  }

  function chooseReading(row) {
    selected=row;
    draw();
    details.replaceChildren();
    if (!row) {
      details.hidden=true;
      return;
    }
    details.hidden=false;
    const value=el('strong','r3d-selected-value',`${VALUE_NUMBER.format(row.value)} ${row.unit}`);
    const metadata=el('p','',`${VALUE_NUMBER.format(row.depth_m)} m · Float ${row.wmo} · ${row.time.slice(0,10)} UTC`);
    details.append(value,metadata);
    const profile=profiles.find(p=>p.id===row.profile_id);
    if (profile && inspectProfile) details.append(control('Open float profile',()=>inspectProfile(profile)));
  }

  function updateEvidence() {
    const current=groups[group]?.bins?.find(item=>item.bin===bin);
    const parts=[`${NICE_NUMBER.format(total)} ${total===1?'reading':'readings'}`];
    if (current) parts.push(`${current.profile_count} ${current.profile_count===1?'profile':'profiles'}`);
    status.textContent=total
      ? parts.join(' · ') + (rows.length<total ? ` · ${NICE_NUMBER.format(rows.length)} plotted` : '')
      : 'This depth slice has no accepted observations.';
    legend.replaceChildren();
    markers.replaceChildren();
    if (!rows.length) return;
    const values=rows.map(row=>row.value);
    const units=[...new Set(rows.map(row=>row.unit))];
    const label=el('span','r3d-legend-label',
      units.length===1?`${variableName || filters.variable} (${units[0]})`:'Samples have different units');
    legend.append(label);
    if (units.length===1) {
      const ramp=el('div','r3d-ramp');
      const ends=el('div','r3d-ramp-ends');
      ends.append(el('span','',VALUE_NUMBER.format(Math.min(...values))),el('span','',VALUE_NUMBER.format(Math.max(...values))));
      legend.append(ramp,ends);
    }
    const perProfile=new Map();
    for (const row of rows) {
      if (!perProfile.has(row.profile_id)) perProfile.set(row.profile_id,[]);
      perProfile.get(row.profile_id).push(row);
    }
    const picker=el('label','r3d-reading-select','Inspect a reading');
    const select=el('select');
    const placeholder=el('option','','Choose a float reading');
    placeholder.value='';
    select.append(placeholder);
    const readable=[];
    for (const readings of perProfile.values()) {
      const first=readings[0];
      const set=el('optgroup');
      set.label=`Float ${first.wmo} · ${first.time.slice(0,10)}`;
      for (const row of readings) {
        const option=el('option','',`${VALUE_NUMBER.format(row.depth_m)} m · ${VALUE_NUMBER.format(row.value)} ${row.unit}`);
        option.value=String(readable.length);
        readable.push(row);
        set.append(option);
      }
      select.append(set);
    }
    select.onchange=()=>chooseReading(select.value===''?null:readable[Number(select.value)]);
    picker.append(select);
    markers.append(picker);
  }

  function refreshSlice() {
    request?.abort();
    const [lo,hi]=range(bin);
    const label=`${NICE_NUMBER.format(lo)}–${NICE_NUMBER.format(hi)} m`;
    output.textContent=label;
    slider.setAttribute('aria-valuetext',label);
    rows=[];
    total=0;
    legend.replaceChildren();
    markers.replaceChildren();
    chooseReading(null);
    const expected=groups[group]?.bins?.find(item=>item.bin===bin);
    if (!expected) {
      updateEvidence();
      return;
    }

    status.textContent='Loading slice evidence…';
    const next=new AbortController();
    request=next;
    Promise.resolve().then(()=>loadRows({bin,group,signal:next.signal})).then(payload=>{
      if (next.signal.aborted) return;
      rows=payload.rows.filter(row=>Number.isFinite(row.value) && Number.isFinite(row.depth_m) && profileCoordinates(row));
      total=payload.total;
      updateEvidence();
      draw();
    }).catch(error=>{
      if (next.signal.aborted || error.name==='AbortError') return;
      status.textContent='Could not load this depth slice.';
      markers.replaceChildren(control('Retry',refreshSlice));
    });
  }

  slider.addEventListener('input',()=>{
    bin=Number(slider.value);
    refreshSlice();
  });
  scene.addEventListener('pointerdown',event=>{
    if (event.button!==0||event.target.closest('.r3d-point')) return;
    drag=[event.clientX,event.clientY,yaw,pitch];
    scene.setPointerCapture(event.pointerId);
    scene.classList.add('r3d-dragging');
  });
  scene.addEventListener('pointermove',event=>{
    if (!drag) return;
    yaw=drag[2]+(event.clientX-drag[0])*DEG*.68;
    pitch=clamp(drag[3]+(event.clientY-drag[1])*DEG*.62,8*DEG,Math.PI/2);
    draw();
  });
  scene.addEventListener('lostpointercapture',()=>{
    drag=null;
    scene.classList.remove('r3d-dragging');
  });
  scene.addEventListener('keydown',event=>{
    if (!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home'].includes(event.key)) return;
    event.preventDefault();
    if (event.key==='Home') {
      reset.click();
      return;
    }
    if (event.key==='ArrowLeft') yaw-=10*DEG;
    if (event.key==='ArrowRight') yaw+=10*DEG;
    if (event.key==='ArrowUp') pitch=clamp(pitch+8*DEG,8*DEG,Math.PI/2);
    if (event.key==='ArrowDown') pitch=clamp(pitch-8*DEG,8*DEG,Math.PI/2);
    draw();
  });

  rebuildGeometry();
  refreshSlice();
  if (typeof ResizeObserver==='function') {
    const observer=new ResizeObserver(()=>{
      if (!root.isConnected) {
        observer.disconnect();
        request?.abort();
        return;
      }
      draw();
    });
    observer.observe(viewport);
  }
  return root;
}

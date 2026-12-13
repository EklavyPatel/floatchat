// Local east/north camera. Horizontal and vertical scales are deliberately independent.
const clamp=(x,min,max)=>Math.max(min,Math.min(max,x));
const mix=(a,b,t)=>a+(b-a)*t;
const TAU=2*Math.PI;
export function diveCamera(canvas,onPick){
  const ctx=canvas.getContext('2d');
  let w,h,angle=-.56,tilt=.31,zoom=1,drag,marks=[],data,frame,start;
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
  function resize(){
    const ratio=Math.min(devicePixelRatio,2);
    w=canvas.clientWidth;h=canvas.clientHeight;
    canvas.width=w*ratio;canvas.height=h*ratio;
    ctx.setTransform(ratio,0,0,ratio,0,0);
    paint();
  }
  const observer=new ResizeObserver(resize);
  observer.observe(canvas);
  function paint(now=performance.now()){
    if(!w||!h||!data)return;
    const {rows,index,terrain,full}=data,active=rows[index];
    const deep=Math.max(1,rows.at(-1).depth_m);
    const extent=full&&terrain?Math.max(deep,...terrain.grid.map(x=>-x)):deep;
    const progress=reduced?1:clamp((now-start)/980,0,1);
    const ease=1-(1-progress)**3;
    const a=angle+(1-ease)*.68,t=tilt+(1-ease)*.45;
    const size=Math.min(w*.45,h*.60)*zoom*(.8+.2*ease);
    const axis=h*.59*zoom;
    const cy=h*.48+(h*.5-axis*active.depth_m/extent)*.17*(zoom-1);
    function project(x,y,z){
      const north=x*Math.sin(a)+y*Math.cos(a),east=x*Math.cos(a)-y*Math.sin(a);
      const up=(.5-z/extent)*axis;
      const away=north*size*Math.cos(t)-up*Math.sin(t);
      const scale=1/(1+away/(h*3.8));
      return [w*.5+east*size*scale,cy-(up*Math.cos(t)+north*size*Math.sin(t))*scale,away];
    }
    function line(points,stroke,width=1,fill){
      ctx.beginPath();
      points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));
      if(fill){ctx.closePath();ctx.fillStyle=fill;ctx.fill();}
      if(stroke){ctx.lineWidth=width;ctx.strokeStyle=stroke;ctx.stroke();}
    }
    function dot(p,r,color){
      ctx.fillStyle=color;ctx.beginPath();ctx.arc(p[0],p[1],r,0,TAU);ctx.fill();
    }
    const gradient=ctx.createLinearGradient(0,0,0,h);
    gradient.addColorStop(0,'#0c5771');gradient.addColorStop(.38,'#08314e');gradient.addColorStop(1,'#030e21');
    ctx.fillStyle=gradient;ctx.fillRect(0,0,w,h);
    for(let i=0;i<14;i++){
      const x=w*(.1+i*.056);
      line([[x,0],[x+3+i%4*6,0],[x-w*.23,h*.88],[x-w*.36,h*.82]],null,0,'#84e9ff06');
    }
    for(let i=0;i<170;i++){
      const p=project(Math.sin(13*i)*1.4,Math.sin(i*5.71),((i*73)%173)/173*extent);
      dot(p,i%5?.75:1.35,'#b2fbff38');
    }
    const square=z=>[[-.7,-.7],[.7,-.7],[.7,.7],[-.7,.7],[-.7,-.7]].map(([x,y])=>project(x,y,z));
    const corners=square(0);
    for(let i=0;i<4;i++)line([corners[i],square(extent)[i]],'#afeaff38');
    if(full&&terrain){
      const mesh=[];
      function vertex(i,j){
        const z=Math.max(0,-terrain.grid[j*11+i]);
        return project((i-5)*.14,(j-5)*.14,z);
      }
      for(let j=0;j<10;j++)for(let i=0;i<10;i++){
        const vs=[vertex(i,j),vertex(i+1,j),vertex(i+1,j+1),vertex(i,j+1)];
        mesh.push({vs,dist:vs.reduce((v,p)=>v+p[2],0),z:-terrain.grid[j*11+i]});
      }
      mesh.sort((a,b)=>b.dist-a.dist).forEach(({vs,z})=>
        line(vs,'#6bd7dc66',.8,'hsl(189 54% '+(53-35*clamp(z/extent,0,1))+'%)'));
    }
    for(let i=0;i<=4;i++){
      const z=i*extent/4;
      if(!full||i<4)line(square(z),'#b8e8ff26');
      const p=project(0,0,z);
      line([[13,p[1]],[23,p[1]]],'#bde5fa8f');
      ctx.font='11px monospace';ctx.fillStyle='#c1d9ed';ctx.fillText(Math.round(z)+' m',29,p[1]+4);
    }
    line(corners,'#55dcff91',1.2,'#53cbe817');
    for(let i=0;i<=14;i++){
      const n=(i-7)/10;
      line([project(n,-.7,0),project(n,.7,0)],'#7cd8ef32');
      line([project(-.7,n,0),project(.7,n,0)],'#7cd8ef32');
    }
    const z=active.depth_m;
    line(square(z),'#6ef5d5b0',1.3,'#27edcb1c');
    line([project(-.7,0,z),project(.7,0,z)],'#6ef5d597');
    line([project(0,-.7,z),project(0,.7,z)],'#6ef5d597');
    const values=rows.map(r=>r.value),min=Math.min(...values),max=Math.max(...values);
    marks=rows.map((r,i)=>{
      const normalized=(r.value-min)/(max-min||1);
      const p=project(.52*(normalized-.5),0,r.depth_m);
      const center=project(0,0,r.depth_m);
      line([center,p],'#82e7ff54');
      dot(center,1.7,'#ade8fc96');
      dot(p,3,'hsl('+(211-185*normalized)+' 94% 69%)');
      return p;
    });
    const p=marks[index],side=p[0]>w*.58?-1:1;
    dot(p,17,'#52f4d334');dot(p,8,'#38e8be');dot(p,4,'white');
    const label=active.value.toFixed(2)+' '+active.unit;
    ctx.font='bold 13px system-ui';
    const width=ctx.measureText(label).width+18;
    const left=clamp(p[0]+side*32-(side<0?width:0),8,w-width-8);
    const top=clamp(p[1]-34,12,h-38);
    line([p,[left+width/2,top+14]],'#a4f2e6');
    ctx.fillStyle='#befcef';ctx.beginPath();ctx.roundRect(left,top,width,28,7);ctx.fill();
    ctx.fillStyle='#052535';ctx.fillText(label,left+9,top+19);
    if(progress<1){cancelAnimationFrame(frame);frame=requestAnimationFrame(paint);}
  }
  canvas.onpointerdown=e=>{
    canvas.setPointerCapture(e.pointerId);
    drag=[e.clientX,e.clientY,angle,tilt];
  };
  canvas.onpointermove=e=>{
    if(!drag)return;
    angle=drag[2]+(e.clientX-drag[0])*.009;
    tilt=clamp(drag[3]+(e.clientY-drag[1])*.005,.01,1.1);paint();
  };
  canvas.onpointercancel=()=>{drag=null;};
  canvas.onpointerup=e=>{
    if(drag&&Math.hypot(e.clientX-drag[0],e.clientY-drag[1])<5){
      let distance=24,pick=-1;
      marks.forEach(([x,y],i)=>{
        const d=Math.hypot(e.offsetX-x,e.offsetY-y);
        if(d<distance){distance=d;pick=i;}
      });
      if(pick>=0)onPick(pick);
    }
    drag=null;
  };
  return {
    set(next){
      if(data?.rows!==next.rows)start=performance.now();
      data=next;paint();
    },
    turn(n){angle+=n;paint();},
    zoom(n){zoom=clamp(zoom+n,.7,1.55);paint();},
    reset(){angle=-.56;tilt=.31;zoom=1;paint();},
    close(){observer.disconnect();cancelAnimationFrame(frame);}
  };
}

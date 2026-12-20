'use strict';
// The archipelago and the Java detail have separate cameras. All positions,
// leader lines and labels are measured in CSS pixels on a single chart.
const $=q=>document.querySelector(q);
const frame=$('#map'), canvas=$('#chart'), c=canvas.getContext('2d',{alpha:false});
let w=0,h=0,active=null,within=sites,markers=[],hover=null,pinSize=19;
let dragged=false,mode='all',sheet=null,gesture,scheduled=0;
const pointers=new Map();
const paper='#fffefa',ink='#35291e',red='#91351e';

const ranges=[
 [96,4.7,97,3.6,98,2.6,98.9,1,99.8,.1,100.5,-.5,101.3,-1.7,102.6,-3.3,104.1,-4.8],
 [106.74,-6.72,107.1,-6.78,107.58,-6.77,107.73,-7.31,108.4,-6.89,109.22,-7.24,109.92,-7.22,110.07,-7.38,110.44,-7.46,110.44,-7.54,111.19,-7.63,111.76,-7.81,112.3,-7.93,112.59,-7.76,112.92,-7.94,112.92,-8.11,113.57,-7.98,114.05,-8.13,114.24,-8.06,115.38,-8.24,115.5,-8.34,116.46,-8.42,118,-8.24,120.7,-8.8,121.8,-8.77,122.78,-8.6],
 [119.9,-4.8,120.1,-3.5,120.3,-2.4,120.6,-1.7,124.8,1.35,127.3,.8,129.87,-4.52,130,-3.2,136.1,-4.1,137.2,-4.1,138.6,-4.1,140,-4.3],
 [114.5,1.4,115.6,2.4,116.6,5.9,110.6,-.5,112,.4,114.5,-.3]
];
function segment(x,y,u,v,color,width=1){
 c.beginPath();c.moveTo(x,y);c.lineTo(u,v);c.strokeStyle=color;c.lineWidth=width;c.stroke()
}
// Set names by ink bounds. The hand has long swashes and an asymmetric
// baseline, so the advance width alone would clip letters at the neatline.
const hand=size=>size+'px ChartHand, serif';
const note=size=>size+'px ChartNote, serif';
function lettering(label,font,angle=0){
 c.font=font;c.textAlign='left';c.textBaseline='alphabetic';
 const m=c.measureText(label);
 const left=m.actualBoundingBoxLeft,right=m.actualBoundingBoxRight;
 const top=m.actualBoundingBoxAscent,bottom=m.actualBoundingBoxDescent;
 const width=(left+right)/2,height=(top+bottom)/2;
 const sin=Math.abs(Math.sin(angle)),cos=Math.abs(Math.cos(angle));
 return {label,font,angle,width,height,x:(left-right)/2,y:(top-bottom)/2,
  a:width*cos+height*sin+2,b:width*sin+height*cos+2}
}
function drawText(ctx,word,x,y,color,halo){
 ctx.save();ctx.translate(x,y);ctx.rotate(word.angle);
 ctx.font=word.font;ctx.textAlign='left';ctx.textBaseline='alphabetic';
 ctx.lineJoin='round';ctx.lineWidth=halo;ctx.strokeStyle=paper+'de';
 ctx.strokeText(word.label,word.x,word.y);
 ctx.fillStyle=color;ctx.fillText(word.label,word.x,word.y);ctx.restore()
}
function inscribe(word,x,y,color=ink,halo=2,item=null){
 if(!item)return drawText(c,word,x,y,color,halo);
 // Stamp the same lettering at fractional positions throughout a pan.
 // Composite the halo and fill together, so a faint name casts no shadow.
 const stamp=inkStamp(item);
 const w=stamp.width/3,h=stamp.height/3;
 c.drawImage(stamp,x-w/2,y-h/2,w,h)
}
function project(p,x,y){return [p.mx+(x-p.x)*p.s,p.my+(p.y-y)*p.s]}
function visible(p,x,y,pad=0){return x>p.left+pad&&x<p.right-pad&&y>p.top+pad&&y<p.bottom-pad}
function paintLand(p){
 const {s,mx,my}=p;
 // Crossfade adjacent pen widths, keeping both impressions during a zoom.
 const unit=Math.max(16,2**Math.floor(Math.log2(s)));
 if(p.washes?.[0].unit!==unit){
  p.washes=[unit,2*unit].map(u=>p.washes?.find(a=>a.unit===u)||{unit:u,shapes:paths.map(()=>[])})
 }
 c.save();c.translate(mx-p.x*s,my+p.y*s);c.scale(s,s);
 c.lineJoin=c.lineCap='round';
 const scale=2**Math.ceil(Math.log2(s)),accent=reveal(s,48,2);
 const pad=22; // maximum reach of the inland wash just before a scale change
 const west=p.x+(p.left-mx-pad)/s,east=p.x+(p.right-mx+pad)/s;
 const north=-p.y+(p.top-my-pad)/s,south=-p.y+(p.bottom-my+pad)/s;
 for(const [group,items] of paths.entries()){
  const coast=group===1,road=group===3||group===5;
  const pen=coast?shorePen:linePens[group];
  // For hairlines, blend the two nib sizes only around their midpoint.
  const blend=coast?smooth(s/unit-1):smooth((s/unit-1.2)/.6);
  // Crossfading two pen sizes should not suddenly double the ink at
  // the first level that resolves the nib. Let the fibres emerge slowly.
  const edge=coast?1:group===0?.72:road?.48:.5*reveal(s,80,2)+.22*reveal(s,440,1);
  const base=road?reveal(s,group===3?105:360,.55):1;
  if(!base)continue;
  for(const a of items){
   if(a.l>east||a.r<west||a.t>south||a.b<north)continue;
   // One fade for an entire course, even when split into drawing chunks.
   // A feeder never starts earlier than the water that receives it.
   const opacity=a.start?reveal(s,a.start,1.06):base;
   if(!opacity)continue;
   const {p:path}=atScale(a,scale);
   // Finish both levels of the wash before applying the darker edge.
   let first,second;
   for(const layer of p.washes){
    const alpha=(layer.unit===unit?1-blend:blend)*opacity*edge;
    // Preserve the centreline fade even when the extra edge is fainter
    // than a single step of 8-bit ink after compositing.
    if(!alpha||(!coast&&(layer.unit<128||alpha<.006)))continue;
    const line=coast?atScale(a,layer.unit):a;
    const shape=layer.shapes[group][a.index]??=strokeLayers(line,layer.unit,pen);
    if(coast)layWash(c,shape,alpha,pen);
    if(layer.unit===unit)first=shape;
    else second=shape
   }
   if(first)penEdge(c,first,(1-blend)*opacity*edge,pen);
   if(second)penEdge(c,second,blend*opacity*edge,pen);
   c.globalAlpha=opacity;
   if(road){
    c.strokeStyle=group===3?'#8f572c98':'#a56a3e78';c.lineWidth=(group===3?2:1.45)/s;c.stroke(path);
    c.strokeStyle='#fff8ea';c.lineWidth=(group===3?1:.68)/s;c.stroke(path);continue
   }
   if(group===6){
    c.fillStyle='#4e888452';c.fill(path);
    c.strokeStyle='#32676398';c.lineWidth=.72/s;c.stroke(path);continue
   }
   if(group===2||group===4){
    c.strokeStyle=group===2?'#346767b8':'#437b798f';
    c.lineWidth=(group===2?1.1+.31*reveal(s,170,2):.7)/s;c.stroke(path);continue
   }
   if(coast){
    stipple(c,a.marks,s);
    inkCoast(c,path,s,accent);
    continue
   }
   if(accent){
    c.globalAlpha=accent;
    c.strokeStyle='#794b263d';c.lineWidth=1.8/s;c.stroke(path);
    c.globalAlpha=1
   }
   c.strokeStyle='#66472b';c.lineWidth=.85/s;c.stroke(path)
  }
 }
 c.restore()
}
// The extent in tools/archipelago.py closes neighbouring countries with
// straight segments. On tall or very wide sheets the cuts can be visible.
// Run the ink out over the last five degrees, before ruling the bearings.
function fadeSurveyEdges(p){
 const {left,right,top,bottom,s}=p;
 const [west,north]=project(p,82,21),[east,south]=project(p,156,-24);
 const span=5*s;
 function edge(x,y,dx,dy){
  const fade=c.createLinearGradient(x,y,x+dx,y+dy);
  fade.addColorStop(0,paper);
  fade.addColorStop(.12,paper);
  fade.addColorStop(.5,paper+'90');
  fade.addColorStop(1,paper+'00');
  c.fillStyle=fade;
  c.fillRect(dx?x-Math.sign(dx)*2:left,dy?y-Math.sign(dy)*2:top,
             dx?dx+Math.sign(dx)*2:right-left,dy?dy+Math.sign(dy)*2:bottom-top)
 }
 if(west+span>left)edge(west,top,span,0);
 if(east-span<right)edge(east,top,-span,0);
 if(north+span>top)edge(left,north,0,span);
 if(south-span<bottom)edge(left,south,0,-span)
}
function paintWater(p,rects=[],prepare=false){
 const {left,right,top,bottom,s}=p;
 const rose=!p.detail&&mode==='all';
 const [[x,y],second]=p.poles.map(([lon,lat])=>project(p,lon,lat));
 c.fillStyle=paper;c.fillRect(left,top,right-left,bottom-top);
 if(!prepare){paintLand(p);fadeSurveyEdges(p)}
 // The compass lines share the chart's projection. Ink spreads a
 // little as the paper enlarges, then recedes behind local lettering.
 const scale=s/p.base,weight=Math.min(1.5,scale**.24);
 c.save();c.globalCompositeOperation='multiply';
 c.globalAlpha=.65-.4*reveal(scale,1,6);
 const tint=color=>rulingInk(c,color,x,y,s/110);
 const ordinary=tint('#81501f51'),cardinal=tint('#b83b1e66');
 for(const [a,b] of [[x,y],second]){
  const reach=Math.hypot(Math.max(a-left,right-a),Math.max(b-top,bottom-b));
  for(let i=0;i<16;i++){
   const vx=reach*Math.cos(i*Math.PI/16),vy=reach*Math.sin(i*Math.PI/16);
   segment(a-vx,b-vy,a+vx,b+vy,i%4?ordinary:cardinal,weight*(i%4?.66:.85))
  }
 }
 c.restore();
 if(!prepare)paintRelief(p);
 const frameOpacity=p.javaPlan?1-reveal(s,p.javaPlan.base*.78,.28):1-reveal(p.z,1,.22);
 if(rose&&frameOpacity>0){
  c.save();c.globalAlpha=frameOpacity;
  const radius=Math.min(42,p.base*1.79);
  compass(x,y,radius);
  rects.push([x-radius,y-1.86*radius,x+radius,y+radius,frameOpacity]);
  const [l,t]=project(p,104.9,-5.7),[r,b]=project(p,116.2,-9.15);
  c.strokeStyle=rulingInk(c,red,l,t);c.lineWidth=1;c.setLineDash([4,2]);c.strokeRect(l,t,r-l,b-t);
  c.restore()
 }
}
const labels=[
 ['Sumatra',101,-.25,.79],['Kalimantan',113.45,-.1,0],['Sulawesi',121,-1.35,0],
 ['Papua',137.75,-3.9,0],['Maluku',128,-2.2,0],['Laut Jawa',110.2,-4.75,0,1],
 ['Samudra Hindia',104.5,-11.35,0,1],['Laut Banda',127.55,-5.65,0,1],
 ['Samudra Pasifik',135.8,5.1,0,1],['Laut Timor',126.8,-11.6,0,1],
 ['Laut Sulawesi',122,3.3,0,1],
 ['Laut Arafura',136,-8.8,0,1],['Laut Cina Selatan',109,5.1,0,1],
 ['Malaysia',102.5,4.05,.7,2],['Filipina',123.9,10.6,0,2],
 ['Timor Leste',126,-8.92,0,2],['Australia',134,-14.7,0,2],
 ['Jawa',107.82,-7.18,0,3],['Bali',115.18,-8.4,0,3],
 ['Laut Jawa',111.27,-5.98,0,4],['Samudra Hindia',108.8,-8.87,0,4]
];
// Longitude, latitude, channel direction and earliest readable scale.
// Give each bay one water anchor even on a chart with little room.
const coastalNames=[
 ['Selat Makassar',118.5,-1.05,-1.38,34],['Selat Sunda',105.71,-6.14,-1,110],
 ['Selat Bali',114.415,-8.35,-1.35,350],['Selat Madura',113.38,-7.42,0,115],
 ['Selat Lombok',115.795,-8.47,-1.38,155],['Teluk Jakarta',106.86,-6.02,0,420],
 ['Teluk Palabuhanratu',106.43,-7.02,0,720],['Teluk Banten',106.17,-5.98,0,850],
 ['Teluk Benoa',115.201,-8.75,0,3100]
];
function collides(rects,x,y,a,b){
 return rects.some(([l,t,r,d])=>x+a>l&&x-a<r&&y+b>t&&y-b<d)
}
// Assign each rank a place once on the fitted chart. Every later camera
// uses the same offsets, including when a neighbour leaves the viewport.
function pinPlan(p,rects){
 const d=pinSize,span=d+3,r=d/2+1;
 const used=[];
 for(const s of sites){
  if(s.isInset!==p.detail)continue;
  const [x,y]=project(p,s.lon,s.lat);
  let placed=false,X,Y;
  function free(gap){
   return visible(p,X,Y,r+2)&&!collides(rects,X,Y,r+1,r+1)&&
    !used.some(m=>(m.X-X)**2+(m.Y-Y)**2<(gap-.1)**2)
  }
  for(let ring=0;ring<16&&!placed;ring++){
   const n=Math.max(1,ring*6);
   for(let i=0;i<n;i++){
    const a=i/n*2*Math.PI-Math.PI/2;
    X=x+ring*span*Math.cos(a);Y=y+ring*span*Math.sin(a);
    if(free(span)){placed=true;break}
   }
  }
  if(!placed){
   let best=Infinity,nearest;
   for(X=p.left+r+2.5;X<p.right-r;X+=3)for(Y=p.top+r+2.5;Y<p.bottom-r;Y+=3){
    const dist=(x-X)**2+(y-Y)**2;
    if(dist<best&&free(d+1)){best=dist;nearest=[X,Y]}
   }
   if(!nearest)continue;
   [X,Y]=nearest
  }
  used.push({s,x,y,X,Y})
 }
 // Eliminate crossed leaders by exchanging endpoints when it shortens
 // the pair. In this order, spreading the anchors initially opens gaps.
 for(let pass=0;pass<used.length;pass++){
  let changed=false;
  for(const a of used)for(const b of used){
   if((a.X-b.X)*(a.x-b.x)+(a.Y-b.Y)*(a.y-b.y)>=0)continue;
   [a.X,b.X]=[b.X,a.X];[a.Y,b.Y]=[b.Y,a.Y];changed=true
  }
  if(!changed)break
 }
 // A nonnegative dot product above guarantees that each pair only
 // spreads apart as we zoom. Keep the leader constant in screen space.
 return {base:p.base,pins:used.map(({s,x,y,X,Y})=>({s,dx:X-x,dy:Y-y}))}
}
function projectPins(p,plan,opacity=1,except=null){
 for(const {s,dx,dy} of plan.pins){
  if(s!==except)placePin(p,s,dx,dy,opacity)
 }
}
function placePin(p,s,dx,dy,alpha){
 const [x,y]=project(p,s.lon,s.lat),X=x+dx,Y=y+dy;
 const r=pinSize/2;
 if(!within.includes(s))return;
 const opacity=alpha*clearance(p,X,Y,r,r,2);
 if(opacity<=0)return;
 if(Math.hypot(dx,dy)>r){
  c.save();c.globalAlpha=opacity;
  segment(x,y,X,Y,rulingInk(c,'#383228ac',x,y),.83);c.beginPath();c.arc(x,y,1.6,0,Math.PI*2);c.fillStyle=ink;c.fill();
  c.restore()
 }
 markers.push({s,X,Y});
 s.button.style.opacity=opacity;
 s.button.hidden=false;
 s.button.style.transform='translate('+(X-r)+'px,'+(Y-r)+'px)'
}
let controls=[];
const locator=$('#locator');
function placePins(p){
 projectPins(p,p.plan);
 if(!p.javaPlan)return;
 const plan=p.javaPlan,ratio=p.s/plan.base;
 const group=within.filter(s=>s.isInset);
 const selected=active?.isInset?active:group.length===1?group[0]:null;
 if(selected){
  // Transfer an already visible number to its full leader before the
  // other Java pins arrive, even when zoom reverses mid-transition.
  const {dx,dy}=plan.pins.find(m=>m.s===selected);
  const f=smooth((ratio-p.base/plan.base)/(1-p.base/plan.base));
  placePin(p,selected,dx*f,dy*f,1);
  if(f<1){
   const [x,y]=project(p,selected.lon,selected.lat),r=pinSize/2+1;
   p.fixed.push([x+dx*f-r,y+dy*f-r,x+dx*f+r,y+dy*f+r])
  }
 }
 if(ratio>=1){projectPins(p,plan,reveal(ratio,1,.19),selected);return}
 if(group.length<2)return;
 const [x,y]=project(p,110.55,-9.15);
 const width=150,height=36;
 const X=Math.max(p.left+width/2+3,Math.min(p.right-width/2-48,x)),Y=y+34;
 const opacity=(1-reveal(ratio,.78,.28))*clearance(p,X,Y,width/2,height/2,6)*
  smooth(Math.min(x-p.left,p.right-x)/12);
 if(!opacity)return;
 p.showLocator=true;
 locator.style.opacity=opacity;
 locator.style.transform='translate('+(X-width/2)+'px,'+(Y-height/2)+'px)';
 const count=locator.querySelector('span');
 if(count.textContent!==String(group.length)){
  count.textContent=group.length;
  locator.setAttribute('aria-label','Show '+group.length+' monuments in Java and Bali')
 }
 c.save();c.globalAlpha=opacity;segment(x,y,X,Y-height/2,red,1);c.restore();
 p.fixed.push([X-width/2-2,Y-height/2-2,X+width/2+2,Y+height/2+2,opacity])
}
function paint(p,prepare=false){
 const {top,bottom,left,right,detail}=p;
 const width=right-left,height=bottom-top;
 c.save();c.beginPath();c.rect(left,top,width,height);c.clip();
 const rects=controls.slice();
 paintWater(p,rects,prepare);

 if(!detail&&h>=410){
  const size=Math.round(Math.min(38,Math.max(25,w*.036)));
  const title=lettering('Monumental Indonesia',hand(size));
  const subtitle=lettering('Fifty structures from before 1800',note(Math.max(13,size*.44)));
  const half=Math.max(title.a,subtitle.a)+6;
  const start=controls[0][3]+3;
  const end=start+title.b*2+subtitle.b*2;
  const tx=w/2;
  rects.push([tx-half,start,tx+half,end]);
  c.save();c.translate(tx,(start+end)/2);c.scale(half*1.45,(end-start)*.88);
  const fade=c.createRadialGradient(0,0,.48,0,0,1);
  fade.addColorStop(0,paper);fade.addColorStop(1,'#fffefa00');
  c.fillStyle=fade;c.fillRect(-1,-1,2,2);c.restore();
  inscribe(title,tx,start+title.b,ink,3);
  inscribe(subtitle,tx,end-subtitle.b,red)
 }
 const km=[1,2,5,10,20,50,100,200,500,1000].filter(v=>v/111*p.s<Math.min(120,w*.18)).pop();
 if(km&&(p.detail||mode!=='all'||w>530)){
  const len=km/111*p.s,l=left+12,b=bottom-18;
  const scale=lettering(km+' km',note(13));
  const middle=Math.max(l+len/2,left+scale.a+4);
  rects.push([left,b-22,l+Math.min(120,w*.18)+8,bottom]);
  segment(l,b,l+len,b,ink,1.2);
  for(let i=0;i<=4;i++)segment(l+len*i/4,b-4,l+len*i/4,b+1,ink,1);
  inscribe(scale,middle,b-12)
 }
 if(prepare)p.plan=pinPlan(p,rects);
 else{
  p.fixed=rects;
  placePins(p);
  // While resizing a close-up, reproject the previous lettering until
  // its replacement is complete. The new pin offsets can differ.
  if(p.previousNames){
   const r=pinSize/2+1;
   for(const {X,Y} of markers)rects.push([X-r,Y-r,X+r,Y+r])
  }
  paintWords(p)
 }
 c.restore();c.lineWidth=1;c.strokeStyle=ink;c.strokeRect(left+.5,top+.5,width-1,height-1)
}
function inset(){return w<=600?6:11}
function draw(){
 if(!sheet||!w||!h)return;
 prepareNames();
 markers=[];sheet.showLocator=false;
 c.fillStyle=paper;c.fillRect(0,0,w,h);c.strokeStyle=ink;c.lineWidth=1.6;
 const a=inset()-3;c.strokeRect(a,a,w-2*a,h-2*a);
 paint(sheet);
 locator.hidden=!sheet.showLocator;
 glaze();
 zoomStatus(sheet.z,5000/sheet.base,sheet.detail?'Java and Bali':'Archipelago');
 const visiblePins=new Set(markers.map(m=>m.s));
 for(const s of sites)if(!visiblePins.has(s))s.button.hidden=true
}
function queueDraw(){
 hideTip();
 if(!scheduled)scheduled=requestAnimationFrame(()=>{scheduled=0;draw()})
}
const cameras=new Map(),layouts=new Map();
// Large jumps (including Yogyakarta) should move the camera immediately.
// Prepare slightly ahead of zoom, yielding between small groups of towns.
let nameTimer=0;
function prepareNames(){
 clearTimeout(nameTimer);
 const p=sheet;
 const complete=p.layout.extend(p.s,performance.now()+5);
 if(complete)p.previousNames=null;
 frame.toggleAttribute('data-painted',complete);
 // Finish a batch before repainting. A new camera supersedes this job.
 function batch(){
  if(p!==sheet)return;
  if(!p.layout.extend(complete?p.s*1.6:p.s,performance.now()+6)){
   nameTimer=setTimeout(batch,0)
  }else if(!complete)draw()
 }
 nameTimer=setTimeout(batch,0)
}
function saveCamera(){
 if(!sheet)return {mode};
 const {x,y,z}=sheet;
 return {mode,x,y,z}
}
function measure(saved=saveCamera()){
 stopMotion();hideTip();
 w=frame.clientWidth;h=frame.clientHeight;
 // The tabs and zoom stack change size with the panel layout, even when
 // two breakpoints happen to leave the same width for the chart.
 const box=frame.getBoundingClientRect();
 controls=['#views','.zoom','.map-actions'].map(selector=>{
  const r=$(selector).getBoundingClientRect();
  return [r.left-box.left-3,r.top-box.top-3,r.right-box.left+3,r.bottom-box.top+3]
 });
 const dpr=Math.min(2.5,window.devicePixelRatio||1);
 canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);c.setTransform(dpr,0,0,dpr,0,0);
 pinSize=w<620||h<460?Math.round(Math.min(24,Math.max(17,Math.min(w/17,h/16)))):Math.max(16,Math.min(24,Math.round(w*.022),Math.round(h*.034)));
 frame.classList.toggle('short',h<410);
 frame.style.setProperty('--diameter',pinSize+'px');
 const margin=inset(),top=margin,bottom=h-margin,extra=38;
 function fitted(detail){
  const base=detail?Math.min((w-2*margin-66)/11.3,(bottom-top-extra-18)/3.45):Math.min((w-2*margin-30)/48.5,(bottom-top-extra-16)/18.5);
  const p={top,bottom,left:margin,right:w-margin,mx:detail?w/2-20:w/2,my:(top+bottom+extra-9)/2,
    base:Math.max(2,base),x:detail?110.55:118.1,y:detail?-7.47:-2.7,z:1,detail};
  // Leave room below Java for its button even on short landscape screens.
  if(!detail)p.my=Math.min(p.my,bottom-59-6.45*p.base);
  p.s=p.base;
  // Locate both origins once on the fitted sheet, before restoring a camera.
  const ground=(x,y)=>[p.x+(x-p.mx)/p.base,p.y+(p.my-y)/p.base];
  p.poles=[
   !detail?[99,-8.8]:ground(p.left+(p.right-p.left)*.15,top+(bottom-top)*.73),
   ground(w*.77,top+(bottom-top)*.21)
  ];
  paint(p,true);return p
 }
 // The full chart uses the same Java pin offsets as the close-up.
 // Only the visible view owns a camera, drawing surface and controls.
 const prior=sheet;
 sheet=fitted(mode!=='all');
 if(prior&&saved.mode===mode&&prior.s>=90)sheet.previousNames=prior.previousNames||prior.names;
 if(!sheet.detail)sheet.javaPlan=fitted(true).plan;
 const {plan,javaPlan,base,detail}=sheet;
 const key=JSON.stringify([pinSize,detail,base,javaPlan?.base,
  ...[plan,javaPlan].flatMap(a=>a?.pins.map(m=>[m.s.num,m.dx,m.dy])||[])]);
 if(!layouts.has(key)){
  if(layouts.size===3)layouts.delete(layouts.keys().next().value);
  layouts.set(key,planNames({...sheet,previousNames:null}))
 }
 sheet.washes=prior?.washes;
 sheet.layout=layouts.get(key);
 sheet.names=sheet.layout.names;
 // Honour history entries made before the two charts were combined.
 const old=saved.panes?.[0]||saved;
 if(old.z)position(sheet,old.x,old.y,old.z);
 else if(mode==='yogya')position(sheet,110.354,-7.765,Math.min(w/.53,h/.48)/base);
 draw()
}
function switchView(view,reset=false){
 if(view!==mode&&sheet)cameras.set(mode,saveCamera());
 mode=view;hideTip();
 document.querySelectorAll('#views button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===mode)));
 measure(reset?{}:cameras.get(mode)||{})
}
function restore(){switchView('all',true)}
function local(e){const box=frame.getBoundingClientRect();return [e.clientX-box.left,e.clientY-box.top]}
function position(p,x,y,z){
 p.z=Math.min(5000/p.base,Math.max(1,z));p.s=p.z*p.base;
 const limit=(a,l,r)=>Math.max(l,Math.min(r,a));
 const factor=1-1/p.z;
 const dx=(p.detail?6:25)*factor,dy=(p.detail?2.3:10)*factor;
 const midX=p.detail?110.55:118.1,midY=p.detail?-7.47:-2.7;
 p.x=limit(x,midX-dx,midX+dx);p.y=limit(y,midY-dy,midY+dy)
}
function move(p,x,y,z){
 position(p,x,y,z);queueDraw()
}
// Ease discrete wheel and keyboard steps in log scale. Interpolating
// projected translations keeps the place beneath the pointer fixed.
const reduceMotion=matchMedia('(prefers-reduced-motion: reduce)');
let motion=0,goal=null,lastTick=0;
function stopMotion(){
 if(motion)cancelAnimationFrame(motion);
 motion=0;goal=null;lastTick=0
}
function tick(time){
 const dt=lastTick?time-lastTick:16;
 lastTick=time;
 const {p,x,y,z}=goal;
 const delta=Math.log(z/p.z);
 const done=reduceMotion.matches||dt>400||(Math.abs(delta)<.00045&&Math.hypot(x-p.x,y-p.y)*p.s<.4);
 const ease=1-Math.exp(-dt/48);
 const next=done?z:p.z*Math.exp(delta*ease);
 const f=done?1:Math.abs(z-p.z)<1e-9?ease:(next-p.z)/(z-p.z)*z/next;
 position(p,p.x+(x-p.x)*f,p.y+(y-p.y)*f,next);
 if(done)stopMotion();else motion=requestAnimationFrame(tick);
 draw()
}
function stepZoom(factor,x,y){
 const p=sheet;
 x??=p.mx;y??=p.my;
 if(goal&&goal.p!==p)stopMotion();
 const start=goal||p;
 const z=Math.min(5000/p.base,Math.max(1,start.z*factor));
 if(z===start.z)return;
 const k=(1/start.z-1/z)/p.base;
 goal={p,detail:p.detail,base:p.base};
 position(goal,start.x+(x-p.mx)*k,start.y-(y-p.my)*k,z);
 hideTip();
 if(reduceMotion.matches){
  position(p,goal.x,goal.y,z);stopMotion();queueDraw()
 }else if(!motion)motion=requestAnimationFrame(tick)
}
function panArrow(key){
 stopMotion();
 const p=sheet;
 move(p,p.x+({ArrowRight:1,ArrowLeft:-1}[key]||0)*w*.12/p.s,p.y+({ArrowUp:1,ArrowDown:-1}[key]||0)*h*.12/p.s,p.z)
}
function baseline(){
 const [a,b]=[...pointers.values()];
 if(!a)return;
 const p=sheet;
 return {x:b?(a[0]+b[0])/2:a[0],y:b?(a[1]+b[1])/2:a[1],dist:b?Math.hypot(b[0]-a[0],b[1]-a[1]):0,cx:p.x,cy:p.y,z:p.z,s:p.s}
}
frame.addEventListener('pointerdown',e=>{
 if(!sheet||e.target.closest('.zoom,.map-actions,#views,#locator')||e.button!==0)return;
 const xy=local(e);
 if(!pointers.size){
  stopMotion();dragged=false
 }
 pointers.set(e.pointerId,xy);gesture=baseline();
 if(pointers.size>1)dragged=true
});
window.addEventListener('pointermove',e=>{
 if(!pointers.has(e.pointerId))return;
 const xy=local(e);pointers.set(e.pointerId,xy);
 const g=gesture,p=sheet,{x,y,dist}=baseline();
 if(!dragged&&Math.hypot(g.x-x,g.y-y)<5)return;
 dragged=true;frame.style.cursor="grabbing";
 if(!frame.hasPointerCapture(e.pointerId))frame.setPointerCapture(e.pointerId);
 const z=Math.min(5000/p.base,Math.max(1,g.dist?g.z*dist/g.dist:g.z));
 move(p,g.cx+(g.x-p.mx)/g.s-(x-p.mx)/(z*p.base),g.cy-(g.y-p.my)/g.s+(y-p.my)/(z*p.base),z)
});
function release(e){if(pointers.delete(e.pointerId))gesture=baseline();if(!gesture)frame.style.cursor=''}
window.addEventListener('pointerup',release);window.addEventListener('pointercancel',release);
window.addEventListener('blur',()=>{pointers.clear();gesture=null;frame.style.cursor=''});
frame.addEventListener('wheel',e=>{
 if(e.ctrlKey||e.metaKey||!sheet)return;
 e.preventDefault();const [x,y]=local(e);
 stepZoom(Math.exp(Math.max(-1,Math.min(1,-e.deltaY*(e.deltaMode===1?.038:.00165)))),x,y)
},{passive:false});
frame.addEventListener('dblclick',e=>{if(sheet&&!e.target.closest('button')&&!pinAt(e))stepZoom(1.55,...local(e))});
locator.onclick=()=>{switchView('java',true);$('#views [data-view=java]').focus({preventScroll:true})};
frame.addEventListener('monumentchange',()=>{if(mode==='all')draw()});
document.querySelectorAll('#views button').forEach(b=>b.onclick=()=>switchView(b.dataset.view,b.dataset.view===mode));
document.addEventListener('DOMContentLoaded',async()=>{
 const fonts=Promise.allSettled([hand(30),note(15),'600 14px Source','13px Source','italic 14px Source','700 15px Standard'].map(font=>document.fonts.load(font)));
 preparePeaks();
 await linesReady;
 borders=borderIndex();
 vellum=await vellum;
 await fonts;
 await new Promise(resolve=>setTimeout(resolve,0));
 const centre=document.createElement('button');centre.id='centre';centre.setAttribute('aria-label','Centre on map');
 centre.innerHTML=icon('locate')+'<span>Centre<span class="suffix"> on map</span></span>';
 $('#entry nav .close').before(centre);
 centre.onclick=()=>{
  switchView(active.isInset?'java':'all');
  const p=sheet,{dx,dy}=p.plan.pins.find(m=>m.s===active);
  const scale=Math.min(1500,Math.max(300,w));
  move(p,active.lon+dx/scale,active.lat-dy/scale,scale/p.base)
 };
 if(returning?.view){
  cameras.set(returning.view.mode,returning.view);
  switchView(returning.view.mode)
 }else measure();
 frame.dataset.ready='';
 document.documentElement.classList.remove('loading');
 const fixed=[$('#views'),$('.zoom'),$('.map-actions')];
 observeMapResize(measure,fixed,()=>fixed.some((el,i)=>{
  const r=el.getBoundingClientRect(),old=controls[i];
  return Math.abs(old[2]-old[0]-6-r.width)>.1||Math.abs(old[3]-old[1]-6-r.height)>.1
 }))
})

'use strict';
// All shortcuts and gestures move one chart. Pin offsets and lettering
// are measured in CSS pixels at every zoom.
const $=q=>document.querySelector(q);
const frame=$('#map'), canvas=$('#chart'), c=canvas.getContext('2d',{alpha:false});
let w=0,h=0,active=null,within=sites,markers=[],hover=null,pinSize=19;
let dragged=false,sheet=null,gesture,scheduled=0;
const pointers=new Map();
const chartLimit=5000,home={x:118.1,y:-2.7,z:1};
const paper='#fffefa',ink='#35291e',red='#91351e';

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
function paintLand(p,ctx=c){
 const {s,mx,my}=p;
 // Crossfade adjacent pen widths, keeping both impressions during a zoom.
 const unit=Math.max(16,2**Math.floor(Math.log2(s)));
 if(p.washes?.[0].unit!==unit){
  p.washes=[unit,2*unit].map(u=>p.washes?.find(a=>a.unit===u)||{unit:u,shapes:paths.map(()=>[])})
 }
 ctx.save();ctx.translate(mx-p.x*s,my+p.y*s);ctx.scale(s,s);
 ctx.lineJoin=ctx.lineCap='round';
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
    if(coast)layWash(ctx,shape,alpha,pen);
    if(layer.unit===unit)first=shape;
    else second=shape
   }
   if(first)penEdge(ctx,first,(1-blend)*opacity*edge,pen);
   if(second)penEdge(ctx,second,blend*opacity*edge,pen);
   ctx.globalAlpha=opacity;
   if(road){
    ctx.strokeStyle=group===3?'#8f572c98':'#a56a3e78';ctx.lineWidth=(group===3?2:1.45)/s;ctx.stroke(path);
    ctx.strokeStyle='#fff8ea';ctx.lineWidth=(group===3?1:.68)/s;ctx.stroke(path);continue
   }
   if(group===6){
    ctx.fillStyle='#4e888452';ctx.fill(path);
    ctx.strokeStyle='#32676398';ctx.lineWidth=.72/s;ctx.stroke(path);continue
   }
   if(group===2||group===4){
    ctx.strokeStyle=group===2?'#346767b8':'#437b798f';
    ctx.lineWidth=(group===2?1.1+.31*reveal(s,170,2):.7)/s;ctx.stroke(path);continue
   }
   if(coast){
    stipple(ctx,a.marks,s);
    inkCoast(ctx,path,s,accent);
    continue
   }
   if(accent){
    ctx.globalAlpha=accent;
    ctx.strokeStyle='#794b263d';ctx.lineWidth=1.8/s;ctx.stroke(path);
    ctx.globalAlpha=1
   }
   ctx.strokeStyle='#66472b';ctx.lineWidth=.85/s;ctx.stroke(path)
  }
 }
 ctx.restore()
}
// A little extra ink beyond each edge lets a taller or wider view
// reveal the neighbouring coast without stretching the islands. Only
// the geography is cached. The frame, paper and lettering fill the pane.
let coastPrint;
function drawLand(p){
 const resizing=frame.hasAttribute('data-resizing');
 if(!resizing&&p.z!==1){coastPrint=null;return paintLand(p)}
 const {s,mx,my,x,y}=p;
 const k=coastPrint?s/coastPrint.s:0;
 if(k>=.72&&k<=1.3){
  const {image,left,top,width,height}=coastPrint;
  const l=mx+(left-x)*s,t=my+(y-top)*s;
  if(l<=0&&t<=0&&l+width*k>=w&&t+height*k>=h){
   c.drawImage(image,l,t,width*k,height*k);return
  }
 }
 const dx=Math.ceil(w*.23),dy=Math.ceil(h*.23),width=w+2*dx,height=h+2*dy;
 const d=Math.min(devicePixelRatio,2,Math.sqrt(3200000/(width*height)));
 // Keep the fitted coast for the first drag when it can be copied
 // pixel for pixel. Only a moving preview may use a smaller bitmap.
 if(!resizing&&(d!==devicePixelRatio||!Number.isInteger(d)))return paintLand(p);
 const image=document.createElement('canvas'),ctx=image.getContext('2d',{alpha:false});
 image.width=Math.ceil(width*d);image.height=Math.ceil(height*d);
 ctx.scale(image.width/width,image.height/height);
 ctx.fillStyle=paper;ctx.fillRect(0,0,width,height);
 const region={...p,left:0,right:width,top:0,bottom:height,mx:mx+dx,my:my+dy};
 paintLand(region,ctx);p.washes=region.washes;
 coastPrint={image,width,height,left:x-region.mx/s,top:y+region.my/s,s};
 c.drawImage(image,-dx,-dy,width,height)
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
function bearings(p){
 const {left,right,top,bottom,s}=p;
 const [[x,y],second]=p.poles.map(([lon,lat])=>project(p,lon,lat));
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
}
function paintWater(p,rects=[],prepare=false){
 const {left,right,top,bottom,s}=p;
 const [x,y]=project(p,...p.poles[0]);
 c.fillStyle=paper;c.fillRect(left,top,right-left,bottom-top);
 if(!prepare){
  drawLand(p);
  fadeSurveyEdges(p)
 }
 // The compass lines share the chart's projection. Ink spreads a
 // little as the paper enlarges, then recedes behind local lettering.
 bearings(p);
 if(!prepare)paintRelief(p);
 const frameOpacity=p.javaPlan?1-reveal(s,p.javaPlan.base*.78,.28):0;
 if(frameOpacity>0){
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
 ['Papua',137.75,-3.9,0],['Maluku',128,-2.2,0],['Laut Jawa',111.27,-5.98,0,1],
 ['Samudra Hindia',104.5,-11.35,0,1],['Laut Banda',127.55,-5.65,0,1],
 ['Samudra Pasifik',135.8,5.1,0,1],['Laut Timor',126.8,-11.6,0,1],
 ['Laut Sulawesi',122,3.3,0,1],
 ['Laut Arafura',136,-8.8,0,1],['Laut Cina Selatan',109,5.1,0,1],
 ['Malaysia',102.5,4.05,.7,2],['Filipina',123.9,10.6,0,2],
 ['Timor Leste',126,-8.92,0,2],['Australia',134,-14.7,0,2],
 ['Jawa',107.82,-7.18,0,3],['Bali',115.18,-8.4,0,3]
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
function pinPlan(p,rects,java){
 const d=pinSize,span=d+3,r=d/2+1;
 const used=[];
 for(const s of sites){
  if(s.isInset!==java)continue;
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
 const plan=p.javaPlan,ratio=p.z/p.views.java.z;
 const group=within.filter(s=>s.isInset);
 const selected=active?.isInset?active:group.length===1?group[0]:null;
 if(selected){
  // Transfer an already visible number to its full leader before the
  // other Java pins arrive, even when zoom reverses mid-transition.
  const {dx,dy}=plan.pins.find(m=>m.s===selected);
  const f=smooth((p.z-1)/(p.views.java.z-1));
  placePin(p,selected,dx*f,dy*f,1);
  if(f<1){
   const [x,y]=project(p,selected.lon,selected.lat),r=pinSize/2+1;
   p.fixed.push([x+dx*f-r,y+dy*f-r,x+dx*f+r,y+dy*f+r])
  }
 }
 // The full group fits at the Java shortcut's scale, however we get there.
 const arriving=smooth((ratio-.92)/.08);
 if(arriving)projectPins(p,plan,arriving,selected);
 if(ratio>=1||group.length<2)return;
 const [x,y]=project(p,110.55,-9.15);
 const width=150,height=36;
 const X=Math.max(p.left+width/2+3,Math.min(p.right-width/2-48,x)),Y=y+34;
 const opacity=(1-reveal(ratio,.78,.18))*clearance(p,X,Y,width/2,height/2,6)*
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
 const {top,bottom,left,right}=p;
 const java=prepare==='java';
 const width=right-left,height=bottom-top;
 c.save();c.beginPath();c.rect(left,top,width,height);c.clip();
 const rects=controls.slice();
 if(!prepare)paintWater(p,rects);
 else if(!java){
  const [x,y]=project(p,...p.poles[0]),r=Math.min(42,p.base*1.79);
  rects.push([x-r,y-1.86*r,x+r,y+r])
 }

 // The title gives way to the scale bar as the map opens up.
 const close=prepare?Number(java):reveal(p.z,1,.5);
 if(close<1&&h>=410){
  const size=Math.round(Math.min(38,Math.max(25,w*.036)));
  const title=lettering('Monumental Indonesia',hand(size));
  const subtitle=lettering('Fifty structures from before 1800',note(Math.max(13,size*.44)));
  const half=Math.max(title.a,subtitle.a)+6;
  const start=controls[0][3]+3;
  const end=start+title.b*2+subtitle.b*2;
  const tx=w/2;
  const opacity=1-close;
  rects.push([tx-half,start,tx+half,end,opacity]);
  if(!prepare){
   c.save();c.globalAlpha=opacity;
   c.save();c.translate(tx,(start+end)/2);c.scale(half*1.45,(end-start)*.88);
   const fade=c.createRadialGradient(0,0,.48,0,0,1);
   fade.addColorStop(0,paper);fade.addColorStop(1,'#fffefa00');
   c.fillStyle=fade;c.fillRect(-1,-1,2,2);c.restore();
   inscribe(title,tx,start+title.b,ink,3);
   inscribe(subtitle,tx,end-subtitle.b,red);c.restore()
  }
 }
 const km=[1,2,5,10,20,50,100,200,500,1000].filter(v=>v/111*p.s<Math.min(120,w*.18)).pop();
 const bar=w>530?1:close;
 if(km&&bar){
  const len=km/111*p.s,l=left+12,b=bottom-18;
  const scale=lettering(km+' km',note(13));
  const middle=Math.max(l+len/2,left+scale.a+4);
  rects.push([left,b-22,l+Math.min(120,w*.18)+8,bottom,bar]);
  if(!prepare){
   c.save();c.globalAlpha=bar;
   segment(l,b,l+len,b,ink,1.2);
   for(let i=0;i<=4;i++)segment(l+len*i/4,b-4,l+len*i/4,b+1,ink,1);
   inscribe(scale,middle,b-12);c.restore()
  }
 }
 if(prepare)p.plan=pinPlan(p,rects,java);
 else{
  p.fixed=rects;
  placePins(p);
  paintWords(p)
 }
 c.restore();
 if(!prepare){c.lineWidth=1;c.strokeStyle=ink;c.strokeRect(left+.5,top+.5,width-1,height-1)}
}
function inset(){return w<=600?6:11}
function draw(){
 if(!sheet||!w||!h)return;
 if(!journey)prepareNames();
 markers=[];sheet.showLocator=false;
 c.fillStyle=paper;c.fillRect(0,0,w,h);c.strokeStyle=ink;c.lineWidth=1.6;
 const a=inset()-3;c.strokeRect(a,a,w-2*a,h-2*a);
 paint(sheet);
 locator.hidden=!sheet.showLocator;
 glaze();
 const view=matchingView(sheet);
 for(const button of shortcuts){
  const pressed=String(button.dataset.view===view);
  if(button.getAttribute('aria-pressed')!==pressed)button.setAttribute('aria-pressed',pressed)
 }
 zoomStatus(sheet.z,chartLimit/sheet.base,'Indonesia');
 const visiblePins=new Set(markers.map(m=>m.s));
 for(const s of sites)if(!visiblePins.has(s))s.button.hidden=true
}
function queueDraw(){
 hideTip();
 if(!scheduled)scheduled=requestAnimationFrame(()=>{scheduled=0;draw()})
}
const shortcuts=document.querySelectorAll('#views button');
function matchingView(camera){
 // Allow round-off from reciprocal zoom steps and inverse pans.
 return Object.keys(sheet.views).find(key=>{
  const {x,y,z}=sheet.views[key];
  return Math.abs(camera.z-z)<1e-8&&Math.hypot(camera.x-x,camera.y-y)<1e-8
 })
}
// Large jumps (including Yogyakarta) should move the camera immediately.
// Prepare slightly ahead of zoom, yielding between small groups of towns.
let nameTimer=0;
function prepareNames(){
 clearTimeout(nameTimer);
 const p=sheet,resizing=frame.hasAttribute('data-resizing');
 // Fit the opening sheet's short list of names in the same frame as
 // its pins. Close-ups keep their previous ink while villages are set.
 const defer=resizing&&p.previousNames&&p.s>=villageScale;
 const deadline=resizing&&p.z===1?Infinity:performance.now()+5;
 const complete=!defer&&p.layout.extend(p.s,deadline);
 if(complete&&p.previousNames){
  if(p.previewInk&&!reduceMotion.matches){
   const now=performance.now();
   p.fadeStart??=now;
   p.blend=smooth((now-p.fadeStart)/160);
   if(p.blend<1){queueDraw();return}
  }
  p.previousNames=null;p.previousBase=null;p.previewInk=null
 }
 frame.toggleAttribute('data-painted',complete&&!resizing);
 if(complete&&resizing)return;
 // Finish a batch before repainting. A new camera supersedes this job.
 function batch(){
  if(p!==sheet)return;
  if(!p.layout.extend(complete?p.s*1.6:p.s,performance.now()+6)){
   nameTimer=setTimeout(batch,0)
  }else if(!complete&&!defer)draw()
 }
 // Give the divider two frames to move again before setting thousands
 // of villages. The final resize draw picks up the work done in a pause.
 nameTimer=setTimeout(batch,defer?32:0)
}
function saveCamera(){
 if(!sheet)return home;
 const camera=journey||sheet;
 const {x,y,z}=camera;
 return {x,y,z,view:matchingView(camera)}
}
// The last drag frame already owns the final layout. Only replace the
// cached coast with full-resolution ink when the divider settles.
function previewResize(){measure()}
function finishResize(){coastPrint=null;draw()}
function measure(saved=saveCamera()){
 stopMotion();hideTip();
 w=frame.clientWidth;h=frame.clientHeight;
 // The shortcuts and zoom stack change size with the panel layout, even when
 // two breakpoints happen to leave the same width for the chart.
 const box=frame.getBoundingClientRect();
 controls=['#views','.zoom'].map(selector=>{
  const r=$(selector).getBoundingClientRect();
  return [r.left-box.left-3,r.top-box.top-3,r.right-box.left+3,r.bottom-box.top+3]
 });
 const dpr=Math.min(2.5,window.devicePixelRatio||1);
 if(canvas.width!==Math.round(w*dpr))canvas.width=Math.round(w*dpr);
 if(canvas.height!==Math.round(h*dpr))canvas.height=Math.round(h*dpr);
 c.setTransform(dpr,0,0,dpr,0,0);
 pinSize=w<620||h<460?Math.round(Math.min(24,Math.max(17,Math.min(w/17,h/16)))):Math.max(16,Math.min(24,Math.round(w*.022),Math.round(h*.034)));
 frame.classList.toggle('short',h<410);
 frame.style.setProperty('--diameter',pinSize+'px');
 const margin=inset(),top=margin,bottom=h-margin,extra=38;
 const base=Math.max(2,Math.min((w-2*margin-30)/48.5,(bottom-top-extra-16)/18.5));
 const javaScale=Math.max(2,Math.min((w-2*margin-66)/11.3,(bottom-top-extra-18)/3.45));
 const mx=w/2,centreY=(top+bottom+extra-9)/2;
 // Leave room for the Java count on short screens. Express every
 // destination relative to this same projection, including the 20px
 // leftward offset that keeps Bali clear of the zoom controls.
 const my=Math.min(centreY,bottom-59-6.45*base);
 function destination(lon,lat,s){
  return {x:lon+20/s,y:lat+(centreY-my)/s,z:s/base}
 }
 const views={all:home,java:destination(110.55,-7.47,javaScale),
              yogya:destination(110.354,-7.765,Math.min(chartLimit,w/.53,h/.48))};
 const prior=sheet;
 sheet={top,bottom,left:margin,right:w-margin,mx,my,base,s:base,...home,views,
        poles:[[99,-8.8],[home.x+(w*.77-mx)/base,home.y+(my-top-(bottom-top)*.21)/base]]};
 // Fit each group of pins once. Both groups and all their captions
 // belong to the same layout for the entire zoom range.
 paint(sheet,'all');
 const java={...sheet,...views.java,base:javaScale,s:javaScale};
 paint(java,'java');
 sheet.javaPlan=java.plan;
 if(prior){
  sheet.previousNames=prior.previousNames||prior.names;
  sheet.previousBase=prior.previousBase??prior.base;
  sheet.washes=prior.washes
 }
 sheet.layout=planNames(sheet);
 sheet.names=sheet.layout.names;
 const {x,y,z}=views[saved.view]||saved;
 position(sheet,x,y,z);
 draw()
}
function restore(){switchView('all')}
let journey=null;
function switchView(view,animate=true){
 stopMotion();
 hideTip();
 const to=sheet.views[view];
 const {x,y,z}=sheet,ratio=to.z/z;
 if(!animate||reduceMotion.matches||matchingView(sheet)===view){
  position(sheet,to.x,to.y,to.z);draw();return
 }
 const duration=Math.min(820,360+110*Math.abs(Math.log(ratio)));
 clearTimeout(nameTimer);
 frame.removeAttribute('data-painted');
 journey=to;
 // A slow first draw should never skip the middle of a long zoom.
 let last=performance.now(),elapsed=0;
 function advance(time){
  elapsed+=Math.min(72,Math.max(0,time-last));last=time;
  const t=smooth(elapsed/duration);
  if(t===1||reduceMotion.matches){
   position(sheet,to.x,to.y,to.z);journey=null;motion=0;draw();return
  }
  // Interpolate in projected space to keep the destination in sight.
  const next=z*ratio**t;
  const k=Math.abs(1-ratio)<.0001?t:(1-z/next)/(1-1/ratio);
  position(sheet,x+(to.x-x)*k,y+(to.y-y)*k,next);
  sheet.layout.extend(to.z*sheet.base,performance.now()+4);
  draw();
  motion=requestAnimationFrame(advance)
 }
 motion=requestAnimationFrame(advance)
}
function local(e){const box=frame.getBoundingClientRect();return [e.clientX-box.left,e.clientY-box.top]}
function position(p,x,y,z){
 // A snapshot in screen coordinates cannot follow a new gesture.
 if(p.previewInk){
  p.previewInk=null;p.fadeStart=null;p.blend=null
 }
 p.z=Math.min(chartLimit/p.base,Math.max(1,z));p.s=p.z*p.base;
 const limit=(a,l,r)=>Math.max(l,Math.min(r,a));
 const factor=1-1/p.z;
 const dx=25*factor,dy=10*factor;
 p.x=limit(x,home.x-dx,home.x+dx);p.y=limit(y,home.y-dy,home.y+dy)
}
function move(p,x,y,z){
 position(p,x,y,z);queueDraw()
}
// Ease discrete wheel and keyboard steps in log scale. Interpolating
// projected translations keeps the place beneath the pointer fixed.
const reduceMotion=matchMedia('(prefers-reduced-motion: reduce)');
let motion=0,goal=null,lastTick=0;
function stopMotion(){
 if(journey){journey=null;queueDraw()}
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
 if(journey)stopMotion();
 const p=sheet;
 x??=p.mx;y??=p.my;
 if(goal&&goal.p!==p)stopMotion();
 const start=goal||p;
 const z=Math.min(chartLimit/p.base,Math.max(1,start.z*factor));
 if(z===start.z)return;
 const k=(1/start.z-1/z)/p.base;
 goal={p,base:p.base};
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
 if(!sheet||e.target.closest('.zoom,#views,#locator')||e.button!==0)return;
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
 const z=Math.min(chartLimit/p.base,Math.max(1,g.dist?g.z*dist/g.dist:g.z));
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
locator.onclick=()=>{switchView('java');$('#views [data-view=java]').focus({preventScroll:true})};
frame.addEventListener('monumentchange',draw);
shortcuts.forEach(b=>b.onclick=()=>switchView(b.dataset.view));
document.addEventListener('DOMContentLoaded',async()=>{
 const fonts=Promise.allSettled([hand(30),note(15),'600 14px Source','13px Source','italic 14px Source','700 15px Standard'].map(font=>document.fonts.load(font)));
 await linesReady;
 borders=borderIndex();
 vellum=await vellum;
 await fonts;
 await new Promise(resolve=>setTimeout(resolve,0));
 const centre=document.createElement('button');centre.id='centre';centre.setAttribute('aria-label','Centre on map');
 centre.innerHTML=icon('locate')+'<span>Centre<span class="suffix"> on map</span></span>';
 $('#entry nav .close').before(centre);
 centre.onclick=()=>{
  stopMotion();
  const p=sheet,plan=active.isInset?p.javaPlan:p.plan;
  const {dx,dy}=plan.pins.find(m=>m.s===active);
  const scale=Math.min(1500,Math.max(300,w));
  move(p,active.lon+dx/scale,active.lat-dy/scale,scale/p.base)
 };
 measure(returning?.view);
 frame.dataset.ready='';
 document.documentElement.classList.remove('loading');
 const fixed=[$('#views'),$('.zoom')];
 observeMapResize(finishResize,fixed,()=>fixed.some((el,i)=>{
  const r=el.getBoundingClientRect(),old=controls[i];
  return Math.abs(old[2]-old[0]-6-r.width)>.1||Math.abs(old[3]-old[1]-6-r.height)>.1
 }))
})

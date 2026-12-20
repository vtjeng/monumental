'use strict';
// The archipelago and the Java detail have separate cameras. All positions,
// leader lines and labels are measured in CSS pixels on a single chart.
const $=q=>document.querySelector(q);
const frame=$('#map'), canvas=$('#chart'), c=canvas.getContext('2d',{alpha:false});
let w=0,h=0,active=null,within=sites,markers=[],hover=null,pinSize=19;
let dragged=false,mode='all',panes=[],current=0,gesture,scheduled=0;
const pointers=new Map();
const paper='#fffefa',ink='#35291e',red='#91351e';

const paths=coasts.map(group=>group.map((line,index)=>{
 const p=new Path2D();let l=Infinity,r=-Infinity,t=Infinity,b=-Infinity;
 for(let i=0;i<line.length;i+=2){
  const x=line[i]/1000,y=-line[i+1]/1000;
  if(i)p.lineTo(x,y);else p.moveTo(x,y);
  l=Math.min(x,l);r=Math.max(x,r);t=Math.min(y,t);b=Math.max(y,b)
 }
 return {p,l,r,t,b,index}
}));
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
 return {label,font,angle,x:(left-right)/2,y:(top-bottom)/2,
  a:width*cos+height*sin+2,b:width*sin+height*cos+2}
}
function inscribe(word,x,y,color=ink,halo=2){
 c.save();c.translate(x,y);c.rotate(word.angle);
 c.font=word.font;c.textAlign='left';c.textBaseline='alphabetic';
 c.lineJoin='round';c.lineWidth=halo;c.strokeStyle=paper+'de';
 c.strokeText(word.label,word.x,word.y);
 c.fillStyle=color;c.fillText(word.label,word.x,word.y);c.restore()
}
function fitWord(p,rects,word,x,y,color){
 const {a,b}=word;
 if(x-a<p.left+2||x+a>p.right-2||y-b<p.top+2||y+b>p.bottom-2||collides(rects,x,y,a,b))return false;
 rects.push([x-a,y-b,x+a,y+b]);inscribe(word,x,y,color);return true
}
function project(p,x,y){return [p.mx+(x-p.x)*p.s,p.my+(p.y-y)*p.s]}
function visible(p,x,y,pad=0){return x>p.left+pad&&x<p.right-pad&&y>p.top+pad&&y<p.bottom-pad}
function paintLand(p){
 const {s,mx,my}=p;
 c.save();c.translate(mx-p.x*s,my+p.y*s);c.scale(s,s);
 c.lineJoin='round';
 for(const [group,items] of paths.entries()){
  if(group===3&&s<130)continue;
  for(const a of items){
   if(a.l>p.x+w/s||a.r<p.x-w/s||a.t>-p.y+h/s||a.b< -p.y-h/s)continue;
   if(group===3){
    c.strokeStyle='#92634380';c.lineWidth=1.8/s;c.stroke(a.p);
    c.strokeStyle='#fff8ea';c.lineWidth=.9/s;c.stroke(a.p);continue
   }
   if(group===2){if(s<27)continue;c.strokeStyle='#609188b3';c.lineWidth=.78/s;c.stroke(a.p);continue}
   // Leave the same parchment visible on either side of the shore.
   const vermilion=a.r-a.l<3&&a.index%4===0;
   if(group){
    const unit=Math.max(22,2**Math.round(Math.log2(s)));
    if(a.wash?.unit!==unit)a.wash=wash(coasts[group][a.index],a.index,unit);
    const {ribbon,dots}=a.wash;
    c.fillStyle=vermilion?'#b6382280':'#547645a8';
    c.fill(ribbon,'evenodd');
    c.fillStyle='#633416a6';c.fill(dots)
   }
   c.strokeStyle=!group?'#794b263d':vermilion?'#c3432136':'#4b662a38';
   c.lineWidth=(group?Math.min(5.2,2.2+s*.14):1.8)/s;c.stroke(a.p);
   c.strokeStyle=!group?'#84633e73':vermilion?'#bb4823c9':'#567847be';
   c.lineWidth=(group?Math.min(2.7,1+s*.08):1.2)/s;c.stroke(a.p);
   c.strokeStyle=group?'#36291d':'#503824';c.lineWidth=(group?.84:.57)/s;c.stroke(a.p)
  }
 }
 c.restore()
}
function paintWater(p,rects=[],prepare=false){
 const {left,right,top,bottom,s}=p;
 const [x,y]=!p.detail&&mode==='all'&&p.z===1?project(p,99,-8.8):[p.left+(right-left)*.15,top+(bottom-top)*.73];
 c.fillStyle=paper;c.fillRect(left,top,right-left,bottom-top);
 for(const [a,b] of [[x,y],[w*.77,top+(bottom-top)*.21]]){
  for(let i=0;i<16;i++){
   let vx=2*w*Math.cos(i*Math.PI/16),vy=2*w*Math.sin(i*Math.PI/16);
   segment(a-vx,b-vy,a+vx,b+vy,i%4?'#81501f51':'#b83b1e66',i%4?.66:.85)
  }
 }
 if(!prepare)paintLand(p);
 for(const line of ranges)for(let i=0;i<line.length;i+=2){
  const [a,b]=project(p,line[i],line[i+1]);
  if(visible(p,a,b,3)){
   if(!prepare)profile(a,b,Math.min(17,3.5+s*.092),Math.round(line[i]*100000));
   if(s>40)rects.push([a-8,b-5,a+8,b+4])
  }
 }
 if(!p.detail&&mode==='all'&&(p.z===1||p.s<p.insetPlan?.base)){
  const [rx,ry]=project(p,99,-8.8);
  if(p.z===1&&(single||h>=410)){
   const radius=Math.min(42,p.s*1.79);
   compass(rx,ry,radius);rects.push([rx-radius,ry-1.65*radius,rx+radius,ry+radius])
  }
  const [l,t]=project(p,104.9,-5.7),[r,b]=project(p,116.2,-9.15);
  c.strokeStyle=red;c.lineWidth=.9;c.setLineDash([4,2]);c.strokeRect(l,t,r-l,b-t);c.setLineDash([]);
  if(!single&&w>620&&h>540)fitWord(p,rects,lettering('Java & Bali  ·  see below',note(14)),(r+l)/2,b+12,red)
 }
}
const labels=[
 ['Sumatra',101,-.25,.79],['Kalimantan',113.7,.15,0],['Sulawesi',121,-1.35,0],
 ['Papua',137.5,-4.9,0],['Maluku',128,-1.2,0],['Laut Jawa',110.2,-4.65,0,1],
 ['Samudra Hindia',103,-11.8,0,1],['Laut Banda',128,-6.55,0,1],
 ['Samudra Pasifik',136.15,4.7,0,1],['Laut Timor',126.8,-11.6,0,1],
 ['Selat Makassar',118.5,-1.05,-1.38,1],['Laut Sulawesi',122,3.3,0,1],
 ['Laut Arafura',136,-8.8,0,1],['Laut Cina Selatan',109,5.1,0,1],
 ['Malaysia',102.5,4.05,.7,2],['Filipina',123.9,10.6,0,2],
 ['Timor Leste',126,-8.92,0,2],['Australia',134,-14.7,0,2],
 ['Jawa',107.82,-7.18,0,3],['Bali',115.18,-8.4,0,3],['Selat Sunda',105.65,-6.05,-1,1],
 ['Selat Bali',114.49,-8.32,-1.35,1],['Laut Jawa',110.7,-5.96,0,4],['Samudra Hindia',108.8,-8.87,0,4]
];
function collides(rects,x,y,a,b){
 return rects.some(([l,t,r,d])=>x+a>l&&x-a<r&&y+b>t&&y-b<d)
}
function paintWords(p,rects){
 if(p.s>250){
  for(const [name,lat] of [['Merapi',-7.54],['Merbabu',-7.46]]){
   const [x,y]=project(p,110.44,lat);
   if(visible(p,x,y))fitWord(p,rects,lettering(name,note(15)),x,y-19,'#674733')
  }
 }
 for(const [name,lon,lat,angle,kind] of labels){
  if(!p.detail&&p.s<10&&(kind!==1||lat< -10))continue;
  if(!p.detail&&p.s<40&&(name==='Selat Bali'||name==='Selat Sunda'))continue;
  if((kind>=3&&!p.detail)||(p.detail&&kind===1&&name==='Laut Jawa'))continue;
  const [x,y]=project(p,lon,lat);
  if(!visible(p,x,y))continue;
  const sea=kind===1||kind===4,other=kind===2;
  const size=Math.round(Math.min(28,Math.max(18,p.detail?17+p.s*.075:13+p.s*.48)));
  const font=other?note(Math.max(13,size*.67)):hand(sea?size:size+2);
  const word=lettering(name,font,angle||(sea?-.07:-.035));
  fitWord(p,rects,word,x,y,sea?'#473321':other?'#654a30':red)
 }
 const count=p.s>270?cities.length:Math.min(190,Math.floor(p.s*.97));
 for(const town of cities.slice(0,count)){
  const [name,lon,lat]=town;
  const [x,y]=project(p,lon,lat);
  const important=p.s>110&&['Yogyakarta','Prambanan','Borobudur','Surabaya','Jakarta','Denpasar','Magelang'].includes(name);
  if(!visible(p,x,y,11)||(!important&&collides(rects,x,y,3,3)))continue;
  const size=Math.round(Math.min(18,13+p.s*.035));
  const word=lettering(name,note(size)),dx=word.a+4,dy=word.b+4;
  const options=[[x,y-dy],[x,y+dy],[x+dx,y],[x-dx,y]];
  if(important)for(const off of [-21,21,-33,33])options.push([x,y+off],[x+dx,y+off],[x-dx,y+off]);
  // A town keeps its first clear side. If it meets a pin or an edge,
  // omit the name until that space clears instead of flipping it across the dot.
  const side=p.sides.get(town);
  for(const [i,[l,t]] of options.entries()){
   if(side!==undefined&&side!==i)continue;
   if(!fitWord(p,rects,word,l,t,ink))continue;
   p.sides.set(town,i);
   rects.push([x-3,y-3,x+3,y+3]);
   c.fillStyle=ink;c.beginPath();c.arc(x,y,2,0,7);c.fill();break
  }
 }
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
 const levels=[used.map(m=>[m.X-m.x,m.Y-m.y])];
 // At successive scales let each number return gradually to its own
 // site, resolving overlaps before interpolating between the two layouts.
 for(let z=1.2;z<1.2*5000/p.base;z*=1.2){
  const offsets=levels.at(-1).map(([x,y])=>[x*.8,y*.8]);
  for(let pass=0;pass<20;pass++){
   let moved=false;
   for(let i=0;i<used.length;i++)for(let j=0;j<i;j++){
    const a=offsets[i],b=offsets[j];
    const x=(used[i].x-used[j].x)*z+a[0]-b[0];
    const y=(used[i].y-used[j].y)*z+a[1]-b[1];
    const distance=Math.hypot(x,y);
    if(distance>=span-.05||!distance)continue;
    const f=(span-distance)*.51/distance;
    a[0]+=x*f;a[1]+=y*f;b[0]-=x*f;b[1]-=y*f;moved=true
   }
   if(!moved)break
  }
  levels.push(offsets)
 }
 return {base:p.base,used,levels}
}
function projectPins(p,rects,plan){
 const {base,used,levels}=plan;
 const step=Math.max(0,Math.log(p.s/base)/Math.log(1.2));
 const before=Math.min(Math.floor(step),levels.length-1),after=Math.min(before+1,levels.length-1);
 const mix=step-before;
 for(const [i,{s}] of used.entries()){
  const [x,y]=project(p,s.lon,s.lat);
  const [a,b]=levels[before][i],[u,v]=levels[after][i];
  placePin(p,rects,s,x,y,x+a+(u-a)*mix,y+b+(v-b)*mix)
 }
}
function placePin(p,rects,s,x,y,X,Y){
 const r=pinSize/2;
 if(!visible(p,X,Y,r+1)||collides(p.fixed,X,Y,r,r))return;
 rects.push([X-r-1,Y-r-1,X+r+1,Y+r+1]);
 if(!within.includes(s))return;
 if(Math.hypot(X-x,Y-y)>r){
  segment(x,y,X,Y,'#383228ac',.83);c.beginPath();c.arc(x,y,1.6,0,Math.PI*2);c.fillStyle=ink;c.fill()
 }
 markers.push({s,X,Y});s.button.hidden=false;
 s.button.style.transform='translate('+Math.round(X-r)+'px,'+Math.round(Y-r)+'px)'
}
let controls=[],single=false;
const locator=$('#locator');
function locateJava(p,rects){
 const group=within.filter(s=>s.isInset);
 const selected=active?.isInset?active:group.length===1?group[0]:null;
 if(selected){
  const [x,y]=project(p,selected.lon,selected.lat);
  placePin(p,rects,selected,x,y,x,y)
 }
 if(group.length<2)return;
 const [x,y]=project(p,110.55,-9.15);
 const width=150,height=36;
 const X=Math.max(p.left+width/2+3,Math.min(p.right-width/2-48,x)),Y=y+34;
 if(Y+height/2>p.bottom-3||Y-height/2<p.top+48||x<p.left||x>p.right)return;
 p.showLocator=true;
 locator.style.transform='translate('+Math.round(X-width/2)+'px,'+Math.round(Y-height/2)+'px)';
 const count=locator.querySelector('span');
 if(count.textContent!==String(group.length)){
  count.textContent=group.length;
  locator.setAttribute('aria-label','Show '+group.length+' monuments in Java and Bali')
 }
 segment(x,y,X,Y-height/2,red,1);
 rects.push([X-width/2-2,Y-height/2-2,X+width/2+2,Y+height/2+2])
}
function placePins(p,rects){
 projectPins(p,rects,p.plan);
 if(!p.insetPlan)return;
 if(p.s>=p.insetPlan.base)projectPins(p,rects,p.insetPlan);
 else locateJava(p,rects)
}
function paint(p,prepare=false){
 const {top,bottom,left,right,detail}=p;
 const width=right-left,height=bottom-top;
 c.save();c.beginPath();c.rect(left,top,width,height);c.clip();
 const rects=controls.slice();
 paintWater(p,rects,prepare);
 const fixedStart=rects.length;
 if(mode==='all'&&(!single||!detail)&&(detail||h>=410)){
  const size=Math.round(Math.min(38,Math.max(25,w*.036)));
  const title=lettering(detail?'Java & Bali':'Monumental Indonesia',hand(detail?size*.9:size));
  const subtitle=detail?null:lettering('Fifty structures from before 1800',note(Math.max(13,size*.44)));
  const half=Math.max(title.a,subtitle?.a||0)+6;
  const start=detail?top+3:controls[0][3]+3;
  const end=start+title.b*2+(subtitle?subtitle.b*2:0);
  const tx=w/2;
  rects.push([tx-half,start,tx+half,end]);
  c.save();c.translate(tx,(start+end)/2);c.scale(half*1.45,(end-start)*.88);
  const fade=c.createRadialGradient(0,0,.48,0,0,1);
  fade.addColorStop(0,paper);fade.addColorStop(1,'#fffefa00');
  c.fillStyle=fade;c.fillRect(-1,-1,2,2);c.restore();
  inscribe(title,tx,start+title.b,detail?red:ink,3);
  if(subtitle)inscribe(subtitle,tx,end-subtitle.b,red)
 }
 const km=[1,2,5,10,20,50,100,200,500,1000].filter(v=>v/111*p.s<Math.min(120,w*.18)).pop();
 if(km&&(p.detail||mode!=='all'||w>530)){
  const len=km/111*p.s,l=left+12,b=bottom-18;
  const scale=lettering(km+' km',note(13));
  const middle=Math.max(l+len/2,left+scale.a+4);
  rects.push([left,b-22,Math.max(l+len+8,middle+scale.a),bottom]);
  segment(l,b,l+len,b,ink,1.2);
  for(let i=0;i<=4;i++)segment(l+len*i/4,b-4,l+len*i/4,b+1,ink,1);
  inscribe(scale,middle,b-12)
 }
 if(prepare)p.plan=pinPlan(p,rects);
 else{
  p.fixed=controls.concat(rects.slice(fixedStart));
  placePins(p,rects);paintWords(p,rects)
 }
 c.restore();c.lineWidth=1;c.strokeStyle=ink;c.strokeRect(left+.5,top+.5,width-1,height-1)
}
function inset(){return w<=600?6:11}
function draw(){
 if(!w||!h)return;
 markers=[];panes[0].showLocator=false;
 c.fillStyle=paper;c.fillRect(0,0,w,h);c.strokeStyle=ink;c.lineWidth=1.6;
 const a=inset()-3;c.strokeRect(a,a,w-2*a,h-2*a);
 for(const p of panes)paint(p);
 locator.hidden=!panes[0].showLocator;
 glaze();
 updateZoom();
 const visiblePins=new Set(markers.map(m=>m.s));
 for(const s of sites)s.button.hidden=!visiblePins.has(s);
}
function queueDraw(){
 hideTip();if(!scheduled)scheduled=requestAnimationFrame(()=>{scheduled=0;draw()})
}
const cameras=new Map();
function saveCamera(){
 return {mode,current,panes:panes.map(({x,y,z})=>({x,y,z}))}
}
function updateZoom(){
 const p=panes[current];
 zoomStatus(p.z,5000/p.base,p.detail?'Java and Bali':'Archipelago');
 $('#zoomLevel').dataset.pane=panes.length===2?(current?'lower':'upper'):''
}
function measure(saved={panes,current}){
 hideTip();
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
 single=w<620||h<460;
 pinSize=single?Math.round(Math.min(24,Math.max(17,Math.min(w/17,h/16)))):Math.max(16,Math.min(24,Math.round(w*.022),Math.round(h*.034)));
 frame.classList.toggle('short',h<410);
 frame.style.setProperty('--diameter',pinSize+'px');
 let margin=inset(),cut=Math.round(h*.56);
 function pane(detail,top,bottom){
  const split=mode==='all'&&!single,extra=split?(detail?30:78):38;
  const base=detail?Math.min((w-2*margin-66)/11.3,(bottom-top-extra-18)/3.45):Math.min((w-2*margin-30)/48.5,(bottom-top-extra-16)/18.5);
  const p={top,bottom,left:margin,right:w-margin,mx:detail?w/2-20:w/2,my:(top+bottom+extra-9)/2,
    base:Math.max(2,base),x:detail?110.55:118.1,y:detail?-7.47:-2.7,z:1,detail};
  // Leave room below Java for its button even on short landscape screens.
  if(single&&!detail)p.my=Math.min(p.my,bottom-57-6.45*p.base);
  p.s=p.base;p.sides=new Map();
  paint(p,true);return p
 }
 if(mode==='all'&&single){
  const main=pane(false,margin,h-margin);
  main.insetPlan=pane(true,margin,h-margin).plan;
  panes=[main]
 }else panes=mode==='all'?[pane(false,margin,cut-2),pane(true,cut+2,h-margin)]:[pane(true,margin,h-margin)];
 current=Math.min(saved.current??0,panes.length-1);
 if(saved.panes?.length){
  panes.forEach((p,i)=>{
   const old=saved.panes[i];
   if(old){
    position(p,old.x,old.y,old.z);
    if(old.sides&&old.base===p.base)p.sides=old.sides
   }
  })
 }else if(mode==='yogya'){
  const p=panes[0];p.x=110.354;p.y=-7.765;p.z=Math.min(w/.53,h/.48)/p.base;p.s=p.z*p.base
 }
 draw()
}
function switchView(view,reset=false){
 if(view!==mode&&panes.length)cameras.set(mode,{panes,current});
 mode=view;hideTip();
 document.querySelectorAll('#views button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===mode)));
 measure(reset?{}:cameras.get(mode)||{})
}
function restore(){switchView('all',true)}
function local(e){const box=frame.getBoundingClientRect();return [e.clientX-box.left,e.clientY-box.top]}
function paneAt(y){return panes.length>1&&y>panes[0].bottom?1:0}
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
function stepZoom(factor,x,y){
 const p=panes[current];
 x??=p.mx;y??=p.my;
 const z=Math.min(5000/p.base,Math.max(1,p.z*factor));
 const k=1/p.s-1/(z*p.base);
 move(p,p.x+(x-p.mx)*k,p.y-(y-p.my)*k,z)
}
function panArrow(key){
 const p=panes[current];
 move(p,p.x+({ArrowRight:1,ArrowLeft:-1}[key]||0)*w*.12/p.s,p.y+({ArrowUp:1,ArrowDown:-1}[key]||0)*h*.12/p.s,p.z)
}
function baseline(){
 const [a,b]=[...pointers.values()];
 if(!a)return;
 const p=panes[current];
 return {x:b?(a[0]+b[0])/2:a[0],y:b?(a[1]+b[1])/2:a[1],dist:b?Math.hypot(b[0]-a[0],b[1]-a[1]):0,cx:p.x,cy:p.y,z:p.z,s:p.s}
}
frame.addEventListener('pointerdown',e=>{
 if(!panes.length||e.target.closest('.zoom,.map-actions,#views,#locator')||e.button!==0)return;
 const xy=local(e);
 if(!pointers.size){current=paneAt(xy[1]);updateZoom();dragged=false}
 pointers.set(e.pointerId,xy);gesture=baseline();
 if(pointers.size>1)dragged=true
});
window.addEventListener('pointermove',e=>{
 if(!pointers.has(e.pointerId))return;
 const xy=local(e);pointers.set(e.pointerId,xy);
 const g=gesture,p=panes[current],{x,y,dist}=baseline();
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
 if(e.ctrlKey||e.metaKey||!panes.length)return;
 e.preventDefault();const [x,y]=local(e);current=paneAt(y);
 stepZoom(Math.exp(Math.max(-1,Math.min(1,-e.deltaY*(e.deltaMode===1?.038:.00165)))),x,y)
},{passive:false});
frame.addEventListener('dblclick',e=>{if(!e.target.closest('button')&&!pinAt(e))stepZoom(1.55,...local(e))});
frame.addEventListener('keydown',e=>{
 if(e.target!==frame||e.key!==' '||e.altKey||e.ctrlKey||e.metaKey||panes.length!==2)return;
 e.preventDefault();current=1-current;updateZoom()
});
locator.onclick=()=>{switchView('java',true);$('#views [data-view=java]').focus({preventScroll:true})};
frame.addEventListener('monumentchange',()=>{if(single&&mode==='all')draw()});
document.querySelectorAll('#views button').forEach(b=>b.onclick=()=>switchView(b.dataset.view,b.dataset.view===mode));
document.addEventListener('DOMContentLoaded',async()=>{
 await Promise.allSettled([hand(30),note(15),'600 14px Source','13px Source','italic 14px Source','700 15px Standard'].map(font=>document.fonts.load(font)));
 const centre=document.createElement('button');centre.id='centre';centre.setAttribute('aria-label','Centre on map');
 centre.innerHTML=icon('locate')+'<span>Centre<span class="suffix"> on map</span></span>';
 $('#entry nav .close').before(centre);
 centre.onclick=()=>{
  switchView(active.isInset?'java':'all');
  current=0;
  const p=panes[0];move(p,active.lon,active.lat,Math.min(1500,Math.max(300,w))/p.base)
 };
 const resize=new ResizeObserver(()=>measure());
 for(const el of [frame,$('#views'),$('.zoom')])resize.observe(el);
 if(returning?.view){
  cameras.set(returning.view.mode,returning.view);
  switchView(returning.view.mode)
 }else measure();
 openFragment();frame.dataset.ready='';panel.dataset.ready='';syncEdges(list);
 window.addEventListener('hashchange',openFragment);
 document.documentElement.classList.remove('loading');

})

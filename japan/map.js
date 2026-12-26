'use strict';
const {shores,lakes,rivers,roads,peaks,posts}=geography;
// Bucket the dense local detail so a pan only visits nearby settlements.
function partition(rows){
 const cells=new Map();
 for(const row of rows){
  const key=Math.floor(row[0])*100+Math.floor(row[1]);
  if(!cells.has(key))cells.set(key,[]);
  cells.get(key).push(row)
 }
 return function* nearby(){
  const {lon,lat,scale}=camera;
  const dx=(w/2+120)/scale/east,dy=(h/2+120)/scale;
  for(let i=Math.floor(lon-dx);i<=lon+dx;i++)for(let j=Math.floor(lat-dy);j<=lat+dy;j++){
   const cell=cells.get(i*100+j);
   if(cell)yield*cell
  }
 }
}
const ridges=partition(geography.ridges),hamlets=partition(geography.villages);
const bounds=new Map();
for(const line of [...shores,...lakes,...rivers,...roads]){
 let l=180,r=0,t=0,b=90;
 for(let i=0;i<line.length;i+=2){
  l=Math.min(l,line[i]);r=Math.max(r,line[i]);t=Math.max(t,line[i+1]);b=Math.min(b,line[i+1])
 }
 bounds.set(line,[l,t,r,b])
}
function inside(x,y,pad=0){return x>=-pad&&y>=-pad&&x<=w+pad&&y<=h+pad}
function pathOf(lines,minSize,closed=false){
 const path=new Path2D(),k=camera.scale;
 for(const line of lines){
  const [l,t,r,b]=bounds.get(line);
  if(Math.max(t-b,r-l)*k<minSize)continue;
  const [left,top]=project(l,t),[right,bottom]=project(r,b);
  if(right<-15||left>w+15||bottom<-15||top>h+15)continue;
  let u,v;
  for(let i=0;i<line.length;i+=2){
   const [x,y]=project(line[i],line[i+1]);
   if(!i){path.moveTo(x,y);u=x;v=y;continue}
   const length=Math.hypot(x-u,y-v);
   if(length<1.3&&i+2<line.length)continue;
   if((u<-12&&x<-12)||(u>w+12&&x>w+12)||(v<-12&&y<-12)||(v>h+12&&y>h+12)){
    if(closed)path.lineTo(x,y);else path.moveTo(x,y)
   }else{
    // A very slight drift of the pen, tied to the surveyed segment.
    const rand=brush(Math.round(line[i]*1e5)+i);
    const n=Math.ceil(length/4);
    for(let j=1;j<n;j++){
     path.lineTo(u+(x-u)*j/n+(rand()-.5)*1.28,v+(y-v)*j/n+(rand()-.5)*1.28)
    }
    path.lineTo(x,y)
   }
   u=x;v=y
  }
  if(closed)path.closePath()
 }
 return path
}
function stroke(path,colour,width){
 c.lineWidth=width;c.strokeStyle=colour;c.stroke(path)
}
function landscape(){
 const k=camera.scale;
 const land=pathOf(shores,1.5,true),water=pathOf(lakes,3,true);
 c.lineCap=c.lineJoin='round';
 c.fillStyle='#c5d5d3';c.fillRect(0,0,w,h);
 c.fillStyle='#fff9ea';c.fill(land,'evenodd');
 c.fillStyle='#b3cacc';c.fill(water,'evenodd');
 for(const line of [land,water]){
  stroke(line,'#4d766b28',5);
  stroke(line,'#475546a0',1.15);
  stroke(line,'#38311fc0',.52)
 }
 const streams=pathOf(rivers,Math.max(1,23-5*Math.log2(k/40)));
 if(k>550){
  c.save();c.clip(land,'evenodd');
  const used=[];
  for(const [lon,lat,relief] of ridges()){
   const [x,y]=project(lon,lat);
   if(!inside(x,y,90))continue;
   const seed=Math.round(lon*1e5+lat*1e6),rand=brush(seed);
   const size=48+48*rand()+Math.min(48,k*.006);
   const box={x:x+(rand()-.5)*29,y:y+(rand()-.5)*32,dx:size*.38,dy:17};
   if(!fits(box,used))continue;
   used.push(box);
   hill(box.x,box.y,size,Math.min(size*.37,9+rand()*8+relief*.04),seed);
   if(rand()<.27)vignette(c,9,box.x-size*.3,box.y,14+rand()*18)
  }
  c.restore()
 }
 const breadth=Math.min(11,Math.sqrt(k/320)+.3);
 stroke(streams,'#3247416b',breadth+1.2);
 stroke(streams,'#3c4d44a1',breadth+.69);
 stroke(streams,'#a4bec7',breadth);
 stroke(streams,'#dce6eb69',breadth*.65);
 if(k>1100){
  c.setLineDash([3,8,6,9,1,5]);
  stroke(streams,'#32495f94',.6);c.setLineDash([])
 }
 const ways=pathOf(roads,0);
 const width=Math.max(.68,Math.min(6,Math.sqrt(k/285)));
 stroke(ways,'#c181391f',width*1.8);
 stroke(ways,'#9353279c',width+Math.min(1.4,k/700));
 stroke(ways,'#edc77e',width);
 stroke(ways,'#fff3d836',width*.46);
 if(k>500){
  c.save();c.clip(land,'evenodd');
  const dry=new Path2D(water);
  dry.rect(0,0,w,h);c.clip(dry,'evenodd');
  const used=[];
  for(const [lon,lat] of hamlets()){
   const [x,y]=project(lon,lat);
   if(!inside(x,y,35)||!reserve(x,y,23,14,used))continue;
   village(x,y,Math.round(lon*100000+lat*1e6),Math.min(1.2,.46+k/12600))
  }
  c.restore()
 }
}
const towns=[
 [135.75,35.012,'京師'],[135.806,34.89,'宇治'],[135.83,34.68,'奈良'],[135.51,34.68,'大坂'],
 [139.76,35.68,'江戸'],[139.598,36.755,'日光'],[135.863,35.01,'大津'],[135.822,35.102,'比叡山'],
 [139.55,35.32,'鎌倉'],[136.903,35.18,'尾張'],[138.7277,35.36,'富士山'],[129.87,32.75,'長崎'],
 [140.87,38.26,'仙台'],[136.65,36.56,'金澤'],[135.49,34.575,'堺'],[135.86,34.37,'吉野山']
];
const fits=(box,used)=>!used.some(a=>Math.abs(a.x-box.x)<a.dx+box.dx&&Math.abs(a.y-box.y)<a.dy+box.dy);
function reserve(x,y,dx,dy,used){
 const box={x,y,dx,dy};
 if(x<dx+5||x>w-dx-5||y<dy+5||y>h-dy-5||!fits(box,used))return false;
 used.push(box);return true
}
function markSites(used){
 const k=camera.scale,small=w<540||h<430;
 markers=[];
 const ordered=active?[active,...within.filter(s=>s!==active)]:within;
 const shown=new Set(),drawn=new Set();
 const size=small?(k>7000?20:17):(k>7000?25:k>1000?23:18);
 const artSize=(small?52:85)*Math.min(1.25,Math.max(.5,Math.sqrt(k/3500)));
 for(const site of ordered){
  const [x,y]=project(site.lon,site.lat);
  if(!inside(x,y,3))continue;
  const side=site.num%3===0?-1:1;
  const art=site.symbol>=10||k<130||drawn.has(site.symbol)&&site!==active?0:Math.round(artSize*(site.symbol===1?.55:1));
  const {width,height}=stamp(site,size,art,side);
  let point;
  for(const [dx,dy] of [[-side*art*.16,0],[side*width*.41,0],[-side*width*.41,0],[0,-height*.49],[0,height*.49]]){
   const X=Math.max(width/2+8,Math.min(w-width/2-8,x+dx));
   const Y=Math.max(height/2+8,Math.min(h-height/2-8,y+dy));
   if(reserve(X,Y,width/2+2,height/2+2,used)){
    point={s:site,X,Y};break
   }
  }
  if(!point)continue;
  const {X,Y}=point;
  const el=site.button;
  shown.add(site);
  drawn.add(site.symbol);
  el.hidden=false;
  el.style.transform='translate('+ (X-width/2)+'px,'+(Y-height/2)+'px)';
  markers.push(point);
  if(site===active||Math.hypot(x-X,y-Y)>width*.35){
   c.beginPath();c.moveTo(x,y);c.lineTo(X-side*art/2,Y);c.strokeStyle='#6a351d99';c.lineWidth=.9;c.stroke();
   c.fillStyle='#85331b';c.beginPath();c.arc(x,y,2.7,0,7);c.fill()
  }
 }
 for(const site of sites)if(!shown.has(site)){
  site.button.hidden=true;
  if(!within.includes(site))continue;
  const [x,y]=project(site.lon,site.lat);
  if(inside(x,y)&&reserve(x,y,10,11,used)){
   const ctx=surface(66,66);
   ctx.scale(3,3);ctx.translate(11,11);
   oval(ctx,5,7,washes[site.faith],brush(site.num));
   ctx.canvas.style.width=ctx.canvas.style.height='22px';
   site.button.replaceChildren(ctx.canvas);
   site.impression=null;
   site.button.hidden=false;
   site.button.style.transform='translate('+(x-11)+'px,'+(y-11)+'px)';
   markers.push({s:site,X:x,Y:y})
  }
 }
}
function context(used){
 const scale=camera.scale,small=w<520||h<420;
 c.save();c.globalCompositeOperation='multiply';
 for(const [lon,lat,name] of towns){
  const [x,y]=project(lon,lat),size=small?18:26;
  if(!inside(x,y))continue;
  for(const dx of [0,-size*2,size*2]){
   if(!reserve(x+dx,y,size*.64,name.length*size*.51,used))continue;
   c.save();c.translate(x+dx,y);write(c,name,size,Math.floor(100*lon),'#603822');c.restore();break
  }
 }
 if(scale>320){
  const seen=new Set();
  for(const [lon,lat,name] of posts){
   const [x,y]=project(lon,lat);
   if(!inside(x,y)||seen.has(name)||towns.some(t=>t[2]===name)||name==='京都')continue;
   if(!reserve(x,y,12,name.length*8+6,used))continue;
   seen.add(name);
   c.save();c.translate(x,y);write(c,name,15,Math.round(100*lon),'#503b29');c.restore()
  }
 }
 if(scale<125){
  for(const [lon,lat] of [[135,39.6],[141.1,32],[131,28.8],[144.5,37.8]]){
   const [x,y]=project(lon,lat);
   if(reserve(x,y,32,24,used))vignette(c,11,x,y,small?32:56)
  }
 }
 const mountains=[];
 for(const [lon,lat,alt] of peaks){
  const [x,y]=project(lon,lat);
  if(!inside(x,y,35)||alt<270||scale<100&&alt<1150)continue;
  const size=(small?31:47)*Math.min(1.75,.53+alt/3900+Math.min(.64,scale/5100));
  const box={x,y,dx:size*.42,dy:size*.21};
  if(!fits(box,mountains)||!fits(box,used))continue;
  mountains.push(box);
  c.save();c.translate(x,y);c.scale(Math.round(lon*100)%2?1:-1,.7+alt/7300);
  c.globalAlpha=.71;
  vignette(c,alt<240?9:10,0,0,size);c.restore()
 }
 c.restore()
}
function paint(){
 const used=[];
 const rect=frame.getBoundingClientRect();
 for(const ctrl of [$('#views'),$('.zoom')]){
  const box=ctrl.getBoundingClientRect();
  used.push({x:box.left-rect.left+box.width/2,y:box.top-rect.top+box.height/2,dx:box.width/2+3,dy:box.height/2+3})
 }
 if(detail){
  const [x,y]=project(detail.lon,detail.lat);
  used.push({x,y,dx:12,dy:12})
 }
 landscape();markSites(used);context(used);
 if(detail){
  const [x,y]=project(detail.lon,detail.lat);
  c.strokeStyle='#a32c19';c.lineWidth=2;c.beginPath();c.arc(x,y,11,0,7);c.stroke()
 }
 c.save();c.globalCompositeOperation='multiply';c.fillStyle=grain;c.fillRect(0,0,w,h);c.restore();
 frame.dataset.painted=''
}
Promise.all([document.fonts.load('24px Brush'),symbols.decode()]).then(()=>{
 const centre=node('button','',$('#entry nav'));
 centre.id='centre';centre.innerHTML=icon('locate')+'<span>Centre<span class="suffix"> on map</span></span>';
 $('#entry nav .close').before(centre);
 centre.onclick=()=>{
  detail=null;
  for(const el of document.querySelectorAll('.buildings button'))el.removeAttribute('aria-pressed');
  locate(active)
 };
 if(returning?.view){camera=returning.view;view=camera.view}
 measure();
 frame.dataset.ready='';
 document.documentElement.classList.remove('loading');
 observeMapResize(measure)
}).catch(error=>{loadingDelay();console.error(error)})

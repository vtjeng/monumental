'use strict';
const $ = s=>document.querySelector(s);
const frame = $('#map'), canvas=$('#chart'), c=canvas.getContext('2d',{alpha:false});
let w,h,dpr,scale,base,cx=82.15,cy=21.45,level=1,pinSize,small,active=null,within=sites;
let markers=[],redrawId,hover=null,inset,fold,blockWidth;
// Equidistant conic on a sphere. Distances in the drawing plane are in degrees
// of meridional arc. Normalise easting for the pan and zoom coordinate system.
const rad=Math.PI/180, meridian=82.15;
const cone=(Math.cos(12*rad)-Math.cos(32*rad))/(20*rad);
const apex=12+Math.cos(12*rad)/(cone*rad);
function conic(lon,lat){
 const azimuth=(lon-meridian)*rad*cone,r=apex-lat;
 return [meridian+r*Math.sin(azimuth)/.93,apex-r*Math.cos(azimuth)];
}
const screen=(u,v)=>[w/2+(u-cx)*scale*.93,h/2+(cy-v)*scale];
const project=(lon,lat)=>screen(...conic(lon,lat));
// Every geographic path, label and site uses the same transform.
function platePath(data){
 return new Path2D(data.replace(/(-?\d+),(-?\d+)/g,(_,a,b)=>{
  const [u,v]=conic(+a/1000,+b/1000);
  return Math.round(1000*u)+','+Math.round(1000*v)
 }))
}
const land=platePath(geo.coast),frontier=platePath(geo.india),adjacent=platePath(geo.countries);
const outlines=Object.entries(geo.states).map(([name,p])=>[name,platePath(p)]);
const water=geo.rivers.map(platePath);
const colors=['#f2c9c0','#f7e8ad','#d0e3c6','#f6d9b6','#e1d4db'];
const tints=[1,0,1,3,1,2,3,0,2,0,2,1,0,1,3,0,1,3,1,0,0,0,0,2,1,2,0,0,1,2,1,2,1,3,2,4];
const shade=Object.fromEntries(outlines.map(([n],i)=>[n,colors[tints[i]]]));

const stateLabels=[
["Rajasthan",74.05,27.1],["Madhya Pradesh",78.89,22.49],["Uttar Pradesh",80.32,27.18],["Maharashtra",77.2,19.12],
["Bihar",86.07,25.8],["Gujarat",71.65,22.5],["Odisha",84.55,21.37],["Telangana",79.28,17.96],
["Karnataka",76.35,14.43],["Tamil Nadu",78.18,10.99],["Ladakh",77.95,34.1],["Assam",93.7,26.45],["Jharkhand",85.75,23.71],
["Chhattisgarh",82.11,21.7,1.25,-58],["Andhra Pradesh",79.14,15.45,1.35,-20],["Kerala",76.14,10.75,1.45,59],["West Bengal",87.65,23,1.75,45],
["Punjab",75.25,31,1.35],["Haryana",76.5,29.5,1.9],["Uttarakhand",79.2,30.15,1.7],["Himachal Pradesh",77.32,31.78,2.1],
["Jammu & Kashmir",74.85,33.62,1.65],["Arunachal Pradesh",94.8,28.2,1.8,-9],
["Goa",74.03,15.32,2.7],["Meghalaya",91.2,25.55,2.45],["Nagaland",94.4,26,2.8,-30],["Manipur",93.93,24.54,2.5],
["Mizoram",92.75,23.21,3.6,64],["Sikkim",88.52,27.62,3.4],["Tripura",91.69,23.73,3.2,-40],["Delhi",77.05,28.85,7],
["Chandigarh",76.78,30.74,13],["Puducherry",79.76,11.97,6],["Dadra & Nagar Haveli",73.05,20.22,9],
["Daman & Diu",72.74,20.42,9],["Lakshadweep",72.4,10.9,1.6,55],["Andaman & Nicobar Islands",92.68,10.8,1.5,76]
];
const cities=[
['New Delhi',77.209,28.614,1],['Mumbai',72.878,19.076,1],['Kolkata',88.364,22.573,1],['Chennai',80.27,13.083,1],
['Bengaluru',77.595,12.972,1],['Hyderabad',78.487,17.385,1],['Ahmedabad',72.57,23.023,1],['Jaipur',75.788,26.912,1],
['Lucknow',80.947,26.847,1],['Patna',85.138,25.594,1],['Guwahati',91.736,26.145,1],['Bhopal',77.412,23.26,1],
['Pune',73.857,18.52,1],['Srinagar',74.797,34.084,1],['Kochi',76.267,9.931,1],['Varanasi',82.973,25.317,1],
['Nagpur',79.088,21.146,1],['Bhubaneswar',85.824,20.296,1],['Chandigarh',76.78,30.734,1],['Visakhapatnam',83.218,17.69,1],
['Agra',78.008,27.177,1],['Madurai',78.12,9.925,1],['Leh',77.58,34.15,1.24],['Jodhpur',73.024,26.239,1.2],
['Raipur',81.63,21.25,1.18],['Ranchi',85.31,23.34,1.35],['Imphal',93.93,24.82,1.45],
['Indore',75.86,22.72,1.28],['Surat',72.83,21.17,1.22],['Thiruvananthapuram',76.95,8.524,1.4],
['Kanpur',80.33,26.45,1.7],['Coimbatore',76.96,11.02,1.55],['Mysuru',76.64,12.3,1.65],['Jammu',74.857,32.727,1.42],
['Amritsar',74.87,31.634,1.43],['Shimla',77.17,31.1,1.6],['Udaipur',73.71,24.59,1.48],['Nashik',73.79,20,1.7],
['Dehradun',78.03,30.32,1.6],['Panaji',73.83,15.49,1.4],['Tiruchirappalli',78.7,10.79,2.8],['Puducherry',79.81,11.94,2.6],
['Mangaluru',74.84,12.91,1.8],['Prayagraj',81.85,25.43,1.55],['Gaya',85,24.79,2.2],['Jabalpur',79.97,23.18,1.7],
['Gwalior',78.18,26.22,1.7],['Siliguri',88.43,26.72,1.7],['Shillong',91.89,25.57,2.1],['Agartala',91.29,23.83,2.1],
['Vijayawada',80.65,16.51,1.7],['Vadodara',73.18,22.31,2.2],['Rajkot',70.8,22.3,1.7],['Chhatrapati Sambhajinagar',75.34,19.88,2.8],
['Sri Vijaya Puram',92.74,11.62,1.6],['Diu',70.99,20.71,3],['Daman',72.85,20.41,3.3],['Silvassa',73.01,20.27,4],
['Gangtok',88.61,27.33,3],['Kavaratti',72.64,10.57,2.7],['Hubballi',75.12,15.36,1.85],['Dharamshala',76.32,32.22,2],
['Ludhiana',75.85,30.9,1.7],['Gurugram',77.026,28.46,4.5],['Thanjavur',79.13,10.78,3],['Bhilai',81.38,21.19,3.5],
['Puri',85.83,19.8,2.5],['Cuttack',85.88,20.46,2.7],['Tirupati',79.42,13.63,2.15],['Ayodhya',82.2,26.79,2.3],
['Jaisalmer',70.908,26.915,2],['Bikaner',73.32,28.02,2],['Kota',75.86,25.19,2.2],['Mathura',77.67,27.49,3.3]
];
function queueDraw(){if(!redrawId)redrawId=requestAnimationFrame(()=>{redrawId=0;draw()})}
function measure(){
 w=frame.clientWidth;h=frame.clientHeight;dpr=document.documentElement.classList.contains('sheet')?2:Math.min(devicePixelRatio||1,2);
 small=w<570||h<520;
 inset=small?15:33;
 blockWidth=Math.min(365,Math.max(255,Math.round(w*.322)));
 frame.style.setProperty('--inset',inset+'px');
 frame.style.setProperty('--block',blockWidth+'px');
 canvas.width=Math.round(dpr*w);canvas.height=Math.round(dpr*h);
 base=Math.max(5.5,Math.min((w-2*inset-16)/28.25,(h-2*inset-9)/29.55));
 if(level===1)cx=small&&w/h<1.2?82.7:82.15;
 draw();
}
function draw(){
 scale=base*level;
 hideTip();
 fold=w<690||h<645||level>1;
 frame.classList.toggle('fold',fold);
 pinSize=Math.min(29,Math.max(small?18:20,Math.round(13+scale*.36)));
 c.setTransform(dpr,0,0,dpr,0,0);c.fillStyle='#fbf9f2';c.fillRect(0,0,w,h);
 c.save();c.beginPath();c.rect(inset,inset,w-2*inset,h-2*inset);c.clip();
 c.fillStyle='#d3e7eb';c.fillRect(0,0,w,h);
 c.save();
 c.translate(...screen(0,0));c.scale(scale*.00093,-scale*.001);
 c.lineJoin='round';c.lineCap='round';
 const stroke=(shape,ink,pixels)=>{c.strokeStyle=ink;c.lineWidth=pixels*1000/scale;c.stroke(shape)};
 // A narrow blue coastal wash, increasing in density towards shore.
 for(let i=9;i>=1;i--)stroke(land,'#4f99ae0c',i*2.7);
 c.fillStyle='#faf8f0';c.fill(land,'evenodd');c.fill(adjacent,'evenodd');
 stroke(adjacent,'#57605e',.73);
 c.fillStyle='#f3dfc4';c.fill(frontier,'evenodd');
 for(let [n,p] of outlines){c.fillStyle=shade[n];c.fill(p,'evenodd')}
 for(const [idx,p] of water.entries()){
  stroke(p,idx===0?'#367c9cec':'#438da5ac',Math.min(1.9,.82*Math.pow(level,.32))*[1.32,.98,.75,.55][idx]);
 }
 for(const [,p] of outlines)stroke(p,'#684137ba',.84);
 c.save();c.clip(frontier,'evenodd');
 stroke(frontier,'#de5c3150',4.2);c.restore();
 stroke(frontier,'#a03a2d',1.28);
 stroke(land,'#213d48',.85);
 c.restore();c.restore();
 grid();
 layout();
 fitRuler();
 labels();
 c.save();c.beginPath();c.rect(inset,inset,w-inset*2,h-inset*2);c.clip();leaders();c.restore();
 scaleBar();
 if(window.renderSheet)window.renderSheet(undefined,true);
 $('#plus').disabled=level>=24;$('#minus').disabled=level<=1;
}
// Print coordinates at the actual intersections of the projected graticule
// with the four sides of the neatline, keeping them aligned while panning.
function grid(){
 const spacing=level<2?4:level<4?2:level<9?1:.5;
 const m=inset,W=w-m,H=h-m;
 const origin=screen(meridian,apex);
 const [ox,oy]=origin;
 c.save();c.textAlign='center';c.textBaseline='middle';c.font=(small?'9.5px':'11.5px')+' Source';
 c.fillStyle='#152630';c.strokeStyle='#435e6b85';c.lineWidth=small?.47:.63;
 const line=(x,y,X,Y)=>{c.beginPath();c.moveTo(x,y);c.lineTo(X,Y);c.stroke()};
 const extent=small?6:10;
 for(let lon=28;lon<=136;lon+=spacing){
  const a=(lon-meridian)*rad*cone,k=Math.tan(a),x=ox+(m-oy)*k,x2=ox+(H-oy)*k;
  if(Math.max(x,x2)<m||Math.min(x,x2)>W)continue;
  c.save();c.beginPath();c.rect(m,m,W-m,H-m);c.clip();line(x,m,x2,H);c.restore();
  for(const [u,y,v] of [[x,m,-1],[x2,H,1]]){
   if(u<m+12||u>W-12)continue;
   if(small&&scale*spacing<45&&(lon/spacing)%2!==0)continue;
   c.fillText(lon+'°',u,y+v*extent);
   line(u,y,u,y+v*(small?1.5:3));
  }
 }
 for(let lat=-16;lat<57;lat+=spacing){
  const r=(apex-lat)*scale;
  if(oy+r<m)continue;
  c.save();c.beginPath();c.rect(m,m,W-m,H-m);c.clip();
  c.beginPath();c.arc(ox,oy,r,0,Math.PI);c.stroke();c.restore();
  for(let x of [m,W]){
   const y=oy+Math.sqrt(r*r-(x-ox)**2);
   if(!Number.isFinite(y)||y<m+12||y>H-12)continue;
   let v=x===m?-1:1;
   if(small&&scale*spacing<38&&(lat/spacing)%2!==0)continue;
   c.fillText(Math.abs(lat)+'°',x+v*(small?7:11.2),y);
   line(x,y,x+v*(small?1.4:3),y)
  }
 }
 c.strokeStyle='#1d2b30';c.lineWidth=.9;c.strokeRect(m+.5,m+.5,w-2*m-1,h-2*m-1);
 if(!small){
  c.lineWidth=1.8;c.strokeRect(10,10,w-20,h-20);
  c.lineWidth=.8;c.strokeRect(13.5,13.5,w-27,h-27);
 }else{
  c.strokeStyle='#1f353b';c.lineWidth=1;c.strokeRect(.5,.5,w-1,h-1);
 }
 c.restore()
}
function fitRuler(){
 const block=$('#titleBlock');
 block.style.removeProperty('width');block.style.removeProperty('visibility');
 if(!fold)return;
 let room=Math.min(w*.4,165);
 const left=inset+8,bottom=h-inset-8;
 for(const {X,Y} of markers){
  const margin=pinSize/2+6;
  if(Y+margin<bottom-29||Y-margin>bottom||X+margin<left)continue;
  room=Math.min(room,X-margin-left)
 }
 if(room<78)block.style.visibility='hidden';
 else block.style.width=Math.floor(room)+'px'
}
function scaleBar(){
 const radius=Math.hypot((cx-meridian)*.93,apex-cy);
 const centreLat=apex-radius;
 const pxKm=scale*radius*rad*cone/Math.cos(centreLat*rad)/111.195;
 const available=fold?$('#titleBlock').clientWidth:blockWidth-10;
 const span=[1000,800,600,500,400,300,250,200,150,100,80,60,50,40,30,25,20,15,10,5,2].find(n=>n*pxKm<=available*.82)||1;
 const length=span*pxKm,parts=span%4===0&&length>=112?4:span%5===0&&length>=150?5:2;
 const width=available, x=(width-length)/2, center=width/2;
 let svg='<svg viewBox="0 0 '+width+' 34" preserveAspectRatio="none"><text x="'+center+'" y="11" text-anchor="middle" style="font:italic 12px Source,serif">Kilometres</text><path d="M'+x+' 16.5h'+length+'" stroke="#192427" stroke-width="1"/>';
 for(let i=0;i<=parts;i++){
  const u=x+i*length/parts;
  svg+='<path d="M'+u+' 13.7v5.6" stroke="#192427" stroke-width="1"/><text x="'+u+'" y="31" text-anchor="middle" style="font:11px Source,serif">'+(i*span/parts)+'</text>';
 }
 $('#ruler').innerHTML=svg+'</svg>';
}

// Distribute medallions in screen space, preserving a separate geographic anchor for every one.
// The solve depends on zoom and the filter, never the selected monument or camera translation.
function layout(){
 markers=within.map(s=>{
  const [x,y]=project(s.lon,s.lat);
  return {s,x,y,X:x,Y:y};
 });
 const gap=pinSize+(small?5:7);
 // Closely spaced sites share a fan of leaders to a patch of clear map.
 const crowded=markers.filter(a=>markers.some(b=>a!==b&&Math.hypot(a.x-b.x,a.y-b.y)<gap*.97));
 const clear=pinSize/2+(small?5.5:7.5);
 for(let iteration=0;iteration<170;iteration++){
  let max=0;
  for(let i=0;i<markers.length;i++){
   const a=markers[i];
   if(iteration<60){a.X+=(a.x-a.X)*.05;a.Y+=(a.y-a.Y)*.05}
   for(let j=0;j<i;j++){
    let b=markers[j],dx=a.X-b.X,dy=a.Y-b.Y;
    if(Math.abs(dx)>gap||Math.abs(dy)>gap)continue;
    let dist=Math.sqrt(dx*dx+dy*dy);
    if(dist>=gap)continue;
    if(dist<.001){dx=.02;dy=.01;dist=Math.hypot(dx,dy)}
    let delta=(gap-dist)*.51; max=Math.max(max,delta);
    let vx=dx*delta/dist,vy=dy*delta/dist;
    a.X+=vx;a.Y+=vy;b.X-=vx;b.Y-=vy;
   }
  }
  if(iteration>23){
   for(const a of markers)for(const b of crowded){
    let dx=a.X-b.x,dy=a.Y-b.y; if(Math.abs(dx)>clear||Math.abs(dy)>clear)continue;
    const r=Math.hypot(dx,dy);
    if(r>=clear)continue;
    if(r<.0001){dx=1;dy=0}
    const diff=(clear-r)*.65;
    a.X+=dx*diff/(r||1);a.Y+=dy*diff/(r||1);max=Math.max(max,diff);
   }
  }
  if(iteration>60&&max<.01)break;
 }
 // Pair marker positions with the nearest anchors. Every swap decreases total leader length.
 for(let n=0;n<10;n++){
  let changed=false;
  for(const a of markers)for(const b of markers)if(a!==b){
   const cost=(i,j)=>Math.hypot(i.x-j.X,i.y-j.Y);
   if(cost(a,b)+cost(b,a)+.1<cost(a,a)+cost(b,b)){
    [a.X,b.X]=[b.X,a.X];[a.Y,b.Y]=[b.Y,a.Y];changed=true;
   }
  }
  if(!changed)break;
 }
 const all=new Set(within);
 for(const s of sites)s.button.hidden=!all.has(s);
 for(const m of markers){
  const el=m.s.button,sz=pinSize;
  el.style.width=el.style.height=sz+'px';el.style.fontSize=Math.min(17,Math.round(sz*.566)+1)+'px';
  el.style.transform='translate('+(m.X-sz/2)+'px,'+(m.Y-sz/2)+'px)';
  const edge=inset+1;
  const visible=m.X>edge&&m.Y>edge&&m.X<w-edge&&m.Y<h-edge;
  el.hidden=!visible;
 }
}
function leaders(){
 c.lineCap='round';
 markers.forEach(({x,y,X,Y})=>{
  if(Math.hypot(x-X,y-Y)<pinSize/2+1)return;
  c.beginPath();c.moveTo(x,y);c.lineTo(X,Y);
  c.strokeStyle='#fffef6';c.lineWidth=2.5;c.stroke();
  c.strokeStyle='#263539';c.lineWidth=1.05;c.stroke();
  c.beginPath();c.arc(x,y,1.85,0,Math.PI*2);c.fillStyle='#263539';c.fill();
 });
}
function labels(){
 const busy=markers.map(({X,Y})=>[X-pinSize*.56,Y-pinSize*.56,X+pinSize*.56,Y+pinSize*.56]);
 busy.push(...markers.map(({x,y})=>[x-3,y-3,x+3,y+3]));
 const collide=(a,b)=>a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1];
 const mr=frame.getBoundingClientRect();
 for(const k of ['#titleBlock','#key','.zoom','.map-actions']){
  const b=$(k).getBoundingClientRect();
  if(b.width&&$(k).style.visibility!=='hidden')busy.push([b.left-mr.left-4,b.top-mr.top-4,b.right-mr.left+4,b.bottom-mr.top+4]);
 }
 const fits=(x,y,W,H)=>{
  const b=[x-W/2-2,y-H/2-1,x+W/2+2,y+H/2+1],edge=inset+2;
  if(b[0]<edge||b[1]<edge||b[2]>w-edge||b[3]>h-edge||busy.some(r=>collide(b,r)))return false;
  busy.push(b);return true;
 };
 function write(str,x,y,fill,outline,angle=0,halo=1.8){
  c.save();c.translate(x,y);c.rotate(angle*rad);c.lineJoin='round';c.lineWidth=halo;
  c.textAlign='center';c.textBaseline='middle';c.strokeStyle=outline;c.fillStyle=fill;
  if(halo)c.strokeText(str,0,0);c.fillText(str,0,0);c.restore()
 }
 c.save();
 const primary=['New Delhi','Mumbai','Kolkata','Chennai','Bengaluru','Hyderabad'];
 const minor=['Jodhpur','Leh','Indore','Kochi','Agra','Madurai','Varanasi','Pune','Bhopal','Srinagar','Chandigarh'];
 for(let [str,lon,lat,z] of cities){
  if(level<z)continue;
  if(small&&level<1.65&&['Jaipur','Pune','Visakhapatnam','Chandigarh','Bhubaneswar','Madurai','Agra','Nagpur','Varanasi','Bhopal'].includes(str))continue;
  const [x,y]=project(lon,lat);if(x<inset||x>w-inset||y<inset||y>h-inset)continue;
  const cap=str==='New Delhi',major=primary.includes(str);
  let fs=(small?10.8:12.8)+(level>1.6?1:0)+(cap?.65:0);
  const face=major?'600 ':minor.includes(str)||z>1.2?'italic ':'';
  const name=major&&!small?str.toUpperCase():str;
  c.font=face+fs+'px Source,serif';
  const width=c.measureText(name).width;
  let off=width/2+(cap?9:6),v=fs*.85;
  let left=['Mumbai','Pune','Kochi','Ahmedabad','Mangaluru','Thiruvananthapuram','Surat','Srinagar','Jaipur'].includes(str)?-1:1;
  const opts=[[off*left,0],[-off*left,0],[0,-v],[0,v],[off*left,v],[off*left,-v],[-off*left,-v],[-off*left,v]];
  if(str==='Bengaluru')opts.push([0,-v-22],[0,-v-33]);
  if(z===1)for(const L of (small?[12,21,30]:[13,23,36,48,58])){
    for(const d of [left,-left])for(const t of [0,-.68,.68])opts.push([(off+L)*d,L*t]);
    opts.push([0,-v-L],[0,v+L]);
  }
  if(small&&major)for(const dx of [0,5,12,19,26,33,40]){
   for(const dy of [13,-13,19,-19,25,-25,30,-30,36,-36,43,-43]){
    for(const sign of [left,-left])opts.push([sign*(off+dx),dy]);
   }
  }
  for(const [u,t] of opts){
   if(!fits(x+u,y+t,width+1,fs*.92))continue;
   if(Math.abs(u)>off+2||Math.abs(t)>v+2){
    c.strokeStyle='#243335ab';c.lineWidth=.7;c.beginPath();c.moveTo(x,y);c.lineTo(x+u-Math.sign(u)*width/2,y+t-Math.sign(t)*3);c.stroke();
   }
   c.beginPath();c.arc(x,y,cap?3.75:2.2,0,Math.PI*2);c.fillStyle='#fffff6';c.strokeStyle='#16262c';c.lineWidth=1.1;c.fill();c.stroke();
   if(cap){c.beginPath();c.arc(x,y,1.55,0,Math.PI*2);c.fillStyle='#16262c';c.fill()}
   write(name,x+u,y+t,'#101d26','#fffdf2b2',0,2.2);busy.push([x-4,y-4,x+4,y+4]);break;
  }
 }
 function area(str,lon,lat,sz,pitch,rot,color,halo,font='600 ',tryOffsets=false,territory=null,face='Standard'){
  const [u,v]=conic(lon,lat);
  let [x,y]=screen(u,v);
  if(x<-100||x>w+100||y<-50||y>h+50)return;
  c.font=font+sz+'px '+face+',serif';c.letterSpacing=pitch+'px';
  const width=c.measureText(str).width,spin=Math.abs(Math.sin(rot*rad)),W=width*Math.sqrt(1-spin*spin)+sz*spin,H=sz+spin*width;
  for(let [dx,dy] of tryOffsets?[[0,0],[0,12],[0,-12],[15,0],[-15,0],[0,22],[0,-22],[18,11],[-18,-11],[16,-12],[-16,12],[25,0],[-25,0]]:[[0,0]]){
   if(territory){
    c.save();c.resetTransform();
    const inside=c.isPointInPath(territory,(u+dx/(scale*.93))*1000,(v-dy/scale)*1000,'evenodd');
    c.restore();
    if(!inside)continue;
   }
   if(fits(x+dx,y+dy,W,H)){
    write(str,x+dx,y+dy,color,halo,rot,halo?1.7:0);break;
   }
  }
  c.letterSpacing='0px';
 }
 if(level>=2.2){
  for(const {X,Y,s} of markers){
   const label=s.name.startsWith('Cave ')?s.town+' '+s.name:s.name;
   c.font='italic 14px Source';
   let width=c.measureText(label).width;
   for(const t of [-1,1]){
    if(fits(X,Y+t*(pinSize/2+12),width+3,15)){
     write(label,X,Y+t*(pinSize/2+12),'#132535','#fffdf0e0',0,3);break
    }
   }
  }
 }
 for(let [s,lo,la,z=1,r=0] of stateLabels)if(level>=z&&(!small||level>1.25||s.length<10))
  area(s.toUpperCase(),lo,la,small?9.2:level>1.5?11.6:10.3,small?.66:level>1.5?2.35:1.45,r-(lo-meridian)*cone,'#283441','#fffdf039','600 ',true, outlines.find(([n])=>n===s&&!['Puducherry','Lakshadweep'].includes(s))?.[1],'Arial');
 const sz=small?11:Math.min(17,12+base*.14);
 for(let [name,lo,la,a] of [['PAKISTAN',68.8,29.65,-29],['NEPAL',84.2,28.34,15],['BHUTAN',90.45,27.49,-4],['CHINA',90,30.8,-4],['MYANMAR',96.3,21.25,-60],['BANGLADESH',90.45,23.92,0],['SRI LANKA',80.8,7.58,0],['AFGHANISTAN',64.93,33.65,-10],['IRAN',57.9,30,0],['OMAN',56.68,21.12,0],['THAILAND',100.2,16.49,0]]){
  const tight=['NEPAL','BHUTAN','BANGLADESH','SRI LANKA'].includes(name);
  area(name,lo,la,tight?sz*.74:sz,tight?1.3:4.1,a,'#263441','#fffef3c8','700 ',name==='CHINA'||name==='BANGLADESH')
 }
 // Keep each sea name together, with both lines tangent to the parallels.
 function sea(first,second,lon,lat){
  const [x,y]=project(lon,lat),rotation=-(lon-meridian)*cone;
  if(x<-90||x>w+90||y<inset||y>h-inset)return;
  const angle=rotation*rad, pitch=small?2:Math.min(11,scale*.32);
  const size=small?11.6:Math.min(19,13+scale*.16);
  for(const ratio of [1,.85,.72,.6]){
   const fs=size*(.62+ratio*.38);
   c.font='italic '+fs+'px Standard,serif';c.letterSpacing=(pitch*ratio*ratio)+'px';
   const W=Math.max(c.measureText(first).width,c.measureText(second).width);
   const gap=Math.min(3.1*fs,Math.max(1.42*fs,scale*2.3*ratio));
   const fullW=W+Math.abs(Math.sin(angle))*(gap+fs),fullH=gap+fs+Math.abs(Math.sin(angle))*W;
   const mid=Math.max(inset+6+fullW/2,x);
   if(mid-x>scale*3.8)continue;
   for(const dx of [0,-.6,.6,-1.25,1.25,-1.8]){
    for(const dy of [0,-.7,.7,1.45,-1.45,2.15]){
     const X=mid+scale*dx,Y=y+scale*dy;
     if(first==='ARABIAN'&&X+fullW/2>project(73.4,lat)[0])continue;
     if(!fits(X,Y,fullW,fullH))continue;
     for(const [line,t] of [[first,-gap/2],[second,gap/2]]){
      write(line,X-t*Math.sin(angle),Y+t*Math.cos(angle),'#1c4052',null,rotation,0)
     }
     c.letterSpacing='0px';return
    }
   }
  }
  c.letterSpacing='0px'
 }
 sea('ARABIAN','SEA',68.25,15.34);
 sea('BAY  OF','BENGAL',88.18,15.45);
 area('INDIAN OCEAN',87.6,8.4,small?11.6:Math.min(19,13+scale*.16),small?1.1:Math.min(6,scale*.18),-2,'#1c4052',null,'italic ',true);
 if(!small){
  area('HIMALAYA',82.7,30.68,12.3,4.6,14,'#404541ce','#fffdf2c0','italic ',true);
  for(let [n,x,y,a,z] of [['Ganges',81.4,25.72,17,1.5],['Indus',68.9,27.6,-52,1],['Brahmaputra',94.2,27.66,-25,1.6],['Narmada',76,22.22,4,2],['Godavari',79.7,18.86,10,2],['Krishna',78.1,16.21,-1,2],['Yamuna',78.9,26.4,21,2.4]])if(level>=z)area(n,x,y,12.3,.45,a,'#255069','#fffdf3d0','italic ',false,null,'Source')
 }
 c.restore()
}


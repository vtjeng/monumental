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
const rails=railPaths.map(platePath),lakes=platePath(lakePath);
const colors=['#f2c8b9','#ffedb2','#d9e6ce','#f6d5b9','#e5d1ce'];
const tints=[1,0,1,3,1,2,3,0,2,0,2,1,0,1,3,0,1,3,1,0,0,0,0,2,1,2,0,0,1,2,1,2,1,3,2,4];
const shade=Object.fromEntries(outlines.map(([n],i)=>[n,colors[tints[i]]]));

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
 w=frame.clientWidth;h=frame.clientHeight;dpr=document.documentElement.classList.contains('sheet')?2:Math.min(Math.max(devicePixelRatio||1,1.5),2);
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
 pinSize=Math.min(24,Math.max(small?17:16,Math.round(11.8+scale*.18)));
 c.setTransform(dpr,0,0,dpr,0,0);c.fillStyle='#fbf9f2';c.fillRect(0,0,w,h);
 c.save();c.beginPath();c.rect(inset,inset,w-2*inset,h-2*inset);c.clip();
 c.fillStyle='#edf2ee';c.fillRect(0,0,w,h);
 c.save();
 c.translate(...screen(0,0));c.scale(scale*.00093,-scale*.001);
 c.lineJoin='round';c.lineCap='round';
 const stroke=(shape,ink,pixels)=>{c.strokeStyle=ink;c.lineWidth=pixels*1000/scale;c.stroke(shape)};
 // A narrow blue coastal wash, increasing in density towards shore.
 for(let i=14;i>=1;i--)stroke(land,'#4394aa07',i*5.3);
 c.fillStyle='#faf8f0';c.fill(land,'evenodd');c.fill(adjacent,'evenodd');
 stroke(adjacent,'#363834',.78);
 c.fillStyle='#f3dfc4';c.fill(frontier,'evenodd');
 for(let [n,p] of outlines){c.fillStyle=shade[n];c.fill(p,'evenodd')}
 // Printed boundary tints sit under the fine outline, on the landward side.
 const enlarge=Math.min(1.8,Math.pow(level,.3));
 c.save();c.clip(frontier,'evenodd');
 for(const [,p] of outlines){
  stroke(p,'#be431710',4.8*enlarge);stroke(p,'#c5502429',2.55*enlarge);
 }
 for(let k=4;k>0;k--)stroke(frontier,'#db441335',2.05*k*enlarge);
 c.restore();
 for(const [,p] of outlines)stroke(p,'#803b26cd',.81*enlarge);
 stroke(frontier,'#922915',1.15*enlarge);stroke(land,'#152831',1*enlarge);
 for(const [idx,p] of water.entries()){
  stroke(p,idx<2?'#215879df':'#2d6178be',[1.15,.95,.73,.58][idx]*enlarge);
 }
 c.fillStyle='#a4cbd1';c.fill(lakes,'evenodd');stroke(lakes,'#224f69',.61*enlarge);
 const railInk=['#141519e0','#16191ac7','#1c1f22bf','#23272ab3'];
 for(let i=0;i<rails.length;i++)if(!small||i<2||level>1.35){
  stroke(rails[i],railInk[i],[1.04,.86,.72,.63][i]*enlarge);
 }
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
 c.fillStyle='#152630';c.strokeStyle='#313d4499';c.lineWidth=small?.5:.72;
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
 // The Tropic is distinct from the four-degree grid.
 c.save();c.beginPath();c.rect(m,m,W-m,H-m);c.clip();
 c.beginPath();c.arc(ox,oy,(apex-23.436)*scale,0,Math.PI);
 c.lineWidth=.66;c.strokeStyle='#564537b0';c.setLineDash([1,1.6]);c.stroke();c.restore();
 c.strokeStyle='#1d2b30';c.lineWidth=.9;c.strokeRect(m+.5,m+.5,w-2*m-1,h-2*m-1);
 if(!small){
  c.lineWidth=2.35;c.strokeRect(10,10,w-20,h-20);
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
 const gap=pinSize+(small?6:8);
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
  el.style.width=el.style.height=sz+'px';el.style.fontSize=Math.min(15,Math.round(sz*.58)+1)+'px';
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
  c.strokeStyle='#fffef6af';c.lineWidth=1.95;c.stroke();
  c.strokeStyle='#191e21';c.lineWidth=.94;c.stroke();
  c.beginPath();c.arc(x,y,1.55,0,Math.PI*2);c.fillStyle='#263539';c.fill();
 });
}

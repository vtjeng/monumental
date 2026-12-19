'use strict';
// Lettering plan. Each inscription has its own centre, span, bearing and rise.
// Spans and rises are angles of meridional arc and are scaled to the plate.
const inscriptions = [
 ['RAJASTHAN',73.35,27.25,4.75,3,-.34],['UTTAR PRADESH',80.64,27.42,5.1,16,-.39],
 ['MADHYA PRADESH',78.6,22.55,5.6,-9,-.46],['MAHARASHTRA',77.15,19.32,4.34,-10,-.38],
 ['GUJARAT',71.55,22.32,2.95,22,.19],['ASSAM',93.1,26.55,2.64,-21,-.18],
 ['LADAKH',77.84,33.33,2.48,11,-.23],['ODISHA',84.46,20.96,2.95,-27,-.3],
 ['BIHAR',85.77,26.16,2.55,5,-.15],['KARNATAKA',75.55,14.7,3.12,-68,-.12],
 ['ANDHRA PRADESH',80.13,15.65,4.75,-33,.38],['TAMIL NADU',78.00,10.94,3.1,-32,.25],
 ['PUNJAB',75.3,30.85,2.04,-17,-.12],['JHARKHAND',85.46,23.47,3.1,-12,-.11],
 ['TELANGANA',79.56,17.88,2.82,9,-.23],['CHHATTISGARH',81.65,21.04,4.20,-69,-.22],
 ['WEST BENGAL',87.82,23.43,3.38,52,.28],['KERALA',76.23,10.67,2.65,66,.17],
 ['UTTARAKHAND',79.25,30.42,3.24,13,-.22],['HARYANA',76.05,29.25,2.0,-46,-.15],
 ['ARUNACHAL PRADESH',94.22,28.08,4.7,-16,-.32],
 ['HIMACHAL PRADESH',77.26,31.67,3.27,18,-.21],['JAMMU & KASHMIR',74.71,33.51,3.02,18,-.28],
 ['MIZORAM',92.78,23.22,1.49,74,.1],['MANIPUR',93.98,24.51,1.28,-30,-.09],
 ['MEGHALAYA',91.28,25.47,2.25,4,-.14],['TRIPURA',91.72,23.7,1.06,-53,-.1],
 ['NAGALAND',94.49,26.19,1.75,-39,-.08],['SIKKIM',88.47,27.56,.79,-13,-.08],
 ['GOA',74.03,15.33,.64,-21,.04],['DELHI',77.08,28.83,.34,0,0],
 ['PUDUCHERRY',79.72,11.96,.42,-12,-.03],['CHANDIGARH',76.77,30.72,.25,0,0],
 ['DADRA & NAGAR HAVELI',73.05,20.23,.7,20,-.03],['DAMAN & DIU',72.82,20.43,.42,0,0]
];
const stateShapes=new Map(outlines.map(([name,path])=>[name.toUpperCase().replace(' AND ',' & '),path]));
const regionCurves=[
 ['PAKISTAN',68.72,29.43,5.45,-26,-.39],['CHINA',89.57,31.15,5.2,-6,.2],
 ['NEPAL',84.64,28.48,3.03,16,.11],['BHUTAN',90.47,27.5,2.08,-5,-.08],
 ['MYANMAR',96.48,21.06,5.55,-68,-.31],['SRI LANKA',80.74,7.58,2.3,4,-.09],
 ['BANGLADESH',90.24,23.96,2.58,6,.13],['AFGHANISTAN',65.56,33.53,5.93,8,-.08],
 ['IRAN',58.25,29.08,4,0,0],['OMAN',56.43,21.62,3.8,-26,.25],
 ['THAILAND',100.83,16.49,4.8,47,.2]
];
const inkMetrics=new Map();
function labels(){
 c.save();c.textAlign='center';c.textBaseline='middle';c.lineJoin='round';c.letterSpacing='0px';
 const edge=inset+2, density=scale/29;
 const busy=new Map();
 const box=(x,y,W,H)=>[x-W/2,y-H/2,x+W/2,y+H/2];
 function reserve(b,check=false){
  if(check&&(b[0]<edge||b[1]<edge||b[2]>w-edge||b[3]>h-edge))return false;
  for(let i=Math.floor(b[0]/32);i<=Math.floor(b[2]/32);i++){
   for(let j=Math.floor(b[1]/32);j<=Math.floor(b[3]/32);j++){
    const id=i*65536+j,group=busy.get(id);
    if(!check){if(group)group.push(b);else busy.set(id,[b])}
    else if(group)for(const a of group)if(a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1])return false;
   }
  }
  return true
 }
 const free=b=>reserve(b,true);
 function fits(x,y,W,H){
  const b=box(x,y,W+1,H+1);if(!free(b))return false;
  reserve(b);return true
 }
 function width(s){
  const k=c.font+':'+s;
  if(!inkMetrics.has(k))inkMetrics.set(k,c.measureText(s).width);
  return inkMetrics.get(k)
 }
 for(const {x,y,X,Y} of markers){
  reserve(box(X,Y,pinSize+2.5,pinSize+2.5));reserve(box(x,y,5,5));
  for(let f=.24;f<.9;f+=.25)reserve(box(x+(X-x)*f,y+(Y-y)*f,2.5,2.5))
 }
 const frameBox=frame.getBoundingClientRect();
 for(const k of ['#titleBlock','#key','.zoom','.map-actions']){
  const b=$(k).getBoundingClientRect();
  if(b.width&&$(k).style.visibility!=='hidden')reserve([b.left-frameBox.left-3,b.top-frameBox.top-3,b.right-frameBox.left+3,b.bottom-frameBox.top+3]);
 }
 function write(str,x,y,fill,outline,angle=0,halo=1.8){
  c.save();c.translate(x,y);c.rotate(angle*rad);c.lineWidth=halo;
  c.fillStyle=fill;
  if(halo&&outline){c.strokeStyle=outline;c.strokeText(str,0,0)}
  c.fillText(str,0,0);c.restore()
 }
 function inside(shape,x,y){
  if(!shape)return true;
  c.save();c.resetTransform();
  const ok=c.isPointInPath(shape,1000*(cx+(x-w/2)/(.93*scale)),1000*(cy-(y-h/2)/scale),'evenodd');c.restore();return ok
 }
 // Shape one label along a parabolic baseline. Each letter is rotated to its
 // tangent and checked against marks already on the sheet before inking.
 function curve(plan,category){
  const [str,lo,la,span,angle,rise]=plan;
  const [X,Y]=project(lo,la);
  if(X<edge-22||X>w-edge+22||Y<edge-22||Y>h-edge+22)return false;
  const country=category===1,terrain=category===2,state=!country&&!terrain;
  const narrow=['BHUTAN','NEPAL','BANGLADESH','SRI LANKA'].includes(str);
  const shape=state&&stateShapes.get(str);
  let size=country?(narrow?11.5:15.5):terrain?12.1:10.9;
  size+=level>1.45?1.1:0;
  if(small)size*=.88;
  else if(density<.88)size*=.94;
  const target=Math.min(span*scale,(str.length-.3)*size*(country?1.55:1.28));
  if(target<str.length*size*.52&&level<3.5)return false;
  const cs=Math.cos(angle*rad),sn=Math.sin(angle*rad);
  const offsets=[[0,0],[0,8],[0,-9],[10,0],[-10,0],[0,15],[0,-15],[14,8],[-14,-8],[-9,10],[8,-11],[20,0],[-20,0],[0,23],[0,-23]];
  for(let cut=0;cut<4;cut++){
   const fs=size*(cut<2?1:cut===2?.92:.86);
   if(fs<8)continue;
   c.font=state?'bold '+fs+'px Arial,sans-serif':(country?'700 ':'italic ')+fs+'px Standard,serif';
   const chars=Array.from(str),adv=chars.map(width),sum=adv.reduce((a,b)=>a+b,0);
   const len=Math.max(sum+fs*.105*(str.length-1),target*[1,.83,.73,.63][cut]);
   if(len>span*scale*1.24&&level<2)continue;
   const tracking=(len-sum)/(str.length-1),bow=len*rise/span;
   let d=-len/2;
   const points=[];
   for(let i=0;i<str.length;i++){
    const u=d+adv[i]/2,t=2*u/len,v=bow*(.5-t*t);
    if(chars[i]!==' ')points.push([chars[i],u*cs-v*sn,u*sn+v*cs,angle-Math.atan(4*bow*t/len)/rad,adv[i]]);
    d+=adv[i]+tracking
   }
   let count=state?offsets.length:11;
   for(let index=0;index<count;index++){
    const [dx,dy]=offsets[index],x=X+dx,y=Y+dy;
    const squares=[];
    for(const [,U,V,r,advance] of points){
     const b=box(x+U,y+V,Math.max(fs*.66,advance)+1.65,fs*.89+1.2);
     if(!free(b))break;
     squares.push(b)
    }
    if(squares.length!==points.length||!inside(shape,x,y))continue;
    for(const b of squares)reserve(b);
    for(const [letter,U,V,r] of points)write(letter,x+U,y+V,terrain?'#514838':country?'#161d25':'#16191e','#fffaf0b0',r,state?1.5:1.9);
    return true
   }
  }
  return false
 }
 const large=new Set(['New Delhi','Mumbai','Kolkata','Bengaluru','Chennai','Hyderabad']);
 const capitals=new Set(['Kabul','Islamabad','Kathmandu','Thimphu','Dhaka','Colombo','Naypyidaw']);
 const west=new Set(['Mumbai','Kochi','Ahmedabad','Srinagar','Kolkata','Mangaluru','Thiruvananthapuram','Jaipur','Kozhikode','Surat','Panaji','Lahore','Karachi','Colombo','Porbandar','Pune','Mysuru']);
 function town(line,tier){
  const [name,lo,la]=line;
  const [x,y]=project(lo,la);
  if(x<edge+2||y<edge+2||x>w-edge-2||y>h-edge-2)return;
  const cap=name==='New Delhi',major=large.has(name),capital=capitals.has(name);
  const symbol=cap?3.25:major?2.08:tier<2?1.68:1.16;
  const dot=box(x,y,2*symbol+1.5,2*symbol+1.5);
  if(tier>0&&!free(dot))return;
  if(tier>=2&&lo>88.5&&lo<92.5&&la<25.5&&la>21&&scale<38)return;
  const fs=(major?12.25:tier===0?11.7:tier===1?10.85:tier===2?10.4:9.9)+(cap?.5:0)+(level>1.6?1:0)-(small?.92:0);
  const slant=(tier>=2||['Varanasi','Pune','Bhopal','Kochi','Madurai'].includes(name))&&!capital;
  c.font=(slant?'italic ':tier<=1||capital?'600 ':'')+fs+'px Source,serif';
  const str=(major||capital)&&!small?name.toUpperCase():name;
  const W=width(str),side=west.has(name)?-1:1;
  const d=W/2+symbol+2.2,f=fs*.77+symbol*.45;
  const choices=[[d*side,0],[-d*side,0],[0,-f],[0,f],[d*side,-f*.82],[d*side,f*.82],[-d*side,-f*.82],[-d*side,f*.82],
                 [W*.32,-f],[-W*.32,-f],[W*.32,f],[-W*.32,f]];
  if(tier===0)for(const L of major?[8,14,24,32,43,54,65]:[8,14,22,32,42]){
    for(const dir of [side,-side])for(const a of [0,-.82,.82,-1.2,1.2])choices.push([(d+L)*dir,L*a]);
    choices.push([0,-f-L],[0,f+L]);
  }
  if(tier===0){
   // When a town is under a site number, put the town just beyond its rim.
   if(name==='Ahmedabad')choices.unshift(...[0,5,9,12,15,18,22].flatMap(l=>[[-d-l,0],[-d-l,-8],[-d-l,8]]));
   if(name==='Pune')choices.unshift([d+5,10],[d+8,12],[d,12],[-d,11.5]);
   if(small&&name==='Hyderabad')choices.unshift(...[4,9,14,19,26].flatMap(l=>[[d+l,1],[d+l,-8],[d+l,7],[d+l,14]]));
   if(small&&major){
    for(let l=0;l<=45;l+=4)for(const v of [-4,0,4,-10,10,-16,16])choices.push([side*(d+l),v],[-side*(d+l),v]);
    choices.sort(([u,v],[s,t])=>(Math.max(0,Math.abs(u)-d)+Math.abs(v)*1.5)-(Math.max(0,Math.abs(s)-d)+Math.abs(t)*1.5));
   }
  }
  let written=false;
  for(const [u,v] of choices){
   if(!fits(x+u,y+v,W+(tier<2?2.6:1.45),fs*.93))continue;
   if(Math.abs(u)>d+2||Math.abs(v)>f+2){
    c.strokeStyle='#181e21b8';c.lineWidth=.65;c.beginPath();c.moveTo(x,y);c.lineTo(x+u-Math.sign(u)*W/2,y+v-Math.sign(v)*3);c.stroke()
   }
   write(str,x+u,y+v,'#111823',major?'#fff9e5fa':'#fffaeac7',0,major?2.35:1.91);
   written=true;break
  }
  if(!written)return;
  c.beginPath();c.arc(x,y,symbol,0,Math.PI*2);c.fillStyle='#fffef2';c.strokeStyle='#141820';c.lineWidth=major?1.23:.94;c.fill();c.stroke();
  if(cap){c.beginPath();c.arc(x,y,1.5,0,Math.PI*2);c.fillStyle='#141820';c.fill()}
  reserve(dot)
 }
 function labelRiver(item){
  const [name,branches]=item;
  const fs=(level>1.5?11.8:10.6)-(small?.8:0);
  c.font='italic '+fs+'px Source,serif';
  const W=width(name);
  for(const branch of branches){
   const pts=branch.map(p=>project(...p));
   const choices=[];
   for(let i=0;i<pts.length-1;i++){
    let [x,y]=pts[i];
    if(x<-W||x>w+W||y<-W||y>h+W)continue;
    let dist=0;
    for(let j=i+1;j<pts.length;j++){
     let [X,Y]=pts[j];dist+=Math.hypot(X-pts[j-1][0],Y-pts[j-1][1]);
     const chord=Math.hypot(X-x,Y-y);
     if(chord<W*.86)continue;
     const a=Math.atan2(Y-y,X-x),u=Math.cos(a),v=Math.sin(a);
     const factor=u<0?-1:1;
     choices.push([(x+X)/2,(y+Y)/2,u*factor,v*factor,(dist/chord-1)*3+Math.abs(v)*.14+.12*Math.abs((i+j)/pts.length-1)]);
     break
    }
   }
   choices.sort((a,b)=>a[4]-b[4]);
   for(const [x,y,u,v,rating] of choices.slice(0,30)){
    if(rating>1.08)break;
    for(const k of [-.66,.66]){
     const dx=x-fs*v*k,dy=y+fs*u*k,boxes=[];
     for(let p=-W/2+2;p<W/2;p+=5)boxes.push(box(dx+p*u,dy+p*v,7.5,fs*.85));
     if(!boxes.every(free))continue;
     boxes.forEach(b=>reserve(b));
     write(name,dx,dy,'#164962','#fffbebdc',Math.atan2(v,u)/rad,2);
     return
    }
   }
  }
 }
 const main = small&&level<1.45?7:22;
 cities.slice(0,main).forEach(city=>town(city,0));
 if(level>=2.2){
  for(const {X,Y,s} of markers){
   const label=s.name.startsWith('Cave ')?s.town+' '+s.name:s.name;
   c.font='italic 14px Source';
   for(const t of [-1,1])if(fits(X,Y+t*(pinSize/2+11),width(label)+3,15)){
    write(label,X,Y+t*(pinSize/2+11),'#162038','#fffdf1f0',0,3);break
   }
  }
 }
 for(const a of inscriptions)curve(a,0);
 for(const a of regionCurves)curve(a,1);
 function feature(str,lo,la,minLevel=1,rot=0,fs=11.2,spacing=.5){
  if(level<minLevel)return;
  const [x,y]=project(lo,la);
  if(x<edge||x>w-edge||y<edge||y>h-edge)return;
  c.font='italic '+fs+'px Source,serif';c.letterSpacing=spacing+'px';
  const W=c.measureText(str).width,s=Math.sin(rot*rad),cs=Math.cos(rot*rad);
  for(const [a,b] of [[0,0],[0,8],[0,-8],[-10,0],[10,0]]){
   if(fits(x+a,y+b,W*Math.abs(cs)+Math.abs(fs*s),fs*.94+Math.abs(s)*W)){
    write(str,x+a,y+b,'#20394a','#fffdf0ae',rot,1.8);break
   }
  }
  c.letterSpacing='0px'
 }
 if(!small||level>1.4){
  curve(['HIMALAYA',82.98,30.7,6.72,18,-.38],2);
  feature('Tropic of Cancer',67.65,23.45,1,5.1,10.15,.24);
  feature('Andaman Is.',91.12,12.43,1,0,11.5,.36);
  feature('Nicobar Is.',92.14,8.15,1,0,11.5,.36);
  feature('Lakshadweep',71.24,10.95,1,0,11.5,.45);
  feature('Gulf of Kachchh',69.36,22.53,1.55,-12);
  feature('Gulf of Khambhat',72.39,21.32,2.35,-72);
  feature('Gulf of Mannar',78.83,8.32,1.32,-17);
  feature('Palk Strait',79.82,9.85,2.1,-41);
  feature('Ten Degree Channel',92.88,10.03,1,0,10,.3);
  feature('Rann of Kachchh',69.7,24,1.35,-3);
  feature('Cape Comorin',77.48,7.74,1,0,10.4,.28)
 }

 // Keep each sea name together, with both lines tangent to the parallels.
 function sea(first,second,lon,lat){
  const [x,y]=project(lon,lat),rotation=-(lon-meridian)*cone;
  if(x<-90||x>w+90||y<inset||y>h-inset)return;
  const angle=rotation*rad, pitch=small?2:Math.min(11,scale*.39);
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
 sea('ARABIAN','SEA',69,15.3);
 sea('BAY  OF','BENGAL',88.18,15.45);

 feature('INDIAN OCEAN',87.65,8.45,1,-2,small?11:16,small?1.2:4.65);
 if(!small||level>=1.45)waterways.slice(0,10).forEach(labelRiver);
 if(!small||level>=1.12){
  for(const townInfo of cities.slice(main))town(townInfo,1);
  for(const t of extraTowns)if(t[3]===1)town(t,1);
  waterways.slice(10).forEach(labelRiver);
  for(const t of extraTowns)if(t[3]===2||(t[3]===3&&scale>=20)||(t[3]===4&&scale>=33))town(t,t[3])
 }else{
  cities.slice(main,22).forEach(t=>town(t,2));
  for(const t of extraTowns)if(t[3]===1)town(t,2)
 }
 c.restore()
}

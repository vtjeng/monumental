'use strict';
// Map typography. The two sheets share a projection. All positions below are
// anchored on the land, in units of the 1008 × 936 reference drawing.
// Each fitted label keeps its shape, anchor and tracking throughout a zoom.
const inks={place:'#15191a',province:'#752326',water:'#005294',relief:'#634328',country:'#453a33',site:'#412c45'};
const plateScale=861/29.55;
const relativeToPlate=(x,y)=>[w/2+(x-504)*base/plateScale+(meridian-centreLon())*.93*base,h/2+(y-468)*base/plateScale];
// Each frame is wholly inside its projected state, including the space
// between words. Its centre, angle, width and height use the reference
// drawing. Candidate frames are checked against every edge in tests/labels.cjs.
// The first two numbers after each name are cap height and signed bow.
// A vertical bar sets two centred lines on the same piece of type.
const letteringPlan=[
 ['Uttar Pradesh',8.1,-3.8,[471.4,285.1,25.8,170,21],[461,301,25,155,19],[471,298,24,134,50,'UTTAR|PRADESH'],[491.26,332.91,.12,93,38,'UTTAR|PRADESH']],
 ['Madhya Pradesh',8.3,-5,[402.9,433.4,-8.1,180,22],[400.8,427.6,-5.8,180,22],[386.51,445.68,-.48,164,21],[444.71,421.62,-13.22,90,44,'MADHYA|PRADESH']],
 ['Rajasthan',8.9,-5,[286.2,293.4,3.8,184,25],[271,290,6,130,17],[272.8,315,15.4,176,24],[267.26,283.72,-16.47,151,38]],
 ['Maharashtra',8.65,-7,[363.3,507.3,-14,180,27],[341.2,536.4,-34.8,183,27],[349.9,536.48,-40.86,164,29]],
 ['Karnataka',6.95,-3.3,[325.8,664.5,-66,104,20],[310,670,-77,74,13.6],[305,645.9,-87.8,89,17],[317.49,667.04,-67.07,78.7,17.3],[304.46,673.9,74.15,66,20.6]],
 ['Andhra Pradesh',7.7,3.1,[437.5,631.8,-33.8,155,20.5],[433,635,-34,136,20.5],[424.03,639.64,-32.43,123.8,21.1],[417.11,643.05,-34.3,109,25]],
 ['Telangana',7.3,-2.3,[426.1,597.4,-25.8,103,18],[425.3,596.2,-23.2,104,18],[409.76,555.43,-44.91,73.5,17.5]],
 ['Ladakh',8.1,-2.6,[393,112.1,32.4,89,19.9],[396.7,120.4,26.2,72,16],[402.92,122.06,22.3,61,19]],
 ['Assam',8.3,-2,[806.5,301,-35.9,94,17.3],[797.66,309.61,-40.38,57,19]],
 ['Punjab',7.55,-2.4,[328.5,192.4,-30.6,61,15],[334.6,198,-15.2,66,16],[334.18,196.8,-16.7,57,21]],
 ['Haryana',7.15,1.6,[362.7,236.2,-63.9,62,15]],
 ['Gujarat',8.05,3.8,[200.5,399.2,27.8,83,18.5],[219.1,402.1,12.9,92,20.5],[207,442,6,54,13.5],[201.55,445.68,16.24,62.7,22.4]],
 ['Bihar',8.25,-2.8,[605.3,328.6,8,89,18.3],[599.4,350,-10.3,97,19.9],[588.84,327.08,6.52,55,20.6],[620.07,335.86,15.58,51.8,22.4]],
 ['Odisha',8.25,-5.7,[564.4,490.5,-41,102,22.5],[547.47,491.18,-60.45,98,26],[548.1,487.55,-67.98,86,32]],
 ['Chhattisgarh',8.1,-4.5,[507.9,464.6,-61.9,140,20],[501,477,-67,108,15.7],[503.77,461.84,-63.29,135,28.7]],
 ['Jharkhand',7.4,-2.7,[594.9,399.3,-22.1,84,15.5],[587.68,398.84,-13.88,70,18.4]],
 ['Kerala',7.1,-1.4,[341.7,789,68.1,64,16.6],[334,772,70,52,13.8]],
 ['Tamil Nadu',7.15,-2.2,[396.3,759,-43.4,92,17.4],[399.1,751.2,-41,105,20],[388,763,-44,74,14.5],[379,773,-39,46,26,'TAMIL|NADU'],[380.02,767.22,-21.47,49.9,31.4,'TAMIL|NADU']],
 ['West Bengal',6.7,-1,[645.7,411.7,-15.6,56,26,'WEST|BENGAL'],[647.6,416.5,2.9,56,26,'WEST|BENGAL'],[648.83,407.93,-8.94,47.8,22.4,'WEST|BENGAL']],
 ['Uttarakhand',6.65,-1.4,[425.6,215.3,50,77.8,13.3],[432.2,211.95,1.29,66.1,14.4],[433,212.19,.86,68.5,12.1]],
 ['Arunachal Pradesh',6.75,-1.9,[810.1,264.2,-27.5,114.5,13.1],[805,264,-27,62,19,'ARUNACHAL|PRADESH'],[820.72,256.06,-24.7,82.7,27.9,'ARUNACHAL|PRADESH']],
 ['Himachal Pradesh',6.55,-1.15,[381.1,156.1,23.1,64.8,26.5,'HIMACHAL|PRADESH'],[378.5,159.3,38.5,61,25,'HIMACHAL|PRADESH']],
 ['Jammu and Kashmir',6.85,-1,[333.7,114.7,4.3,49,21.4,'JAMMU &|KASHMIR'],[328.8,121.3,23.1,43,18.5,'JAMMU &|KASHMIR']],
 ['Tripura',6.45,-1.2,[756.2,391.4,-50.1,33.3,9.4],[754.4,395.2,-69.6,28,8]],
 ['Meghalaya',6.55,-1.2,[740.6,343.5,1.9,66.2,13.5]],
 ['Mizoram',6.65,-.9,[783,409.4,79.3,54.5,14.6]],
 ['Manipur',6.6,-1.2,[809.1,361.2,-42,45.8,12.2]],
 ['Nagaland',6.85,1.4,[822.1,317.2,-56,41.7,10.1],[822.77,316.02,-54.21,45.8,8.4]],
];
const smallRegions=[
 ['Goa',7,-.6,[279.8,641.2,88,12.8,7]],
 ['Sikkim',7,-.8,[665,285,-78,21.7,7.2]],
 ['Delhi',7,-.6,[376.1,255.7,-24.8,8.8,2.9]],
 ['Chandigarh',6.6,0,[369.63,194.39,-30,2.4,.66]],
 ['Puducherry',6.6,0,[435.38,745.23,52.18,5.2,.94],[436.37,773.23,-27.55,3.36,.94]],
 ['Dadra and Nagar Haveli and Daman and Diu',6.45,0,[259.31,499.86,.06,5,1.65,'DADRA & NAGAR|HAVELI &|DAMAN & DIU']]
];
const faces={cap:'AtlasBold',city:'AtlasBold',town:'AtlasRoman',italic:'AtlasSloped',country:'AtlasRoman'};
const fontLoads=Array.from(new Set(Object.values(faces)),f=>'13px '+f);
const maxT=plateLimit/inkRatio(plateLimit);
const nameFade=labelFade(maxT,.145);
// The frame and its fixed controls move only on resize or fold. Keep
// these measurements out of the animation loop, after pin transforms.
let furnitureCache=null;
function mapBlocks(){
 if(furnitureCache){
  const {blocks,bar}=furnitureCache;
  if(!bar)return blocks;
  bar.right=bar.left+rulerWidth+6;
  return rulerWidth?furnitureCache.all:blocks
 }
 const blocks=[];
 for(const selector of fold?['.zoom']:['#key','#titleBlock','.zoom']){
  const el=$(selector);
  if(!el?.offsetWidth||el.style.visibility==='hidden')continue;
  const {offsetLeft:x,offsetTop:y,offsetWidth:W,offsetHeight:H}=el;
  blocks.push({left:x-3,top:y-3,right:x+W+3,bottom:y+H+3})
 }
 if(fold){
  const bar={left:inset+5,top:h-inset-40,bottom:h-inset-5};
  furnitureCache={bar,blocks,all:[...blocks,bar]}
 }else furnitureCache={blocks};
 return mapBlocks()
}
// The village face and its metrics are constant across camera and filter changes.
const localWidths=new Map();
// Give selected pilgrimage towns the type and priority of larger towns.
// Match nearby coordinates as well as names to disambiguate namesakes.
const pilgrimageTowns=new Set();
if(typeof localTowns!=='undefined'){
 const centres=new Map([
  ['Pushkar',[74.55,26.49]],['Nathdwara',[73.82,24.94]],['Osian',[72.91,26.73]],
  ['Palitana',[71.82,21.53]],['Dwarka',[68.97,22.24]],['Pandharpur',[75.33,17.68]],
  ['Haridwar',[78.16,29.95]],['Rishikesh',[78.29,30.11]],['Kedarnath',[79.07,30.72]],
  ['Vrindavan',[77.70,27.58]],['Bodh Gaya',[84.99,24.70]],['Rajgir',[85.42,25.03]],
  ['Kushinagar',[83.89,26.74]],['Sanchi',[77.58,23.50]],['Rameswaram',[79.31,9.29]],
  ['Sringeri',[75.25,13.42]],['Gokarna',[74.32,14.55]],['Srirangam',[78.70,10.86]]
 ]);
 for(const place of localTowns){
  const near=centres.get(withoutAccents(place[0]));
  if(near&&Math.abs(place[1]-near[0])<.02&&Math.abs(place[2]-near[1])<.02)pilgrimageTowns.add(place)
 }
}
// A new placement can reuse the previous sheet's engraved words. Keep at
// most one generation, with a separate bound for village labels below.
const previousType=new Map();

// Keep the projected points of named reaches before the pen releases
// its source paths. Only their placement on the sheet changes on resize.
const waterways=(()=>{
 const reaches=water.flatMap(path=>segments.get(path));
 return geometry.riverCaptions.map(([name,indices])=>[name,indices.map(i=>reaches[i].points)])
})();
function channelPoints(branch){
 return Array.from({length:branch.length/2},(_,i)=>planProjected(branch[2*i]/1000,branch[2*i+1]/1000))
}
// Keep shores and the national border in map coordinates. The pen releases
// the original vertices after building its strokes.
function nameLines(path,starts=0){
 return segments.get(path).map(({points},i)=>{
  const projected=new Float32Array(points.length);
  for(let j=0;j<points.length;j+=2){
   projected[j]=points[j]*.93/1000;
   projected[j+1]=-points[j+1]/1000
  }
  return {points:projected,first:Array.isArray(starts)?starts[i]:starts}
 })
}
const nameEdges=borderIndex([land,lakes,frontier].flatMap(path=>nameLines(path)));
const nameStrokes=[
 ...water.flatMap((path,i)=>nameLines(path,i===3?geometry.fineRiverStarts:0)),
 ...rails.flatMap((path,i)=>nameLines(path,railStarts[i]))
];
function networkIndex(){
 // Invert the pen's reveal scale, then express it in the same optical
 // units as the lettering. A narrow sheet reveals tributaries later.
 function line(points,first,detail){
  const z=Math.max(1,first/detail(1,base));
  return {points,start:base*z/inkRatio(z)}
 }
 return borderIndex([
  ...nameStrokes.map(({points,first})=>line(points,first,detailScale)),
  ...mappedRoads().map(({points,rank})=>line(points,roadStarts[rank],roadDetail))
 ])
}
function edgeUntil(x,y,dx,dy,width,height,t,margin,lines=nameEdges){
 const b={x:(x-w/2)/base+centreLon()*.93,y:(y-h/2)/base-principal,dx,dy};
 const word={angle:0,margin,width:width/2,height:height/2,a:width/2+2,b:height/2+2};
 const last=lastContact(b,word,t*base,maxT*base,lines);
 return last===maxT*base?maxT:last/base
}
function composeNames(inBatches=false,priority=null){
 const placed=[],metrics=new Map();
 previousType.clear();
 for(const word of words)if(word.bitmap&&!word.minor)previousType.set(word.str,word);
 villageInk.clear();
 const overviewTowns=new Set(cities.slice(22,32).map(t=>t[0]));
 // Work in opening-sheet pixels at zoom / optical scale. Treat projected
 // anchors within a ten-thousandth of a pixel as coincident.
 const {reserve,clearFrom,relocate}=reservations(small?3:6,maxT,.0001);
 const box=(x,y,dx,dy,width,height)=>({x,y,dx,dy,rx:width/2,ry:height/2});
 // Keep lettering clear of the furniture on the opening sheet. This is
 // evaluated once during placement, never during a zoom. A crowded name
 // can still appear on the same curve as soon as the margins clear it.
 const furniture=level===1?mapBlocks():[];
 function startFor(b,min=1,limit=maxT){
  if(min===1){
   const X=b.x+b.dx,Y=b.y+b.dy;
   for(const block of furniture){
    if(X+b.rx>block.left&&X-b.rx<block.right&&Y+b.ry>block.top&&Y-b.ry<block.bottom){min=1.02;break}
   }
  }
  const start=clearFrom(b,min,limit);
  return start<=nameFade.lastStart?start:maxT
 }
 function sizeOf(text,font){
  const k=font+'|'+text;
  if(!metrics.has(k)){c.font=font;metrics.set(k,c.measureText(text).width)}
  return metrics.get(k)
 }
 const fontOf=(face,size)=>size+'px '+faces[face]+',serif';
 function add(item,boxes,t=1){
  if(t>nameFade.lastStart)return false;
  item.t=t;placed.push(item);for(const b of boxes)reserve(b,t);
  return true
 }
 for(const m of markers){
  reserve(box(m.a,m.b,m.dx,m.dy,pinBase+2.2,pinBase+2.2));
  reserve(box(m.a,m.b,0,0,4.6,4.6));
  const n=Math.ceil(Math.hypot(m.dx,m.dy)/3);
  for(let i=1;i<n;i++)reserve(box(m.a,m.b,m.dx*i/n,m.dy*i/n,2.25,2.25))
 }

 const capital=new Set(['New Delhi','Mumbai','Kolkata','Chennai','Bengaluru','Hyderabad']);
 const outside=new Set(['Islamabad','Kathmandu','Dhaka','Thimphu','Kabul','Lhasa','Naypyidaw']);
 const west=new Set(['Mumbai','Kochi','Kolkata','Mangaluru','Thiruvananthapuram','Srinagar','Jaipur','Surat','Panaji','Lahore','Karachi','Colombo','Kozhikode','Porbandar','Alappuzha','Kollam','Udaipur','Bhuj','Diu','Mysuru','Gwalior']);
 // The first preference on each coast is the seaward side of the town.
 const angles={
  Bengaluru:['N','NNE','S','SSE','NNW','SSW','NW','NE'],Chennai:['E','NE','SE'],Mumbai:['SW','W','NW'],Pune:['S','SE','E'],
  Ahmedabad:['E','SE','NE'],Kolkata:['W','SW','S'],Patna:['W','NW','SW'],
  Agra:['E','SE','W'],Varanasi:['W','SW','NW'],Delhi:['E'],Kochi:['W','NW'],Bhubaneswar:['E','NE','SE'],
  Hyderabad:['E','S','SE'],Guwahati:['W','SW','S'],Madurai:['W','SW','S'],Jaipur:['W','NW'],
  'New Delhi':['E','W','NE'],Lucknow:['E','W','SE'],Visakhapatnam:['E','SE'],Puducherry:['E','SE']
 };
 const dir={NNE:[.22,-1],NNW:[-.22,-1],SSE:[.22,1],SSW:[-.22,1],W:[-1,0],E:[1,0],N:[0,-1],S:[0,1],NW:[-1,-1],NE:[1,-1],SW:[-1,1],SE:[1,1]};
 function town([str,lon,lat],tier,minScale=tier?14:0){
  const [x,y]=planPoint(lon,lat),major=capital.has(str),national=str==='New Delhi',regional=outside.has(str);
  const important=major||tier===0;
  if(Math.abs(x-w/2)>w/2+base*18||Math.abs(y-h/2)>h/2+base*17)return;
  // A city should still read as a city once every smaller place has
  // appeared. Use the same rank for its type and its point symbol.
  const name=important||regional?str.toUpperCase():str;
  const face=important?'cap':tier===1?'city':'town';
  const fs=(major?14.5:important?13.75:regional?10.45:tier===1?12.55:11.45)+(national?.65:0)-(small?.6:0);
  const sx=(important?.94:1)*(base<15?.92:base<22?.97:1),sy=important?.99:.94;
  const font=fontOf(face,fs),W=sizeOf(name,font)*sx,H=fs*sy;
  const dot=national?3.25:major?2.65:important?2.4:tier===1?1.95:1.42;
  // Leave more room for neighbouring dots than for the name’s own
  // dot. A diagonal needs less clearance along each axis.
  const dotBox=box(x,y,0,0,2*dot+2.5,2*dot+2.5);
  const start=Math.max(1,minScale/base,small&&important&&!major&&str.length>9?1.25:1);
  const on=startFor(dotBox,start);
  if(!important&&on>=maxT)return;
  const candidates=angles[str]||[],seq=Array.from(new Set([...candidates,...(west.has(str)?['W','E','NW','SW','N','S','NE','SE']:['E','W','NE','SE','N','S','NW','SW'])]));
  let win=null,score=Infinity,edgeEnd=0;
  const coast=['Mumbai','Chennai','Kolkata','Bhubaneswar','Visakhapatnam'].includes(str);
  const expand=coast?[0,4,8,12,15,18,20,22,25]:important?[0,3,6,9]:tier===1?[0,3]:[0];
  const first=important?start:on;
  for(const n of expand){
   if(n>0&&score<=n*(coast?.043:.08))break;
   for(let i=0;i<seq.length;i++){
    const d=seq[i],[u,v]=dir[d];
    const dx=u*(W/2+dot+(v?1:1.8)+n);
    const dy=v*(H*.48+dot+(u?1:1.6)+(u?n*.54:n));
    const b=box(x,y,dx,dy,W+2.2,H+.5);
    let t=startFor(b,first);
    if(t>=maxT)continue;
    if(t===1&&(x+dx-W/2<inset+2||x+dx+W/2>w-inset-2||y+dy-H/2<inset+2||y+dy+H/2>h-inset-2))t=1.03;
    const time=t===1?0:.72+Math.log(t)*(major?18:important?9:3.5);
    const preference=(i<1?0:i<2?.095:.14+.037*i)+(candidates.length&&i>=candidates.length?.19:0);
    const cost=time+preference+n*(coast?.043:.08)+(u&&v?.033:0)+(str==='Mumbai'&&u!==-1?.8:0);
    // Keep the chosen side for capitals and the opening cities. For
    // equally early towns, prefer a word clear of shores and borders.
    const tied=edgeEnd&&t===win.t&&!n;
    if(!tied&&cost>=score)continue;
    const last=t===1||important||n||candidates.length?0:edgeUntil(x,y,dx,dy,W,H,t);
    if(tied&&last>=edgeEnd)continue;
    edgeEnd=last;
    // A change of side must not make a later town placement cheaper.
    if(!tied)score=cost;
    win={x,y,dx,dy,str:name,font,fs,sx,sy,W,H,b,t,dot,national,city:tier<2&&!regional,leader:n>0,secondary:tier>0&&!regional&&!(tier===1&&overviewTowns.has(str)),fill:tier>1?'#37312d':inks.place,halo:tier>1?1.25:1.8}
   }
  }
  if(!win)return;
  reserve(dotBox,win.t);
  add(win,[win.b],win.t)
 }
 // A province has one anchor, bitmap and zoom threshold. Its letters stay
 // together even when the distance between geographic points grows.
 function province([name,height,curve,...frames]){
  const unit=base/plateScale,padding=2.3;
  const delay=z=>z===1?0:.64+3.4*Math.log(z);
  const fs=Math.max(6.35,height*Math.min(1,Math.max(.83,unit)));
  let best=Infinity,pick;
  for(const [i,frame] of frames.entries()){
   const [px,py,degrees,width,depth,label=name.toUpperCase()]=frame;
   const rows=label.split('|'),[X,Y]=relativeToPlate(px,py);
   const a=degrees*rad,cs=Math.cos(a),sn=Math.sin(a);
   const longest=rows.reduce((a,b)=>a.length>=b.length?a:b);
   const edge=(provincial[longest[0]].width+provincial[longest.at(-1)].width)*fs/200;
   const minPitch=fs*(label.includes('W')?1.155:1.035);
   const pitch=Math.max(minPitch,Math.min(1.95*fs,(width*unit-6-edge)/(longest.length-1)));
   for(const factor of [1,.88,.76,.64,.53]){
    const step=Math.max(minPitch,pitch*factor);
    const points=[];
    let rx=0,ry=0;
    for(const [j,line] of rows.entries()){
     const widths=Array.from(line,ch=>provincial[ch].width*fs/100);
     const span=step*(line.length-1)+(widths[0]+widths.at(-1))/2;
     const bow=curve*span/width;
     const centres=capitalPositions(line,widths,span,bow);
     for(const [k,u] of centres.entries()){
      const v=bow*(.5-(2*u/span)**2)+(j-(rows.length-1)/2)*fs*1.62;
      const tilt=-Math.atan(8*u*bow/(span*span)),C=Math.cos(tilt),S=Math.abs(Math.sin(tilt));
      const advance=widths[k];
      rx=Math.max(rx,Math.abs(u)+(C*advance+S*fs)/2);
      ry=Math.max(ry,Math.abs(v)+(S*advance+C*fs)/2);
      points.push([line[k],u*cs-v*sn,u*sn+v*cs,a+tilt,advance])
     }
    }
    // At t = zoom / optical scale the frame is width*unit*t across.
    // After first fit it only expands. Reserve the capitals, halo and a
    // strip of clear paper even at the very first visible fraction.
    const t=Math.max(1,2*(rx+padding)/(width*unit),2*(ry+padding)/(depth*unit));
    const slackX=width*unit/2-(rx+padding)/t,slackY=depth*unit/2-(ry+padding)/t;
    for(const [along,across] of [[0,0],[0,-1],[0,1],[-1,0],[1,0],[-1,-1],[1,1],[1,-1],[-1,1]]){
     const u=along*slackX,v=across*slackY;
     const x=X+u*cs-v*sn,y=Y+u*sn+v*cs;
     const cost=i*.045+(1-factor)*.9+.11*Math.hypot(along,across);
     if(cost+delay(t)>=best)continue;
     let at=t;
     const rects=[];
     for(const [,dx,dy,r,adv] of points){
      const C=Math.abs(Math.cos(r)),S=Math.abs(Math.sin(r));
      const b=box(x,y,dx,dy,adv*C+fs*S+3,fs*C+adv*S+3);
      at=startFor(b,at);
      if(at>=maxT||cost+delay(at)>=best)break;
      rects.push(b)
     }
     if(rects.length!==points.length)continue;
     best=cost+delay(at);
     pick={x,y,str:label.replaceAll('|',' '),frame,points:points.filter(p=>p[0]!==' '),fs,local:true,rects,t:at,fill:inks.province,halo:1.4}
    }
    if(step===minPitch||best===0)break
   }
   if(best===0)break
  }
  if(!pick)return;
  // Keep the entire name away from the outer rule when panning.
  const boxes=pick.rects;
  pick.left=Math.min(...boxes.map(b=>b.dx-b.rx));
  pick.right=Math.max(...boxes.map(b=>b.dx+b.rx));
  pick.top=Math.min(...boxes.map(b=>b.dy-b.ry));
  pick.bottom=Math.max(...boxes.map(b=>b.dy+b.ry));
  add(pick,boxes,pick.t)
 }
 function band(str,X,Y,length,a,bow,height,kind,min=1){
  const sea=kind==='water',terrain=kind==='landform';
  const cs=Math.cos(a),sn=Math.sin(a);
  const shifts=[[0,0],[0,-6],[0,6],[-9,0],[9,0],[0,-11],[0,11],[-7,-7],[7,7],[7,-7],[-7,7],[0,16],[0,-16],[-16,0],[16,0]];
  const letters=Array.from(str),sz=height;
  const font=fontOf(sea||terrain?'italic':'country',sz);
  const sx=sea?1.19:terrain?1.05:1.04,sy=sea?.88:.92;
  const widths=letters.map(ch=>sizeOf(ch,font)*sx);
  const sum=widths.reduce((a,b)=>a+b,0);
  let best=Infinity,pick=null;
  const minLen=sum+(letters.length-1)*sz*.075;
  let previousFactor=1;
  for(const factor of [1,.88,.735,.61]){
   if(factor!==1&&length*previousFactor<=minLen)break;
   previousFactor=factor;
   const span=Math.max(minLen,Math.min(length*factor,sz*2.3*letters.length));
   let t=Math.max(min,span/Math.max(.1,length));
   if(t>=maxT)continue;
   const gap=(span-sum)/(letters.length-1),rise=bow*span/length;
   const points=[];
   let pos=-span/2;
   for(let i=0;i<str.length;i++){
    const advance=widths[i],u=pos+advance/2,k=2*u/span,v=rise*(.5-k*k),r=a-Math.atan(4*k*rise/span);
    if(str[i]!==' ')points.push([str[i],u*cs-v*sn,u*sn+v*cs,r,advance]);
    pos+=advance+gap
   }
   for(const [du,dv] of shifts){
    const x=X+du/Math.max(1,t),y=Y+dv/Math.max(1,t);
    const rects=[],cost0=(1-factor)*.78+Math.hypot(du,dv)*.014;
    if(cost0>=best)continue;
    let at=t;
    for(const [,dx,dy,r,adv] of points){
     const ww=Math.abs(adv*Math.cos(r))+Math.abs(sz*Math.sin(r))*.74;
     const hh=Math.abs(sz*Math.cos(r))*.78+Math.abs(adv*Math.sin(r));
     const b=box(x,y,dx,dy,ww+.8,hh+1.1);
     at=Math.max(at,startFor(b,at));if(at>maxT||at>1&&best<.6)break;
     rects.push(b)
    }
    if(rects.length!==points.length||at>=maxT)continue;
    let score=cost0+(at===1?0:.68+2.7*Math.log(at));
    if(score>=best)continue;
    best=score;
    pick={x,y,str,t:at,points,fs:sz,font,sx,sy,rects,fill:sea?inks.water:terrain?inks.relief:inks.country,halo:1.65};
    if(score===0)break
   }
   if(best===0)break
  }
  if(!pick)return false;
  add(pick,pick.rects,pick.t);return true
 }
 function arc(text,lo,la,span,angle,rise,size,kind='country',min=1){
  const [x,y]=planPoint(lo,la);
  return band(text,x,y,span*base,angle*rad,rise*base,size*(small?.9:1),kind,min)
 }
 c.save();c.resetTransform();c.textAlign='center';c.textBaseline='middle';c.letterSpacing='0px';
 if(priority)landmark(priority);
 cities.slice(0,22).forEach(t=>town(t,0));
 letteringPlan.forEach(province);
 for(const [name,lo,la,len,angle,bow,size] of [
 ['PAKISTAN',68.55,29.12,5.35,-25,-.36,15.4],['CHINA',89.75,31.18,5.54,-6,.14,15.2],
 ['AFGHANISTAN',65.65,33.52,5.57,10,.13,14.1],['MYANMAR',96.54,21.1,5.58,-68,-.43,14.6],
 ['NEPAL',84.7,28.46,3.07,16,.08,12.5],['BHUTAN',90.44,27.49,2.1,-5,-.07,11.6],
 ['BANGLADESH',90.33,23.91,2.73,14,.14,10.5],['SRI LANKA',80.75,7.62,2.7,0,-.09,11.6],
 ['IRAN',58.28,29.01,4.2,-9,.1,14.2],['OMAN',56.42,21.47,3.75,-26,.3,14.6],
 ['THAILAND',100.83,16.49,4.76,43,.27,14.5]
 ])arc(name,lo,la,len,angle,bow,size);

 // The two words of each sea name stay together. The capital spacing
 // opens out over the water and both lines follow the nearby parallel.
 function waterTitle(lines,lo,la,fs,spacing,leading){
  const [px,py]=planPoint(lo,la),ang=(meridian-lo)*cone*rad;
  const font=fontOf('italic',fs),sx=1.16,sy=.9;
  let best=null,score=Infinity;
  for(const scaleX of [1,.86,.72,.60]){
   const pts=[];
   for(let i=0;i<lines.length;i++){
    const chars=Array.from(lines[i]),ww=chars.map(ch=>sizeOf(ch,font)*sx+(ch===' '?fs*.75:0));
    const pitch=spacing*scaleX,span=ww.reduce((a,b)=>a+b,0)+(chars.length-1)*pitch;
    let u=-span/2;
    for(let j=0;j<chars.length;j++){
     const pos=u+ww[j]/2,dy=(i-(lines.length-1)/2)*leading;
     const v=dy-pos*pos/(base*255);
     if(chars[j]!==' ')pts.push([chars[j],pos*Math.cos(ang)-v*Math.sin(ang),pos*Math.sin(ang)+v*Math.cos(ang),ang-pos/(base*130),ww[j]]);
     u+=ww[j]+pitch
    }
   }
   const width=Math.max(...pts.map(p=>Math.abs(p[1])+p[4]*.5));
   for(const dx of [0,.4,-.4,1,-1,1.65,-1.65,2.25,3]){
    const X=px+base*dx;
    for(const dy of [0,.55,-.55,1.1,-1.1,1.65,-1.65]){
     const value=Math.abs(dx)+Math.abs(dy)*1.4+(1-scaleX)*3;
     if(value>=score)continue;
     const Y=py+base*dy;
     if(X-width<inset+3||X+width>w-inset-3||Y+leading*.5+fs/2>h-inset)continue;
     if(lo<75&&X+width>planPoint(73.6,la)[0])continue;
     const boxes=pts.map(([,x,y,r,a])=>box(X,Y,x,y,a+2,fs*.8+2));
     if(boxes.some(b=>startFor(b,1,1)>1))continue;
     score=value;best={x:X,y:Y,str:lines.join(' '),fs,sx,sy,font,points:pts,rects:boxes,fill:inks.water,halo:0}
    }
   }
  }
  if(best)add(best,best.rects)
 }
 const seaSize=small?10:Math.max(13,Math.min(17.8,base*.63)),space=small?1.2:Math.min(13,base*.44);
 waterTitle(['ARABIAN','SEA'],68.9,15.36,seaSize,space,base*2.28);
 waterTitle(['BAY OF','BENGAL'],88.15,15.42,seaSize,space,base*2.05);
 waterTitle(['INDIAN OCEAN'],87.4,8.12,seaSize*.9,space*.57,0);
 arc('HIMALAYA',82.88,30.58,6.1,19,-.26,11.96,'landform');
 function feature(lines,lo,la,fs=10.9,min=1,angle=0,roman=false,ink=roman?inks.province:inks.water){
  const [x,y]=planPoint(lo,la),font=fontOf(roman?'town':'italic',fs);
  const W=Math.max(...lines.map(s=>sizeOf(s,font))),H=fs*lines.length;
  const a=angle*rad,U=Math.abs(W*Math.cos(a))+Math.abs(H*Math.sin(a)),V=Math.abs(H*Math.cos(a))+Math.abs(W*Math.sin(a));
  const b=box(x,y,0,0,U+2,V+1),t=startFor(b,min);
  if(t<maxT)add({x,y,dx:0,dy:0,font,fs,str:lines.join(' '),lines,angle:a,sx:1,sy:.95,fill:ink,halo:1.55},[b],t)
 }
 feature(['Andaman','Islands'],90.94,12.41,11.52,1,0,true);
 feature(['Nicobar','Islands'],91.5,8.01,11.48,1,0,true);
 feature(['Lakshadweep'],71.01,10.85,11.36,1,0,true);
 feature(['Ten Degree Channel'],93.01,10.06,10.4,1);
 feature(['Cape Comorin'],77.46,7.68,10.29,1,0,false,inks.relief);
 feature(['Tropic of Cancer'],67.14,23.5,10.48,1,5.57,false,inks.country);
 feature(['Gulf of Mannar'],78.74,8.57,10.55,1.39,-19);
 feature(['Palk Strait'],79.83,9.77,10.62,1.67,-47);
 feature(['Gulf of Kachchh'],69.44,22.53,10.55,1.45,-11);
 feature(['Gulf of Khambhat'],72.37,21.32,10.55,2.4,-72);
 feature(['Rann of Kachchh'],69.6,24.07,10.84,1.44,-2,false,inks.relief);
 // Interpolate a low-curvature portion of each river. Reject tight bends
 // and use an offset on the bank so that the channel can be followed.
 function river([str,branches],rank){
  const label=rank>0&&rank<15?'R. '+str:str,fs=rank===0?10.1:rank<15?10.83:10.2,font=fontOf('italic',fs);
  const adv=Array.from(label,ch=>sizeOf(ch,font)),W=adv.reduce((a,b)=>a+b,0);
  let best=Infinity,winner;
  for(const branch of branches){
   const pts=channelPoints(branch),L=[0];
   for(let i=1;i<pts.length;i++)L.push(L[i-1]+Math.hypot(pts[i][0]-pts[i-1][0],pts[i][1]-pts[i-1][1]));
   const total=L[L.length-1];if(total<W/maxT)continue;
   function sample(d){
    let lo=0,hi=pts.length-1;
    while(lo<hi-1){const mid=(lo+hi)>>1;if(L[mid]<=d)lo=mid;else hi=mid}
    let f=(d-L[lo])/Math.max(.001,L[hi]-L[lo]);
    return [pts[lo][0]*(1-f)+pts[hi][0]*f,pts[lo][1]*(1-f)+pts[hi][1]*f]
   }
   for(const u of [1,1.6,2.5,4,7,12]){
    const floor=u===1?0:.75+Math.log(u);
    if(W/u>total||floor>best||u*base<17)continue;
    const t0=W/u;
    const samples=rank===0?50:18; for(let i=0;i<=samples;i++){
     const d=t0/2+(total-t0)*(.5+((i%2?-1:1)*Math.ceil(i/2)/samples));
     const A=sample(d-t0/2),B=sample(d+t0/2),M=sample(d);
     let U=B[0]-A[0],V=B[1]-A[1],len=Math.hypot(U,V);
     if(len<.75*t0)continue;
     U/=len;V/=len;if(U<0){U=-U;V=-V}
     const a=Math.atan2(V,U);
     const bow=(((A[0]+B[0])/2-M[0])*V-((A[1]+B[1])/2-M[1])*U)*u;
     if(Math.abs(bow)>.145*W)continue;
     const ut=Math.min(1,len/t0),pull=.7+ut*.3;
     let cost0=Math.abs(V)*.15+(1-ut)*.5+Math.abs(bow)*.014+i*.006;
     if(cost0+floor>=best)continue;
     // A broad, straight reach can hide a sharp bend under the name
     // at closer scales. Prefer sites that hold their direction.
     for(let z=u*2;z<maxT*2;z*=2){
      const span=W/(2*Math.min(z,maxT));
      const l=sample(d-span),r=sample(d+span);
      const across=(r[0]-l[0])*V-(r[1]-l[1])*U;
      cost0+=.4*Math.abs(across)/(2*span)
     }
     if(cost0+floor>=best)continue;
     for(const sign of [-1,1]){
      // Anchor the name on the channel. The bank offset scales with
      // the type, while the distance between anchors scales with the map.
      const dx=-V*sign*fs*.76,dy=U*sign*fs*.76;
      let at=u,pos=-W/2;const points=[],rects=[];
      for(let j=0;j<label.length;j++){
       const p=pos+adv[j]/2,q=2*p/W;
       pos+=adv[j];
       if(label[j]===' ')continue;
       const v=-q*q*bow,rx=p*pull*U-v*V,ry=p*pull*V+v*U;
       const b=box(M[0],M[1],dx+rx,dy+ry,adv[j]+2,fs*.75+1);
       at=startFor(b,at,u*1.1);if(at>u*1.1||at>=maxT)break;
       points.push([label[j],rx,ry,a-Math.atan(4*bow*q/W),adv[j]]);
       rects.push(b)
      }
      if(at>=maxT||at>u*1.1)continue;
      const cost=(at===1?0:.75+Math.log(at))+cost0;
      if(cost>=best)continue;
      best=cost;winner={x:M[0],y:M[1],dx,dy,str:label,fs,font,points,rects,sx:pull,sy:.9,t:at,fill:inks.water,halo:1.82}
     }
    }
   }
  }
  if(winner){
   winner.startZoom=geometry.riverNameStarts[str]||0;
   add(winner,winner.rects,winner.t)
  }
 }
 // Give the principal river its name on the Gangetic plain before
 // setting the smaller towns. The delta has several separate channels.
 river(waterways[0],0);
 cities.slice(22).forEach(t=>town(t,1));
 waterways.slice(1,10).forEach((v,i)=>river(v,i+1));
 for(const a of extraTowns)if(a[3]===1)town(a,1);
 waterways.slice(10).forEach((v,i)=>river(v,10+i));
 smallRegions.forEach(province);
 // Only introduce fine site names once there is room near their number.
 for(const m of markers){
  const str=m.s.name.startsWith('Cave ')?m.s.town+' '+m.s.name:m.s.name;
  // Let higher-ranked sites lead the reveal instead of introducing
  // up to fifty long labels at exactly the same scale.
  const first=Math.max(1.84,44/base)*(1+.35*(m.s.num-1)/49);
  const font=fontOf('italic',11.55),W=sizeOf(str,font);
  let pick=null;
  for(const [hdir,vdir] of [[0,-1],[0,1],[1,0],[-1,0],[1,-1],[-1,-1],[1,1],[-1,1]]){
   const dx=m.dx+hdir*(W/2+pinBase/2+4),dy=m.dy+vdir*(pinBase/2+8.5);
   const b=box(m.a,m.b,dx,dy,W+4,12.1);
   const t=startFor(b,first);
   if(t<maxT&&(!pick||t<pick.t))pick={x:m.a,y:m.b,dx,dy,str,font,fs:11.55,sx:1,sy:1,fill:inks.site,halo:2.65,t,b}
  }
  if(pick){pick.pin=m;add(pick,[pick.b],pick.t)}
 }
 for(const place of pilgrimageTowns)town(place,2,58);
 // Let physical features take space ahead of minor settlement names.
 // GeoNames anchors, with lettering aligned to the extent of each range.
 const reliefAt=Math.max(2.45,61/base);
 for(const [name,lo,la,len,angle,bow] of [
  ['Aravalli Range',74.03,25.94,3.8,-52,-.15],
  ['Thar Desert',70.96,27.27,3.1,-32,.18],
  ['Vindhya Range',79.64,24.45,4.2,-7,.15],
  ['Satpura Range',77.65,22.34,3.5,-7,-.17],
  ['Western Ghats',75,14.05,4.5,-72,.12],
  ['Eastern Ghats',82.65,18.38,3.9,-40,-.1],
  ['Deccan Plateau',77.27,16.92,4.4,4,.19],
  ['Chota Nagpur Plateau',85.02,23.24,3.6,4,.12],
  ['Malwa Plateau',76,23.78,2.75,8,.13],
  ['Pir Panjal',74.63,33.62,2.7,28,-.12],
  ['Nilgiri Hills',76.54,11.41,1.35,-9,.07],
  ['Khasi Hills',91.63,25.47,1.6,6,.05]
 ])arc(name,lo,la,len,angle,bow,11.15,'landform',reliefAt);
 for(const [str,lo,la] of summits){
  const [x,y]=planPoint(lo,la),fs=10.6,font=fontOf('italic',fs),W=sizeOf(str,font);
  let best=null;
  for(const [side,v] of [[1,0],[-1,0],[0,-1],[0,1]]){
   const b=box(x,y,side*(W/2+1),v*fs/2,W+(side?14:4),fs+(side?5:11));
   const t=startFor(b,Math.max(3.5,90/base));
   if(t<maxT&&(!best||t<best.t))best={x,y,dx:side*(W/2+6),dy:v*(fs/2+5),str,W,font,fs,sx:1,sy:1,dot:3,peak:true,fill:inks.relief,halo:1.5,b,t}
  }
  if(best)add(best,[best.b],best.t)
 }
 // Spread each tier over a range of screen scales in source priority order.
 for(const [tier,start,end] of [[2,25,34],[3,35,48],[4,50,68]]){
  const group=extraTowns.filter(t=>t[3]===tier);
  group.forEach((t,i)=>town(t,tier,start+(end-start)*i/group.length))
 }
 // Give water, terrain and historic landmarks a place before fitting
 // villages. Keep the sign and its name together as the map scales.
 function landmark(row){
  const [str,lon,lat,feature]=row;
  const [x,y]=planPoint(lon,lat),fs=10.8,font=fontOf('italic',fs),W=sizeOf(str,font);
  const usual=Math.max(5,(feature==='fort'||feature==='lake'?104:132)/base);
  const first=row===priority?Math.min(usual,nameFade.lastStart):usual;
  // A neighbouring sign can fit beside the lettering even when the
  // rectangle enclosing both would block it. Reserve the ink separately.
  const sign=box(x,y,0,0,12,12),on=startFor(sign,first);
  if(on>=maxT)return;
  let best,edgeEnd=Infinity;
  for(const [a,b] of [[1,0],[-1,0],[0,-1],[0,1]]){
   const dx=a*(W/2+8),dy=b*(fs/2+7);
   const label=box(x,y,dx,dy,W+4,fs+3);
   const t=startFor(label,on,best?.t??maxT);
   if(t>=maxT||best&&t>best.t)continue;
   const last=edgeUntil(x,y,dx,dy,W,fs,t);
   if(best&&t===best.t&&last>=edgeEnd)continue;
   edgeEnd=last;
   best={x,y,dx,dy,str,W,fs,font,sx:1,sy:1,t,rects:[sign,label],dot:5,feature,fill:signs[feature].ink,halo:1.65};
   if(t===on&&!last)break
  }
  if(best)return add(best,best.rects,best.t)
 }
 for(const row of landmarks){
  if(row===priority)continue;
  const fitted=landmark(row);
  if(fitted||row!==requestedLandmark)continue;
  // Keep the ordinary layout when both names fit. If a search result
  // lost its place, reserve it first on a single retry before fitting villages.
  c.restore();
  return composeNames(inBatches,row)
 }
 // Small settlements take free space only after sites, states and towns.
 // Each combined box includes both the dot and the label. Its starting
 // scale is stable as the camera moves in either direction.
 if(typeof localTowns!=='undefined'){
  // GeoNames is ordered by population within the first spacing pass.
  // Keep the larger district towns distinct from the background villages.
  const cuts=[{fs:11.1,font:fontOf('town',11.1),dot:1.28,fill:'#3c3530'},
              {fs:10.25,font:fontOf('town',10.25),dot:.95,fill:'#605448'}];
  for(const cut of cuts){
   if(!localWidths.has(cut.font))localWidths.set(cut.font,new Float32Array(localTowns.length));
  }
  const maxScale=base*nameFade.lastStart;
  // Admit lower-ranked places more slowly than the visible area grows.
  // Keep the spacing independent of pans and the direction of zoom.
  const narrow=smooth((25-base)/12);
  const initial=48-28*narrow,perName=3.75-2.55*narrow;
  const later=[],anchors=[dir.E,dir.W,dir.N,dir.S,dir.NE,dir.NW,dir.SE,dir.SW];
  function villagePosition(x,y,W,fs,village,side,vertical){
   const pad=village?6:0;
   const b=box(x,y,side*(W/2+.6),vertical*fs/2,W+(vertical?17:20)+pad,fs+(side?11:15)+pad);
   return {b,dx:side*(W/2+2.9),dy:vertical*(fs/2+2.65)}
  }
  function settle(i,first,limit){
   const [str,lo,la]=localTowns[i],[x,y]=planPoint(lo,la);
   const village=i>=900;
   const {font,fs,dot,fill}=cuts[village?1:0],widths=localWidths.get(font);
   if(!widths[i]){c.font=font;widths[i]=c.measureText(str).width}
   const W=widths[i];
   let pick=null,edgeEnd=0,inkEnd=0,score=maxT,earliest=maxT;
   for(const [side,vertical] of anchors){
    // On wider sheets try a vertical offset only to clear an edge.
    if(vertical&&!small&&!edgeEnd)break;
    // Try corners only if an edge still crosses the name at full zoom.
    if(vertical&&side&&edgeEnd<maxT)break;
    // A clear margin around the whole name and dot also protects nearby
    // monument captions and more important towns. A corner needs
    // the smaller margin on each axis, as for the larger towns.
    const {b,dx,dy}=villagePosition(x,y,W,fs,village,side,vertical);
    const t=startFor(b,first,score);
    if(t>=maxT||t>score)continue;
    earliest=Math.min(t,earliest);
    const last=edgeUntil(x,y,dx,dy,W,fs,t);
    // If even the best halo touches an edge, prefer to keep the
    // letters themselves clear. Approximate their height by 0.8 em.
    const ink=last===maxT?edgeUntil(x,y,dx,dy,W,fs*.8,t,0):0;
    const clearer=last<edgeEnd||last===edgeEnd&&ink<inkEnd;
    if(vertical&&(side||!small)&&!clearer)continue;
    // Prefer a clear position within one doubling of scale. A line
    // through the letters even at full zoom is the last resort.
    const cost=ink===maxT?maxT+t:last?Math.min(last,2*t):t;
    if(pick&&(cost>score||cost===score&&!clearer))continue;
    inkEnd=ink;
    edgeEnd=last;
    score=cost;
    pick={x,y,str,W,font,fs,dx,dy,sx:1,sy:1,dot,fill,halo:village?1:1.35,t,b,minor:true,village,anchor:localTowns[i]};
    if(t===first&&!edgeEnd)break
   }
   // Keep the town's priority if any position fits on the first pass,
   // even when the clearer position starts later.
   if(earliest<limit)add(pick,[pick.b],pick.t);
   else if(limit<maxT)later.push([i,limit])
  }
  function clearNetwork(item,network){
   const {x,y,W,fs,t}=item;
   if(!edgeUntil(x,y,item.dx,item.dy,W,fs,t,0,network))return;
   for(const [side,vertical] of anchors){
    const {b,dx,dy}=villagePosition(x,y,W,fs,item.village,side,vertical);
    const clear=()=>!edgeUntil(x,y,dx,dy,W,fs,t,0,network)&&!edgeUntil(x,y,dx,dy,W,fs,t);
    if(!relocate(item.b,b,clear))continue;
    Object.assign(item,{b,dx,dy});
    return
   }
  }
  function* fitVillages(){
   const from=placed.length;
   for(let i=0;i<localTowns.length;i++){
    if(i&&i%128===0)yield;
    if(pilgrimageTowns.has(localTowns[i]))continue;
    const required=Math.sqrt(initial*initial+perName*i*Math.pow(1+i/1800,.18));
    if(required>=maxScale)break;
    const first=Math.max(1.9,required/base);
    // On small screens, reserve the places that already fit before trying
    // long names whose boxes would otherwise obstruct several neighbours.
    settle(i,first,small?Math.min(maxT,first*1.7):maxT)
   }
   for(let j=0;j<later.length;j++){
    if(j%128===0)yield;
    const [i,first]=later[j];
    settle(i,first,maxT)
   }
   // These villages have not yet been painted. Change sides only in
   // space left after every other name has secured its full zoom range.
   let network;
   for(let i=from;i<placed.length;i++){
    if(i%128===0)yield;
    if(placed[i].village)clearNetwork(placed[i],network??=networkIndex())
   }
  }
  const job=fitVillages();
  if(inBatches){
   // Print the first sheet promptly. Only the fine lettering can change
   // after this point. A resize or filter change cancels the old job.
   // Reproject the villages that were on the page during a close-up
   // resize. Keep this temporary lettering out of the new priority order.
   const prior=level>1.9?words.filter(item=>item.minor&&item.bitmap&&item.t<=level/ratio):[];
   if(!prior.length)job.next();
   const sheet=placed.slice();
   for(const item of prior){
    const [,lon,lat]=item.anchor,[x,y]=planPoint(lon,lat);
    const t=startFor({...item.b,x,y},item.t);
    if(t<level/ratio)sheet.push({...item,x,y,t})
   }
   sheet.sort((a,b)=>a.t-b.t);
   sheet.pending=true;
   function batch(){
    if(words!==sheet)return;
    if(resizePlan){setTimeout(batch,80);return}
    const end=performance.now()+4;
    c.save();
    let done;
    do{done=job.next().done}while(!done&&performance.now()<end);
    c.restore();
    if(!done){setTimeout(batch,0);return}
    words=placed.sort((a,b)=>a.t-b.t);
    if(level>1.9)queueDraw()
   }
   setTimeout(batch,0);
   c.restore();
   return sheet
  }
  for(const _ of job){}
 }
 c.restore();
 return placed.sort((a,b)=>a.t-b.t)
}
// Draw each word once at high resolution. Using a strip of type lets
// the letterforms move smoothly through fractional screen pixels.
// Warm the next names in short idle slices. A layout change invalidates
// the entire job. A moving camera needs only the labels visible right now.
function warmLettering(plan){
 if(!window.requestIdleCallback)return;
 let i=0;
 function batch(time){
  if(words!==plan)return;
  const end=performance.now()+3;
  while(i<plan.length&&time.timeRemaining()>1&&performance.now()<end){
   const word=plan[i++];
   if(!word.bitmap&&word.t<4&&word.x>-80&&word.x<w+80&&word.y>-80&&word.y<h+80)inkWord(word)
  }
  if(i<plan.length)requestIdleCallback(batch)
 }
 requestIdleCallback(batch)
}
// Keep a bounded set of village bitmaps even after long pans.
const villageInk=new Set();
function inkWord(item){
 if(item.minor){
  if(villageInk.size>=768){
   const oldest=villageInk.values().next().value;
   villageInk.delete(oldest);
   oldest.bitmap=null
  }
  villageInk.add(item)
 }
 const {points,font,fs,local,sx,sy,str}=item;
 const old=previousType.get(str);
 if(old&&old.local===local&&old.font===font&&old.fs===fs&&old.sx===sx&&old.sy===sy&&
    old.fill===item.fill&&old.halo===item.halo&&
    JSON.stringify(old.points)===JSON.stringify(points)&&JSON.stringify(old.lines)===JSON.stringify(item.lines)){
  item.bitmap=old.bitmap;item.W0=old.W0;item.H0=old.H0;
  return
 }
 let W,H;
 if(points){
  W=Math.max(...points.map(p=>Math.abs(p[1])))*2+fs*2.8;
  H=Math.max(...points.map(p=>Math.abs(p[2])))*2+fs*2.8
 }else{
  if(!item.W)c.font=font;
  W=(item.W||c.measureText(str).width)+fs;
  H=(item.lines?.length||1)*fs+fs*.85
 }
 const bitmap=document.createElement('canvas'),q=local?5:3;
 bitmap.width=Math.ceil(W*q);bitmap.height=Math.ceil(H*q);
 // These are small, immutable sources. Avoid a GPU backing store and a
 // deferred text rasterisation pass on the first draw of each word.
 const g=bitmap.getContext('2d',{willReadFrequently:true});g.translate(bitmap.width/2,bitmap.height/2);g.scale(q,q);
 g.lineJoin='round';g.textBaseline='middle';g.textAlign='center';g.fillStyle=item.fill;
 if(font)g.font=font;
 for(const outline of [true,false]){
  if(outline&&!item.halo)continue;
  // At the smallest scale, a little extra ink keeps hairlines intact.
  const weight=font?.includes('AtlasSloped') ? .30 : .18;
  g.strokeStyle=outline?'#fffbedce':item.fill;g.lineWidth=outline?item.halo:weight;
  const text=(s,y=0)=>{g.strokeText(s,0,y);if(!outline)g.fillText(s,0,y)};
  if(points){
   for(const [ch,x,y,r] of points){
    g.save();g.translate(x,y);g.rotate(r);
    if(local)setCapital(g,ch,fs,outline,item.fill);
    else{g.scale(sx,sy);text(ch)}
    g.restore()
   }
  }else{
   g.save();g.scale(sx,sy);
   if(item.lines)item.lines.forEach((s,i)=>text(s,(i-(item.lines.length-1)/2)*fs*1.04));
   else text(str);
   g.restore()
  }
 }
 item.bitmap=bitmap;item.W0=bitmap.width/q;item.H0=bitmap.height/q
}
// Each sign marks a point. Its size carries no information about area.
const signs={
 lake:{ink:inks.water,path:new Path2D('M-4 -2 Q-3 -3 -1 -2 T2 -2 M-5 .5 Q-4 -.5 -2 .5 T1 .5 T4 .5 M-3 3 Q-2 2 0 3 T3 3')},
 marsh:{ink:inks.water,path:new Path2D('M-5 3h3 M0 3h4 M-4 1h7 M-1 1q0 -3 -3 -4 M-1 1v-5 M-1 1q0 -3 3 -4 M2 1l2 -2')},
 falls:{ink:inks.water,path:new Path2D('M-5 -3h3q2 0 2 3v3 M-5 -1h2v3 M-1 -4q3 0 3 3v3 M-4 4h8 M3 2l1 -1')},
 wood:{ink:'#225a45',path:new Path2D('M-3 3v-2 M-4 1a1.8 2 0 1 1 2 0Z M0 2v-3 M-1 -1a1.9 2 0 1 1 2 0Z M3 3v-2 M2 1a1.8 2 0 1 1 2 0Z M-4 4h8')},
 fort:{ink:inks.province,path:new Path2D('M-4 3v-7h2v2h1v-2h2v2h1v-2h2v7h-3v-2a1 1 0 0 0 -2 0v2Z')},
 mountain:{ink:inks.relief,path:new Path2D('M-4 3L0 -4L4 3Z M0 -2L2 2')}
};
function landmarkSign(ctx,item,x,y,r){
 const {path}=signs[item.feature];
 ctx.save();ctx.translate(x,y);ctx.scale(r/5,r/5);
 ctx.lineJoin='round';ctx.lineCap='round';
 ctx.lineWidth=2.4;ctx.strokeStyle='#fff9e5';ctx.stroke(path);
 ctx.lineWidth=.95;ctx.strokeStyle=item.fill;ctx.stroke(path);
 ctx.restore()
}
function townDot(ctx,item,x,y,r){
 ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);
 if(item.village){ctx.fillStyle=item.fill;ctx.fill();return}
 ctx.lineWidth=ratio*(item.dot>1.6?1.14:.89);
 ctx.strokeStyle=item.fill;ctx.fillStyle='#fffdef';ctx.fill();ctx.stroke();
 if(item.national){ctx.beginPath();ctx.arc(x,y,1.27*ratio,0,Math.PI*2);ctx.fillStyle='#121619';ctx.fill()}
}
function printNames(){
 // Downsample the engraved strokes with a wider kernel. Bilinear sampling
 // drops parts of thin serifs on 1× screens when reducing the 3× type.
 c.imageSmoothingQuality='high';
 const t=level/inkRatio(level),blocks=mapBlocks();
 for(const item of words){
  if(item.t>t)break;
  const x=item.x*layoutZoom+tx,y=item.y*layoutZoom+ty;
  const u=(item.dx||0)*ratio,v=(item.dy||0)*ratio;
  if(item.dot){
   const pad=(item.W+item.fs)*ratio/2+4;
   if(Math.max(x,x+u+pad)<inset-6||Math.min(x,x+u-pad)>w-inset+6||
      Math.max(y,y+v+17)<inset-6||Math.min(y,y+v-17)>h-inset+6)continue
  }else if(x<-280||y<-150||x>w+280||y>h+150)continue;
  let opacity=nameFade.opacity(t,item.t===1?0:item.t);
  // Retain the major cities and the fitted state names on the opening plate.
  if(item.secondary)opacity*=smooth((level-1.12)/1.04);
  if(item.pin&&item.pin.s.button.hidden)continue;
  if(item.dot||item.pin){
   const px=x+u,py=y+v,rx=(item.W||item.b.rx*2)*ratio*.5,ry=item.fs*ratio*.5;
   const margin=Math.min(px-rx,w-px-rx,py-ry,h-py-ry);
   opacity*=smooth((margin-inset-1)/6);
   if(item.dot)opacity*=smooth((Math.min(x,w-x,y,h-y)-inset-item.dot*ratio)/4);
   for(const b of blocks){
    const gap=Math.max(b.left-px-rx,px-rx-b.right,b.top-py-ry,py-ry-b.bottom);
    opacity*=smooth(gap/6)
   }
  }
  if(item.startZoom)opacity*=detailOpacity(detailScale(level,scale),item.startZoom);
  if(item.local){
   const l=x+item.left*ratio,r=x+item.right*ratio,top=y+item.top*ratio,bottom=y+item.bottom*ratio;
   let gap=Math.min(l,w-r,top,h-bottom)-inset;
   for(const b of blocks)gap=Math.min(gap,Math.max(b.left-r,l-b.right,b.top-bottom,top-b.bottom));
   if(gap<=1)continue;
   opacity*=smooth((gap-1)/10)
  }
  if(opacity<1)opacity=smooth(opacity);
  if(!opacity)continue;
  c.globalAlpha=opacity;
  if(item.dot){
   if(item.leader){
    const X=Math.sign(u)*Math.max(0,Math.abs(u)-item.W*ratio/2),Y=Math.sign(v)*Math.max(0,Math.abs(v)-item.H*ratio*.32);
    c.beginPath();c.moveTo(x,y);c.lineTo(x+X,y+Y);c.strokeStyle='#1d272ace';c.lineWidth=.65*ratio;c.stroke()
   }
   if(item.peak){
    const r=item.dot*ratio;
    c.beginPath();c.moveTo(x,y-r);c.lineTo(x+r,y+r*.78);c.lineTo(x-r,y+r*.78);c.closePath();
    c.fillStyle='#fffbed';c.fill();c.strokeStyle=item.fill;c.lineWidth=ratio;c.stroke()
   }else drawSymbol(c,item,x,y,item.dot*ratio,item.feature?landmarkSign:townDot)
  }
  if(!item.bitmap)inkWord(item);
  // Leave a little extra paper around city names on the national sheet.
  const typeScale=item.city?ratio*(.86+.14*smooth((level-1)/2)):ratio;
  const ww=item.W0*typeScale,hh=item.H0*typeScale;
  if(item.angle){c.save();c.translate(x,y);c.rotate(item.angle);c.drawImage(item.bitmap,-ww/2,-hh/2,ww,hh);c.restore()}
  else c.drawImage(item.bitmap,x+u-ww/2,y+v-hh/2,ww,hh)
 }
 c.globalAlpha=1
}

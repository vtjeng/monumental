// Geometry and camera regression checks. Run from the checkout with Node.
const fs=require('node:fs'),assert=require('node:assert/strict');
const read=name=>fs.readFileSync('india/'+name+'.js','utf8');
const src=['geometry','monuments','terrain','map'].map(read).join('\n')+
 '\n'+read('atlas').split('function findPlace(')[0];
function check(){
 // A stroke on a block boundary can tint the next block diagonally.
 // The last row and column are partial blocks. A blank layer after an
 // inked one must discard the old distances and have nothing to tint.
 const W=43,H=31,reach=4.5,mask=new Uint8Array(W*H*4),field=new Float32Array(W*H);
 const ink=[[0,0],[9,9],[25,12],[W-1,H-1]];
 for(const [x,y] of ink)mask[(y*W+x)*4+3]=255;
 const covered=new Set();
 for(const {left,right} of washRuns(mask,W,H,reach,field)){
  assert.equal(Math.floor(left/W),Math.floor((right-1)/W));
  for(let i=left;i<right;i++){
   assert(!covered.has(i));
   covered.add(i)
  }
 }
 assert(covered.size<W*H);
 for(let y=0;y<H;y++)for(let x=0;x<W;x++){
  if(ink.some(([u,v])=>Math.hypot(u-x,v-y)<=reach))assert(covered.has(y*W+x));
 }
 mask.fill(0);
 assert.deepEqual(washRuns(mask,W,H,reach,field),[]);
 assert(field.every(d=>d>reach));
 // Inspect the actual projected reaches before penPaths divides them
 // into drawing chunks. Every shared end, including changes of river
 // name or width, must receive ink in the same frame.
 // Compare each full-detail segment with its source before the renderer
 // discards the original paths. Order, chunking and pen width can vary.
 const expected=new Map();
 function edge(mode,start,x,y,u,v){
  const a=x+','+y,b=u+','+v;
  return mode+' '+start+' '+(a<b?a+' '+b:b+' '+a)
 }
 function record(mode,start,q){
  assert(Number.isFinite(start)&&start>=0&&start<plateLimit,'unreachable '+mode+' detail');
  for(let i=2;i<q.length;i+=2){
   const key=edge(mode,start,q[i-2],q[i-1],q[i],q[i+1]);
   expected.set(key,(expected.get(key)||0)+1)
  }
 }
 for(const [rank,path] of rails.entries()){
  for(const {points} of segments.get(path))record('rail',railStarts[rank],points)
 }
 const ends=new Map(),fine=geometry.fineRiverStarts;
 assert.equal(fine.length,segments.get(water[3]).length);
 for(const [rank,path] of water.entries()){
  for(const [i,{points:q}] of segments.get(path).entries()){
   const start=rank===3?fine[i]:0;
   record('river',start,q);
   for(const j of [0,q.length-2]){
    const key=q[j]+','+q[j+1];
    if(ends.has(key))assert.equal(start,ends.get(key),'delayed river join at '+key);
    ends.set(key,start)
   }
   if(rank===2&&q[0]===q.at(-2)&&q[1]===q.at(-1)){
    const [x,y]=conic(77.223,28.694);
    assert(Math.hypot(q[0]-x*1000,q[1]-y*1000)>10,'duplicate Yamuna spur')
   }
  }
 }
 for(const path of water)for(const {points:q,flags} of segments.get(path)){
  // Every tributary tied to an interior vertex needs that vertex on
  // the main stroke even at the coarsest level of simplification.
  for(let j=1;j<flags.length-1;j++)if(ends.has(q[2*j]+','+q[2*j+1]))
   assert.equal(flags[j]>>1,0,'tributary junction lost at overview scale')
 }
 // A shared mouth must survive every simplification of the coast.
 for(const {points:q,flags} of segments.get(land)){
  for(let j=0;j<flags.length;j++)if(ends.has(q[2*j]+','+q[2*j+1]))
   assert.equal(flags[j]>>1,0,'river mouth lost at overview scale')
 }
 const mouths=[...ends.keys()].map(k=>k.split(',').map(Number));
 // A simplified chord used to close these inlets across the river mouth.
 // Allow .005 degrees for independent rounding and smoothed banks.
 for(const [name,lon,lat] of [
  ['Kaladan',93.073,20.555],['Brahmaputra',90.25,23.462],
  ['Dhaka',90.476,23.583],['Barishal',90.394,22.775],['Sundarbans',89.476,22.295]
 ]){
  const [u,v]=conic(lon,lat).map(n=>1000*n);
  // Locate the actual mouth near the source endpoint. The last reach
  // may have been extended to meet the finished shoreline.
  const distance=([x,y])=>Math.hypot(u-x,v-y);
  const mouth=mouths.reduce((a,b)=>distance(a)<distance(b)?a:b);
  assert(distance(mouth)<5,name+' river is missing');
  const [x,y]=mouth;
  let closest=Infinity;
  for(const {points:q} of segments.get(land)){
   for(let j=2;j<q.length;j+=2){
    const u=x-q[j-2],v=y-q[j-1],dx=q[j]-q[j-2],dy=q[j+1]-q[j-1];
    const t=Math.min(1,Math.max(0,(u*dx+v*dy)/(dx*dx+dy*dy||1)));
    closest=Math.min(closest,Math.hypot(u-t*dx,v-t*dy))
   }
  }
  assert(closest<5,name+' estuary is missing')
 }
 const blocks=penPaths();
 const rivers=blocks.filter(b=>b.network==='river');
 // Count the arms meeting at the exact projected dot on every simplified
 // drawing. A tiny separation in the source can span several pixels at full zoom.
 for(const [name,lon,lat] of [
  ['Bhima–Krishna',77.2854,16.4104],['Sutlej–Chenab',71.0161,29.3679],['Panjnad–Indus',70.6372,29.0424]
 ]){
  const [x,y]=conic(lon,lat).map(v=>Math.fround(1000*v));
  for(const [i,p] of blocks.pathsAt.entries()){
   let arms=0;
   for(const line of rivers){
    if(x<line.left||x>line.right||y<line.bottom||y>line.top)continue;
    const a=line.offsets[i],b=line.limit[i];
    for(let j=a;j<b;j+=2)if(p[j]===x&&p[j+1]===y){
     assert.equal(line.startZoom,0,name+' delayed arm');
     arms+=j===a||j===b-2?1:2
    }
   }
   assert.equal(arms,3,name+' junction missing at detail level '+i)
  }
 }
 const details=[...new Set(blocks.map(layer=>layer.startZoom))].sort((a,b)=>a-b);
 assert(railStarts.includes(0)&&railStarts.some(z=>z>0),'expected main lines and later rail detail');
 assert(new Set(rivers.map(b=>b.startZoom)).size>50,'fine rivers appear in bulk');
 for(const [first,last,name] of [[70,72,'Beas'],[73,77,'Tungabhadra'],[46,47,'Ravi']]){
  for(let i=first;i<=last;i++)assert.equal(geometry.fineRiverStarts[i],geometry.riverNameStarts[name],name+' split across scales')
 }
 assert.equal(geometry.fineRiverStarts[160],0,'Kollidam arrives after the Kaveri');
 assert.equal(geometry.fineRiverStarts[139],geometry.fineRiverStarts[155],'Luhit arrives after its upper reach');
 for(const start of details){
  assert.equal(detailOpacity(1,start),start?0:1);
  assert.equal(detailOpacity(start*2,start),1);
  if(start){
   const mid=detailOpacity(start*1.5,start);
   assert(mid>0&&mid<1,'detail did not fade in')
  }
 }
 let full=0,overview=0;
 for(const line of blocks){
  const path=i=>blocks.pathsAt[i].subarray(line.offsets[i],line.limit[i]);
  const p=path(penScales.length-1),q=path(3);
  if(line.network==='rail'||line.network==='river'){
   for(let i=2;i<p.length;i+=2){
    const key=edge(line.network,line.startZoom,p[i-2],p[i-1],p[i],p[i+1]);
    const count=expected.get(key);
    assert(count,'unexpected segment or reveal scale '+key);
    if(count===1)expected.delete(key);else expected.set(key,count-1)
   }
  }
  for(let i=0;i<penScales.length-1;i++){
   const smaller=path(i);
   let j=0,worst=0;
   for(let a=2;a<smaller.length;a+=2){
    const x=smaller[a-2],y=smaller[a-1],dx=smaller[a]-x,dy=smaller[a+1]-y;
    const denom=dx*dx+dy*dy||1;
    do{
     j+=2;
     assert(j<p.length);
     const u=p[j]-x,v=p[j+1]-y,t=Math.max(0,Math.min(1,(u*dx+v*dy)/denom));
     worst=Math.max(worst,Math.hypot((u-t*dx)*.93,v-t*dy))
    }while(p[j]!==smaller[a]||p[j+1]!==smaller[a+1])
   }
   assert.equal(j,p.length-2);
   assert(worst*penScales[i]/1000<.22,'visible discontinuity')
  }
  assert(p.length<=98&&p.length>=q.length&&q.length>=4);
  full+=p.length/2-1;overview+=q.length/2-1;
  assert(p[0]===q[0]&&p[1]===q[1]&&p.at(-2)===q.at(-2)&&p.at(-1)===q.at(-1));
  for(let i=0;i<p.length;i+=2){
   assert(line.left<=p[i]&&p[i]<=line.right&&line.bottom<=p[i+1]&&p[i+1]<=line.top)
  }
 }
 assert.equal(expected.size,0,'missing segment '+expected.keys().next().value);
 assert(full>300000&&overview<full*.5);
 for(let i=0;i<penScales.length;i++)assert.equal(blocks.at(-1).limit[i],blocks.pathsAt[i].length);
 console.log(overview+' overview segments, '+full+' detail segments');
 for(const site of sites)site.button={style:{}};
 let checks=0;
 for([w,h] of [[320,313],[390,456],[584,390],[944,840],[1760,1440]]){
  small=w<570||h<520;inset=small?15:33;
  base=Math.max(5.5,Math.min((w-2*inset-16)/28.25,(h-2*inset-9)/29.55));
  pinBase=Math.min(21,Math.max(small?(base<8.2?14:base<10.2?16:17):16,Math.round(11.8+base*.18)));
  layout();
  for(level of [1,9,plateLimit])for(const m of markers){
   const {x,y,z}=centreTarget(m);
   assert(z>=level&&z<=plateLimit);
   const X=m.a*z+w/2*(1-z)+(centreLon()-x)*base*z*.93+m.dx*inkRatio(z);
   const Y=m.b*z+h/2*(1-z)+(y-principal)*base*z+m.dy*inkRatio(z);
   assert(Math.hypot(X-w/2,Y-h/2)<.001,m.s.name);
   checks++
  }
 }
 console.log(checks+' camera targets centred');
}
new Function('document','Path2D','matchMedia','assert',src+'\n('+check+')()')(
 {querySelector:()=>({getContext:()=>({})})},class Path2D{moveTo(){}lineTo(){}closePath(){}},()=>({matches:true}),assert);

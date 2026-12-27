'use strict';
// Finest drawing scale, in CSS pixels per degree.
const chartLimit=5900;
// Use a single geographic curve for every zoom, including the coloured
// edge of the brush. Start and end each bend on the original tangents.
function bend(x,y,px,py,nx,ny,fixed,limit){
 const left=Math.hypot(px-x,py-y),right=Math.hypot(nx-x,ny-y);
 const ax=(px-x)/left,ay=(py-y)/left,bx=(nx-x)/right,by=(ny-y)/right;
 const turn=Math.hypot(ax+bx,ay+by);
 // A quadratic's midpoint moves by cut*turn/4. As in India, stop
 // before the neighbour's cut and preserve junctions and pointed spits.
 const cut=fixed||turn<.02||turn>1.95?0:Math.min(.46*left,.46*right,4*limit/turn);
 return {x,y,ix:x+cut*ax,iy:y+cut*ay,ox:x+cut*bx,oy:y+cut*by,cut}
}
// At small scales a river can first be requested as a set of samples.
// At large scales the pen needs the original path instead. Build both
// from the same bends, once, whichever is requested first.
class DetailLine{
 constructor(build){this.build=build}
 get p(){return (this.curve??=this.build()).p}
 get samples(){return (this.curve??=this.build()).samples}
}
function* readLines(data,group,shores){
 const bytes=atob(data);
 let cursor=0;
 function read(){
  let b,n=0,shift=0;
  do{b=bytes.charCodeAt(cursor++);n|=(b&127)<<shift;shift+=7}while(b&128);
  return n
 }
 const signed=n=>(n>>>1)^-(n&1);
 const coast=group===1,starts=riverZoom[group],limit=group<2?.0014:.002;
 let ring=0;
 while(cursor<bytes.length){
  // Newly mapped river banks can change the inferred mouth. A negative
  // scale moves the whole course to the other pen, including every chunk.
  const startScale=starts?.[ring],lines=paths[startScale<0?6-group:group];
  const count=read(),coords=new Float64Array(2*count),fixed=new Uint8Array(count);
  let x=0,y=0,area=0;
  for(let j=0;j<count;j++){
   const u=read();
   fixed[j]=u&1;
   x+=signed(u>>>1);y+=signed(read());
   coords[j*2]=x/100000;coords[j*2+1]=-y/100000;
   if(coast&&j)area+=coords[j*2-2]*coords[j*2+1]-coords[j*2-1]*coords[j*2];
  }
  // A zero scale omits a duplicate stroke or an isolated fragment.
  // Consume its geometry without changing any other IDs.
  if(startScale===0){ring++;continue}
  const closed=coords[0]===coords.at(-2)&&coords[1]===coords.at(-1);
  const end=closed?count-1:count;
  const random=coast&&pigment(709+ring*657);
  function vertex(j,pen=false){
   const i=j*2,prev=j?i-2:closed?2*end-2:2,next=j+1<end?i+2:closed?0:i-2;
   const v=bend(coords[i],coords[i+1],coords[prev],coords[prev+1],coords[next],coords[next+1],
                fixed[j]||(!closed&&(j===0||j===end-1)),limit);
   v.fixed=fixed[j];
   if(coast||pen){
    const dx=coords[next]-coords[prev],dy=coords[next+1]-coords[prev+1];
    // In canvas coordinates a clockwise ring has land to the right.
    const load=coast?random():inkGrain(v.x,v.y);
    const pressure=(area>0?1:-1)*(.9+load*3.1)/(Math.hypot(dx,dy)||1);
    v.u=-dy*pressure;v.v=dx*pressure;
    if(coast){v.dot=random();v.radius=.35+random()*.53}
   }
   return v
  }
  // Bound the work at close range. Adjacent pieces share the exact
  // outgoing tangent and brush offset, including at a ring's closure.
  const first=vertex(0);
  let last=first;
  const stride=group===6?count:128;
  for(let start=0;start<count-1;start+=stride){
   // A lake or broad channel must close along both real banks. Never
   // close a chunk with a fictitious chord across the water.
   const stop=Math.min(count,start+stride+1);
   const head=last,brush=coast?[head]:null;
   // Index the bounds now and trace inland curves only when visible.
   let l=head.ox,r=head.ox,t=head.oy,b=head.oy;
   for(let i=start+1;i<stop;i++){
    const x=coords[i*2],y=coords[i*2+1];
    l=Math.min(l,x);r=Math.max(r,x);t=Math.min(t,y);b=Math.max(b,y);
    if(brush)brush.push(i===end?first:vertex(i))
   }
   // Each outgoing tangent lies between two survey points. Only the
   // final one can extend past the bounds of those in this piece.
   const tail=brush?brush.at(-1):stop-1===end?first:vertex(stop-1);
   function build(){
    const p=new Path2D();
    p.moveTo(head.ox,head.oy);
    // Triples of projected x, y and signed vertex index. A negative
    // index means this point is fixed at every level.
    const samples=group<4?[head.ox,head.oy,1]:null;
    for(let i=start+1;i<stop;i++){
     const v=brush?brush[i-start]:i===stop-1?tail:vertex(i);
     p.lineTo(v.ix,v.iy);
     if(v.cut)p.quadraticCurveTo(v.x,v.y,v.ox,v.oy);
     if(samples){
      const id=brush?i-start+1:1;
      samples.push(v.ix,v.iy,v.fixed?-id:id);
      if(v.cut)samples.push((v.ix+2*v.x+v.ox)/4,(v.iy+2*v.y+v.oy)/4,id,v.ox,v.oy,id)
     }
    }
    return {p,samples:samples?new Float64Array(samples):null}
   }
   const line=group<2?build():new DetailLine(build);
   line.brush=brush;
   line.index=lines.length;
   // Preserve reach boundaries for the outlet audit, even through a pen change.
   if(start&&(group===2||group===4))line.continuation=true;
   // Preserve the shape of a bend even when a shortcut would cross another bank.
   if(group<2)for(const i of shoreDetail[group][line.index]||[])
    line.samples[3*i+2]=-Math.abs(line.samples[3*i+2]);
   // Share the surveyed vertices with the label planner. It can
   // index roads and rivers without building every curve on the sheet.
   if(group>=2&&group<=5)line.points=coords.subarray(start*2,stop*2);
   if(group===6){
    // Let the label planner inspect the banks without tracing every
    // inland curve or allocating a second set of coordinates.
    line.bank=coords;
    line.islands=bankIslands[line.index]
   }
   line.l=Math.min(l,tail.ox);line.r=Math.max(r,tail.ox);
   line.t=Math.min(t,tail.oy);line.b=Math.max(b,tail.oy);
   if(starts){
    const at=Math.abs(startScale);
    // Give the longest rivers room to appear even on the fitted Java chart.
    line.start=at*(.5+.5*Math.min(1,at/100))
   }
   // Recreate pen samples only for visible reaches at close range.
   // Retain the original coordinates, not a second full set of bends.
   if(!coast)line.trace=()=>{
    const points=[];
    for(let i=start;i<stop;i++)points.push(vertex(i===end?0:i,true));
    return points
   };
   // Only identical, pinned edges survive at every scale. A single
   // shared vertex or a nearby shore is not a river opening.
   if(coast||group===6)for(let i=start+1;i<stop;i++){
    if(!fixed[i-1]||!fixed[i])continue;
    const a=coords[2*i-2]+','+coords[2*i-1],b=coords[2*i]+','+coords[2*i+1];
    const key=a<b?a+' '+b:b+' '+a;
    if(coast)shores.set(key,{line,i:i-start});
    else{
     const shore=shores.get(key);
     if(!shore)continue;
     (shore.line.openings??=new Map()).set(shore.i,line.start);
     (line.openings??=new Map()).set(i-start,line.start)
    }
   }
   if(brush)line.marks=shoreMarks(brush);
   if(group<4)line.levels=new Map();
   lines.push(line);
   last=tail;
   yield
  }
  ring++
 }
}
// Keep islands in the same fill and stroke as their river. The original
// outer bank remains available for tracing the river network.
function addIslands(p,islands){
 for(const ring of islands){
  p.moveTo(ring[0]/100000,ring[1]/100000);
  for(let j=2;j<ring.length;j+=2)p.lineTo(ring[j]/100000,ring[j+1]/100000)
 }
 return p
}

// Keep the closed survey path for fills and geometry checks. Split only
// the ink and wash at mouths, leaving the coastal stroke until the river
// has faded in. Each opening is indexed by its last vertex.
function openWater(line){
 if(line.ink)return line.ink;
 const brush=line.brush||line.trace(),p=new Path2D(),mouths=new Map(),runs=[],rim=[];
 p.moveTo(brush[0].ox,brush[0].oy);
 let from=0;
 for(let i=1;i<brush.length;i++){
  const v=brush[i],start=line.openings.get(i);
  if(start===undefined){
   p.lineTo(v.ix,v.iy);
   if(v.cut)p.quadraticCurveTo(v.x,v.y,v.ox,v.oy);
   continue
  }
  if(line.brush){
   if(!mouths.has(start))mouths.set(start,new Path2D());
   const gap=mouths.get(start),prev=brush[i-1];
   gap.moveTo(prev.ox,prev.oy);gap.lineTo(v.ix,v.iy)
  }else rim.push(brush[i-1],v);
  p.moveTo(v.ox,v.oy);
  if(i>from+1)runs.push(brush.slice(from,i));
  from=i
 }
 if(brush.length>from+1)runs.push(brush.slice(from));
 if(line.islands)addIslands(p,line.islands);
 // A ring can start halfway across its mouth. Count breaks cyclically.
 let outlets=0;
 if(!line.brush)for(const i of line.openings.keys()){
  if(!line.openings.has(i===1?brush.length-1:i-1))outlets++
 }
 return line.ink={p,mouths,runs,rim:outlets===1?rim:null}
}

function lineSplit(pts,a,b,worst){
 const x=pts[a],y=pts[a+1],dx=pts[b]-x,dy=pts[b+1]-y,len=dx*dx+dy*dy||1;
 let split=0;
 for(let j=a+3;j<b;j+=3){
  const u=pts[j]-x,v=pts[j+1]-y,t=Math.min(1,Math.max(0,(u*dx+v*dy)/len));
  const d=(u-t*dx)**2+(v-t*dy)**2;
  if(d>worst){worst=d;split=j}
 }
 return split
}

// Flatten the same bends for small views. At 128 px/degree two chords
// per quadratic cost at most .002*128/4 = .064 px. Allow another .15 px
// for replacing almost-collinear runs. Never skip a junction.
function atScale(line,unit){
 if(line.islands||(!line.brush&&line.openings))return line.compound??={
  p:line.islands?addIslands(new Path2D(line.p),line.islands):line.p,
  outline:line.openings?openWater(line).p:null
 };
 if(unit>128||!line.samples)return line;
 if(line.levels.has(unit))return line.levels.get(unit);
 const pts=line.samples,last=pts.length-3;
 const p=new Path2D(),brush=line.brush?[]:null;
 p.moveTo(pts[0],pts[1]);
 const openings=line.openings?new Map():null;
 const keep=i=>{
  const x=pts[i],y=pts[i+1];
  if(i)p.lineTo(x,y);
  if(brush){
   const id=Math.abs(pts[i+2])-1,{u,v}=line.brush[id];
   if(openings&&line.openings.has(id))openings.set(brush.length,line.openings.get(id));
   brush.push({x,y,u,v,ox:x,oy:y,ix:x,iy:y})
  }
 };
 function trace(a,b){
  const split=lineSplit(pts,a,b,(.15/unit)**2);
  if(split){trace(a,split);trace(split,b)}else keep(b)
 }
 keep(0);
 let start=0;
 for(let i=3;i<=last;i+=3)if(pts[i+2]<0||i===last){
  trace(start,i);start=i
 }
 const reduced={p,brush,openings};
 line.levels.set(unit,reduced);
 return reduced
}
const roadStarts={3:105,5:360};
const paths=coasts.map(()=>[]);
// Allow the reader to respond even partway through a long coastline.
// Keep survey order across groups since a river can change pens.
async function prepareLines(){
 const shores=new Map();
 const budget=typeof document==='undefined'?Infinity:8;
 let deadline=performance.now()+budget;
 for(const [group,data] of coasts.entries()){
  const decoder=readLines(data,group,shores);
  while(!decoder.next().done){
   if(performance.now()<deadline)continue;
   // A normal-priority task also gives timers and painting a turn
   // between slices, even with a long run of consecutive continuations.
   await (globalThis.scheduler?.postTask?.(()=>{})??new Promise(resolve=>setTimeout(resolve,0)));
   deadline=performance.now()+budget
  }
 }
 shores.clear();
 for(const line of paths[1])if(line.openings)line.marks=shoreMarks(line.brush,line.openings)
}
const linesReady=prepareLines();

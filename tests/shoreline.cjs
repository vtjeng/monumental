// Test the actual pen paths, including the approximations used during zoom.
const fs=require('node:fs'),assert=require('node:assert/strict');
const read=name=>fs.readFileSync('indonesia/'+name+'.js','utf8');
let pathCount=0;
class Path {
 constructor(base){pathCount++;this.base=base;this.points=[];this.bends=0}
 moveTo(x,y){(this.moves??=new Set()).add(this.points.length);this.points.push(x,y)}
 lineTo(x,y){this.points.push(x,y)}
 quadraticCurveTo(x,y,u,v){this.bends++;this.points.push(u,v)}
 addPath(p){(this.parts??=[]).push(p)}
 closePath(){}
 arc(){}
}
const paper=read('manuscript'),chart=read('chart'),lettering=read('lettering');
const src=[read('monuments'),read('coasts'),read('river-links'),read('river-banks'),paper.slice(0,paper.indexOf('function parchment')),
           paper.slice(paper.indexOf('const shorePen=')),read('linework'),
           fs.readFileSync('shared/zoom.js','utf8')].join('\n');
const paint=chart.slice(chart.indexOf('function paintLand('),chart.indexOf('function paintWater('));
const {roadStarts,chartLimit,paths,sites,bend,atScale,strokeLayers,shorePen,linePens,painter}=new Function('Path2D',src+
  '\nreturn {roadStarts,chartLimit,paths,sites,bend,atScale,strokeLayers,shorePen,linePens,painter:(c,paths)=>{'+paint+'return paintLand}}')(Path);
const coast=paths[1];
// Choosing a label position should not trace inland pen paths.
// Request the simplified road first, then zoom in and back out.
assert.equal(pathCount,paths[0].length+coast.length,'traced inland detail during decode');
const road=paths[3][0],smallRoad=atScale(road,32).p;
assert.notEqual(smallRoad,road.p);
assert.equal(atScale(road,32).p,smallRoad);
assert.equal(pathCount,paths[0].length+coast.length+2,'rebuilt a cached road');
const junction=bend(0,0,-1,0,0,1,true,.0014);
assert.equal(junction.cut,0);
const a=bend(0,0,-1,0,0,1,false,.0014),b=bend(0,0,0,1,-1,0,false,.0014);
assert(a.cut>0&&a.ix===b.ox&&a.oy===b.iy,'opposite banks must agree');

let curves=0,worst=0;
const runs=[];
const detail=new Map([8,16,32,64,128].map(unit=>[unit,0]));
for(const line of coast){
 const {p,brush,samples}=line;
 // The brush may start a hair inland, but it must still follow the
 // shore at both ends of a chunk, including around small islands.
 const ink=strokeLayers(line,256);
 for(const {path} of ink.ribbons){
  const parts=path.parts||[path];
  let first=0,n=0;
  for(let i=1;i<=brush.length;i++){
   if(i<brush.length&&!line.openings?.has(i))continue;
   if(i>first+1){
    const q=parts[n++].points;
    for(const [index,v] of [[q.length/2,brush[first]],[q.length-2,brush[i-1]]]){
     const x=q[index]-v.ox,y=q[index+1]-v.oy;
     assert(x*v.u+y*v.v>=-1e-12&&Math.hypot(x,y)*256<1.71,'brush left the shoreline')
    }
   }
   first=i
  }
  assert.equal(n,parts.length,'wash bridges a river mouth')
 }
 curves+=p.bends;
 for(let i=1;i<brush.length;i++){
  const v=brush[i],u=brush[i-1];
  // The source exteriors are clockwise in screen coordinates. The
  // inland normal must point right on north and south shores alike.
  if(i+1<brush.length){
   const next=brush[i+1];
   assert((next.x-u.x)*v.v-(next.y-u.y)*v.u>=0,'wash faces the sea')
  }
  if(v.fixed)assert.equal(v.cut,0);
  // Java, Madura and Bali. Measure remaining straight runs in CSS pixels.
  if(v.x>105.25&&v.x<115.75&&v.y>6&&v.y<9){
   runs.push(chartLimit*Math.hypot(v.ix-u.ox,v.iy-u.oy))
  }
 }
 // Finer paths insert detail between the same bends. Even the coarsest
 // path must keep the survey points pinned beside towns and junctions.
 let required=new Set();
 for(let j=0;j<samples.length;j+=3)if(samples[j+2]<0)required.add(j);
 for(const [unit,count] of detail){
  const short=atScale(line,unit).p.points;
  detail.set(unit,count+short.length/2);
  const kept=new Set([0]);
  let j=0;
  for(let i=2;i<short.length;i+=2){
   const x=short[i-2],y=short[i-1],dx=short[i]-x,dy=short[i+1]-y;
   do{
    j+=3;
    assert(j<samples.length);
    const u=samples[j]-x,v=samples[j+1]-y;
    const t=Math.max(0,Math.min(1,(u*dx+v*dy)/(dx*dx+dy*dy||1)));
    worst=Math.max(worst,Math.hypot(u-t*dx,v-t*dy)*unit)
   }while(samples[j]!==short[i]||samples[j+1]!==short[i+1])
   kept.add(j)
  }
  for(const k of required)assert(kept.has(k),'coast dropped a fixed or previously visible bend');
  required=kept;
  assert.equal(j,samples.length-3,'the next piece must start at this endpoint')
 }
}
let previous=0;
for(const count of detail.values()){
 assert(count>previous,'zooming in should reveal finer coastline detail');
 previous=count
}
runs.sort((a,b)=>a-b);
const p95=runs[Math.floor(.95*runs.length)];
assert(curves>10000&&p95<45,'the close-up lost its source bends');
assert(worst<=.150001,'coarse line strays from the sampled bends');
for(const i of [2,3,4,5])assert(paths[i].some(l=>l.p.bends>0),'angular rivers or roads');

// A long straight coast needs pen texture between the survey vertices.
// Zooming in should reveal finer pressure changes at the same locations.
const straight={p:new Path(),brush:[0,.1].map(x=>({x,ix:x,ox:x,y:0,iy:0,oy:0,u:0,v:2}))};
const nib=unit=>{
 const {ribbons,edge}=strokeLayers(straight,unit);
 assert(ribbons.length>=3);
 for(const [i,{path,density}] of ribbons.entries()){
  assert(density>0&&(!i||density<ribbons[i-1].density),'hard edge on the wash');
  for(let j=1;j<path.points.length/2;j+=2)
   assert(path.points[j]>(i?ribbons[i-1].path.points[j]:0),'pigment must fade inland')
 }
 const samples=new Map(),outer=ribbons.at(-1).path.points;
 for(let i=0;i<edge.points.length/2;i+=2){
  samples.set(edge.points[i],[edge.points[i+1]*unit,outer[i+1]*unit,outer[outer.length-1-i]*unit])
 }
 assert(new Set([...samples.values()].map(v=>v[0])).size>20,'mechanically uniform pen');
 return samples
};
// Even with constant pen pressure the wash should spread and recede.
// Check the two outlines separately at the same geographical positions.
const painted=strokeLayers(straight,2048);
const broadNib=strokeLayers(straight,2048,{...shorePen,nib:2,grain:0});
assert.deepEqual(broadNib.ribbons,painted.ribbons,'the brush followed the nib');
assert.notDeepEqual(broadNib.edge,painted.edge);
const dry=strokeLayers(straight,2048,{...shorePen,spread:0});
assert.equal(dry.ribbons.length,0);
assert.deepEqual(dry.edge,painted.edge,'the pen followed the wash');
const outer=painted.ribbons.at(-1).path.points;
const reach=[],gap=[];
for(let j=1;j<outer.length/2;j+=2){
 const offset=outer[outer.length-j]*2048;
 gap.push(offset);reach.push(outer[j]*2048-offset)
}
assert(Math.min(...gap)===0&&Math.max(...gap)>.8,'brush never leaves the shore or never returns');
assert(Math.max(...reach)>2*Math.min(...reach),'uniform wash');
// Correlate widths on a fixed, straight shore. Turning a layer off would
// not catch both tools silently taking their pressure from the same noise.
function correlation(ink,green){
 const n=ink.length;
 assert.equal(n,green.length);
 const mean=values=>values.reduce((a,b)=>a+b,0)/n;
 const a=mean(ink),b=mean(green);
 let xx=0,xy=0,yy=0;
 for(let i=0;i<n;i++){
  const x=ink[i]-a,y=green[i]-b;
  xx+=x*x;xy+=x*y;yy+=y*y
 }
 return xy/Math.sqrt(xx*yy)
}
function widths({points}){
 const values=[];
 for(let j=1;j<points.length/2;j+=2)values.push(Math.abs(points[j]-points[points.length-j]));
 return values
}
const control={brush:[0,1].map(x=>({x,y:0,ix:x,iy:0,ox:x,oy:0,u:0,v:1}))};
const {edge,ribbons}=strokeLayers(control,2048);
// Allow incidental overlap on the sample. The original shared pressure
// gave a correlation of 0.99, compared with 0.045 for separate strokes.
const similarity=correlation(widths(edge),widths(ribbons.at(-1).path));
assert(Math.abs(similarity)<.3,'wash copies pen pressure: '+similarity);
// The darker, broken edges share the coastal pen. Keep the green
// inland wash off roads, rivers, inland banks and neighbouring borders.
for(const group of [0,2,3,4,5,6]){
 const line=paths[group].find(a=>a.p.bends>5);
 const a=strokeLayers(line,512,linePens[group]),b=strokeLayers(line,512,linePens[group]);
 assert.equal(a.ribbons.length,0);
 assert(a.edge.points.length>line.p.points.length&&a.edge.points.every(Number.isFinite));
 assert.deepEqual(a.edge.points,b.edge.points,'pen changes with repaint')
}
assert(linePens[2].nib>linePens[4].nib);
const light=nib(2048),fine=nib(4096);
assert(fine.size>light.size);
for(const [x,offsets] of light)assert.deepEqual(fine.get(x),offsets,'ink or wash moved on refinement');

// Follow an actual coastline across every wash transition and back. Each
// speck must be drawn once, always at its original offset in CSS pixels.
const sample=coast.reduce((a,b)=>a.marks.length>b.marks.length?a:b);
const dots=[];
const draw=painter({
 save(){},restore(){},translate(){},scale(){},fill(){},stroke(){},beginPath(){},moveTo(){},
 arc(x,y,r){dots.push({x,y,r})}
},[[],[sample]]);
const camera={x:sample.l,y:-sample.t,mx:0,my:0,left:0,top:0,right:600,bottom:400};
const scales=[8,16,32,64,128,256,512,1024,2048,4096].flatMap(s=>[s*.999,s,s*1.001,s*1.25]);
scales.push(chartLimit);
const frames=new Map();
for(const s of [...scales,...scales.slice().reverse()]){
 dots.length=0;
 draw(Object.assign(camera,{s}));
 const visible=sample.marks.filter(m=>m.start<s);
 assert.equal(dots.length,visible.length,'stipple doubled or dropped between resolutions');
 for(const [i,{x,y,r}] of dots.entries()){
  const m=visible[i];
  assert(Math.hypot((x-m.x)*s-m.dx,(y-m.y)*s-m.dy)<1e-6,'stipple moved with wash scale');
  assert(r*s<=m.radius+1e-6,'stipple grew beyond its original radius')
 }
 if(frames.has(s))assert.deepEqual(dots,frames.get(s),'stipple changed on reversal');
 else frames.set(s,dots.slice())
}
assert(frames.get(4096).length>20&&frames.get(16).length<frames.get(4096).length);
// Growth must also be continuous at the first visible sample of each speck.
for(const {start} of sample.marks){
 const s=start*1.001;
 dots.length=0;
 draw(Object.assign(camera,{s}));
 assert(dots.at(-1).r*s<.01,'stipple popped in at full size')
}

// An offset name can cross a coast halfway through a zoom even if the
// endpoints are both clear. The same word on the opposite side stays clear.
const zoom=fs.readFileSync('shared/zoom.js','utf8');
const borderTest=new Function('paths',zoom+'\n'+lettering.slice(lettering.indexOf('let borders,'),
 lettering.indexOf('function planNames('))+';return borderClearance');
const crossing=borderTest([[{samples:[1,-2,1,1,2,1]}],[]]);
const label={width:6.5,height:3.5,angle:0,a:8.5,b:5.5};
const offset={x:0,y:0,dx:30,dy:0};
assert.deepEqual(crossing(offset,label,10,60),{first:22,last:38});
assert.equal(crossing({...offset,dx:-30},label,10,60).first,Infinity);
assert.equal(crossing(offset,{...label,angle:Math.PI/2,a:5.5,b:8.5},10,60).last,35);

// The same word crosses two shores at scales 11–19 and 22–38. A
// divider drag can change either endpoint or start inside the clear gap.
const shores=borderTest([[1,2].map(x=>({samples:[x,-2,1,x,2,1]})),[]]);
assert.deepEqual(shores(offset,label,16,17),{first:16,last:17});
assert.deepEqual(shores(offset,label,19,22),{first:Infinity,last:19});
assert.deepEqual(shores(offset,label,20,30),{first:22,last:30});
assert.deepEqual(shores(offset,label,10,60),{first:11,last:38});

// An inland bank can pass through the preferred town name well after
// first paint. Choose the clear side at the same scale, but ignore a
// bank that will only be drawn after the word has cleared it.
const planLabel=new Function('paths','word','chartLimit','local','feature','fine','otherTowns',zoom+
 '\n'+lettering.slice(0,lettering.indexOf('// Small pen signs'))+`
 const chartBase=60,roadStarts=${JSON.stringify(roadStarts)};
 const towns=feature?[]:[['Town',0,0]],cities=local?[]:towns,detailTowns=local?towns.concat(otherTowns||[]):[];
 const labels=[],coastalNames=[],peaks=[],riverNames=[];
 const lettering=()=>word,note=()=>null;
 const neighbouringTemples=[],localLandmarks=fine||[],chartLandmarks=feature?[['Landmark',0,0,feature]]:[];
 const chartSigns={lake:{color:'blue',first:460}};
 const plan=planNames({base:chartBase});
 if(fine){plan.extend(chartLimit);return plan.names}
 plan.extend(feature?460:local?villageScale:chartBase);
 return plan.names[0]`);
function beside(start,feature){
 return planLabel([[],[],[],[],[],[],[{bank:[-.1,-.01,.1,-.01],start}]],label,chartLimit,false,feature)
}
const early=beside(100),late=beside(2000);
assert(early.dy>0&&late.dy<0,'town did not choose the clear side of a visible bank');
assert.equal(early.start,late.start,'town waited for the riverbank to clear');

// The same placement choice applies to rivers drawn with one stroke.
// A late tributary arrives only after the name has cleared its course.
for(const pen of [2,4]){
 function byRiver(start,points=[-.1,-.01,.1,-.01]){
  const paths=[[],[],[],[],[],[],[]];
  paths[pen].push({points,start});
  return planLabel(paths,label,chartLimit,true)
 }
 const visible=byRiver(100),late=byRiver(2000);
 assert(visible.dy>0&&late.dy<0,'village ignored a river crossing the preferred name');
 assert.equal(visible.start,late.start,'village waited for a river to clear');
 // Even an unavoidable crossing must leave a label on the sheet.
 const loop=[-.01,-.01,.01,-.01,.01,.01,-.01,.01,-.01,-.01];
 assert.equal(byRiver(100,loop).start,late.start)
}

// Each road pen has its own threshold. The word clears a road at
// scale 260 on this drawing, between the two reveal scales.
function byRoad(pen,y){
 const paths=[[],[],[],[],[],[],[]];
 paths[pen].push({points:[-.1,y,.1,y]});
 return planLabel(paths,label,chartLimit,true)
}
const highway=byRoad(3,-.05),lane=byRoad(5,-.05);
assert(highway.dy>0&&lane.dy<0,'road timing did not match the visible pen');
assert(byRoad(5,-.01).dy>0,'label ignored a later local road');
assert.equal(highway.start,lane.start,'village waited for a road to clear');

// Keep the ordinary order in a crowded neighbourhood. Before moving
// the word to the south, leave room for a later village at close range.
const channel={points:[-.1,-.01,.1,-.01],start:100};
const crowded=planLabel([[],[],[channel],[],[],[],[]],label,chartLimit,true,null,null,
 [['Neighbour',0,-15/chartLimit]]);
assert(crowded.dy<0,'river preference displaced a neighbouring village');

// The same bank runs through the first choice above a lake sign.
const lakeName=beside(100,'lake');
assert(lakeName.dy>=0,'lake name crosses a bank despite a clear alternative');
assert.equal(lakeName.start,beside(chartLimit,'lake').start,'lake name waited for the bank to clear');

// On a narrow island every position crosses the coast at some scale.
// Prefer one that becomes clear on a close-up.
const island=[-.002,-.001,1,.002,-.001,1,.002,.005,1,-.002,.005,1,-.002,-.001,1];
const village=planLabel([[{samples:island}],[],[],[],[],[],[]],label,chartLimit,true);
const closeUp=borderTest([[{samples:island}],[]]);
const position={x:0,y:0,dx:village.dx,dy:village.dy};
assert(closeUp(position,label,village.start,chartLimit).last<chartLimit,
       'town kept a coastline through the word at maximum zoom');
const inlandTown=planLabel([[],[],[],[],[],[],[]],label,chartLimit,true);
assert.equal(village.start,inlandTown.start,'town waited for the coast to clear');

// On this smaller island all four halos touch the shore at full
// zoom. The southern edge is 13.6 pixels away, just outside the ink.
const spit=[-.002,-.002,1,.002,-.002,1,.002,.0023,1,-.002,.0023,1,-.002,-.002,1];
const smallIsland=planLabel([[{samples:spit}],[],[],[],[],[],[]],label,chartLimit,true);
assert(smallIsland.dy>0,'a halo touching the shore is preferable to a line through the letters');
assert.equal(smallIsland.start,inlandTown.start);

// The bank wraps around three sides of a village. The open side is
// initially too close to a coast, but clears it with a little more zoom.
const inlet=[-.002,.004,-.002,-.002,.002,-.002,.002,.004];
const facing=[{samples:[-1,.115,1,1,.115,1]}];
const shoreTown=planLabel([facing,[],[],[],[],[],[{bank:inlet,start:200}]],label,chartLimit,true);
const inletTest=borderTest([[{samples:inlet.flatMap((v,i)=>i%2?[v,1]:[v])}],[]]);
const settled={x:0,y:0,dx:shoreTown.dx,dy:shoreTown.dy};
assert(inletTest(settled,label,shoreTown.start,chartLimit).last<chartLimit,
       'village kept a permanent bank crossing despite a clear alternative');

// This wider inlet clears before full zoom but crosses the letters
// for most of the approach. The south side clears during one fade.
const wideInlet=[-.006,.004,-.006,-.006,.006,-.006,.006,.004];
const opposite=[{samples:[-1,.145,1,1,.145,1]}];
const besideBend=planLabel([opposite,[],[],[],[],[],[{bank:wideInlet,start:90}]],label,chartLimit,true);
assert(besideBend.dy>0&&besideBend.start>inlandTown.start,
       'village chose a prolonged bank crossing over a short wait');

// The village has a clear choice on either side. Keep space for a
// later lake sign 24 pixels away at full zoom, in either direction.
for(const side of [-1,1]){
 const fine=[['Lake',0,side*24/chartLimit,'lake']];
 const names=planLabel([[],[],[],[],[],[],[]],label,chartLimit,true,null,fine);
 assert.equal(names.length,2,'village label blocked a later sign despite a clear alternative');
 assert.equal(names[0].start,inlandTown.start,'village waited for the sign')
}

// Sample the drawn strokes on either side of each Bali confluence.
// The chart stores negated latitude. Allow .002 degrees for curved bends.
function riverAt(x,y){
 const hits=[2,4].filter(layer=>paths[layer].some(({p:{points},l,r,t,b})=>{
  if(x<l-.002||x>r+.002||y<t-.002||y>b+.002)return false;
  for(let i=2;i<points.length;i+=2){
   const u=x-points[i-2],v=y-points[i-1],dx=points[i]-points[i-2],dy=points[i+1]-points[i-1];
   const f=Math.max(0,Math.min(1,(u*dx+v*dy)/(dx*dx+dy*dy||1)));
   if(Math.hypot(u-dx*f,v-dy*f)<.002)return true
  }
 }));
 assert.equal(hits.length,1,'missing or duplicate river '+x+', '+y);
 return hits[0]
}
const trunk=2,minor=4;
// The heavy pen can continue through a fork but must never split.
const degree=new Map();
for(const {p:{points}} of paths[trunk]){
 for(const j of [0,points.length-2]){
  const key=points[j]+','+points[j+1];
  degree.set(key,(degree.get(key)||0)+1);
  assert(degree.get(key)<=2,'multiple heavy branches at '+key)
 }
}
for(const [name,a,b,c,expected] of [
 ['Balian',[115.01426,8.38631],[114.96628,8.39712],[114.98291,8.48170],[minor,minor,minor]],
 ['Petanu',[115.32189,8.38309],[115.28214,8.44722],[115.28852,8.55220],[minor,minor,trunk]],
 ['Bunbun',[115.40414,8.41644],[115.37813,8.37868],[115.36533,8.51579],[minor,minor,trunk]],
 // Follow the Ayung through the fork even though the Siap arm is longer.
 ['Ayung',[115.23595,8.35213],[115.25398,8.37787],[115.21517,8.54581],[trunk,minor,trunk]]
]){
 assert.deepEqual([a,b,c].map(p=>riverAt(...p)),expected,name+' upstream arms and receiving river')
}

// Test the drawn graph, including the broad channels represented as two
// banks rather than a single line. The renderer negates latitude.
const network=new Map();
function node(x,y){
 const key=x+','+y;
 if(!network.has(key))network.set(key,{x,y,arms:[],start:Infinity});
 return network.get(key)
}
for(const group of [2,4]){
 const starts=new Set();
 for(const {start,p:{points:q}} of paths[group]){
  assert(start>0&&start<2500,'missing or unreachable river scale');
  assert(q.every(Number.isFinite),'invalid point on a river path');
  starts.add(start);
  const a=node(q[0],q[1]),b=node(q.at(-2),q.at(-1));
  a.arms.push(b);b.arms.push(a);
  a.start=Math.min(start,a.start);b.start=Math.min(start,b.start)
 }
 assert(starts.size>40,'a whole river class appears at once')
}
// A reviewed mouth must share a fixed coastal vertex with a drawn
// channel. The generator can trim up to .003 degrees of overhang
// if the new shore crosses the final segment before its surveyed end.
const survey=require('../tools/survey.json');
const shoreline=new Map(coast.flatMap(line=>line.brush.map(v=>[v.x+','+v.y,v])));
const shared=[...network].filter(([key])=>shoreline.get(key)?.fixed).map(([,u])=>u);
for(const [name,,,course] of survey.mouths){
 const [x,y]=course.at(-1);
 assert(shared.some(p=>Math.hypot(p.x-x,p.y+y)<=.00301),name+' lost its surveyed outlet')
}
for(const [name,[x,y,u,v]] of survey.coastalArcs.indonesia){
 assert(shoreline.has(x+','+-y)&&shoreline.has(u+','+-v),name+' lost a port connection')
}
for(const {p:{points:q},start} of paths[6]){
 assert.deepEqual(q.slice(0,2),q.slice(-2),'cut across an open bank');
 for(let i=0;i<q.length;i+=2){
  const u=network.get(q[i]+','+q[i+1]);
  if(!u)continue;
  assert(start<=u.start,'water appears after its tributary');
  u.bank=true
 }
}
// A shared edge closes the water fill, but neither bank nor coast should
// draw a bar across it. Discover the edges from the full survey paths.
function edgeKey(q,i){
 const a=q[i-2]+','+q[i-1],b=q[i]+','+q[i+1];
 return a<b?a+' '+b:b+' '+a
}
const banksByEdge=new Map(),mouthEdges=new Map();
for(const bank of paths[6]){
 const q=bank.p.points;
 for(let i=2;i<q.length;i+=2)banksByEdge.set(edgeKey(q,i),bank)
}
for(const line of coast){
 const q=line.p.points;
 for(let i=2;i<q.length;i+=2){
  const key=edgeKey(q,i),bank=banksByEdge.get(key);
  if(bank)mouthEdges.set(key,{line,bank})
 }
}
assert(mouthEdges.size,'no shared mouths to check');
const openingLines=[...new Set([...mouthEdges.values()].map(m=>m.line))];
const openingBanks=[...new Set([...mouthEdges.values()].map(m=>m.bank))];
const bars=new Map(),fills=new Set(),fullInk=new Set();
function edges(path,record){
 for(let p=path;p;p=p.base){
  for(let i=2;i<p.points.length;i+=2)if(!p.moves?.has(i))record(edgeKey(p.points,i))
 }
}
const openMap=painter({
 save(){},restore(){},translate(){},scale(){},beginPath(){},moveTo(){},arc(){},
 createRadialGradient(){return {addColorStop(){}}},
 fill(path,rule){if(rule==='evenodd')fills.add(path.base||path)},
 stroke(path){
  edges(path,key=>{
   if(mouthEdges.has(key))bars.set(key,(bars.get(key)||0)+this.globalAlpha);
   else if(frame.s===chartLimit)fullInk.add(key)
  })
 }
},[[],openingLines,[],[],[],[],openingBanks]);
const frame={x:0,y:0,mx:0,my:0,left:-Infinity,right:Infinity,top:-Infinity,bottom:Infinity};
for(const s of [8,32,64,128,256,chartLimit,64]){
 bars.clear();fills.clear();
 openMap(Object.assign(frame,{s}));
 for(const [key,{bank}] of mouthEdges){
  const t=Math.max(0,Math.min(1,(s/bank.start-1)/1.06));
  assert.equal(fills.has(bank.p),t>0,'lost the closed water fill');
  assert(Math.abs((bars.get(key)||0)-(1-t*t*(3-2*t)))<1e-8,'wrong ink across '+key+' at '+s)
 }
}
for(const line of [...openingLines,...openingBanks]){
 edges(atScale(line,chartLimit).p,key=>assert(mouthEdges.has(key)||fullInk.has(key),'lost bank or island at '+key))
}
console.log(mouthEdges.size+' shared edges across '+openingBanks.length+' water polygons');

// A half-kilometre tolerance accounts for independent shoreline surveys.
function reachesSea({x,y}){
 return coast.some(({l,r,t,b,samples:q})=>{
  if(x<l-.005||x>r+.005||y<t-.005||y>b+.005)return false;
  for(let i=3;i<q.length;i+=3){
   const u=x-q[i-3],v=y-q[i-2],dx=q[i]-q[i-3],dy=q[i+1]-q[i-2];
   const f=Math.min(1,Math.max(0,(u*dx+v*dy)/(dx*dx+dy*dy||1)));
   if(Math.hypot(u-dx*f,v-dy*f)<.005)return true
  }
 })
}
assert([...network.values()].filter(u=>u.bank).length>=650,'lost mapped bank connections');
let detached=0,systems=0,contacts=0;
for(const u of network.values()){
 if(u.seen||u.x<=105||u.x>=116||u.y<=5.8||u.y>=9.3)continue;
 const nodes=[u];u.seen=true;
 for(const v of nodes){
  if(v.bank)contacts++;
  for(const w of v.arms)if(!w.seen){nodes.push(w);w.seen=true}
 }
 systems++;
 if(!nodes.some(v=>v.bank||v.arms.length===1&&reachesSea(v)))detached++
}
assert(contacts>=210&&systems>=450&&detached<=30,'lost Java or Bali river connections');
console.log(contacts+' bank contacts, '+detached+' of '+systems+' river systems without a mapped outlet in Java and Bali');

// Work backwards from every outlet twice. First find everything connected
// at maximum zoom. Then admit only neighbours whose fade begins no earlier
// than the outlet route. Both walks must reach the same water.
const reaches=[...paths[2],...paths[4],...paths[6]],banks=new Set(paths[6]);
function fromSea(ordered,seeds=outlets){
 const wet=new Set(seeds);
 for(const line of wet)for(const point of joins.get(line)){
  for(const next of point.channels){
   if(!ordered||next.start>=line.start)wet.add(next)
  }
 }
 return wet
}
const joins=new Map(),outlets=[];
for(const line of reaches){
 const q=line.p.points,bank=banks.has(line),points=[];
 const stride=bank?2:q.length-2;
 let sea=false;
 for(let i=0;i<q.length;i+=stride){
  const x=q[i],y=q[i+1],u=node(x,y);
  if(!sea&&(bank||u.arms.length===1))sea=reachesSea({x,y});
  points.push(u);
  (u.channels??=[]).push(line)
 }
 if(sea)outlets.push(line);
 joins.set(line,points)
}
const complete=fromSea(false),timely=fromSea(true);
console.log(complete.size+' strokes reach the coast, '+(complete.size-timely.size)+' without a timely route');
assert(complete.size>3400);
assert.equal(timely.size,complete.size,'an upstream line arrives before its outlet');
// A path through a neighbouring canal alone is insufficient. The
// Citarum must connect Saguling to its own mouth north of Karawang.
const citarum=node(107.09908,5.93770).channels;
const saguling=node(107.36197,6.90830).channels.find(line=>banks.has(line));
assert(citarum&&saguling&&fromSea(true,citarum).has(saguling),'Citarum appears to drain only through a side canal');

// Check the actual shared ends of the reviewed joins, including the
// short surveyed reaches that used to be dropped before drawing.
for(const [name,x,y,arms] of [
 ['Kampar',100.50001,-.39859,2],['Kapur',100.50013,-.25580,2],
 ['Nenan Gadang',100.49998,-.09987,2],['Southern Java',110.99943,8.21672,2],
 ['Mota Baen',124.82710,9.55679,3],['Ci Legok',106.49973,7.30562,2],
 ['Citarum–Citarik',107.71851,6.99311,3]
]){
 const join=node(x,y);
 assert.equal(join.arms.length,arms,name+' lost a branch');
 assert(join.channels.every(line=>timely.has(line)),name+' has no timely route to sea')
}
// The Landak centreline ends at a surveyed bank, outside the set
// of watercourses with a complete mapped connection to the coast.
const landak=node(109.5,-.07012),bank=node(109.5048,-.06448);
assert(landak.arms.length===2&&landak.arms.includes(bank)&&bank.bank,'missing Landak reach');
assert.equal(landak.start,bank.start,'Landak reaches fade separately');

// Ray crossings on the detailed coast. This also catches a missing island
// (previously Banda Neira) without tying the test to its index in a file.
for(const site of sites){
 const x=site.lon,y=-site.lat;
 let inside=false;
 for(const {samples:q,t,b,r} of coast){
  if(y<t||y>b||x>r)continue;
  for(let i=3;i<q.length;i+=3){
   const u=q[i-3],v=q[i-2];
   if((v>y)!==(q[i+1]>y)&&x<u+(q[i]-u)*(y-v)/(q[i+1]-v))inside=!inside
  }
 }
 assert(inside,site.name+' outside the shoreline')
}
console.log(sites.length+' sites on land, '+curves+' curved bends, p95 straight run '+p95.toFixed(1)+'px, max simplification '+worst.toFixed(3)+'px');

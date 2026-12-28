// Run from the checkout with node tests/labels.cjs. The map uses the same
// polygon projection, plate scale, lettering, collision grid and pin layout.
const assert=require('node:assert/strict'),fs=require('node:fs');
const src=['geometry','monuments','towns','landmarks','terrain','map','capitals','zoom','letterpress']
 .map(f=>fs.readFileSync((f==='zoom'?'shared/':'india/')+f+'.js','utf8')).join('\n');
// Simulate different town widths as obstacles. State capitals are vector paths
// with exact advances and do not depend on browser fonts.
let em=.54;
const ctx={save(){},restore(){},resetTransform(){},measureText(s){return {width:em*parseFloat(this.font)*s.length}}};
function fixture(){
  indexNames();
  const regions=new Map(outlines.map(([name,path])=>[name,segments.get(path).map(({points})=>
   Array.from({length:points.length/2},(_,i)=>[504+(points[2*i]/1000-meridian)*.93*plateScale,468+(principal-points[2*i+1]/1000)*plateScale])
  )]));
  for(const s of sites)s.button={style:{}};
  function compose(W,H,faith){
   w=W;h=H;small=w<570||h<520;inset=small?15:33;
   base=Math.max(5.5,Math.min((w-2*inset-16)/28.25,(h-2*inset-9)/29.55));
   pinBase=Math.min(21,Math.max(small?(base<8.2?14:base<10.2?16:17):16,Math.round(11.8+base*.18)));
   within=faith?sites.filter(s=>s.faith===faith):sites;
   layout();
   return {items:composeNames(),landmarks,markers,pinBase,unit:base/plateScale,relativeToPlate,maxT,
    channels:new Map(waterways.map(([name,branches])=>[name,branches.map(channelPoints)]))};
  }
  function checkFrontier(assert){
   // A segment drawn only on the national outline must enter the
   // lettering index just like a shore. Pen lifts mark shared coasts.
   const word={angle:0,a:2,b:2,margin:0,width:1,height:1};
   for(const {points,flags} of segments.get(frontier)){
    for(let i=1;i<flags.length;i++){
     if(flags[i]&1)continue;
     const x=(points[2*i]+points[2*i-2])*.93/2000;
     const y=-(points[2*i+1]+points[2*i-1])/2000;
     assert.equal(lastContact({x,y,dx:0,dy:0},word,100,1000,nameEdges),1000,
      'national boundary missing from lettering index at '+[x,y])
    }
   }
  }
  function villageBesideShore(side){
   // Use open water, away from real towns. A short vertical shore on
   // either side sweeps through the name as the map expands.
   const [,lon,lat]=localTowns[0];
   const [u,v]=conic(lon,lat),x=.93*u+side*.08;
   // A tiny island reaches under the letters in the four cardinal
   // directions at full zoom. A corner clips only the halo.
   const r=.009; // About five pixels at full zoom on the sheet below.
   const shore=borderIndex([{points:side?[x,-v-1,x,-v+1]:
    [x-r,-v,x,-v-r,x+r,-v,x,-v+r,x-r,-v]}]);
   nameEdges.clear();
   for(const [key,runs] of shore)nameEdges.set(key,runs);
   return compose(1000,850).items.find(n=>n.minor)
  }
  function villageBesideRiver(first,road=false){
   nameEdges.clear();
   const [,lon,lat]=localTowns.at(-1);
   const [u,v]=conic(lon,lat),x=.93*u+.12;
   // An eastward name crosses the channel early but clears it before
   // the last zoom levels. At 25× the offset projects to about 59 px,
   // beyond the 48 px occupied by the word and its gap from the dot.
   nameStrokes.splice(0,nameStrokes.length,{points:[x,-v-1,x,-v+1],first});
   roadLines.length=0;
   if(road)roadLines.push([0,[lon+.13,lat-1,lon+.13,lat+1]]);
   roadPaths=null;
   return compose(1000,850).items.find(n=>n.village)
  }
  function neighbours(assert){
   // Two island forts about four kilometres apart. Only the wider
   // sheet has room for both signs, with the names facing outwards.
   landmarks.splice(0,landmarks.length,['Outer',87,12,'fort'],['Inner',86.968,11.978,'fort']);
   const names=(w,h)=>compose(w,h).items.filter(i=>i.feature).map(i=>i.str).sort();
   assert.deepEqual(names(1000,850),['Inner','Outer']);
   assert.deepEqual(names(390,456),['Outer']);
   requestedLandmark=landmarks[1];
   assert.deepEqual(names(390,456),['Inner']);
   assert.deepEqual(names(1000,850),['Inner','Outer']);
   // The narrowest sheet never reaches the usual scale for a wood.
   requestedLandmark=['Wood',87,12,'wood'];
   landmarks.push(requestedLandmark);
   assert.deepEqual(names(200,350),['Wood']);
  }
  return {regions,plan:letteringPlan.concat(smallRegions),compose,villageBesideShore,villageBesideRiver,neighbours,checkFrontier}
 }
const setup=new Function('document','Path2D','localTowns','roadLines=[]','pilgrimageTowns=new Map()',src+'\nreturn ('+fixture+')()');
const doc={querySelector:()=>({getContext:()=>ctx})};
class Path2D{moveTo(){}lineTo(){}closePath(){}}
const {regions,plan,compose,checkFrontier}=setup(doc,Path2D);
checkFrontier(assert);

// Transform each state boundary into the axes of each fitted rectangle.
// Clip every segment against the box, including holes and disconnected parts.
function crosses([x,y],[u,v],w,h){
 let start=0,end=1;
 for(const [a,b,r] of [[x,u,w],[y,v,h]]){
  if(a===b){if(Math.abs(a)>r)return false;continue}
  const t=(-r-a)/(b-a),s=(r-a)/(b-a);
  start=Math.max(start,Math.min(t,s));end=Math.min(end,Math.max(t,s))
 }
 return start<=end
}
function fits(rings,x,y,angle,w,h){
 const c=Math.cos(angle*Math.PI/180),s=Math.sin(angle*Math.PI/180);
 let inside=false;
 for(const ring of rings){
  const pts=ring.map(([u,v])=>[(u-x)*c+(v-y)*s,(v-y)*c-(u-x)*s]);
  for(let i=0;i<pts.length;i++){
   const a=pts[i],b=pts[(i+1)%pts.length];
   if((a[1]>0)!==(b[1]>0)&&a[0]-a[1]*(b[0]-a[0])/(b[1]-a[1])>0)inside=!inside;
   if(crosses(a,b,w/2,h/2))return false
  }
 }
 return inside
}
function nearbyFrame(rings,[x,y,...rest]){
 // Preserve the lettering and angle. Try nearby centres in order of
 // displacement, up to half the frame's depth in the reference drawing.
 const moves=[],limit=rest[2]/2;
 for(let u=-Math.floor(limit);u<=limit;u++)for(let v=-Math.floor(limit);v<=limit;v++)
  if(Math.hypot(u,v)<=limit)moves.push([u,v]);
 moves.sort(([a,b],[c,d])=>a*a+b*b-c*c-d*d);
 for(const [u,v] of moves){
  const frame=[+(x+u).toFixed(2),+(y+v).toFixed(2),...rest];
  if(fits(rings,...frame))return frame
 }
}
let frames=0;
for(const [name,,, ...options] of plan){
 for(const [x,y,angle,w,h,label=name.toUpperCase()] of options){
  assert.equal(label.replaceAll('|',' ').replaceAll('&','AND'),name.toUpperCase());
  const rings=regions.get(name),frame=[x,y,angle,w,h];
  if(!fits(rings,...frame)){
   const alternative=nearbyFrame(rings,frame);
   assert.fail(name+' exceeds outline at '+frame+(alternative?' · nearest fit on unit grid '+alternative:''))
  }
  frames++
 }
}
// A label and each pin move linearly in zoom / optical scale. Test the
// intersection of their x and y overlap intervals, including fractional zoom.
function disjoint(a,b,t,end){
 for(const [axis,delta,r] of [['x','dx','rx'],['y','dy','ry']]){
  const v=a[axis]-b[axis],d=b[delta]-a[delta],extent=a[r]+b[r]-.001;
  if(!v){if(Math.abs(d)>=extent)return true;continue}
  t=Math.max(t,d/v-extent/Math.abs(v));end=Math.min(end,d/v+extent/Math.abs(v))
 }
 return t>=end
}
const {nearest}=require('./map-paths.js');
function checkRiverNames(items,channels,zoom){
 const rivers=items.filter(item=>'startZoom' in item);
 assert(rivers.length,'no river names to check');
 for(const {x,y,dx=0,dy=0,str,fs} of rivers){
  // At the closest scale the name should still hug its own channel.
  // A nearby tributary cannot stand in for it.
  const px=x+dx/zoom,py=y+dy/zoom;
  let distance=Infinity;
  for(const branch of channels.get(str.replace(/^R\. /,''))){
   for(let i=1;i<branch.length;i++){
    const [u,v]=nearest(px,py,...branch[i-1],...branch[i]);
    distance=Math.min(distance,Math.hypot(px-u,py-v)*zoom)
   }
  }
  assert(distance<fs*1.5,str+' drifts '+distance.toFixed(1)+' px from the river at the planned type size')
 }
}

let layouts=0;
for(const [W,H] of [[320,338],[390,456],[412,495],[568,390],[650,768],[705,720],[890,800],[1008,936],[1220,960],[1760,1440]]){
 for(const faith of [null,'H','B','J']){
  em=faith==='J'?.62:.54;
  const {items,landmarks,markers,pinBase,unit,relativeToPlate,maxT,channels}=compose(W,H,faith);
  checkRiverNames(items,channels,maxT);
  // Once the detail is visible the cities must still have different
  // ranks. Check the actual point sizes and symbols in the drawing plan.
  if(W===1008&&!faith){
   const city=items.find(i=>i.str==='JAIPUR'),regional=items.find(i=>i.str==='Ajmer'),town=items.find(i=>i.str==='Pali');
   assert(city.city);
   assert(city.fs>regional.fs&&regional.fs>town.fs);
   assert(city.dot>regional.dot&&regional.dot>town.dot);
   assert(items.some(i=>i.str==='Aravalli Range'&&i.points.length>5));
   assert(items.some(i=>i.str==='Nanda Devi'&&i.peak));
   const details=items.filter(i=>i.feature);
   assert.deepEqual(new Set(details.map(i=>i.feature)),new Set(landmarks.map(p=>p[3])));
   assert(details.some(i=>i.t>1),'all local landmarks arrive on the opening map');
  }
  const states=items.filter(i=>i.local);
  const ap=states.filter(i=>i.str==='ANDHRA PRADESH');
  assert.equal(ap.length,1);
  assert.equal(ap[0].points.map(p=>p[0]).join(''),'ANDHRAPRADESH');
  assert(ap[0].points.every((p,i,ps)=>!i||p[1]>ps[i-1][1]));
  if(W>=890)assert.equal(ap[0].t,1);
  if(W===1008)assert(states.filter(i=>i.t===1).length>=20);
  for(const item of states){
   const [px,py,angle,w,h]=item.frame,[X,Y]=relativeToPlate(px,py);
   const c=Math.cos(angle*Math.PI/180),s=Math.sin(angle*Math.PI/180);
   // The rectangle is convex. Check the anchor and all four corners of
   // every capital at first appearance. They only move inward from there.
   const x=(item.x-X)*c+(item.y-Y)*s,y=(item.y-Y)*c-(item.x-X)*s;
   assert(Math.abs(x)<w*unit/2&&Math.abs(y)<h*unit/2);
   for(const [,dx,dy,r,width] of item.points){
    const C=Math.abs(Math.cos(r-angle*Math.PI/180)),S=Math.abs(Math.sin(r-angle*Math.PI/180));
    assert(Math.abs(x*item.t+dx*c+dy*s)+(width*C+item.fs*S)/2+2.299<w*unit*item.t/2,item.str);
    assert(Math.abs(y*item.t+dy*c-dx*s)+(width*S+item.fs*C)/2+2.299<h*unit*item.t/2,item.str)
   }
   for(const box of item.rects){
    for(const m of markers){
     const pin={x:m.a,y:m.b,dx:m.dx,dy:m.dy,rx:pinBase/2,ry:pinBase/2};
     assert(disjoint(box,pin,item.t,maxT),item.str+' overlaps pin '+m.s.num)
    }
    for(const other of items){
     if(other===item)continue;
     const boxes=other.rects||(other.b?[other.b]:[]);
     for(const b of boxes)assert(disjoint(box,b,Math.max(item.t,other.t),maxT),item.str+' overlaps '+other.str)
    }
   }
  }
  layouts++
 }
}
const villages=[];
setup(doc,Path2D).neighbours(assert);
const {villageBesideShore}=setup(doc,Path2D,villages);
villages.push(['Village',87,12]);
const east=villageBesideShore(1),west=villageBesideShore(-1);
assert(east.dx<0&&west.dx>0,'village name crosses a shore with a clear alternative');
assert.equal(east.t,west.t,'changing side delayed an equally early name');
const island=villageBesideShore(0);
assert(island.dx&&island.dy,'the coast runs through the lettering despite a clear corner');
assert.equal(island.t,east.t,'the island name waited for its halo to clear');
// Earlier records belong to the district tier. Repeat a distant point
// to exercise the village pass without crowding the test channel.
const locals=[];
const {villageBesideRiver}=setup(doc,Path2D,locals);
locals.push(...Array(900).fill(['District',81,15]),['Village',87,12]);
const bank=villageBesideRiver(0),late=villageBesideRiver(25);
assert(bank.dx<0&&late.dx>0,'village ignored when its river comes into view');
assert.equal(bank.t,late.t,'moving away from the river delayed the label');
const besideRoad=villageBesideRiver(25,true);
assert(besideRoad.dx<0,'village placed across the road before the tributary is visible');
assert.equal(besideRoad.t,late.t);
console.log(frames+' frames inside state boundaries, '+layouts+' layouts checked over continuous zoom');

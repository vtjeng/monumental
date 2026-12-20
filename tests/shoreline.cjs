// Test the actual pen paths, including the approximations used during zoom.
const fs=require('node:fs'),assert=require('node:assert/strict');
const read=name=>fs.readFileSync('indonesia/'+name+'.js','utf8');
class Path {
 constructor(base){this.base=base;this.points=[];this.bends=0}
 moveTo(x,y){this.points.push(x,y)}
 lineTo(x,y){this.points.push(x,y)}
 quadraticCurveTo(x,y,u,v){this.bends++;this.points.push(u,v)}
 closePath(){}
 arc(){}
}
const paper=read('manuscript');
const src=[read('monuments'),read('coasts'),paper.slice(0,paper.indexOf('function parchment')),
           paper.slice(paper.indexOf('function wash(')),read('linework')].join('\n');
const {paths,sites,bend,atScale,wash}=new Function('Path2D',src+
  '\nreturn {paths,sites,bend,atScale,wash}')(Path);
const coast=paths[1];
const junction=bend(0,0,-1,0,0,1,true,.0014);
assert.equal(junction.cut,0);
const a=bend(0,0,-1,0,0,1,false,.0014),b=bend(0,0,0,1,-1,0,false,.0014);
assert(a.cut>0&&a.ix===b.ox&&a.oy===b.iy,'opposite banks must agree');

let curves=0,worst=0;
const runs=[];
for(const line of coast){
 const {p,brush,samples}=line;
 const ink=wash(line,4096).ribbon;
 assert.equal(ink.base,p,'the colour wash must share the pen path');
 assert.equal(ink.bends,p.bends);
 curves+=p.bends;
 for(let i=1;i<brush.length;i++){
  const v=brush[i],u=brush[i-1];
  if(v.fixed)assert.equal(v.cut,0);
  // Java, Madura and Bali. Measure remaining straight runs in CSS pixels.
  if(v.x>105.25&&v.x<115.75&&v.y>6&&v.y<9){
   runs.push(5000*Math.hypot(v.ix-u.ox,v.iy-u.oy))
  }
 }
 for(const unit of [8,16,32,64,128]){
  const short=atScale(line,unit).p.points;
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
  }
  assert.equal(j,samples.length-3,'the next piece must start at this endpoint')
 }
}
runs.sort((a,b)=>a-b);
const p95=runs[Math.floor(.95*runs.length)];
assert(curves>10000&&p95<45,'the close-up lost its source bends');
assert(worst<=.150001,'coarse line strays from the sampled bends');
for(const i of [2,3,4,5])assert(paths[i].some(l=>l.p.bends>0),'angular rivers or roads');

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

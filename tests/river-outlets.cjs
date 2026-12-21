// Exercise the same graph check on small drawings and every staged volume.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {checkOutlets,index}=require('./river-graph.js');
const line=(start,...points)=>({start,points});
const land=[0,0,10,0,10,10,0,10,0,0],lake=line(2,2,3,4,3,4,5,2,5,2,3);
function test(rivers,lakes=[],shores=[land]){
 return checkOutlets({rivers,lakes,shores,tolerance:.001})
}
// A tributary ends halfway along the main channel. Reversing a source
// path must not turn a headwater into an unexplained mouth.
const main=line(1,0,2,8,2),branch=line(2,4,2,4,6);
assert.deepEqual(test([main,branch]),[]);
assert.deepEqual(test([branch,line(2,8,2,0,2)]),[]);
assert.equal(test([branch])[0].kind,'isolated');
assert.equal(test([branch,line(3,0,2,8,2)])[0].kind,'early');
assert.equal(test([line(1,4,4,9,9)],[lake])[0].kind,'early');
assert.deepEqual(test([line(2,3,4,9,9)],[lake]),[]);
assert.deepEqual(test([line(2,4,4,9,9)],[lake]),[]);
assert.equal(test([line(2,4.01,4,9,9)],[lake])[0].kind,'isolated');
assert.deepEqual(test([line(1,.0005,4,7,4)]),[]);
// A loop, an inland border or a crossing without a junction is no outlet.
assert.equal(test([line(1,5,5,6,6,7,5,5,5)])[0].kind,'isolated');
assert.equal(test([line(1,5,4,7,4)],[],[[0,0,5,0,5,10,0,10,0,0],[5,0,10,0,10,10,5,10,5,0]])[0].kind,'isolated');
assert.equal(test([main,line(2,4,1,4,3)])[0].kind,'isolated');
// Two reaches can arrive together, despite the receiver being stored last.
assert.deepEqual(test([line(3,4,5,6,5),line(3,4,5,4,2),main]),[]);
assert.equal(test([line(2,4,5,6,5),line(3,4,5,4,2),main])[0].kind,'early');
assert.throws(()=>test([]),/No river/);
assert.throws(()=>test([main],[],[]),/No land/);
console.log('River mouths, tributaries, loops, inland water and reveal order passed');

// Collect the paths from the production decoders, after smoothing,
// omission of unplotted reaches and assignment of reveal scales.
function drawing(volume,{mapData}){
 const read=file=>fs.readFileSync('public/'+volume+'/'+file,'utf8');
 const html=read('index.html');
 if(html.includes('"terrain.js"')){
  // The plate stores projected millidegrees. Use the same horizontal
  // compression as the pen. One pixel at 24× with a 42 px/degree base.
  return new Function('Path2D','document',read(mapData)+'\n'+read('terrain.js')+`
   function lines(path){
    return segments.get(path).map(({points})=>Array.from(points,(v,i)=>(i%2?v:v*.93)/1000))
   }
   return {
    tolerance:.001,
    shores:lines(land),home:lines(frontier),
    lakes:lines(lakes).map(points=>({points,start:0})),
    // A lone survey point with no line segment makes no mark.
    rivers:water.flatMap((path,rank)=>lines(path).map((points,i)=>({
     points,start:rank===3?geometry.fineRiverStarts[i]:0
    }))).filter(line=>line.points.length>=4),
    lonlat(x,y){
     const dx=x-meridian*.93,dy=apex-y;
     return [meridian+Math.atan2(dx,dy)/rad/cone,apex-Math.hypot(dx,dy)]
    }
   }
  `)(class {moveTo(){} lineTo(){}},{})
 }
 if(!html.includes('"linework.js"'))throw Error(volume+': connect this renderer to the river outlet test');
 class Path{
  points=[];
  moveTo(x,y){this.points.push(x,y)}
  lineTo(x,y){this.points.push(x,y)}
  quadraticCurveTo(x,y,u,v){
   const a=this.points.at(-2),b=this.points.at(-1);
   // Four chords keep the error of a .002 degree bend below one
   // pixel at the chart's maximum scale of 5,000 pixels per degree.
   for(let i=1;i<=4;i++){
    const t=i/4,s=1-t;
    this.points.push(s*s*a+2*t*s*x+t*t*u,s*s*b+2*t*s*y+t*t*v)
   }
  }
 }
 const paper=read('manuscript.js');
 const source=[read(mapData),read('river-links.js'),read('river-banks.js'),
  paper.slice(0,paper.indexOf('function parchment')),paper.slice(paper.indexOf('const shorePen=')),read('linework.js')];
 return new Function('Path2D',source.join('\n')+`
  const lines=i=>paths[i].map(({p,start})=>({points:p.points,start}));
  return {
   tolerance:1/5000,
   home:paths[1].map(line=>line.p.points),
   shores:[...paths[0],...paths[1]].map(line=>line.p.points),
   lakes:lines(6),rivers:[...lines(2),...lines(4)],
   lonlat:(x,y)=>[x,-y]
  }
 `)(Path)
}

const current=[],report=['volume,region,group,issue,reveal,strokes,longitude1,latitude1,longitude2,latitude2'];
for(const [volume,config] of Object.entries(require('../tools/volumes.json'))){
 const map=drawing(volume,config),issues=checkOutlets(map);
 // The drawings include adjoining countries. Classify a group as local
 // if it has a point in the country. Check all groups across borders.
 const home=index(map.home.map(points=>({points})),0);
 function domestic({points:q}){
  for(let i=0;i<q.length;i+=2)if(home(q[i],q[i+1]).inside.size%2)return true;
  return false
 }
 const counts={home:{isolated:0,early:0},surroundings:{isolated:0,early:0}};
 const point=(x,y)=>map.lonlat(x,y).map(v=>+v.toFixed(5)).join(',');
 for(const [i,{kind,group,at}] of issues.entries()){
  const region=group.some(domestic)?'home':'surroundings';
  counts[region][kind]++;
  // Match both ends of every stroke, independent of direction and file
  // order. Fixing one gap cannot pay for a break on a different river.
  const ends=group.map(({points:q})=>[point(q[0],q[1]),point(q.at(-2),q.at(-1))].sort().join(' ')).sort();
  const start=at===undefined?'':+at.toFixed(5);
  current.push([volume,kind,start,...ends].filter(x=>x!=='').join(' '));
  for(const pair of ends)report.push([volume,region,i+1,kind,start,group.length,...pair.split(' ')].join(','))
 }
 console.log(volume,map.rivers.length,'river strokes checked',counts)
}

const strict=process.argv.includes('--strict');
const known=fs.readFileSync('tests/known-river-gaps.txt','utf8').split('\n').filter(s=>s&&!s.startsWith('#'));
const remaining=new Set(known),unexpected=[];
for(const gap of current)if(!remaining.delete(gap))unexpected.push(gap);
if(strict||unexpected.length||remaining.size){
 fs.mkdirSync('test-results',{recursive:true});
 fs.writeFileSync('test-results/river-outlets.csv',report.join('\n')+'\n');
 for(const gap of unexpected.slice(0,5))console.error('Unrecognised river gap:',gap);
 if(remaining.size)console.error('Review resolved or changed gaps:',[...remaining][0]);
 console.log('See test-results/river-outlets.csv for each flagged reach.')
}
if(strict&&current.length)throw Error(current.length+' unresolved river outlet checks');
if(unexpected.length||remaining.size)throw Error(unexpected.length+' new and '+remaining.size+' stale river gaps');

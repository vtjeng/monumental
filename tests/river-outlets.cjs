// Exercise the same graph check on small drawings and every staged volume.
const assert=require('node:assert/strict');
const {drawing,index,checkGaps,riverReaches}=require('./map-paths.js');
const {checkOutlets}=require('./river-graph.js');
const line=(start,...points)=>({start,points});
// Two channels can share their ends or part of their route. Only a
// second copy of an entire stroke paints the same river twice.
function checkCopies(rivers){
 const seen=new Set();
 for(const {points} of rivers){
  const forward=points.join(',');
  const reversed=[];
  for(let i=points.length-2;i>=0;i-=2)reversed.push(points[i],points[i+1]);
  const back=reversed.join(',');
  const key=forward<back?forward:back;
  assert(!seen.has(key),'Repeated river stroke at '+points.slice(0,2).join(','));
  seen.add(key)
 }
}
const bend=line(1,0,0,1,1,2,0);
assert.throws(()=>checkCopies([bend,line(3,2,0,1,1,0,0)]),/Repeated river/);
checkCopies([bend,line(1,0,0,1,-1,2,0)]);
// A renderer may split a river at a crossing. A drawing seam is neither
// a junction nor a reason to merge the next independent reach.
const split=[line(1,1,1,5,5),{...line(1,5,5,9,9),continuation:true},line(1,9,9,9,8)];
assert.deepEqual(riverReaches(split),[line(1,1,1,5,5,9,9),split[2]]);
assert.throws(()=>riverReaches([split[0],{...line(1,6,5,9,9),continuation:true}]),/Broken river/);
const land=[0,0,10,0,10,10,0,10,0,0],lake=line(2,2,3,4,3,4,5,2,5,2,3);
function test(rivers,lakes=[],shores=[land]){
 return checkOutlets({rivers,lakes,shores,tolerance:.001})
}
// A tributary ends halfway along the main channel. Reversing a source
// path must not turn a headwater into an unexplained mouth.
const main=line(1,0,2,8,2),branch=line(2,4,2,4,6);
assert.deepEqual(test([main,branch]),[]);
// A collapsed bend can leave invalid coordinates between two valid ends.
assert.throws(()=>test([line(1,0,2,NaN,NaN,8,2)]),/Invalid river stroke/);
assert.deepEqual(test([branch,line(2,8,2,0,2)]),[]);
assert.equal(test([branch])[0].kind,'isolated');
assert.equal(test([branch,line(3,0,2,8,2)])[0].kind,'early');
assert.equal(test([line(1,4,4,9,9)],[lake])[0].kind,'early');
assert.deepEqual(test([line(2,3,4,9,9)],[lake]),[]);
assert.deepEqual(test([line(2,4,4,9,9)],[lake]),[]);
// A mapped island is dry even when the outer lake ring contains the endpoint.
const islet=line(2,3,3.5,3.8,3.5,3.8,4.5,3,4.5,3,3.5);
assert.equal(test([line(2,3.4,4,9,9)],[lake,islet])[0].kind,'isolated');
assert.equal(test([line(2,4.01,4,9,9)],[lake])[0].kind,'isolated');
assert.deepEqual(test([line(1,.0005,4,7,4)]),[]);
// A loop, an inland border or a crossing without a junction is no outlet.
assert.equal(test([line(1,5,5,6,6,7,5,5,5)])[0].kind,'isolated');
assert.equal(test([line(1,5,4,7,4)],[],[[0,0,5,0,5,10,0,10,0,0],[5,0,10,0,10,10,5,10,5,0]])[0].kind,'isolated');
assert.equal(test([main,line(2,4,1,4,3)])[0].kind,'isolated');
// The opening lies between two compass bearings. Closing the same
// wedge with a neighbouring country turns the mouth into a land border.
const notch=[0,0,10,0,10,10,8,10,5,5,6,10,0,10,0,0];
const inlet=line(1,5,2,5,5);
assert.deepEqual(test([inlet],[],[notch]),[]);
// The closing vertex can be the tip of the same inlet.
assert.deepEqual(test([inlet],[],[[...notch.slice(8),...notch.slice(2,10)]]),[]);
assert.equal(test([inlet],[],[notch,[8,10,5,5,6,10,8,10]])[0].kind,'isolated');
// Two reaches can arrive together, despite the receiver being stored last.
assert.deepEqual(test([line(3,4,5,6,5),line(3,4,5,4,2),main]),[]);
assert.equal(test([line(2,4,5,6,5),line(3,4,5,4,2),main])[0].kind,'early');
assert.throws(()=>test([]),/No river/);
assert.throws(()=>test([main],[],[]),/No land/);
console.log('River mouths, tributaries, loops, inland water and reveal order passed');

const current=[],report=['volume,region,group,issue,reveal,strokes,longitude1,latitude1,longitude2,latitude2'];
for(const [volume,config] of Object.entries(require('../tools/volumes.json'))){
 const map=drawing(volume,config);
 if(!map.rivers.length)continue;
 checkCopies(map.rivers);
 const issues=checkOutlets(map);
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

checkGaps('river','test-results/river-outlets.csv',current,report);

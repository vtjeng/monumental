// Inspect each finished outline on its own. Distinct rings can
// share a bank, enclose islands or overlap at a river mouth.
const assert=require('node:assert/strict');
const {drawing,outlines}=require('./map-paths.js');

const {defect}=require('../tools/outline-check.js');

// Two islands touch at their starting point. Only the first is split
// into drawing chunks. Completing that ring must end the first island.
const touching=outlines([[0,0, 2,0, 2,2], [2,2, 0,0], [0,0, -2,0, -2,-2, 0,0]]);
assert.deepEqual(touching.map(o=>o.points),[[0,0, 2,0, 2,2, 0,0],[0,0, -2,0, -2,-2, 0,0]]);

assert.equal(defect([0,0, 4,4, 0,4, 4,0, 0,0]).reason,'crosses itself');
assert.equal(defect([0,0, 0,0]).reason,'encloses no area');
assert.equal(defect([0,0, 4,0, 3,1, 4,0, 4,4, 0,0]).reason,'retraces an edge');
assert(defect([0,0, 4,0, 2,-1, 2,1, 0,0]));
assert(!defect([0,0, 4,0, 4,4, 2,0, 0,4, 0,0]));
assert(!defect([0,0, 4,0, 4,4, 2,.001, 0,4, 0,0]));

for(const [volume,config] of Object.entries(require('../tools/volumes.json'))){
 const {lakes,shores,home,boundaries,simplifications,lonlat}=drawing(volume,config);
 const layers={water:lakes,land:outlines(shores),territory:outlines(home)};
 for(const [name,rings] of Object.entries(boundaries?.()||{}))
  layers[name]=rings.map(points=>({points}));
 let checked=0;
 for(const [name,rings] of Object.entries(layers)){
  for(const {points} of rings){
   const issue=defect(points);
   if(issue)assert.fail(volume+' '+name+' outline '+issue.reason+' near '+lonlat(issue.x,issue.y).join(', '));
   checked++
  }
 }
 // A small island may collapse at overview scale. Its ink should never cross itself.
 for(const {name,tier,points} of simplifications?.()||[]){
  const issue=defect(points,true);
  if(issue)assert.fail(volume+' '+name+' tier '+tier+' crosses near '+lonlat(issue.x,issue.y).join(', '))
 }
 console.log(volume+' checked '+checked+' outlines for crossings, retraced edges and empty fills')
}

// Both volumes must wait out future collisions, even during a clear spell.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {reservations,reveal,labelFade}=new Function(fs.readFileSync('shared/zoom.js','utf8')+
 ';return {reservations,reveal,labelFade}')();
const {reserve,clearFrom}=reservations(1,24);
const box=(x,dx)=>({x,y:0,dx,dy:0,rx:1,ry:1});
// The moving box crosses the first at scales 2–6 and the second at
// 10–14. The second is itself still hidden during the gap at scale 8.
reserve(box(0,4),1);
reserve(box(0,12),9);
const moving=box(1,0);
for(const scale of [1,4,8,12]){
 const start=clearFrom(moving,scale);
 assert(start>=14&&start<14.001,'admitted a temporary gap or delayed a clear label');
}
assert.equal(clearFrom(moving,15),15);
// An overview name that retires before the second crossing fits in the gap.
assert.equal(clearFrom(moving,8,24,9),8);

// A second placement pass can change sides without changing the
// lifetime of a word or taking space already promised to a neighbour.
const grid=reservations(1,24);
const original=box(0,0),replacement=box(0,1);
grid.reserve(original,2,12);
grid.reserve(box(1,0),9);
assert.equal(grid.relocate(original,box(0,10)),false); // Occupied at 9–12.
assert.equal(grid.relocate(original,replacement,()=>false),false);
assert(grid.clearFrom(box(0,-1),2)>2,'a failed ink check lost the original reservation');
assert(grid.relocate(original,replacement)); // Only the old box overlaps.
assert.equal(grid.clearFrom(box(0,-1),2),2);
assert(grid.clearFrom(box(0,2),2)>2);
assert.equal(grid.clearFrom(box(0,2),12),12);

// Check the last admissible name, including an overview label that
// retires earlier. An opening label needs no fade.
for(const width of [.145,.18]){
 const {lastStart,opacity}=labelFade(28,width);
 assert.equal(opacity(1,0),1);
 assert.equal(opacity(lastStart,lastStart),0);
 assert(Math.abs(opacity((lastStart+28)/2,lastStart)-.5)<1e-10);
 assert.equal(opacity(28,lastStart),1);
 assert.equal(opacity(28,2,20),0)
}

// Sample in both directions. A permanent feature only gains ink. An
// overview feature may retire once, and must stay gone thereafter.
for(const end of [20,Infinity]){
 const scales=Array.from({length:241},(_,i)=>i/10);
 const alpha=s=>reveal(s,10,.5,end);
 const ink=scales.map(alpha);
 assert.deepEqual(scales.reverse().map(alpha).reverse(),ink);
 assert.equal(alpha(10),0);
 assert.equal(alpha(15),1);
 assert.equal(alpha(24),end===Infinity?1:0);
 for(let i=1;i<ink.length;i++){
  if(i<=150||end===Infinity)assert(ink[i]>=ink[i-1]);
  else assert(ink[i]<=ink[i-1])
 }
}
console.log('Single zoom ranges and future label collisions passed');

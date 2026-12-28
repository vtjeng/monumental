// Both volumes must wait out future collisions, even during a clear spell.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {reservations,reveal,labelFade,borderIndex,borderContacts,lastContact,exactCopy}=new Function(fs.readFileSync('shared/zoom.js','utf8')+
 ';return {reservations,reveal,labelFade,borderIndex,borderContacts,lastContact,exactCopy}')();

// Half a CSS pixel is an exact translation at double density. A quarter
// would blur the paper, as would a reduced-resolution preview.
const image={width:800,height:600};
assert(exactCopy(image,-5.5+1e-10,-1,400,300,2));
assert(!exactCopy(image,-5.25,-1,400,300,2));
assert(!exactCopy(image,-5,-1.25,400,300,2));
assert(!exactCopy(image,-5,-1,800,600,2));

// A tilted label has a halo too. At 45° its 1.5px margin extends
// just over two pixels beyond the projected letters on each axis.
const tilted={angle:Math.PI/4,width:6,height:2,a:4*Math.SQRT2+2,b:4*Math.SQRT2+2};
for(const side of [-1,1]){
 const anchor={x:0,y:0,dx:side*10,dy:0};
 const shore=borderIndex([{points:[side*1.77,-1,side*1.77,1]}]);
 assert(lastContact(anchor,tilted,10,100,shore)>10);
 // As the chart opens out, the inner edge approaches its anchor.
 const bank=borderIndex([{points:[side*.1,-1,side*.1,1]}]);
 assert.equal(lastContact(anchor,tilted,10,100,bank),100);
}
// A fixed word 10 px right of its anchor meets the more distant line
// first. A search for any contact may stop there. Fitting the word must
// wait for the nearer line to clear too, in either survey order.
const word={width:1,height:1,angle:0,margin:0},anchor={x:0,y:0,dx:10,dy:0};
for(const order of [[.1,.2],[.2,.1]]){
 const grid=borderIndex(order.map(x=>({points:[x,-1,x,1]})));
 assert.equal(borderContacts(anchor,word,30,140,grid).length,4);
 assert.equal(borderContacts(anchor,word,30,140,grid,0,'any').length,2);
 assert.equal(lastContact(anchor,word,30,140,grid),110);
 assert.equal(lastContact(anchor,word,30,100,grid),100);
 assert.equal(lastContact(anchor,word,120,140,grid),0);
}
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

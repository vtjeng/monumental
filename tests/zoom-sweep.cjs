const assert=require('node:assert/strict'),fs=require('node:fs');
const {drawSymbol,reveal}=new Function(fs.readFileSync('shared/zoom.js','utf8')+
 ';return {drawSymbol,reveal}')();
const {zoomSweep:sweep,checkSettlementLabels:checkLabels}=new Function(
 fs.readFileSync('tools/zoom_sweep.js','utf8')+';return {zoomSweep,checkSettlementLabels}')();

// Two towns share a name. One retires before the other appears.
const west='Town at 1,2',east='Town at 3,4';
function towns(z,mark){
 if(z<2)mark(west,Math.min(1,(2-z)*3));
 if(z>3)mark(east,Math.min(.5,(z-3)*2))
}
assert.doesNotThrow(()=>sweep(4,towns));
// A skipped drawing call must count as a disappearance, just like zero ink.
for(const skip of [true,false]){
 assert.throws(()=>sweep(4,(z,mark)=>{
  towns(z,mark);
  if(z>3)mark(west,Math.min(1,(z-3)*3));
  else if(!skip&&z>=2)mark(west,0,z,2*z)
 }),/Town at 1,2.*reappeared/)
}
assert.throws(()=>sweep(4,()=>{}),/no features/);
assert.throws(()=>sweep(4,(z,mark)=>mark(undefined,1)),/Missing feature identity/);
assert.throws(()=>sweep(4,(z,mark)=>{towns(z,mark);towns(z,mark)}),/twice/);
for(const change of ['position','opacity','size','missing','extra']){
 let back=false;
 assert.throws(()=>sweep(4,(z,mark)=>{
  towns(z,mark);
  if(z===4)back=true;
  const changed=back&&z<4;
  if(!changed||change!=='missing')mark('Peak',changed&&change==='opacity'?.2:1,0,changed&&change==='position'?1:0,changed&&change==='size'?3:2);
  if(changed&&change==='extra')mark('River',1)
 }),/reversal/)
}

// A repeatable jump used to pass the round trip. Also exercise omitted
// calls at either end of a fade and a change along only one axis.
for(const show of [z=>z>=2,z=>z<2]){
 assert.throws(()=>sweep(4,(z,mark)=>{if(show(z))mark('Peak',1)}),/Peak.*opacity/)
}
assert.throws(()=>sweep(4,(z,mark)=>mark(west,1,z>=2?2:0,0)),/position/);
assert.throws(()=>sweep(4,(z,mark)=>mark(west,1,0,0,8,z>=2?14:8)),/size/);

// The town stays put. A dot gives way to a larger illustration. Each
// drawing has its own size and fade, but they share one town's ink.
const fade=z=>reveal(z,2,.2);
const ctx={globalAlpha:.8,save(){this.previous=this.globalAlpha},restore(){this.globalAlpha=this.previous}};
function settlement(z,mark,t=fade(z),weight=1-t){
 if(weight)mark.symbol(west,'dot',1,0,0,2,weight);
 if(t)mark.symbol(west,'houses',1,0,0,12,t)
}
// Exercise the actual shared drawing helper as well as the recorder.
const result=sweep(4,(z,mark)=>{
 const t=fade(z);
 function dot(c,place,x,y,r){
  mark.symbol(place,'dot',.8,x,y,r,c.globalAlpha/.8)
 }
 function houses(c,place,x,y,r){
  mark.symbol(place,'houses',.8,x,y,r,c.globalAlpha/.8)
 }
 drawSymbol(ctx,west,0,0,2,dot,1-t);
 drawSymbol(ctx,west,0,0,12,houses,t);
 assert.equal(ctx.globalAlpha,.8);
 assert(mark.hasSymbol(west))
});
assert(result.blendSamples>1);
sweep(4,(z,mark)=>{
 mark.symbol(west,'dot',0,0,0,2);
 assert(!mark.hasSymbol(west),'invisible drawing counted as a visible place');
 towns(z,mark)
});
assert.throws(()=>sweep(4,(z,mark)=>mark.symbol(west,'dot',1,0,0,0)),/invalid symbol/);
assert.throws(()=>sweep(4,(z,mark)=>settlement(z,mark,Number(z>2))),/opacity/);
assert.throws(()=>sweep(4,(z,mark)=>settlement(z,mark,fade(z),1-fade(z-.2))),/weights/);
assert.throws(()=>sweep(4,(z,mark)=>settlement(z,mark,fade(z),1-fade(z+.2))),/weights/);
assert.throws(()=>sweep(4,(z,mark)=>{
 // Two individually smooth drawings with a blank interval between them.
 if(z<2)mark.symbol(west,'dot',Math.min(1,(2-z)*3),0,0,2);
 if(z>3)mark.symbol(west,'houses',Math.min(1,(z-3)*3),0,0,12)
}),/reappeared/);
assert.throws(()=>sweep(4,(z,mark)=>{
 mark.symbol(west,'dot',1,0,0,2,1-fade(z));
 mark.symbol(west,'houses',1,3,0,12,fade(z))
}),/anchor/);
let last=0,reachedEnd=false;
assert.throws(()=>sweep(4,(z,mark)=>{
 if(z===4)reachedEnd=true;
 // This fault only occurs when turning back before reaching full zoom.
 settlement(z,mark,z<last&&!reachedEnd?1:fade(z));
 last=z
}),/reversal/);
console.log('Zoom sweep checks visibility, motion, changes of form and reversal');

// A long name can have a distant centre but sit close to its dot.
// With 12px type, allow up to 8px between the dot and the name.
const label={name:'West',x:0,y:0,r:2,cx:46,cy:0,hw:40,hh:5,em:12};
const other={...label,name:'East',x:96,cx:142};
assert.equal(checkLabels([other,label]).checked,2);
// The same unambiguous gap can suit a different lettering style.
const loose={...label,cx:51};
assert.equal(checkLabels([loose]).widestEm,.75);
assert.equal(checkLabels([loose],.8).checked,1);
assert.equal(checkLabels([{...label,leader:true}]).linked,1);
assert.throws(()=>checkLabels([{...label,cx:41}]),/label gap/);
assert.throws(()=>checkLabels([loose],2/3),/label gap/);
assert.throws(()=>checkLabels([{...label,cx:48,cy:12}],2/3),/label gap/);
assert.throws(()=>checkLabels([label,{...other,x:91,leader:true}]),/West.*East/);
assert.throws(()=>checkLabels([label,{...other,x:92,leader:true}]),/West.*East/);
assert.equal(checkLabels([label,{...other,cx:165,leader:true}]).checked,1);
assert.throws(()=>checkLabels([]),/No settlement/);
assert.throws(()=>checkLabels([{...label,em:0}]),/label gap/);
assert.throws(()=>checkLabels([{...label,cx:41,leader:true}]),/label gap/);
console.log('Settlement label distance and association passed');

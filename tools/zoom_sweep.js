// Draw the same views in both directions. Keep a history per identity,
// including frames in which the renderer made no drawing call at all.
function zoomSweep(limit,draw){
 // Logarithmic steps keep the gap below 3% even near the fitted view.
 const steps=Math.ceil(Math.log(limit)/Math.log(1.03));
 const scales=Array.from({length:steps+1},(_,i)=>limit**(i/steps));
 const history=new Map(),counts=new Uint32Array(scales.length);
 function frame(i,back){
  const z=scales[i],seen=new Set();
  draw(z,(id,alpha,x=0,y=0)=>{
   if(!id)throw Error('Missing feature identity at '+z);
   if(!(alpha>=0&&alpha<=1&&Number.isFinite(x)&&Number.isFinite(y)))
    throw Error(id+' invalid ink at '+z);
   if(!alpha)return;
   if(seen.has(id))throw Error(id+' drawn twice at '+z);
   seen.add(id);
   let record=history.get(id);
   const offset=3*i;
   if(back){
    const ink=record?.ink;
    if(!ink||ink[offset]!==alpha||ink[offset+1]!==x||ink[offset+2]!==y)
     throw Error(id+' changed on reversal at '+z);
    return
   }
   if(!record){
    record={ink:new Float64Array(3*scales.length)};
    history.set(id,record)
   }else if(record.last!==i-1){
    throw Error(id+' reappeared at '+z+' after disappearing at '+scales[record.last+1])
   }
   record.last=i;
   record.ink[offset]=alpha;record.ink[offset+1]=x;record.ink[offset+2]=y
  });
  if(!back)counts[i]=seen.size;
  else if(counts[i]!==seen.size){
   for(const [id,{ink}] of history)if(ink[3*i]&&!seen.has(id))
    throw Error(id+' missing on reversal at '+z)
  }
 }
 for(let i=0;i<=steps;i++)frame(i,false);
 if(!history.size)throw Error('no features drawn during zoom');
 for(let i=steps;i>=0;i--)frame(i,true);
 return {features:history.size,scales:scales.length}
}

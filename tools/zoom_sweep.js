// Draw with unlimited paper. Report positions relative to the projected
// anchor in CSS pixels, so normal camera motion never counts as a jump.
function zoomSweep(limit,draw){
 // The shortest planned fade (the arriving group of pins) spans 8% of
 // zoom. Sample at most 1% apart and allow a quarter of full ink per step.
 const steps=Math.ceil(Math.log(limit)/Math.log(1.01));
 const scales=Array.from({length:steps+1},(_,i)=>limit**(i/steps));
 const maxFade=.25;
 // Store opacity, two offsets and two dimensions for exact reversal.
 const stride=5;
 const history=new Map(),counts=new Uint32Array(scales.length);
 let previous=new Set(),changes=0;
 function frame(i,back){
  const z=scales[i],seen=new Set(),symbols=new Map();
  function jump(id,kind){
   throw Error(id+' abrupt '+kind+' between '+scales[i-1]+' and '+z)
  }
  function mark(id,alpha,x=0,y=0,width=0,height=width){
   if(!id)throw Error('Missing feature identity at '+z);
   if(!(alpha>=0&&alpha<=1&&Number.isFinite(x)&&Number.isFinite(y)&&
        width>=0&&height>=0&&Number.isFinite(width+height)))
    throw Error(id+' invalid ink at '+z);
   if(!alpha)return;
   if(seen.has(id))throw Error(id+' drawn twice at '+z);
   seen.add(id);
   let record=history.get(id);
   if(!record){
    if(back)throw Error(id+' appeared on reversal at '+z);
    // Only retain samples from the first appearance onwards.
    record={first:i,ink:new Float64Array(stride*(scales.length-i))};
    history.set(id,record)
   }
   const {ink,first}=record,k=stride*(i-first),prior=k-stride;
   if(back){
    if(ink[k]!==alpha||ink[k+1]!==x||ink[k+2]!==y||ink[k+3]!==width||ink[k+4]!==height)
     throw Error(id+' changed on reversal at '+z);
    return
   }
   if(first!==i&&record.last!==i-1)
    throw Error(id+' reappeared at '+z+' after disappearing at '+scales[record.last+1]);
   if(i&&Math.abs(alpha-(k?ink[prior]:0))>maxFade)jump(id,'opacity');
   if(k){
    // Allow subpixel motion of leaders and proportional growth of type
    // and symbols, with a small absolute margin for fine lines.
    if(Math.hypot(x-ink[prior+1],y-ink[prior+2])>.5)jump(id,'position');
    if(Math.abs(width-ink[prior+3])>.1+.04*ink[prior+3]||
       Math.abs(height-ink[prior+4])>.1+.04*ink[prior+4])jump(id,'size')
   }
   record.last=i;
   ink[k]=alpha;ink[k+1]=x;ink[k+2]=y;ink[k+3]=width;ink[k+4]=height
  }
  // Each drawing fades independently. Track the underlying place too:
  // two perfectly smooth fades can still leave a gap or double the ink.
  let blending=false;
  mark.hasSymbol=id=>symbols.has(id);
  mark.symbol=(id,form,alpha,x,y,size,weight=1)=>{
   if(!id||!form||!(weight>=0&&weight<=1))throw Error(id+' invalid symbol at '+z);
   if(!weight||alpha===0)return;
   if(!(size>0&&Number.isFinite(size)))throw Error(id+' invalid symbol size at '+z);
   if(Math.hypot(x,y)>.5)throw Error(id+' symbol off anchor at '+z);
   const total=symbols.get(id)||0;
   if(total)blending=true;
   symbols.set(id,total+weight);
   mark('symbol '+id+' / '+form,alpha*weight,x,y,size);
   if(!total)mark('place '+id,alpha,x,y)
  };
  draw(z,mark);
  for(const [id,total] of symbols)if(Math.abs(total-1)>.01)
   throw Error(id+' symbol weights add to '+total+' at '+z);
  if(!back){
   for(const id of previous)if(!seen.has(id)){
    const {ink,first}=history.get(id);
    if(ink[stride*(i-1-first)]>maxFade)jump(id,'opacity')
   }
   previous=seen;counts[i]=seen.size
  }else if(counts[i]!==seen.size){
   for(const [id,{ink,first}] of history)if(ink[stride*(i-first)]&&!seen.has(id))
    throw Error(id+' missing on reversal at '+z)
  }
  return blending
 }
 for(let i=0;i<=steps;i++){
  if(frame(i,false)&&i){
   // Turn around during the handover, while both forms are still on paper.
   frame(i-1,true);frame(i,true);changes++
  }
 }
 if(!history.size)throw Error('no features drawn during zoom');
 for(let i=steps;i>=0;i--)frame(i,true);
 return {features:history.size,scales:scales.length,blendSamples:changes}
}

// Measure from the dot's edge to the nearest edge or corner of the
// unpadded name. Report the widest gap in every style. Only enforce
// a particular distance where the map has a calibrated limit.
function checkSettlementLabels(towns,maxGapEm=Infinity){
 if(!towns.length)throw Error('No settlement names measured');
 const dots=towns.slice().sort((a,b)=>a.x-b.x);
 let radius=0,checked=0,widest=0,widestName;
 for(const dot of dots)radius=Math.max(radius,dot.r);
 for(const [i,t] of dots.entries()){
  const gap=dot=>Math.hypot(Math.max(0,Math.abs(t.cx-dot.x)-t.hw),
                            Math.max(0,Math.abs(t.cy-dot.y)-t.hh))-dot.r;
  const own=gap(t);
  if(!(Number.isFinite(t.em)&&t.em>0&&Number.isFinite(own)&&own>=0))
   throw Error(t.name+' invalid label gap '+own+'px');
  // A leader resolves ambiguity, but its dot can compete with other names.
  if(t.leader)continue;
  if(own>t.em*maxGapEm)
   throw Error(t.name+' label gap '+own.toFixed(2)+'px exceeds '+(t.em*maxGapEm).toFixed(2)+'px');
  checked++;
  if(own/t.em>widest){widest=own/t.em;widestName=t.name}
  // Search only the strip in which another dot could be as close.
  const reach=t.hw+own+radius;
  for(const step of [-1,1])for(let j=i+step;dots[j];j+=step){
   const other=dots[j];
   if(Math.abs(other.x-t.cx)>reach)break;
   if(gap(other)<=own)
    throw Error(t.name+' label is no closer to its own dot than to '+other.name)
  }
 }
 return {checked,linked:dots.length-checked,widestEm:+widest.toFixed(3),widestName}
}

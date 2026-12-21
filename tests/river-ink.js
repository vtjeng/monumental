// Compare darkness against white in the same windows at nearby scales.
// A local surge matters on a plate. A chart also has a calibrated range
// for the median, since rivers can occupy an entire coastal window.
function checkRiverInk(sites,scales,sample,{maxJump,maxPeak=Infinity,tolerance=0,median}){
 if(!sites.length)throw Error('No river sampling locations');
 const history=new Map();
 let jump=0,peak=0;
 for(const scale of scales){
  const values=sites.map(([lon,lat])=>sample(scale,lon,lat));
  if(values.some(v=>!Number.isFinite(v)||v<0))throw Error('Invalid river ink at '+scale);
  peak=Math.max(peak,...values);
  const prior=history.get(scale);
  if(prior&&values.some((v,i)=>Math.abs(v-prior.values[i])>tolerance))
   throw Error('River ink changed on reversal at '+scale);
  const row=median?[median(values,scale)]:values;
  history.set(scale,{values,row});
  for(const [z,old] of history)if(z<scale&&scale<=z*1.2+1e-6){
   for(const [i,value] of row.entries()){
    jump=Math.max(jump,value-old.row[i]);
    if(jump>maxJump)throw Error('River ink rose by '+jump+' points from '+z+' to '+scale+' at '+(median?'median':sites[i]))
   }
  }
 }
 if(!peak||peak>maxPeak)throw Error('River ink peak: '+peak+'%');
 return {peak,jump}
}

// Sample only the river impression in 300 x 240 CSS-pixel windows.
// Measure local increases too. A median can conceal a sudden influx in a delta.
()=>{
 const sites=[
  [77.21,28.61],[81.85,25.43],[82.97,25.32],[85.138,25.594], // Delhi to Patna
  [88.364,22.573],[91.74,26.15],[75.79,26.91],[79.97,23.18],
  [73.86,18.52],[76.46,15.33],[85.88,20.46],[79.13,10.78],[76.27,9.93]
 ];
 const all=strokes??penPaths(),W=300*dpr,H=240*dpr;
 let jump=0,peak=0;
 try{
  strokes=all.filter(line=>line.network==='river');
  strokes.pathsAt=all.pathsAt;
  for(const [lon,lat] of sites){
   const [x,y]=conic(lon,lat),samples=new Map();
   for(const z of [...Array.from({length:91},(_,i)=>1+i/20),6,7,8,9,10,12,14,16,18,20,22,24,3,2,1]){
    const k=base*z;
    rasterInk(W,H,dpr,150-x*k*.93,120+y*k,k,z);
    let alpha=0;
    for(let i=3;i<inkImage.data.length;i+=4)alpha+=inkImage.data[i];
    // Blue ink (12,96,154) over white, weighted by pixel opacity.
    const ink=100*alpha/(255*W*H)*(1-(12+96+154)/765);
    if(samples.has(z)&&samples.get(z)!==ink)throw Error('river ink changed on reversal');
    for(const [prev,v] of samples)if(z>prev&&z<=prev*1.2+1e-6)jump=Math.max(jump,ink-v);
    samples.set(z,ink);
    peak=Math.max(peak,ink)
   }
  }
  if(!peak||jump>.20)throw Error('India river ink change: '+jump+' pp, peak '+peak+'%');
  return {dpr,peak,jump}
 }finally{strokes=all}
}

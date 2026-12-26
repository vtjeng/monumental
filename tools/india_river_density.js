// Sample only the river impression in 300 x 240 CSS-pixel windows.
// Measure local increases too. A median can conceal a sudden influx in a delta.
sites=>{
 const all=strokes??penPaths(),W=300*dpr,H=240*dpr;
 try{
  strokes=all.filter(line=>line.network==='river');
  strokes.pathsAt=all.pathsAt;
  function sample(z,lon,lat){
   const [x,y]=conic(lon,lat),k=base*z;
   rasterInk(W,H,dpr,150-x*k*.93,120+y*k,k,z);
   let alpha=0;
   for(let i=3;i<inkImage.data.length;i+=4)alpha+=inkImage.data[i];
   // Blue ink (12,96,154) over white, weighted by pixel opacity.
   return 100*alpha/(255*W*H)*(1-(12+96+154)/765)
  }
  const scales=[...Array.from({length:91},(_,i)=>1+i/20),6,7,8,9,10,12,14,16,18,20,22,24,26,plateLimit,3,2,1];
  return checkRiverInk(sites,scales,sample,{maxJump:.20})
 }finally{strokes=all}
}

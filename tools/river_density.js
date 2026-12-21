// Measure the actual darkness of the river drawing in fixed 300 × 240 CSS
// pixel windows. Counting paths misses the ink in wide channels and fades.
sites=>{
 const groups=paths.slice(),dpr=canvas.width/w;
 const camera={left:0,top:0,right:300,bottom:240,mx:150,my:120};
 function sample(s,x,y){
  c.fillStyle='white';c.fillRect(0,0,300,240);
  paintLand(Object.assign(camera,{s,x,y}));
  const {data}=c.getImageData(0,0,Math.round(300*dpr),Math.round(240*dpr));
  let total=0;
  for(let i=0;i<data.length;i+=4)total+=765-data[i]-data[i+1]-data[i+2];
  return 400*total/(765*data.length)
 }
 c.save();
 try{
  for(const i of [0,1,3,5])paths[i]=[];
  c.beginPath();c.rect(0,0,300,240);c.clip();
  // The pen blends adjacent widths. Check the median across the survey
  // and cap the darkest individual window. Units are pixels per degree.
  const scales=[24,30,36,50,60,72,85,100,110,120,130,150,165,190,195,215,230,245,255,280,300,330,385,420,500,800,1400,245,120];
  function median(values,s){
   const sorted=values.slice().sort((a,b)=>a-b),i=sorted.length>>1;
   const mid=(sorted[i]+sorted[sorted.length-1-i])/2;
   if(s>=120&&s<=500&&(mid<.65||mid>1.8))throw Error('River coverage at '+s+' px/degree: '+mid);
   return mid
  }
  return checkRiverInk(sites,scales,sample,{maxJump:.35,maxPeak:3.1,tolerance:.01,median})
 }finally{
  c.restore();groups.forEach((g,i)=>paths[i]=g);draw()
 }
}

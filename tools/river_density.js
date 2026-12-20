// Measure the actual darkness of the river drawing in fixed 300 × 240 CSS
// pixel windows. Counting paths misses the ink in wide channels and fades.
()=>{
 const sites=[
  [106.8,-6.6],[107.62,-6.91],[108.5,-6.8],       // Bogor, Bandung, Cirebon
  [110.204,-7.608],[110.36,-7.8],[110.82,-7.57], // Borobudur, Yogyakarta, Solo
  [112.63,-7.98],[115.266,-8.51],[115.18,-8.33]  // Malang, Ubud, Baturiti
 ];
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
 const medians=new Map();
 let jump=0,peak=0;
 c.save();
 try{
  for(const i of [0,1,3,5])paths[i]=[];
  c.beginPath();c.rect(0,0,300,240);c.clip();
  for(const s of [24,30,36,50,60,72,85,100,110,120,130,150,165,190,195,215,230,245,255,280,300,330,385,420,500,800,1400,245,120]){
   const values=sites.map(([x,y])=>sample(s,x,y)).sort((a,b)=>a-b);
   const mid=values[4];
   if(medians.has(s)&&Math.abs(medians.get(s)-mid)>.01)throw Error('river ink changed on reversal');
   medians.set(s,mid);
   for(const [prev,v] of medians)if(s>prev&&s<=prev*1.2)jump=Math.max(jump,mid-v);
   peak=Math.max(peak,values.at(-1));
   if(s>=120&&s<=500&&(mid<.65||mid>1.8))throw Error('river coverage at '+s+' px/degree: '+mid)
  }
  if(jump>.35||peak>3.1)throw Error('river ink surge: '+jump+' pp, peak '+peak+'%');
  return {dpr,peak,jump}
 }finally{
  c.restore();groups.forEach((g,i)=>paths[i]=g);draw()
 }
}

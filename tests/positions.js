// Browser tests and paired benchmarks. A step resolves only when the matching
// linework, lettering and pin transforms have all been submitted.
const seaChart=typeof paintWords==='function';
if(!seaChart&&typeof printNames!=='function')throw Error('Connect this renderer to the browser tests');
window.letteringPending=()=>!seaChart&&words.pending;
window.penStatus=()=>typeof inkReady==='undefined'?'original':inkReady?'worker':inkWorker?'starting':'local';
function clutterArea(g){
 if(seaChart){
  // Water is part of the chart. Omit the frame and fixed furniture.
  const blocks=sheet.fixed.filter(r=>r[4]!==0).map(([left,top,right,bottom])=>({left,top,right,bottom}));
  return {margin:sheet.left,blocks}
 }
 // Keep the original plate benchmark's land sample and camera path.
 return {margin:inset,blocks:mapBlocks(),contains(x,y){
  const u=cx+(x-w/2)/(.93*scale),v=cy-(y-h/2)/scale;
  return g.isPointInPath(frontier,1000*u,1000*v,'evenodd')
 }}
}
function clutterScales(){
 const limit=seaChart?chartLimit/sheet.base:plateLimit;
 const scales=new Set([limit]);
 for(let z=1;z<limit;z*=1.06)scales.add(z);
 // A group of pins can fade in over the last 8% before a shortcut.
 // Sample the transition rather than comparing its two endpoints.
 if(seaChart)for(const {z} of Object.values(sheet.views)){
  for(let i=92;i<=100;i++)if(z*i/100>1&&z*i/100<=limit)scales.add(z*i/100)
 }
 return [...scales].sort((a,b)=>a-b)
}
window.drawAt=(zoom,focus,centred=false)=>new Promise(resolve=>{
 stopMotion();
 const f=centred?1:1-1/zoom;
 if(seaChart){
  const {lon,lat}=focus;
  position(sheet,home.x+(lon-home.x)*f,home.y+(lat-home.y)*f,zoom);
  sheet.layout.extend(sheet.s);
  draw();resolve();return
 }
 // Paired benchmarks keep their historical path across the plate.
 const [x,y]=focus?conic(focus.lon,focus.lat):[centreLon()-3.5,22.45];
 const view={x:centreLon()+(x-centreLon())*f,y:21.45+(y-21.45)*f,z:zoom};
 if(typeof sendView==='undefined'){
  cx=view.x;cy=view.y;level=view.z;draw();resolve();return
 }
 const original=presentView;
 presentView=(target,ink)=>{
  original(target,ink);
  presentView=original;resolve()
 };
 sendView(view)
});

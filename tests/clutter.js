// Mean contrast between neighbouring pixels as a percentage of black to
// white, in overlapping tiles. Inspired by Barvíř & Voženílek, doi:10.3390/ijgi9120705.
function tileContrast(data,w,h,{margin=0,blocks=[],contains=()=>true}={}){
 const grey=new Float32Array(w*h);
 // The finished map is opaque. Measure isolated linework against white.
 for(let i=0,j=0;i<grey.length;i++,j+=4){
  const luma=.2126*data[j]+.7152*data[j+1]+.0722*data[j+2];
  grey[i]=data[j+3]===255?luma:255-(255-luma)*data[j+3]/255
 }
 const samples=[],N=128;
 for(let y=margin;y+N<=h-margin;y+=N/2)for(let x=margin;x+N<=w-margin;x+=N/2){
  if(!contains(x+N/2,y+N/2))continue;
  if(blocks.some(b=>b.left<x+N&&b.right>x&&b.top<y+N&&b.bottom>y))continue;
  let sum=0;
  for(let j=y;j<y+N;j++)for(let i=x;i<x+N;i++){
   const p=j*w+i;
   if(i>x)sum+=Math.abs(grey[p]-grey[p-1]);
   if(j>y)sum+=Math.abs(grey[p]-grey[p-w])
  }
  samples.push(100*sum/(2*N*(N-1)*255))
 }
 if(!samples.length)throw Error('No eligible map tiles');
 samples.sort((a,b)=>a-b);
 return [samples.length,samples.reduce((a,b)=>a+b)/samples.length,samples[Math.floor(.9*samples.length)]]
}

// Composite the map at CSS resolution. Approximate the separate pin layer
// from its displayed size and opacity, including any camera transform.
function clutter(){
 const canvas=document.querySelector('#chart'),box=canvas.getBoundingClientRect();
 const w=canvas.clientWidth,h=canvas.clientHeight;
 const paper=document.createElement('canvas');
 paper.width=w;paper.height=h;
 const g=paper.getContext('2d',{willReadFrequently:true});
 g.drawImage(canvas,0,0,w,h);
 for(const pin of document.querySelectorAll('#markers .pin:not([hidden])')){
  const rect=pin.getBoundingClientRect(),css=getComputedStyle(pin);
  if(!rect.width||css.visibility==='hidden')continue;
  const size=rect.width/pin.offsetWidth,x=rect.left-box.left+rect.width/2,y=rect.top-box.top+rect.height/2;
  g.globalAlpha=Number(css.opacity);
  g.lineWidth=parseFloat(css.borderTopWidth)*size;
  g.beginPath();g.arc(x,y,(rect.width-g.lineWidth)/2,0,2*Math.PI);
  g.fillStyle=css.backgroundColor;g.fill();
  g.strokeStyle=css.borderColor;g.stroke();
  g.fillStyle=css.color;g.textAlign='center';g.textBaseline='middle';
  g.font=css.fontWeight+' '+parseFloat(css.fontSize)*size+'px '+css.fontFamily;
  g.fillText(pin.dataset.rank,x,y)
 }
 return tileContrast(g.getImageData(0,0,w,h).data,w,h,clutterArea(g))
}

// Limits are changes in percentage points. A relative change is unstable
// in a nearly blank tile, for example when an island enters open water.
// The largest measured steps on the two opening routes were about
// 0.7 and 1 point. Leave headroom for differences in font rendering.
function checkClutter(previous,current){
 for(const [key,index,limit] of [['mean',1,1],['p90',2,1.5]]){
  const value=current[index];
  if(!Number.isFinite(value)||value<=0)throw Error('Invalid '+key+' contrast: '+value);
  if(previous&&value-previous[index]>limit)
   throw Error(key+' contrast rose from '+previous[index]+' to '+value+' (limit +'+limit+')')
 }
}

// Start with a cluster and an isolated monument, then cover the largest
// gaps between sample locations. Use the fourth neighbour so a single
// pair of adjoining monuments does not count as a crowded district.
function closeUps(places){
 const distance=(a,b)=>Math.hypot((a.lon-b.lon)*Math.cos((a.lat+b.lat)*Math.PI/360),a.lat-b.lat);
 const radius=new Map(places.map(a=>[a,places.map(b=>distance(a,b)).sort((a,b)=>a-b)[4]]));
 const ordered=places.slice().sort((a,b)=>radius.get(a)-radius.get(b));
 const chosen=[ordered.shift(),ordered.pop()];
 while(chosen.length<5){
  const gap=a=>Math.min(...chosen.map(b=>distance(a,b)));
  ordered.sort((a,b)=>gap(a)-gap(b));
  chosen.push(ordered.pop())
 }
 return chosen
}

async function checkMapClutter(){
 const scales=clutterScales(),areas=closeUps(sites);
 let meanRise=0,p90Rise=0;
 async function sweep(focus,steps,centred){
  for(const back of [false,true]){
   const samples=[];
   for(const z of back?steps.slice().reverse():steps){
    await drawAt(z,focus,centred);
    try{samples.push(clutter())}
    catch(e){throw Error('Monument '+focus.num+' at '+z+'×: '+e.message)}
   }
   // Compare the closer view with the wider one on both passes.
   if(back)samples.reverse();
   for(const [i,sample] of samples.entries()){
    const previous=samples[i-1];
    try{checkClutter(previous,sample)}
    catch(e){throw Error('Monument '+focus.num+' zoom '+(back?'out':'in')+' at '+steps[i]+'×: '+e.message)}
    if(previous){
     meanRise=Math.max(meanRise,sample[1]-previous[1]);
     p90Rise=Math.max(p90Rise,sample[2]-previous[2])
    }
   }
  }
 }
 await sweep(sites[0],scales,false);
 // Short runs around three levels of detail. Do not count a jump across
 // unsampled scales or a change of location as a change in density.
 const limit=scales.at(-1);
 for(const site of areas)for(const power of [.5,.75,1]){
  const steps=[3,2,1,0].map(i=>limit**power/1.06**i);
  await sweep(site,steps,true)
 }
 await drawAt(1,sites[0]);
 return {scales:scales.length,closeUps:areas.map(s=>s.num),meanRise,p90Rise}
}

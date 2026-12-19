// Copy with perf.html into a local static preview. Use identical input steps
// for comparisons. Frame intervals include composition and host scheduling.
const frame=document.querySelector('iframe'),out=document.querySelector('pre');
const win=frame.contentWindow,get=q=>frame.contentDocument.querySelector(q);
const nextFrame=()=>new Promise(r=>requestAnimationFrame(r));
const log=s=>out.textContent+=s+'\n';
const quantile=(obs,p)=>obs.slice().sort((a,b)=>a-b)[Math.floor(p*obs.length)]?.toFixed(2);
async function run(){
 const timings={};
 for(const name of ['draw','drawLand','linework','grid','printNames','movePins','scaleBar','mapBlocks','syncEdges']){
  const f=win[name];if(!f)continue;
  const samples=timings[name]=[];
  win[name]=function(...args){
   const start=performance.now();
   const result=f.apply(this,args);
   samples.push(performance.now()-start);return result
  }
 }
 for(const [width,height] of [[1280,840],[390,844]]){
  frame.width=width;frame.height=height;
  await nextFrame();await nextFrame();
  get('#home').click();
  while(!get('#minus').disabled)await nextFrame();
  await nextFrame();
  const map=get('#map'),box=map.getBoundingClientRect();
  const zoom=deltaY=>map.dispatchEvent(new win.WheelEvent('wheel',{deltaY,clientX:box.x+box.width*.4,clientY:box.y+box.height*.53,cancelable:true}));
  const scroll=q=>i=>{get(q).scrollTop=i*35};
  log(width+'×'+height+'   median / p90 ms');
  async function measure(name,fn,n=24){
   const intervals=[];
   for(const a of Object.values(timings))a.length=0;
   let prev=await nextFrame();
   for(let i=0;i<n;i++){
    fn(i);const now=await nextFrame();intervals.push(now-prev);prev=now
   }
   log(' '+name+' interval '+quantile(intervals,.5)+' / '+quantile(intervals,.9));
   for(const [k,a] of Object.entries(timings))if(a.length&&quantile(a,.9)>=.1)
    log('  '+k+' '+quantile(a,.5)+' / '+quantile(a,.9)+' ('+a.length+')')
  }
  await measure('index',scroll('#list'),16);
  get('.row').click();
  await measure('notes',scroll('.page'),16);
  get('#back').click();
  await measure('wheel',()=>zoom(-28));
  await measure('close',()=>zoom(-34));
  await measure('out',()=>zoom(54));
 }
 log('Done')
}
frame.onload=async()=>{
 while(!get('#map[data-ready]'))await nextFrame();
 out.textContent='';
 run().catch(e=>log(e.stack))
};

// Compare identical views in short alternating groups. This balances
// warm-up and changes in browser load between the baseline and candidate.
const pane=document.querySelector('iframe'),pre=document.querySelector('pre');
const log=s=>pre.textContent+=s+'\n';
const raf=()=>new Promise(resolve=>requestAnimationFrame(resolve));
function stats(samples){
 const arr=samples.slice().sort((a,b)=>a-b);
 return [.5,.9].map(p=>arr[Math.floor(arr.length*p)].toFixed(1)).join('/');
}
async function setup(element,build,width,height){
 element.width=width;element.height=height;
 await new Promise(resolve=>{element.onload=resolve;element.src=build+'/measure.html'});
 const page=element.contentWindow;
 while(!page.document.querySelector('#map[data-ready]')||page.penStatus()==='starting'||page.letteringPending())await raf();
 const samples={total:[],draw:[],printNames:[],grid:[]};
 for(const name of ['draw','printNames','grid']){
  const fun=page[name];
  page[name]=function(...args){
   const start=performance.now();fun(...args);
   samples[name].push(performance.now()-start)
  }
 }
 return {page,samples,build}
}
function comparison(){
 pre.textContent='';
 const other=pane.cloneNode(false);pane.after(other);
 for(const el of [pane,other])el.style.cssText='position:absolute;left:0;top:0';
 pre.style.zIndex=1;
 return other
}
async function main(){
 const other=comparison();
 for(const [width,height] of [[1280,840],[390,844]]){
  const pair=await Promise.all([setup(pane,'baseline',width,height),setup(other,'.',width,height)]);
  const sequence=[...Array.from({length:20},(_,i)=>1.04**(i+1)),...Array.from({length:20},(_,i)=>2.2*1.095**(i+1))];
  log(width+'  median/p90 total, draw, labels, grid (ms)');
  for(const positions of [sequence,sequence.slice().reverse()]){
   for(const {samples} of pair)for(const a of Object.values(samples))a.length=0;
   for(let i=0;i<positions.length;i+=5){
    for(const {page,samples} of (i%10?[pair[1],pair[0]]:pair)){
     for(const zoom of positions.slice(i,i+5)){
      const start=performance.now();
      await page.drawAt(zoom);
      samples.total.push(performance.now()-start)
     }
    }
    await raf()
   }
   for(const {build,page,samples} of pair){
    log((build==='.'?'new':'old')+' '+page.penStatus()+' '+Object.values(samples).map(stats).join('  '))
   }
  }
 }
 log('Done')
}
async function compareDensity(){
 const other=comparison();
 const spikes=[];
 for(const [width,height] of [[1280,840],[390,844]]){
  const pair=await Promise.all([setup(pane,'baseline',width,height),setup(other,'.',width,height)]);
  // Atlas-specific regression limits, not perceptual constants. Allow
  // for subpixel rendering, different fonts and tiles entering the sample.
  let last=Infinity,tail=Infinity;
  log(width+'  zoom tiles   mean old/new   p90 old/new');
  for(const z of [1,1.15,1.35,1.55,1.8,2,2.2,2.4,2.6,2.8,3.2,3.6,4,4.8,6,8,12,16,20,24]){
   const [[n,m,p],[count,mean,p90]]=await Promise.all(pair.map(async({page})=>{
    await page.drawAt(z);
    return page.clutter()
   }));
   if(n!==count)throw Error('Inconsistent sample');
   if(mean>last*1.03||p90>tail*1.08)spikes.push(width+' at '+z+'×');
   last=mean;tail=p90;
   log([z,n,...[m,mean,p,p90].map(v=>v.toFixed(2))].join('  '))
  }
 }
 if(spikes.length)throw Error('Contrast increased too quickly at '+spikes.join(', '));
 log('Done')
}
const density=new URLSearchParams(location.search).has('clutter');
(density?compareDensity():main()).catch(e=>log(e.stack))

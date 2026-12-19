// Compare the two printed maps at identical positions. No readbacks on the
// public page. Inspired by Barvíř & Voženílek, doi:10.3390/ijgi9120705.
// The input is the final, composited map at CSS resolution, after all ink,
// lettering and opacity changes. Approximate the separate DOM pin layer.
function clutter(){
 const paper=document.createElement('canvas');
 paper.width=w;paper.height=h;
 const g=paper.getContext('2d',{willReadFrequently:true});
 g.drawImage(canvas,0,0,w,h);
 for(const {s,X,Y} of markers){
  if(s.button.hidden)continue;
  const css=getComputedStyle(s.button);
  g.beginPath();g.arc(X,Y,(pinSize-ratio)/2,0,2*Math.PI);
  g.fillStyle=css.backgroundColor;g.fill();
  g.lineWidth=ratio;g.strokeStyle=css.borderColor;g.stroke();
  g.fillStyle=css.color;g.textAlign='center';g.textBaseline='middle';
  g.font='600 '+parseFloat(css.fontSize)*ratio+'px Source';
  g.fillText(s.num,X,Y)
 }
 const data=g.getImageData(0,0,w,h).data,grey=new Float32Array(w*h);
 for(let i=0,j=0;i<grey.length;i++,j+=4)grey[i]=.2126*data[j]+.7152*data[j+1]+.0722*data[j+2];
 // Sample local contrast in overlapping tiles centred inside India. Exclude
 // the page border and controls, which stay fixed as the map moves.
 const samples=[],N=128,blocks=mapBlocks();
 for(let y=inset;y+N<=h-inset;y+=N/2)for(let x=inset;x+N<=w-inset;x+=N/2){
  const u=cx+(x+N/2-w/2)/(.93*scale),v=cy-(y+N/2-h/2)/scale;
  if(!g.isPointInPath(frontier,1000*u,1000*v,'evenodd'))continue;
  if(blocks.some(b=>b.left<x+N&&b.right>x&&b.top<y+N&&b.bottom>y))continue;
  let sum=0;
  for(let j=y;j<y+N;j++)for(let i=x;i<x+N;i++){
   const p=j*w+i;
   if(i>x)sum+=Math.abs(grey[p]-grey[p-1]);
   if(j>y)sum+=Math.abs(grey[p]-grey[p-w])
  }
  samples.push(100*sum/(2*N*(N-1)*255))
 }
 if(!samples.length)throw Error('No land tiles');
 samples.sort((a,b)=>a-b);
 return [samples.length,samples.reduce((a,b)=>a+b)/samples.length,samples[Math.floor(.9*samples.length)]]
}

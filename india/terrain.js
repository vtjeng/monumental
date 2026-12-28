'use strict';
// Equidistant conic on a sphere. Distances in the drawing plane are in degrees
// of meridional arc. Normalise easting for the pan and zoom coordinate system.
const rad=Math.PI/180, meridian=82.15;
const cone=(Math.cos(12*rad)-Math.cos(32*rad))/(20*rad);
const apex=12+Math.cos(12*rad)/(cone*rad);
function conic(lon,lat){
 const azimuth=(lon-meridian)*rad*cone,r=apex-lat;
 return [meridian+r*Math.sin(azimuth)/.93,apex-r*Math.cos(azimuth)];
}
// Rings are delta-coded in ten-thousandths of a degree. The fills use
// whole rings. Each nibble packs a pen lift and the first visible scale.
const penOnly=typeof document==='undefined'&&!!globalThis.penOnly;
const needsLines=penOnly||typeof document!=='undefined';
const segments=new WeakMap();
function platePath(data,fill=true){
 const bytes=atob(data),path=new Path2D(),parts=[];
 let i=0;
 function read(){
  let b,n=0,shift=0;
  do{b=bytes.charCodeAt(i++);n|=(b&127)<<shift;shift+=7}while(b&128);
  return n
 }
 const signed=n=>(n>>>1)^-(n&1);
 while(i<bytes.length){
  const n=read(),points=new Float32Array(n*2),flags=new Uint8Array(n);
  const start=i;i+=Math.ceil(n/2);
  let lon=0,lat=0;
  for(let j=0;j<n;j++){
   if(needsLines)flags[j]=(bytes.charCodeAt(start+(j>>1))>>((j&1)*4))&15;
   lon+=signed(read());lat+=signed(read());
   const [u,v]=conic(lon/10000,lat/10000);
   points[j*2]=1000*u;points[j*2+1]=1000*v;
   if(!fill||penOnly)continue;
   if(j)path.lineTo(points[j*2],points[j*2+1]);
   else path.moveTo(points[0],points[1])
  }
  // Closed rings already repeat their first vertex. The fill and clip
  // operations also close open contours without scanning the path here.
  if(needsLines)parts.push({points,flags})
 }
 segments.set(path,parts);
 return path
}
const roadStarts=[1.95,2.4,3.15],railStarts=[0,1.25,2.25,3.65];
let land,frontier,adjacent,outlines,lakes,water,rails,shade;
function tracePlate(){
 land=platePath(geometry.coast);
 frontier=platePath(geometry.india);
 adjacent=needsLines?platePath(geometry.countries,false):null;
 outlines=Object.entries(geometry.states).map(([name,p])=>[name,platePath(p)]);
 lakes=platePath(geometry.lakePath);
 water=needsLines?geometry.rivers.map(p=>platePath(p,false)):[];
 rails=needsLines?geometry.railPaths.map(p=>platePath(p,false)):[];
 const colors=['#f2c8b9','#ffedb2','#d9e6ce','#f6d5b9','#e5d1ce'];
 const tints=[1,0,1,3,1,2,3,0,2,0,2,1,0,1,3,0,1,3,1,0,0,0,0,2,1,2,0,0,1,2,1,2,1,3,2,4];
 shade=Object.fromEntries(outlines.map(([n],i)=>[n,colors[tints[i]]]))
}
// The page waits for the index. Workers and offline tools can start now.
if(typeof window==='undefined')tracePlate();

// A block as wide as the wash can only tint itself and its eight
// neighbours. Join adjacent blocks into runs along each scan line so
// the distance passes can skip blank paper without seams at the joins.
function washRuns(alpha,W,H,reach,distance){
 const size=Math.ceil(reach),columns=Math.ceil(W/size)+2;
 const used=new Uint8Array((Math.ceil(H/size)+2)*columns);
 distance.fill(999);
 for(let y=0,j=0;y<H;y++){
  const row=(1+Math.floor(y/size))*columns+1;
  for(let x=0;x<W;x++,j++){
   if(alpha[j*4+3]<=72)continue;
   distance[j]=0;
   const block=row+Math.floor(x/size);
   for(let i=block-columns;i<=block+columns;i+=columns)used[i-1]=used[i]=used[i+1]=1
  }
 }
 const runs=[];
 for(let y=0;y<H;y++){
  let i=(1+Math.floor(y/size))*columns+1;
  for(let x=0;x<W;){
   if(!used[i]){i++;x+=size;continue}
   const a=x;
   while(x<W&&used[i]){i++;x+=size}
   // Only interior columns have neighbours on both sides.
   runs.push({left:y*W+a,right:y*W+Math.min(W,x),
              start:y*W+Math.max(1,a),end:y*W+Math.min(W-1,x)})
  }
 }
 return runs
}
// Washes are indexed by distance on the projected plate. The same two
// continuous gradients are sampled at all resolutions and camera positions.
function washField(x,y,width,height,rate,layers){
 const W=width*rate,H=height*rate;
 const paper=typeof OffscreenCanvas==='function'?new OffscreenCanvas(W,H):document.createElement('canvas');
 paper.width=W;paper.height=H;
 const ctx=paper.getContext('2d',{willReadFrequently:true});
 ctx.setTransform(rate*.00093,0,0,-rate*.001,-x*rate,y*rate);
 ctx.lineWidth=1100/rate;ctx.lineCap='round';ctx.lineJoin='round';
 const tint=ctx.createImageData(W,H),rgba=tint.data;
 const distance=new Float32Array(W*H);
 for(const [paths,colour,opacity,radius] of layers){
  ctx.save();ctx.resetTransform();ctx.clearRect(0,0,W,H);ctx.restore();
  for(const path of paths)ctx.stroke(path);
  const alpha=ctx.getImageData(0,0,W,H).data;
  // Distance to the nearest inked pixel, including diagonal neighbours.
  const sigma=radius*rate;
  const runs=washRuns(alpha,W,H,3.5*sigma,distance);
  for(const {start,end} of runs){
   if(start<W)continue;
   for(let j=start;j<end;j++){
    distance[j]=Math.min(distance[j],1+Math.min(distance[j-1],distance[j-W]),Math.SQRT2+Math.min(distance[j-W-1],distance[j-W+1]))
   }
  }
  for(let i=runs.length-1;i>=0;i--){
   const {start,end}=runs[i];
   if(start>=distance.length-W)continue;
   for(let j=end-1;j>=start;j--){
    distance[j]=Math.min(distance[j],1+Math.min(distance[j+1],distance[j+W]),Math.SQRT2+Math.min(distance[j+W+1],distance[j+W-1]))
   }
  }
  for(const {left,right} of runs)for(let i=left;i<right;i++){
   const d=distance[i]/sigma;if(d>3.5)continue;
   const a=opacity*Math.exp(-d*d/2),j=i*4;
   const b=rgba[j+3]/255*(1-a),s=a+b;
   for(let k=0;k<3;k++)rgba[j+k]=(colour[k]*a+rgba[j+k]*b)/s;
   rgba[j+3]=255*s
  }
 }
 ctx.putImageData(tint,0,0);
 return c=>{
  c.save();c.scale(1000/.93,-1000);
  c.drawImage(paper,x,-y,width,height);
  c.restore()
 }
}
let seaTint,landTint;
function prepareWashes(){
 if(!seaTint){
  seaTint=washField(38,55,78,63,16,[[[land],[57,141,165],.315,.55]]);
  landTint=washField(60,40,34,37,50,[
   [outlines.map(o=>o[1]),[187,67,28],.255,.048],
   [[frontier],[211,58,16],.54,.073]
  ])
 }
}
function landInk(c,{w,h,px,py,cx,cy,W,H,width,height,scale},preview=false){
 if(!preview)prepareWashes();
 c.setTransform(W/width,0,0,H/height,0,0);c.translate(px,py);
 c.fillStyle='#edf2ee';c.fillRect(-px,-py,w+px*2,h+py*2);
 c.save();
 c.translate(w/2-cx*scale*.93,h/2+cy*scale);c.scale(scale*.00093,-scale*.001);
 if(!preview)seaTint(c);
 c.fillStyle='#faf8f0';c.fill(land,'evenodd');
 c.fillStyle='#f3dfc4';c.fill(frontier,'evenodd');
 for(let [n,p] of outlines){c.fillStyle=shade[n];c.fill(p,'evenodd')}
 if(!preview){
  c.save();c.clip(frontier,'evenodd');landTint(c);c.restore();
  if(typeof reliefInk==='function')reliefInk(c,cx,cy,scale,width,height);
 }
 c.fillStyle='#a4cbd1';c.fill(lakes,'evenodd');
 c.restore()
}
// An ink pass over the washes. Project the lines once, then rasterise only
// the visible segments. Re-stroking every full path for every frame was
// expensive and scaling last frame's strokes made the lines change weight.
let strokes,inkPaper,inkImage,inkPixels;
// Store the first useful scale for each bend. Adjacent resolutions are
// nested, share endpoints, and differ by less than a quarter CSS pixel.
// The full projected path is kept intact for fills and close zooms.
const penScales=[...geometry.scales,Infinity];
const littleEndian=new Uint8Array(new Uint32Array([1]).buffer)[0]===1;
const colourMask=littleEndian?0xffffff:0xffffff00;
const riverInk=[12,96,154];
// Open each tier over a doubling of scale. Smaller maps need more zoom
// to reach the same spacing on paper. Keep this independent of pan and DPR.
const detailScale=(z,k)=>Math.min(z,k/18);
function detailOpacity(z,start,duration=start){
 if(!start)return 1;
 const t=Math.max(0,Math.min(1,(z-start)/duration));
 return t*t*(3-2*t)
}
// Resizes need a local pen pass even when a worker draws the opening sheet.
// Build it in short idle slices. A draw with no deadline finishes the same
// iterator synchronously, including any partially processed river or border.
let penJob;
function penPaths(deadline){
 if(strokes)return strokes;
 penJob??=preparePenPaths();
 const end=deadline&&performance.now()+3;
 while(!deadline||deadline.timeRemaining()>1&&performance.now()<end){
  const next=penJob.next();
  if(next.done){
   penJob=null;
   strokes=next.value;
   return strokes
  }
 }
 requestIdleCallback(penPaths)
}
function* preparePenPaths(){
 const result=[];
 const pathsAt=geometry.counts.map(n=>new Float32Array(2*n));
 const used=new Uint32Array(penScales.length);
 function* pen(paths,r,g,b,alpha,width,revealAt=0,network=''){
  for(const path of paths){
   let course=0;
   for(const {points,flags} of segments.get(path)){
    // All the chunks of a single reach take the same impression.
    const startZoom=Array.isArray(revealAt)?revealAt[course++]:revealAt;
    let start=0;
    for(let j=1;j<=flags.length;j++){
     const end=j===flags.length||flags[j]&1;
     if(!end&&j-start<48)continue;
     const last=end?j-1:j;
     if(start<last){
      const offsets=result.length?result[result.length-1].limit:new Uint32Array(used.length);
      let left=Infinity,right=-Infinity,bottom=Infinity,top=-Infinity;
      for(let k=start;k<=last;k++){
       const x=points[2*k],y=points[2*k+1];
       for(let i=flags[k]>>1;i<penScales.length;i++){
        const p=pathsAt[i],pos=used[i];
        p[pos]=x;p[pos+1]=y;used[i]+=2
       }
       left=Math.min(left,x);right=Math.max(right,x);
       bottom=Math.min(bottom,y);top=Math.max(top,y)
      }
      const colour=littleEndian?r|(g<<8)|(b<<16):(r<<24)|(g<<16)|(b<<8);
      result.push({offsets,limit:used.slice(),left,right,bottom,top,colour,alpha,width,startZoom,network});
      if(result.length%64===0)yield
     }
     start=j
    }
   }
   segments.delete(path)
  }
 }
 // The coastline takes precedence over any coincident administrative edge.
 yield* pen([land],21,40,49,255,1);
 yield* pen([frontier],146,41,21,255,1.15);
 yield* pen(outlines.map(o=>o[1]),128,59,38,227,.85);
 yield* pen([adjacent],54,56,52,255,.78);
 for(const [i,p] of water.entries())yield* pen([p],...riverInk,[235,228,180,161][i],[1.15,.95,.73,.58][i],i===3?geometry.fineRiverStarts:0,'river');
 yield* pen([lakes],34,79,105,225,.61);
 for(const [i,p] of rails.entries())yield* pen([p],23,25,29,[180,154,130,112][i],[1.04,.86,.72,.63][i],railStarts[i],'rail');
 result.pathsAt=pathsAt;
 return result
}
function ruleLines(data,W,H,ox,oy,sx,sy,px,layer,p,tier,alpha,overlaps){
 const {colour,width}=layer,R=.5+.5*px*width;
 const xCap=W-1,yCap=H-1;
 for(let i=layer.offsets[tier],stop=layer.limit[tier]-2;i<stop;i+=2){
  let a=ox+sx*p[i],c=ox+sx*p[i+2];
  if(a < -R&&c < -R||a > xCap+R&&c > xCap+R)continue;
  let d=oy+sy*p[i+1],e=oy+sy*p[i+3];
  if(d < -R&&e < -R||d > yCap+R&&e > yCap+R)continue;
  // Iterate along the longer axis. Only the narrow strip within the pen
  // radius needs a distance calculation. The end caps are semicircular.
  const flip=Math.abs(d-e)>Math.abs(a-c);
  if(flip){let z=a;a=d;d=z;z=c;c=e;e=z}
  if(a>c){let z=a;a=c;c=z;z=d;d=e;e=z}
  if(c===a)continue;
  const dx=c-a,dy=e-d,m=dy/dx,inv=1/Math.sqrt(1+m*m);
  const end=dx*dx+dy*dy,yRange=R/inv;
  const first=Math.max(0,Math.ceil(a-R)),last=Math.min(flip?yCap:xCap,Math.floor(c+R));
  for(let u=first;u<=last;u++){
   const centre=d+(u-a)*m;
   const lo=Math.max(0,Math.ceil(centre-yRange)),hi=Math.min(flip?xCap:yCap,Math.floor(centre+yRange));
   for(let v=lo;v<=hi;v++){
    const j=flip?u*W+v:v*W+u;
    const old=littleEndian?data[j]>>>24:data[j]&255;
    const shared=overlaps&&old&&(data[j]&colourMask)!==colour;
    if(old>=alpha&&!shared)continue;
    // Only pixels near a segment end need the round-cap distance.
    let dist=Math.abs(v-centre)*inv;
    if(u<a+R||u>c-R){
     const pos=(u-a)*dx+(v-d)*dy;
     if(pos<0)dist=Math.sqrt((u-a)**2+(v-d)**2);
     else if(pos>end)dist=Math.sqrt((u-c)**2+(v-e)**2)
    }
    const A=Math.min(1,R-dist)*alpha;
    if(A>old)data[j]=colour|((A+.5)<<(littleEndian?24:0));
    else if(shared&&A>0)overlaps.set(j,Math.max(A,overlaps.get(j)||0))
   }
  }
 }
}
// A river often defines a border. Keep the stronger stroke's opacity
// but let the river colour show through. Use the greatest coverage
// only once, even at bends where several segment ends meet.
function riverBorders(pixels,overlaps){
 for(const [j,amount] of overlaps){
  // Favour blue at the centre while leaving the border at the margins.
  const i=4*j,t=1-(1-amount/pixels[i+3])**2;
  for(let k=0;k<3;k++)pixels[i+k]+=(riverInk[k]-pixels[i+k])*t
 }
 overlaps.clear()
}
function rasterInk(W,H,px,x,y,k,z){
 if(!strokes)strokes=penPaths();
 if(!inkImage||inkImage.width!==W||inkImage.height!==H){
  if(penOnly)inkImage=new ImageData(W,H);
  else{
   inkPaper=document.createElement('canvas');inkPaper.width=W;inkPaper.height=H;
   inkImage=inkPaper.getContext('2d',{willReadFrequently:true}).createImageData(W,H)
  }
  inkPixels=new Uint32Array(inkImage.data.buffer)
 }
 inkPixels.fill(0);
 const tier=penScales.findIndex(max=>k<=max),p=strokes.pathsAt[tier];
 const sx=k*.00093,sy=k*.001;
 const left=(-3-x)/sx,right=(W/px+3-x)/sx,bottom=(y-H/px-3)/sy,top=(y+3)/sy;
 const detail=detailScale(z,k);
 // Ease the extra blue ink in over a wider interval than rail ink.
 // The opening and close-up impressions keep their original weights.
 const weights={'':1,rail:.55+.45*detailOpacity(z,1.32),river:.55+.45*detailOpacity(z,1.05,2.5)};
 const overlaps=new Map();
 for(const layer of strokes){
  if(layer.left>right||layer.right<left||layer.bottom>top||layer.top<bottom)continue;
  const river=layer.network==='river';
  if(!river&&overlaps.size)riverBorders(inkImage.data,overlaps);
  const alpha=layer.alpha*detailOpacity(detail,layer.startZoom)*weights[layer.network];
  if(alpha)ruleLines(inkPixels,W,H,x*px-.5,y*px-.5,sx*px,-sy*px,px,layer,p,tier,alpha,river&&overlaps)
 }
 if(overlaps.size)riverBorders(inkImage.data,overlaps);
 if(penOnly)return inkImage;
 inkPaper.getContext('2d').putImageData(inkImage,0,0);
 return inkPaper
}
function linework(ctx,x,y,k,ink,z){
 const image=ink||rasterInk(ctx.canvas.width,ctx.canvas.height,ctx.getTransform().a,x,y,k,z);
 ctx.save();ctx.resetTransform();ctx.drawImage(image,0,0);ctx.restore()
}

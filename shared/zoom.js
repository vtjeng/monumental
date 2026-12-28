'use strict';
// Each feature has one continuous zoom range. It can fade in once and,
// for an overview caption, retire once. Reversing a gesture retraces it.
// Use a zero start for features already visible on the fitted sheet.
function smooth(t){return t<=0?0:t>=1?1:t*t*(3-2*t)}
function reveal(scale,start,width=.18,end=Infinity){
 const opacity=start===0?1:smooth((scale/start-1)/width);
 return end===Infinity?opacity:opacity*(1-smooth((scale/(end*.8)-1)/.25))
}

// A settled map can reuse an impression after a pure pan if every
// source pixel lands on a device pixel. Allow for projection round-off.
function exactCopy(image,x,y,width,height,dpr){
 return image.width===width*dpr&&image.height===height*dpr&&
  Math.abs(x*dpr-Math.round(x*dpr))<1e-7&&Math.abs(y*dpr-Math.round(y*dpr))<1e-7
}

// Limit the cost of compositing several large sheets on dense screens.
// Keep at least one pixel per CSS pixel in motion and restore the normal
// backing store on the final frame. The projection stays in CSS pixels.
function sizePaper(ctx,width,height,limit,moving,travel=false){
 let dpr=Math.min(limit,devicePixelRatio||1);
 const area=width*height;
 if(moving&&area*dpr*dpr>2400000){
  // A long trip can cross the entire country in a handful of frames.
  const preview=travel?1:Math.max(1,Math.sqrt(1500000/area));
  dpr=Math.min(dpr,preview)
 }
 const W=Math.round(width*dpr),H=Math.round(height*dpr);
 if(ctx.canvas.width!==W)ctx.canvas.width=W;
 if(ctx.canvas.height!==H)ctx.canvas.height=H;
 ctx.setTransform(dpr,0,0,dpr,0,0)
}

// Leave room for the last name to finish fading. Reservations still
// extend to the camera limit so later collisions remain visible to the planner.
function labelFade(limit,width=.18){
 return {
  width,lastStart:limit/(1+width),
  opacity:(scale,start,end=Infinity)=>reveal(scale,start,width,end)
 }
}

// Give each form of a place its own named drawing function. To change
// form, draw both at the same anchor with weights 1-t and t from reveal().
// Keep the place's own fade independent of the transition between forms.
function drawSymbol(ctx,place,x,y,size,paint,weight=1){
 if(!weight)return;
 if(weight===1)return paint(ctx,place,x,y,size);
 ctx.save();
 ctx.globalAlpha*=weight;
 paint(ctx,place,x,y,size);
 ctx.restore()
}

// A box has fixed half-extents (rx,ry) and centre (x*s+dx,y*s+dy).
// Index its entire sweep in map coordinates, from the starting scale
// towards its anchor. All neighbours matter, even those off screen.
function reservations(step,maxScale,epsilon=0){
 const cells=new Map();
 let stamp=0;
 function span({x,y,dx,dy,rx,ry},s){
  return [Math.floor((x+Math.min(0,dx-rx)/s)/step),Math.floor((x+Math.max(0,dx+rx)/s)/step),
          Math.floor((y+Math.min(0,dy-ry)/s)/step),Math.floor((y+Math.max(0,dy+ry)/s)/step)]
 }
 function reserve(b,start=1,end=maxScale){
  b.start=start;b.end=end;
  const [left,right,top,bottom]=span(b,start);
  for(let i=left;i<=right;i++)for(let j=top;j<=bottom;j++){
   const key=i*8192+j;
   if(!cells.has(key))cells.set(key,[]);
   cells.get(key).push(b)
  }
 }
 // Wait out the LAST overlap on both axes. Taking an earlier gap
 // would force a visible feature to vanish when the boxes meet again.
 function clearFrom(b,start,limit=maxScale,end=maxScale){
  const [left,right,top,bottom]=span(b,start),id=++stamp;
  for(let i=left;i<=right;i++)for(let j=top;j<=bottom;j++){
   const near=cells.get(i*8192+j);
   if(!near)continue;
   for(const g of near){
    if(g.seen===id)continue;
    g.seen=id;
    const x=b.x-g.x,y=b.y-g.y,u=g.dx-b.dx,v=g.dy-b.dy,rx=b.rx+g.rx,ry=b.ry+g.ry;
    let lo=Math.max(start,g.start),hi=Math.min(g.end,end);
    if(Math.abs(x)>epsilon){
     lo=Math.max(lo,u/x-rx/Math.abs(x));hi=Math.min(hi,u/x+rx/Math.abs(x))
    }else if(Math.abs(u)>=rx)continue;
    if(lo>=hi)continue;
    if(Math.abs(y)>epsilon){
     lo=Math.max(lo,v/y-ry/Math.abs(y));hi=Math.min(hi,v/y+ry/Math.abs(y))
    }else if(Math.abs(v)>=ry)continue;
    if(lo<hi){start=hi+.00001;if(start>limit)return start}
   }
  }
  return start
 }
 // Keep the entire original interval. An empty interval releases the
 // old box in every cell while testing the replacement against its peers.
 // Inspect the linework only if no other name needs that space.
 function relocate(original,replacement,accept){
  const {start,end}=original;
  original.end=start;
  if(clearFrom(replacement,start,start,end)>start||accept&&!accept()){
   original.end=end;
   return false
  }
  reserve(replacement,start,end);
  return true
 }
 return {reserve,clearFrom,relocate}
}

// Index short runs from the pen paths. Both banks of a shared border
// matter, as do small islands that a generalised outline might omit.
function borderIndex(lines){
 // Group 16 consecutive segments per run. Bank vertices are pairs,
 // while coast samples carry a third value for simplification.
 const grid=new Map();
 for(const {points:p,stride=2,start=0} of lines){
  for(let k=0;k<p.length-stride;k+=16*stride){
   const end=Math.min(k+16*stride,p.length-stride);
   let l=Infinity,r=-Infinity,t=Infinity,b=-Infinity;
   for(let i=k;i<=end;i+=stride){
    l=Math.min(l,p[i]);r=Math.max(r,p[i]);
    t=Math.min(t,p[i+1]);b=Math.max(b,p[i+1])
   }
   const run={l,r,t,b,p,k,end,stride,start};
   for(let i=Math.floor(4*l);i<=4*r;i++)for(let j=Math.floor(4*t);j<=4*b;j++){
    const key=i*1024+j;
    if(!grid.has(key))grid.set(key,[]);
    grid.get(key).push(run)
   }
  }
 }
 return grid
}
let borderPass=0;
// A fixed word can cross several islands with clear water in between.
// Keep the individual scale intervals so a later fit may start in a gap.
function borderContacts(b,word,start,end,grid,margin=word.margin??1.5,mode='all'){
 const id=++borderPass;
 const {x,y,dx,dy}=b,cos=Math.cos(word.angle),sin=Math.sin(word.angle);
 const cx=dx*cos+dy*sin,cy=dy*cos-dx*sin,a=word.width+margin,h=word.height+margin;
 // Sweep the rotated box, including its halo, towards the anchor.
 // A word east of its dot never reaches the same distance west.
 const rx=Math.abs(cos)*a+Math.abs(sin)*h,ry=Math.abs(sin)*a+Math.abs(cos)*h;
 const left=x+Math.min(0,dx-rx)/start,right=x+Math.max(0,dx+rx)/start;
 const top=y+Math.min(0,dy-ry)/start,bottom=y+Math.max(0,dy+ry)/start;
 // The chart expands around the anchor while the lettering holds its size.
 // Intersect scale intervals on both axes of the word and the segment
 // normal. A tilted strait occupies a much narrower strip than its box.
 let lo,hi;
 const contacts=[];
 function overlaps(min,max,l,r){
  if(min>0)hi=Math.min(hi,r/min);
  else if(min<0)lo=Math.max(lo,r/min);
  else if(r<0)return false;
  if(max>0)lo=Math.max(lo,l/max);
  else if(max<0)hi=Math.min(hi,l/max);
  else if(l>0)return false;
  return lo<hi
 }
 for(let i=Math.floor(4*left);i<=4*right;i++)for(let j=Math.floor(4*top);j<=4*bottom;j++){
  const runs=grid.get(i*1024+j);
  if(!runs)continue;
  for(const run of runs){
   if(run.visit===id||run.start>=end||run.r<left||run.l>right||run.t>bottom||run.b<top)continue;
   run.visit=id;
   const {p,k,end:stop,stride}=run;
   let u=(p[k]-x)*cos+(p[k+1]-y)*sin,v=(p[k+1]-y)*cos-(p[k]-x)*sin;
   for(let n=k+stride;n<=stop;n+=stride){
    const r=(p[n]-x)*cos+(p[n+1]-y)*sin,t=(p[n+1]-y)*cos-(p[n]-x)*sin;
    lo=Math.max(start,run.start);hi=end;
    if(overlaps(Math.min(u,r),Math.max(u,r),cx-a,cx+a)&&
       overlaps(Math.min(v,t),Math.max(v,t),cy-h,cy+h)){
     const nx=t-v,ny=u-r,d=u*nx+v*ny,m=cx*nx+cy*ny,pad=Math.abs(nx)*a+Math.abs(ny)*h;
     if(overlaps(d,d,m-pad,m+pad)){
      // A tie-break only needs one hit. For the last collision, ignore
      // scales already ruled out and stop if the line never clears.
      if(mode==='any')return [lo,hi];
      if(mode==='last'){
       if(hi===end)return [lo,hi];
       start=hi
      }
      // Adjacent segments usually meet the word over overlapping scales.
      const n=contacts.length;
      if(n&&lo<=contacts[n-1]&&hi>=contacts[n-2]){
       contacts[n-2]=Math.min(contacts[n-2],lo);
       contacts[n-1]=Math.max(contacts[n-1],hi)
      }else contacts.push(lo,hi)
     }
    }
    u=r;v=t
   }
  }
 }
 return contacts
}
function lastContact(b,word,start,end,grid){
 return borderContacts(b,word,start,end,grid,undefined,'last').at(-1)??0
}

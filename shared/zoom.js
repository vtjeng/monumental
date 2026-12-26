'use strict';
// Each feature has one continuous zoom range. It can fade in once and,
// for an overview caption, retire once. Reversing a gesture retraces it.
// Use a zero start for features already visible on the fitted sheet.
function smooth(t){return t<=0?0:t>=1?1:t*t*(3-2*t)}
function reveal(scale,start,width=.18,end=Infinity){
 const opacity=start===0?1:smooth((scale/start-1)/width);
 return end===Infinity?opacity:opacity*(1-smooth((scale/(end*.8)-1)/.25))
}

// Leave room for the last name to finish fading. Reservations still
// extend to the camera limit so later collisions remain visible to the planner.
function labelFade(limit,width=.18){
 return {
  lastStart:limit/(1+width),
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
 return {reserve,clearFrom}
}

'use strict';
// Make small bundles of tapered hachures pointing downhill. Their positions
// and widths are fixed on the plate so the same marks persist through zooms.
let reliefTiles;
function cutRelief(){
 const bytes=atob(slopes),tiles=new Map();
 let pos=-1,seed=1909;
 function jitter(){
  seed=(Math.imul(1664525,seed)+1013904223)>>>0;
  return seed/4294967296-.5
 }
 for(let i=0;i<bytes.length;){
  const skip=bytes.charCodeAt(i++);pos+=skip;if(skip===255)continue;
  pos++;
  const a=bytes.charCodeAt(i++)*Math.PI/128,s=bytes.charCodeAt(i++)/255;
  const u=Math.cos(a),v=Math.sin(a);
  const x=-16+(pos%512)*.0625+.015625+jitter()*.042;
  const y=6+(pos>>9)*.0625+.015625+jitter()*.042;
  const left=Math.floor(x),bottom=Math.floor(y),key=left+bottom*64;
  if(!tiles.has(key))tiles.set(key,{left,bottom,path:new Path2D()});
  const p=tiles.get(key).path;
  const width=(.0007+.0028*s)*(.79+.39*(u-v));
  for(let j=-2;j<=2;j++){
   const d=(j+jitter()*.4)*.011;
   const h=(.018+.021*s)*(1+jitter()*.7);
   const X=x-d*v,Y=y+d*u;
   const bend=(j*.065+jitter()*.12)*h;
   p.moveTo(X-h*u-v*width,Y-h*v+u*width);
   p.quadraticCurveTo(X-v*(width+bend),Y+u*(width+bend),X+h*u,Y+h*v);
   p.quadraticCurveTo(X+v*(width-bend),Y-u*(width-bend),X-h*u+v*width,Y-h*v);
   // fill() closes each mark. Explicitly closing every contour makes
   // some browsers scan all earlier marks in the tile each time.
  }
 }
 return [...tiles.values()]
}
function reliefInk(c,cx,cy,scale,width,height){
 if(!reliefTiles)reliefTiles=cutRelief();
 const x=(cx-meridian)*.93,dx=width/(2*scale)+.1,dy=height/(2*scale)+.1;
 c.save();
 c.clip(land,'evenodd');
 c.translate(meridian*1000,0);c.scale(1000/.93,1000);
 c.fillStyle='rgba(99,67,40,.22)';
 for(const {left,bottom,path} of reliefTiles){
  if(left>x+dx||left+1<x-dx||bottom>cy+dy||bottom+1<cy-dy)continue;
  c.fill(path)
 }
 c.restore()
}

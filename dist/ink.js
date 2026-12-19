'use strict';
// A separate worker keeps pen strokes independent of slower wash updates.
self.penOnly=true;
importScripts('geometry.js','terrain.js');
strokes=penPaths();
self.onmessage=async ({data:{W,H,dpr,x,y,k,z}})=>{
 try{
  const ink=await createImageBitmap(rasterInk(W,H,dpr,x,y,k,z));
  self.postMessage(ink,[ink])
 }catch{self.postMessage('fallback')}
};
self.postMessage('ready');

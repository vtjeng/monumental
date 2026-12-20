'use strict';
// The high-resolution geography can be printed while the old plate is moving.
importScripts('geometry.js','terrain.js','slopes.js','relief.js');
prepareWashes();
reliefTiles=cutRelief();
self.onmessage=({data})=>{
 const {W,H}=data;
 const paper=new OffscreenCanvas(W,H);
 landInk(paper.getContext('2d',{alpha:false}),data);
 const image=paper.transferToImageBitmap();
 self.postMessage({image},[image])
};

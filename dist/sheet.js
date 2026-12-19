if(parent!==window&&new URLSearchParams(location.search).get('sheet')==='1'){
 document.documentElement.classList.add('sheet');
 // The thin strokes of the full atlas alias if a large canvas is simply
 // shrunk with a CSS transform. Filter a copy at the panel's pixel density.
 let printCanvas,lastScale=1,lastWidth=0;
 window.renderSheet=(ratio=lastScale,force=false)=>{
  lastScale=ratio;
  const source=document.querySelector('#chart');
  if(!source||source.width<500)return;
  const px=Math.min(source.width,Math.round(ratio*devicePixelRatio*source.clientWidth));
  if(px<10||(!force&&px===lastWidth))return;
  lastWidth=px;
  if(!printCanvas){
   printCanvas=document.createElement('canvas');
   printCanvas.setAttribute('aria-hidden','true');
   source.after(printCanvas);
   printCanvas.style.cssText='position:absolute;inset:0;width:100%;height:100%;pointer-events:none';
   source.style.visibility='hidden'
  }
  printCanvas.width=px;printCanvas.height=Math.round(px*source.height/source.width);
  const ctx=printCanvas.getContext('2d',{alpha:false});
  ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';
  ctx.drawImage(source,0,0,px,printCanvas.height);
 }
}

// An offset pin can still be visible after the place at the other end
// of its line has left the map. Check both through the last zoom step.
async ()=>{
 const limit=clutterScales().at(-1);
 const zoom=()=>seaChart?sheet.z:level;
 const point=s=>seaChart?project(sheet,s.lon,s.lat):project(s.lon,s.lat);
 const key=key=>frame.dispatchEvent(new KeyboardEvent('keydown',{key,bubbles:true}));
 async function settle(){
  const until=performance.now()+5000;
  do{
   if(performance.now()>until)throw Error('Camera did not settle at '+active?.name);
   await new Promise(requestAnimationFrame)
  }while(motion||(seaChart?scheduled:requestedView()||redrawId))
 }
 let steps=0;
 sites[0].row.click();
 for(const s of sites){
  if(s!==sites[0]){
   const camera=JSON.stringify(saveCamera());
   $('#next').click();
   if(JSON.stringify(saveCamera())!==camera)throw Error('Paging moved the map at '+s.name);
   if(s.button.hidden&&!$('#centre').textContent.includes('Show '+s.num))
    throw Error('Missing location cue for '+s.name);
   $('#home').click();
   await settle()
  }
  $('#centre').click();
  await settle();
  if(active!==s||zoom()<=1)throw Error('Failed to centre '+s.name);
  const [u,v]=point(s);
  for(;;){
   const z=zoom(),[x,y]=point(s),pin=s.button,r=pin.getBoundingClientRect();
   const where=s.num+' '+s.name+' at '+z.toFixed(2)+'×';
   if(!(x>=0&&x<w&&y>=0&&y<h))throw Error(where+' lost the selected site');
   if(!r.width||document.elementFromPoint(r.left+r.width/2,r.top+r.height/2)!==pin)
    throw Error(where+' lost the selected pin');
   // Compare unrounded projections in CSS pixels, allowing floating-point error.
   if(Math.hypot(x-u,y-v)>.05)throw Error(where+' moved away from the centred site');
   if(z===limit)break;
   if(steps%2)key('+');else $('#plus').click();
   await settle();
   if(!(zoom()>z))throw Error(where+' failed to zoom in');
   steps++
  }
 }
 $('#home').click();
 await settle();
 if(!steps)throw Error('No centred zoom steps tested');
 // After a deliberate pan, zoom at the new camera centre again.
 $('#centre').click();
 await settle();
 key('ArrowRight');
 await settle();
 const before=saveCamera(),z=zoom();
 $('#plus').click();
 await settle();
 const after=saveCamera();
 if(zoom()<=z||Math.hypot((before.x??before.cx)-(after.x??after.cx),
                          (before.y??before.cy)-(after.y??after.cy))>1e-9)
  throw Error('Zoom did not respect the pan away from '+active.name);
 $('#back').click();
 $('#home').click();
 await settle();
 return {sites:sites.length,steps}
}

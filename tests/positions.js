// Test-only hook in measure.html. A step resolves only when the matching
// linework, lettering and pin transforms have all been submitted.
window.letteringPending=()=>words.pending;
window.penStatus=()=>typeof inkReady==='undefined'?'original':inkReady?'worker':inkWorker?'starting':'local';
window.drawAt=zoom=>new Promise(resolve=>{
 stopMotion();
 const view={x:centreLon()-(1-1/zoom)*3.5,y:21.45+(1-1/zoom),z:zoom};
 if(typeof sendView==='undefined'){
  cx=view.x;cy=view.y;level=view.z;draw();resolve();return
 }
 const original=presentView;
 presentView=(target,ink)=>{
  original(target,ink);
  presentView=original;resolve()
 };
 sendView(view)
});

()=>{
 // Follow every seal from the country view. A split can bring other
 // sites into the frame, so only pursue members of the parent group.
 const found=new Set(),rect=frame.getBoundingClientRect();
 function visit(members){
  const previous=camera,shortcut=view;
  for(const [n,group] of groupsAt(groupNodes,camera.scale)){
   if(!members.includes(n.site))continue;
   const many=group.sites.length>1,button=many?n.button:n.site.button;
   // Seals can sit beside a drawing. Single sites still need a hit at
   // their actual coordinates, even with an off-centre name alongside.
   const r=button?.getBoundingClientRect();
   const [x,y]=project(n.site.lon,n.site.lat);
   if(!r||button.hidden||button.inert||!button.contains(many?
      document.elementFromPoint(r.x+r.width/2,r.y+r.height/2):document.elementFromPoint(rect.x+x,rect.y+y)))
    throw Error('Unreachable map target at '+n.site.name);
   if(!many){found.add(n.site.num);continue}
   if(button.textContent!==group.sites.length+'箇所')throw Error('Incorrect seal count');
   // The Japanese line is widest at the narrow end of the oval. Keep
   // both lower corners inside the vermilion fill (35 by 36 on a 40px seal).
   const text=button.querySelector('small').getBoundingClientRect();
   for(const x of [text.left,text.right]){
    const u=(x-r.left-r.width/2)/(r.width*17.5/40);
    const v=(text.bottom-r.top-r.height/2)/(r.height*18/40);
    if(Math.hypot(u,v)>1)throw Error('Lettering outside seal at '+n.site.name)
   }
   button.click();
   paint();
   if(camera.scale<=previous.scale)throw Error('Seal failed to zoom in');
   visit(group.sites);
   position(previous,shortcut);
   paint()
  }
 }
 visit(within);
 return [...found]
}

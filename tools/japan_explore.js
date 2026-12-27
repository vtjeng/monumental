()=>{
 // Follow every seal from the country view. A split can bring other
 // sites into the frame, so only pursue members of the parent group.
 const found=new Set(),rect=frame.getBoundingClientRect();
 function visit(members){
  const previous=camera,shortcut=view;
  for(const [n,group] of groupsAt(groupNodes,camera.scale)){
   if(!members.includes(n.site))continue;
   const many=group.sites.length>1,button=many?n.button:n.site.button;
   const [x,y]=project(n.site.lon,n.site.lat);
   if(!button||button.hidden||button.inert||!button.contains(document.elementFromPoint(rect.x+x,rect.y+y)))
    throw Error('Unreachable map target at '+n.site.name);
   if(!many){found.add(n.site.num);continue}
   if(button.textContent!==group.sites.length+'sites')throw Error('Incorrect seal count');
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

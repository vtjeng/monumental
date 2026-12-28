()=>{
 // Follow every count from the country view. A split can bring other
 // sites into the frame, so only pursue members of the parent group.
 const found=new Set(),rect=frame.getBoundingClientRect();
 // The Kyoto count used to float offshore. Measure the lettering,
 // since the 40px button extends beyond it to keep a generous target.
 const kyoto=groupNodes.find(n=>n.site.slug==='kiyomizu-dera');
 const roof=kyoto.site.button.firstElementChild.getBoundingClientRect();
 const label=kyoto.button.firstChild.getBoundingClientRect(),target=kyoto.button.getBoundingClientRect();
 const centre=[label.left+label.width/2-rect.left,label.top+label.height/2-rect.top];
 if(!surface(1,1).isPointInPath(pathOf(shores,1,true),...centre,'evenodd'))
  throw Error('Kyoto count offshore');
 // Allow half a line of type between the lettering and the drawing.
 if(Math.max(roof.left-label.right,label.left-roof.right,roof.top-label.bottom,label.top-roof.bottom)>8)
  throw Error('Count detached from the Kyoto drawing');
 if(target.width<40||target.height<40)throw Error('Shrunken count target');
 // Test an exposed dot on the fitted sheet, away from the buttons.
 // The dot and count must take the reader to the same group.
 const dot=inkDots.find(({x,y})=>document.elementFromPoint(rect.x+x,rect.y+y)===canvas);
 if(!dot)throw Error('No exposed site dots');
 const home=camera,shortcut=view;
 const {group}=groupNodes.find(n=>n.button===dot.button);
 if(!group.sites.some(s=>{
  const [x,y]=project(s.lon,s.lat);
  return !pinAvailable(s)&&x===dot.x&&y===dot.y
 }))throw Error('Dot detached from its site');
 canvas.dispatchEvent(new PointerEvent('click',{bubbles:true,detail:1,pointerType:'mouse',
  clientX:rect.x+dot.x,clientY:rect.y+dot.y}));
 if(camera.scale!==groupDestination(group).scale)throw Error('Dot failed to zoom to its group');
 position(home,shortcut);
 paint();
 function visit(members){
  const previous=camera,shortcut=view;
  for(const [n,group] of groupsAt(groupNodes,camera.scale)){
   if(!members.includes(n.site))continue;
   // Several drawings can become clickable before their group splits.
   const hidden=group.sites.filter(s=>inView(s)&&!pinAvailable(s));
   const button=n.button;
   if(!hidden.length){
    if(button&&!button.hidden)throw Error('Redundant count at '+n.site.name);
    for(const site of group.sites){
     const [x,y]=project(site.lon,site.lat);
     if(!pinAvailable(site)||!site.button.contains(document.elementFromPoint(rect.x+x,rect.y+y)))
      throw Error('Unreachable drawing at '+site.name);
     found.add(site.num)
    }
    continue
   }
   const r=button?.getBoundingClientRect();
   if(!r||button.hidden||button.inert||!button.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)))
    throw Error('Unreachable count at '+n.site.name);
   const label=hidden.length+' more '+(hidden.length===1?'site':'sites');
   if(button.textContent!=='+'+hidden.length||!button.getAttribute('aria-label').includes(label))
    throw Error('Incorrect count at '+n.site.name);
   button.click();
   paint();
   if(camera.scale<=previous.scale)throw Error('Count failed to zoom in');
   visit(group.sites);
   position(previous,shortcut);
   paint()
  }
 }
 visit(within);
 return [...found]
}

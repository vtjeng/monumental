()=>{
 // Follow every group from the country view. A split can bring other
 // sites into the frame, so only pursue members of the parent group.
 const found=new Set(),rect=frame.getBoundingClientRect();
 // The national view should leave the straits visible, even when
 // the nearest site is far enough away to fit a whole drawing.
 for(const {s} of markers){
  if(s.button.firstChild!==s.dot||s.button.children.length!==1)
   throw Error('Artwork on the national view at '+s.name);
  const oval=s.dot.getBoundingClientRect();
  if(Math.abs(oval.width-2*smallDot)>.1||Math.abs(oval.height-2*smallDot)>.1)
   throw Error('Site oval differs from grouped ovals at '+s.name)
 }
 const kyoto=groupNodes.find(n=>n.site.slug==='kiyomizu-dera');
 if(!kyoto.button||kyoto.button.hidden||groupNodes.some(n=>n.button&&!n.button.hidden&&n.button.textContent))
  throw Error('Expected unnumbered groups on the national view');
 // Even the sites under Kyoto's leading mark should contribute ink.
 for(const s of within.filter(s=>s.town==='Kyoto')){
  const [x,y]=project(s.lon,s.lat);
  if(!inkDots.some(d=>d.x===x&&d.y===y&&d.button===kyoto.button))
   throw Error('Missing cartouche at '+s.name)
 }
 const home=camera,shortcut=view;
 // At twice the fitted scale, counts return. The Kyoto count used to
 // float offshore. Measure its lettering inside the 40px hit area.
 camera={lon:kyoto.site.lon,lat:kyoto.site.lat,scale:2*base};
 paint();
 if(!kyoto.button.textContent||kyoto.button.hidden)throw Error('Missing Kyoto count after zoom');
 const pin=kyoto.site.button.firstElementChild.getBoundingClientRect();
 const label=kyoto.button.firstChild.getBoundingClientRect(),target=kyoto.button.getBoundingClientRect();
 const centre=[label.left+label.width/2-rect.left,label.top+label.height/2-rect.top];
 if(!surface(1,1).isPointInPath(pathOf(shores,1,true),...centre,'evenodd'))
  throw Error('Kyoto count offshore');
 // Allow half a line of type between the lettering and the dot.
 if(Math.max(pin.left-label.right,label.left-pin.right,pin.top-label.bottom,label.top-pin.bottom)>8)
  throw Error('Count detached from the Kyoto dot');
 if(target.width<40||target.height<40)throw Error('Shrunken count target');
 // At this Kansai scale the desktop Kyoto group used to say +23
 // even though seven of those sites already had small cartouches.
 camera={lon:135.64,lat:35,scale:550};
 paint();
 function checkCount(n,group){
  const grouped=group.sites.filter(s=>inView(s)&&!pinAvailable(s));
  const dots=inkDots.filter(d=>d.button===n.button);
  const hidden=grouped.length-dots.length;
  const numbered=camera.scale>=2*base&&hidden>0;
  const count=numbered?hidden:grouped.length;
  const label=count+(numbered?' more ':' ')+(count===1?'site':'sites');
  if(n.button.textContent!==(numbered?'+'+count:'')||!n.button.getAttribute('aria-label').includes(label))
   throw Error('Incorrect count at '+n.site.name+' with '+dots.length+' visible cartouches')
 }
 checkCount(kyoto,kyoto.group);
 // The extended hit area of a group without a number must leave
 // nearby individual sites clickable as the group splits.
 for(const scale of [85,900]){
  camera={...camera,scale};
  paint();
  for(const {s,X,Y} of markers){
   const target=document.elementFromPoint(rect.x+X,rect.y+Y);
   if(pinAvailable(s)&&target?.matches('.site-group')&&!target.textContent)
    throw Error('Unnumbered group covers '+s.name)
  }
 }
 position(home,shortcut);
 paint();
 // Test an exposed dot on the fitted sheet, away from the buttons.
 // The dot and count must take the reader to the same group.
 const dot=inkDots.find(({x,y})=>document.elementFromPoint(rect.x+x,rect.y+y)===canvas);
 if(!dot)throw Error('No exposed site dots');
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
   const grouped=group.sites.filter(s=>inView(s)&&!pinAvailable(s));
   const button=n.button;
   if(!grouped.length){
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
   checkCount(n,group);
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

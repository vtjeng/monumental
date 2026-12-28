"""Exercise the reader before the map arrives and the live divider on every volume."""

def read_entry(page,mobile):
    page.locator('#panel[data-ready] #search').wait_for()
    def choose(button):
        if mobile:button.tap()
        else:button.click()
    choose(page.locator('.filters button').nth(1))
    rows=page.locator('.row:visible')
    count=rows.count()
    assert 2<=count<page.locator('.row').count()
    name=rows.nth(1).locator('strong').inner_text()
    rank=rows.nth(1).locator('.number').inner_text()
    choose(rows.first)
    first=page.url
    choose(page.locator('#next'))
    selected=page.url
    assert selected!=first and '#' in selected
    assert page.locator('#monument').inner_text()==name
    assert page.locator('#map [role=status]').is_visible()
    # The loading indicator must not turn the reader's plate into an overlay.
    assert page.locator('#entry .notes figure').evaluate_all("""figures=>figures.every(f=>{
        const plate=f.getBoundingClientRect(), text=$('#entry .notes p').getBoundingClientRect();
        return plate.bottom<=text.top || text.bottom<=plate.top
    })""")
    return selected,name,rank,count

def drag(page,session,cancel=False):
    axis='height' if session else 'width'
    grip=page.locator('#splitter')
    panel=page.locator('#panel').bounding_box()[axis]
    chart=page.locator('#map').bounding_box()[axis]
    def touch(event,points):
        session.send('Input.dispatchTouchEvent',dict(type='touch'+event,touchPoints=points))
    # Require the panes themselves to resize while the pointer is still down.
    # Allow for fractional grid tracks at the starting and ending positions.
    def check_size(delta):
        page.wait_for_function("""([axis,p,m])=>
            Math.abs(panel.getBoundingClientRect()[axis]-p)<=1 &&
            Math.abs(frame.getBoundingClientRect()[axis]-m)<=1""",arg=[axis,panel+delta,chart-delta])
    box=grip.bounding_box()
    edge=page.locator('#map').bounding_box()
    if session:
        assert abs(box['x']+box['width']/2-edge['x']-edge['width']/2)<1
        assert abs(box['y']-edge['y']-edge['height'])<1
    else:
        assert abs(box['y']+box['height']/2-edge['y']-edge['height']/2)<1
        assert abs(box['x']+box['width']-edge['x'])<1
    x,y=box['x']+box['width']/2,box['y']+box['height']/2
    if session:
        touch('Start',[dict(x=x,y=y)])
        touch('Move',[dict(x=x,y=y-56)])
    else:
        page.mouse.move(x,y)
        page.mouse.down()
        page.mouse.move(x+56,y,steps=3)
    check_size(56)
    if page.locator('#map[data-ready]').count():
        # The sheet fills the pane even when the aspect ratio changes.
        # A scaled screenshot would expose empty bands on two sides.
        page.wait_for_function("""()=>{
            const box=frame.getBoundingClientRect(), ink=canvas.getBoundingClientRect();
            const pins=$('#markers').getBoundingClientRect();
            return frame.hasAttribute('data-resizing') && w===frame.clientWidth && h===frame.clientHeight &&
                ['x','y','width','height'].every(k=>Math.abs(ink[k]-box[k])<1 && Math.abs(ink[k]-pins[k])<1)
        }""")
        during=page.evaluate('typeof sheet!=="undefined" ? sheet.s : typeof camera!=="undefined" ? camera.scale : scale')
    if session:
        touch('Cancel' if cancel else 'End',[])
    else:
        if cancel:page.keyboard.press('Escape')
        page.mouse.up()
    check_size(0 if cancel else 56)
    if page.locator('#map[data-ready]').count():
        page.wait_for_function('!frame.hasAttribute("data-resizing")')
        if not cancel:assert page.evaluate('typeof sheet!=="undefined" ? sheet.s : typeof camera!=="undefined" ? camera.scale : scale')==during

def delayed_map(page, url, resource, session):
    held=[]
    page.route('**/'+resource,lambda route:held.append(route),times=1)
    page.goto(url,wait_until='commit')
    try:
        selected,name,rank,count=read_entry(page,session is not None)
        drag(page,session)
        size=page.evaluate('[frame.clientWidth,frame.clientHeight]')
        assert held and not page.locator('#map[data-ready]').count()
    finally:
        if held:held[0].continue_()
    page.locator('#map[data-ready]').wait_for()
    assert page.evaluate('[w,h]')==size
    assert page.locator('#map [role=status]').is_hidden()
    assert not page.locator('#expand,.map-actions').count()
    assert page.locator(f'.pin.on[data-rank="{rank}"]').count()==1
    assert page.locator('.paging span').inner_text()==f'2 of {count}'
    assert page.locator('#monument').inner_text()==name and page.url==selected

def delayed_villages(page, url):
    # A district link and filter changes can precede the fine lettering.
    # Finishing an obsolete layout must not reset the filter or camera.
    held=[]
    page.route('**/villages.json',lambda route:held.append(route),times=1)
    page.goto(url+'india/?view=25.43,81.85,5',wait_until='commit')
    try:
        page.wait_for_selector('#map[data-ready]')
        assert held and page.evaluate('level===5 && words.pending && !localTowns.length')
        page.locator('.filters button[data-f=H]').click()
        page.locator('.filters button[data-f=B]').click()
        page.locator('#map').press('+')
        page.wait_for_function('level>5 && !motion && !requestedView()')
        before=page.evaluate('saveCamera()')
    finally:
        if held:held[0].continue_()
    page.wait_for_function('!words.pending && frame.hasAttribute("data-painted")')
    assert page.evaluate('saveCamera()')==before
    assert page.evaluate("""tradition==='B' && markers.length && markers.every(m=>m.s.faith==='B')
        && words.some(word=>word.village)""")

def delayed_districts(page, url):
    # Kyoto and the national overview need no extra terrain. If the
    # reader moves to Nara first, finish that view without resetting it.
    held=[]
    page.route('**/districts.json',lambda route:held.append(route),times=1)
    page.goto(url+'japan/',wait_until='commit')
    try:
        page.wait_for_selector('#map[data-ready][data-painted]')
        assert held and page.evaluate("view==='kyoto' && localOnly")
        opening=page.evaluate('terrain.relief.length')
        page.locator('[data-view=all]').click()
        page.wait_for_function("view==='all' && frame.hasAttribute('data-painted')")
        page.locator('[data-view=nara]').click()
        page.wait_for_function("view==='nara' && !motion && missingDistricts()")
        assert not page.locator('#map[data-painted]').count()
        before=page.evaluate('saveCamera()')
    finally:
        if held:held[0].continue_()
    page.wait_for_selector('#map[data-painted]')
    assert page.evaluate('saveCamera()')==before
    assert page.evaluate('terrain.relief.length')>opening

def check_zoom_input(page):
    # Intercept the requested zoom before each renderer schedules its frames.
    calls=page.evaluate("""()=>{
        const original=stepZoom,calls=[],box=frame.getBoundingClientRect();
        stepZoom=(...args)=>calls.push(args);
        try{
            const point={clientX:box.left+10,clientY:box.top+10,bubbles:true};
            for(const options of [{ctrlKey:true},{metaKey:true},{},{deltaMode:1}]){
                canvas.dispatchEvent(new WheelEvent('wheel',{...point,deltaY:-2,...options}))
            }
            for(const target of [canvas,$('#plus')])target.dispatchEvent(new MouseEvent('dblclick',point));
            const {X,Y}=markers[0];
            canvas.dispatchEvent(new MouseEvent('dblclick',{...point,clientX:box.left+X,clientY:box.top+Y}));
            return calls
        }finally{stepZoom=original}
    }""")
    # MouseEvent rounds client coordinates at a fractional divider position.
    assert len(calls)==3 and all(abs(v-10)<1 for _,x,y in calls for v in (x,y)),calls
    assert 1<calls[0][0]<calls[1][0] and calls[2][0]==page.evaluate('zoomStep'),calls

def check_dense_screen(browser,url):
    # A laptop-sized sheet at double density exceeds the motion budget.
    # Interrupt a zoom before its last frame can restore full resolution.
    with browser.new_page(viewport=dict(width=1360,height=860),device_scale_factor=2,has_touch=True,
                          reduced_motion='no-preference') as page:
        session=page.context.new_cdp_session(page)
        for volume in ['indonesia','japan']:
            page.goto(url+volume+'/')
            page.wait_for_selector('#map[data-painted]')
            sizes=page.evaluate("""async()=>{
                const full=()=>canvas.width===w*2 && canvas.height===h*2;
                const opening=full();
                stepZoom(zoomStep,w*.6,h*.4);
                await new Promise(requestAnimationFrame);
                const moving=!!motion && !full() && canvas.width>=w && canvas.height>=h;
                stopMotion();
                await new Promise(requestAnimationFrame);
                return [opening,moving,full()]
            }""")
            assert all(sizes),(volume,sizes)
            page.wait_for_selector('#map[data-painted]')
            # Releasing the first finger must leave the pinch anchored.
            # The last release or cancellation ends the preview immediately.
            page.evaluate("""()=>{
                window.releases=[];
                for(const event of ['pointerup','pointercancel']){
                    let before;
                    window.addEventListener(event,()=>{before=panTimer},true);
                    window.addEventListener(event,()=>{
                        releases.push([event,pointers.size,pointers.size?panTimer===before:!panTimer])
                    })
                }
            }""")
            box=page.locator('#map').bounding_box()
            x=box['x']+box['width']/2
            y=box['y']+box['height']/2
            def touch(event,*offsets):
                points=[dict(x=x+dx,y=y,id=i) for i,dx in enumerate(offsets)]
                session.send('Input.dispatchTouchEvent',dict(type='touch'+event,touchPoints=points))
            touch('Start',-50,50)
            touch('Move',-80,80)
            touch('Move',-110,110)
            touch('End')
            page.wait_for_selector('#map[data-painted]')
            touch('Start',0)
            touch('Move',40)
            touch('Move',80)
            touch('Cancel')
            assert page.evaluate('releases')==[
                ['pointerup',1,True],['pointerup',0,True],['pointercancel',0,True]]
            page.wait_for_selector('#map[data-painted]')
            assert page.evaluate('canvas.width===w*2 && canvas.height===h*2')

def live_resize(page, session):
    page.locator('#map').press('+')
    page.wait_for_function('(saveCamera().z ?? saveCamera().level)>1 && !motion')
    page.keyboard.press('ArrowRight')
    camera=page.evaluate('saveCamera()')
    selected=page.url
    for cancel in (True,False):
        drag(page,session,cancel)
        page.wait_for_function('w===frame.clientWidth && h===frame.clientHeight')
        if not cancel:page.locator('#map[data-painted]').wait_for()
        assert page.evaluate('saveCamera()')==camera
        assert page.url==selected and page.locator('#entry').is_visible()

def detail_resize(page):
    # Sample actual lettering on the first and last paints of a close-up.
    # Several quick keyboard steps should only require one new layout.
    page.locator('[data-view=yogya]').click()
    page.wait_for_selector('#map[data-painted]')
    assert page.evaluate('saveCamera().view')=='yogya'
    page.evaluate("""()=>{
        const original=draw,write=inscribe;
        let towns;
        window.paints=[];
        window.restoreDrawing=()=>{draw=original;inscribe=write};
        inscribe=(...args)=>{
            if(args.at(-1)?.dot)towns++;
            return write(...args)
        };
        draw=()=>{
            const before=sheet.names.length;
            towns=0;original();
            if(frame.hasAttribute('data-resizing')&&sheet.names.length!==before)
                throw Error('close-up resize set new names during the drag frame');
            paints.push([w,h,towns])
        };
        const grip=$('#splitter');
        const key=grip.getAttribute('aria-orientation')==='vertical'?'ArrowLeft':'ArrowDown';
        for(let i=0;i<3;i++)grip.dispatchEvent(new KeyboardEvent('keydown',{key}))
    }""")
    page.wait_for_function("""paints.length && !frame.hasAttribute('data-resizing') && w===frame.clientWidth && h===frame.clientHeight
        && frame.hasAttribute('data-painted')""")
    page.evaluate('restoreDrawing()')
    paints=page.evaluate('paints')
    assert len({(w,h) for w,h,_ in paints})==1,paints
    assert all(count>0 for _,_,count in paints),paints
    assert page.evaluate('saveCamera().view')=='yogya'

def check_views(page,mobile):
    def choose(view):
        button=page.locator(f'#views [data-view={view}]')
        if mobile:button.tap()
        else:button.click()
        page.wait_for_function("!motion && frame.hasAttribute('data-painted')")
        assert button.get_attribute('aria-pressed')=='true'

    # Start with reduced motion. No intermediate view should be drawn.
    page.evaluate("""()=>{
        const render=draw;
        window.scales=[];
        draw=()=>{render();scales.push(sheet.s)}
    }""")
    choose('all')
    assert len(set(page.evaluate('scales')))==1
    home=page.evaluate('saveCamera()')
    # The delayed-load test leaves a filter and selection in place.
    pins=page.locator('.pin:visible')
    ranks=pins.all_text_contents()
    count=page.locator('#locator').inner_text()
    # A shortcut moves the same map. Zoom back out without using Fit or
    # another shortcut, and recover the national pins and Java count.
    page.evaluate('window.atlasLayout=sheet.layout')
    for view in ['java','yogya']:
        choose(view)
        assert page.locator('#minus').is_enabled()
        assert page.evaluate('sheet.layout===atlasLayout')
        page.locator('#map').press('ArrowRight')
        page.wait_for_function('!scheduled')
        assert not page.locator('#views [aria-pressed=true]').count()
        page.keyboard.press('ArrowLeft')
        page.wait_for_function('!scheduled')
        assert page.locator(f'[data-view={view}]').get_attribute('aria-pressed')=='true'
        if view=='java':
            # Pan about one screen east, past the former Java bounds.
            for _ in range(8):page.keyboard.press('ArrowRight')
            assert page.evaluate('sheet.x')>120
        for _ in range(20):
            if page.locator('#minus').is_disabled():break
            page.locator('#map').press('-')
            page.wait_for_function('!scheduled')
        assert page.evaluate('saveCamera()')==home
        assert page.locator('[data-view=all]').get_attribute('aria-pressed')=='true'
        assert page.locator('#locator').is_visible()
        assert page.locator('#locator').inner_text()==count
        assert pins.all_text_contents()==ranks
    page.emulate_media(reduced_motion='no-preference')
    for view,direction in [('java',1),('yogya',1),('all',-1)]:
        page.evaluate('scales=[sheet.s]')
        choose(view)
        scales=page.evaluate('scales')
        assert len(set(scales))>2 and all((b-a)*direction>=-1e-6 for a,b in zip(scales,scales[1:])),scales
        assert page.evaluate('sheet.layout===atlasLayout')
    assert page.evaluate('saveCamera()')==home

    # Retarget during the zoom. The first new frame must begin at the
    # current scale. The pending zoom must never overwrite the last click.
    page.evaluate("""()=>{
        const start=sheet.s;
        $('[data-view=yogya]').click();
        window.reversed=false;
        function reverse(){
            if(sheet.s<=start*1.2){requestAnimationFrame(reverse);return}
            const before=sheet.s;
            $('[data-view=all]').click();
            window.sameScale=before===sheet.s;
            window.reversed=true
        }
        requestAnimationFrame(reverse)
    }""")
    page.wait_for_function("reversed && !motion && frame.hasAttribute('data-painted')")
    assert page.evaluate('sameScale && sheet.layout===atlasLayout')
    assert page.evaluate('saveCamera()')==home

    # Cross the old redraw threshold in both directions. The coastline
    # and the rivers should use the current pen width on every frame.
    assert page.evaluate("""()=>{
        const {x,y,z}=sheet,original=paintLand,scales=[];
        const half=Math.sqrt(zoomStep);
        paintLand=(p,...args)=>{scales.push(p.s);original(p,...args)};
        try{
            stepZoom(zoomStep);
            cancelAnimationFrame(motion);
            for(const k of [half*.998,half*1.002,zoomStep*.999,half*1.1]){
                position(sheet,x,y,z*k);draw();
                if(scales.length!==1||scales.pop()!==sheet.s)return false
            }
            return true
        }finally{
            paintLand=original;
            stopMotion();position(sheet,x,y,z);draw()
        }
    }""")

def check_resize_ink(browser,url):
    # Cross the major-town type change at 24 pixels per degree in both
    # directions. Makassar is close enough to a pin to expose extra masking.
    page=browser.new_page(viewport=dict(width=1720,height=900))
    try:
        page.goto(url+'indonesia/')
        page.wait_for_selector('#map[data-painted]')
        page.evaluate("""()=>{
            const render=draw,write=inscribe;
            window.framesOfInk=[];
            let words;
            inscribe=(word,x,y,...args)=>{
                if(args.at(-1)?.word)words.push([word.label,word.font,x,y,c.globalAlpha]);
                write(word,x,y,...args)
            };
            draw=()=>{
                words=[];
                render();
                framesOfInk.push({drag:frame.hasAttribute('data-resizing'),words})
            };
            draw()
        }""")
        grip=page.locator('#splitter')
        for delta in [180,-180]:
            box=grip.bounding_box()
            x,y=box['x']+box['width']/2,box['y']+box['height']/2
            page.mouse.move(x,y)
            page.mouse.down()
            end=page.evaluate('w')-delta
            page.mouse.move(x+delta,y,steps=6)
            page.wait_for_function('end=>w===end && framesOfInk.at(-1).drag',arg=end)
            page.mouse.up()
            page.wait_for_selector('#map[data-painted]:not([data-resizing])')
            frames=page.evaluate('framesOfInk.splice(0)')
            last=max(i for i,f in enumerate(frames) if f['drag'])
            assert last+1<len(frames)
            for f in frames:
                names={word[0] for word in f['words']}
                assert {'Singapore','Makassar'}<=names,names
            for f in frames[last+1:]:
                assert f['words']==frames[last]['words'],'lettering changed on release'
    finally:
        page.close()

def check_japan_text(page):
    # Text-only zoom leaves the map at its original pixel size.
    page.locator('#entry .close').press('Enter')
    page.locator('#splitter').press('Enter')
    page.set_viewport_size(dict(width=1024,height=640))
    page.evaluate("document.documentElement.style.fontSize='200%'")
    page.locator('#search').fill('')
    page.locator('.filters [data-f=all]').click()
    page.wait_for_function('!frame.hasAttribute("data-resizing")')
    def check_fit(selector):
        assert page.locator(selector).evaluate_all("""nodes=>{
            const {left,right}=panel.getBoundingClientRect();
            return nodes.length && nodes.every(el=>{
                const r=el.getBoundingClientRect();
                return r.left>=left-1 && r.right<=right+1 && el.scrollWidth<=el.clientWidth+1
            })
        }"""),selector
    check_fit('.filters button, footer a, footer button, #list')
    assert page.locator('#list').bounding_box()['height']>=100
    page.locator('#search').fill('61')
    page.locator('#search').press('Enter')
    check_fit('#entry nav button, #entry .page, .paging, .copyLink')
    page.locator('#entry .close').press('Enter')
    page.wait_for_selector('#index')

def check_responsive(browser,url,volumes):
    check_resize_ink(browser,url)
    check_dense_screen(browser,url)
    with browser.new_page(reduced_motion='reduce') as page:
        delayed_villages(page,url)
        delayed_districts(page,url)
    for volume,config in volumes.items():
        for mobile in (False,True):
            width,height=(390,844) if mobile else (1360,860)
            page=browser.new_page(viewport=dict(width=width,height=height),is_mobile=mobile,
                                  has_touch=mobile,device_scale_factor=2 if mobile else 1,reduced_motion='reduce')
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.set_default_timeout(12000)
            try:
                session=page.context.new_cdp_session(page) if mobile else None
                delayed_map(page,url+volume+'/',config['mapData'],session)
                if not mobile:check_zoom_input(page)
                live_resize(page,session)
                if volume=='japan' and not mobile:
                    check_japan_text(page)
                if volume=='indonesia':
                    detail_resize(page)
                    check_views(page,mobile)
                assert not errors,errors
                print(volume,width,'delayed map and live resize passed')
            finally:
                page.close()

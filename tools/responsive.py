"""Exercise the reader before the map arrives and the live divider on both editions."""

def read_entry(page,mobile):
    page.locator('#panel[data-ready] #search').wait_for()
    def choose(button):
        if mobile:button.tap()
        else:button.click()
    choose(page.locator('.filters button').nth(1))
    rows=page.locator('.row:visible')
    count=rows.count()
    assert 2<=count<50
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
        # The preview must keep the drawing and its pins in register without
        # recalculating the map for every intermediate pointer position.
        page.wait_for_function("""()=>{
            const ink=canvas.getBoundingClientRect(), pins=$('#markers').getBoundingClientRect();
            return (w!==frame.clientWidth || h!==frame.clientHeight) &&
                Math.abs(ink.width-ink.height*w/h)<1 &&
                ['x','y','width','height'].every(key=>Math.abs(ink[key]-pins[key])<1)
        }""")
    if session:
        touch('Cancel' if cancel else 'End',[])
    else:
        if cancel:page.keyboard.press('Escape')
        page.mouse.up()
    check_size(0 if cancel else 56)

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
    assert page.locator(f'.pin.on[data-rank="{rank}"]').count()==1
    assert page.locator('.paging span').inner_text()==f'2 of {count}'
    assert page.locator('#monument').inner_text()==name and page.url==selected

def live_resize(page, session):
    page.locator('#map').press('+')
    page.wait_for_function('(saveCamera().z ?? saveCamera().level)>1.5')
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
    camera=page.evaluate('saveCamera()')
    page.evaluate("""()=>{
        const original=draw,write=inscribe;
        let towns;
        window.paints=[];
        inscribe=(...args)=>{
            if(args.at(-1)?.dot)towns++;
            return write(...args)
        };
        draw=()=>{
            towns=0;original();
            paints.push([w,h,towns])
        };
        const grip=$('#splitter');
        const key=grip.getAttribute('aria-orientation')==='vertical'?'ArrowLeft':'ArrowDown';
        for(let i=0;i<3;i++)grip.dispatchEvent(new KeyboardEvent('keydown',{key}))
    }""")
    page.wait_for_function("""paints.length && w===frame.clientWidth && h===frame.clientHeight
        && frame.hasAttribute('data-painted')""")
    paints=page.evaluate('paints')
    assert len({(w,h) for w,h,_ in paints})==1,paints
    assert all(count>0 for _,_,count in paints),paints
    assert page.evaluate('saveCamera()')==camera

def check_responsive(browser,url):
    for volume,resource in [('india','geometry.js'),('indonesia','coasts.js')]:
        for mobile in (False,True):
            width,height=(390,844) if mobile else (1360,860)
            page=browser.new_page(viewport=dict(width=width,height=height),is_mobile=mobile,
                                  has_touch=mobile,device_scale_factor=2 if mobile else 1,reduced_motion='reduce')
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.set_default_timeout(12000)
            try:
                session=page.context.new_cdp_session(page) if mobile else None
                delayed_map(page,url+volume+'/',resource,session)
                live_resize(page,session)
                if volume=='indonesia':detail_resize(page)
                assert not errors,errors
                print(volume,width,'delayed map and live resize passed')
            finally:
                page.close()

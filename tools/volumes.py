"""Smoke test the staged website. With --refresh, render map crops and social cards."""
from base64 import b64decode, b64encode
from html import escape
from io import BytesIO
from pathlib import Path
import argparse, csv, json, os, subprocess
from playwright.sync_api import sync_playwright
from PIL import Image
from atlas_server import serve
from responsive import check_responsive

VOLUMES = json.loads(Path(__file__).with_suffix('.json').read_text())

def stage():
    subprocess.run(['node','tools/stage.mjs'],check=True)

def show(page,url):
    page.goto(url)
    page.evaluate('document.fonts.ready')
    page.evaluate("Promise.all([...document.images].filter(i=>i.offsetWidth).map(i=>i.decode()))")

def refresh(browser, url):
    page=browser.new_page(viewport={'width':1360,'height':860},device_scale_factor=2)
    for volume in ['india','indonesia']:
        show(page,url+volume+'/')
        page.wait_for_selector('#map[data-painted]')
        page.add_style_tag(content='#map>:not(.map-sheet),.map-sheet>:not(canvas){visibility:hidden!important}')
        if volume=='indonesia':
            page.evaluate("""() => {
                // Fit the unnumbered crop at its own scale, with the compass
                // centred on the same geographic origin as the spokes.
                const p={...sheet,mx:483,my:253,x:111,y:-2.7,s:18,base:18,z:2,plan:null,javaPlan:null};
                const [x,y]=project(p,...p.poles[0]);
                const layout=planNames(p);layout.extend(p.s);
                p.names=layout.names.filter(n=>!n.dot||n.start>p.s||
                    borderClearance(block(n.lon,n.lat,n.dx,n.dy),n.word,p.s,p.s+1).first>p.s);
                p.fixed=[[x-40,y-68,x+40,y+40]];
                c.clearRect(0,0,w,h);paintWater(p);
                // Apply the usual label clearance at the edges of the crop.
                paintWords({...p,left:200,right:720,top:161,bottom:446});
                compass(x,y,36);glaze();
            }""")
        else:
            page.evaluate('within=[];draw()')
        rect=page.locator('#map').bounding_box()
        x,y=(87,218) if volume=='india' else (200,161)
        path=Path('series/'+volume+'.webp')
        raw=page.screenshot(clip=dict(x=rect['x']+x,y=y,width=520,height=285))
        Image.open(BytesIO(raw)).save(path,quality=91)
        if volume=='indonesia':
            # Keep the modern half of the comparisons in step with the map.
            for name,lon,lat,scale,width,height in [
                ('pacitan',111.1,-8.240,1390,450,274),
                ('bali-lombok',115.59,-8.48,191,516,270)
            ]:
                mx,my=page.evaluate("""([x,y,s,width,height])=>{
                    const {mx,my}=sheet;
                    sheet.layout.extend(s);
                    const p={...sheet,x,y,s,z:s/sheet.base,fixed:[]};
                    paintWater(p);
                    paintWords({...p,left:mx-width/2,right:mx+width/2,
                                     top:my-height/2,bottom:my+height/2});
                    glaze();
                    return [mx,my]
                }""",[lon,lat,scale,width,height])
                clip=dict(x=round(rect['x']+mx-width/2),y=round(rect['y']+my-height/2),
                          width=width,height=height)
                page.screenshot(clip=clip,path='indonesia/plates/'+name+'.jpg',quality=93)
    page.close()


def refresh_cards(browser,url):
    # Frame Kiyomizu-dera and its cartouche in both the wide and square crops.
    page=browser.new_page(viewport={'width':1360,'height':860},device_scale_factor=2)
    page.goto(url+'japan/')
    page.wait_for_selector('#map[data-painted]')
    page.add_style_tag(content='#map>:not(.map-sheet),#groups{visibility:hidden}')
    page.evaluate('position({lon:135.7905,lat:34.9958,scale:9500});paint()')
    rect=page.locator('#map').bounding_box()
    tile=page.screenshot(clip=dict(x=round(rect['x']+(rect['width']-520)/2),
                                   y=round(rect['y']+(rect['height']-285)/2),width=520,height=285))
    Image.open(BytesIO(tile)).save('series/japan.webp',quality=91)
    page.close()

    stage()
    page=browser.new_page(viewport={'width':1200,'height':630})
    page.goto(url)
    page.set_content(Path('tools/cards.html').read_text())
    page.evaluate('document.fonts.ready')
    page.evaluate('Promise.all([...document.images].map(i=>i.decode()))')
    for name in ['series',*VOLUMES]:
        page.locator('#'+name).screenshot(path=name+'/social-card.png')

    # Keep rounded corners transparent on tabs and fill them for iOS.
    for volume in ['indonesia','japan']:
        for name,size in [('favicon',32),('apple-touch-icon',180)]:
            data=page.locator('#'+volume+' header img').evaluate("""(seal,size)=>{
                const canvas=document.createElement('canvas');
                canvas.width=canvas.height=size;
                const ctx=canvas.getContext('2d');
                if(size===180){
                    ctx.fillStyle=getComputedStyle(seal.parentElement).color;
                    ctx.fillRect(0,0,size,size)
                }
                ctx.drawImage(seal,0,0,size,size);
                return canvas.toDataURL().split(',')[1]
            }""",size)
            Path(volume,name+'.png').write_bytes(b64decode(data))
    page.close()
    stage()

def check_splitter(p,touch=None):
    # Start on a zoomed chart, with a scrolled reader open.
    url=p.url
    # Japan’s shorter entries fit on desktop. Use the two halls of Nishi Hongan-ji.
    p.locator('.row').nth(54 if url.endswith('/japan/') else 16).press('Enter')
    p.wait_for_selector('#entry')
    location=p.url
    reader=p.locator('#entry .page')
    reader.evaluate('el=>el.scrollTop=100')
    divider=p.locator('#splitter')
    assert divider.get_attribute('role')=='separator'
    assert divider.get_attribute('aria-orientation')==('horizontal' if touch else 'vertical')
    axis='height' if touch else 'width'
    def sizes():
        p.wait_for_function('!frame.hasAttribute("data-resizing") && w===frame.clientWidth && h===frame.clientHeight')
        return [p.locator(id).bounding_box()[axis] for id in ['#panel','#map']]
    initial=sizes()
    camera=p.evaluate('saveCamera()')
    box=divider.bounding_box()
    x,y=box['x']+box['width']/2,box['y']+box['height']/2
    if touch:
        for event,points in [('Start',[dict(x=x,y=y)]),('Move',[dict(x=x,y=y-56)]),('End',[])]:
            touch.send('Input.dispatchTouchEvent',dict(type='touch'+event,touchPoints=points))
    else:
        p.mouse.move(x,y)
        p.mouse.down()
        p.mouse.move(x+56,y,steps=3)
        p.mouse.up()
    grown=sizes()
    # Fractional grid tracks can round at either end of the drag.
    assert abs(grown[0]-initial[0]-56)<=1 and abs(initial[1]-grown[1]-56)<=1,(initial,grown)
    assert p.url==location and p.evaluate('saveCamera()')==camera
    assert reader.evaluate('el=>el.scrollTop>0')
    p.locator('#back').click()
    p.wait_for_url(url)
    assert p.evaluate('list.scrollTop>0')
    if not touch:
        # Stacked and side-by-side splits have independent proportions.
        desktop=p.viewport_size
        p.set_viewport_size(dict(width=390,height=730))
        p.wait_for_selector('#splitter[aria-orientation="horizontal"]')
        p.wait_for_function('h===frame.clientHeight && h<400')
        p.set_viewport_size(desktop)
        p.wait_for_selector('#splitter[aria-orientation="vertical"]')
        assert sizes()==grown and p.evaluate('saveCamera()')==camera
    divider.focus()
    p.keyboard.press('ArrowDown' if touch else 'ArrowLeft')
    assert sizes()[0]<grown[0]
    for key,bound in [('Home','min'),('End','max')]:
        p.keyboard.press(key)
        index,chart=sizes()
        value=float(divider.get_attribute('aria-valuenow'))
        assert value==float(divider.get_attribute('aria-value'+bound))
        assert index>0 and chart>0 and p.evaluate('list.clientHeight>0')
        for selector in ['#search','#about','#plus']:
            p.locator(selector).click(trial=True)
    p.keyboard.press('Enter')
    assert sizes()==initial and p.evaluate('saveCamera()')==camera

def check_search(page,volume):
    page.locator('.skipMap').press('Enter')
    assert page.evaluate('document.activeElement===frame')
    field=page.locator('#search')
    # A bare number always identifies a pin, even when another site has a cave number.
    page.evaluate("""()=>{
        for(const site of sites){
            search.value=String(site.num);
            search.dispatchEvent(new Event('input'));
            if(within.length!==1||within[0]!==site)throw Error('Ambiguous rank '+site.num)
        }
    }""")
    field.fill('1')
    field.press('Enter')
    assert page.locator('#entry').is_visible() and '#' in page.url
    assert page.evaluate('entry.contains(document.activeElement) && active===sites[0]')
    page.locator('#back').click()
    page.wait_for_selector('#index')
    field.fill('🧭')
    assert page.locator('.empty').is_visible()
    if volume=='india':
        queries={'Konark Sun Temple':6,'Cave 26':17,'Eḷḷora':1,'महाराष्ट्र':1}
        city='Kolkata'
        # Accents survive on the map and in search results. Matching ignores them.
        assert page.evaluate("[...pilgrimageTowns.values()].some(([name])=>name==='Vrindāvan')")
        for query, label in [('Kawar Lake', 'Kawar Lake'), ('Bad Reserved Forest', 'Bād Reserved Forest')]:
            field.fill(query)
            assert page.get_by_role('button',name=f'Show {label} on map').is_visible()
        # Two island forts can compete for a single label on a narrow map.
        # A search must reveal the chosen name as well as centre the camera.
        for fort in ('Janjīra Fort','Kansa Fort'):
            field.fill(fort)
            page.get_by_role('button',name=f'Show {fort} on map').click()
            page.wait_for_function("""name=>!motion && !words.pending && words.some(i=>
                i.feature && i.str===name && i.t<=level/ratio &&
                Math.hypot(i.x*layoutZoom+tx-w/2,i.y*layoutZoom+ty-h/2)<1)""",arg=fort)
    elif volume=='indonesia':
        queries={'Jawa Tengah':1,'Candi Borobudur':1,'Jogja':2}
        city='Medan'
        assert page.evaluate("detailTowns.some(([name])=>name==='Wör Bugaq')")
        assert page.evaluate("[...chartLandmarks,...localLandmarks].some(([name])=>name==='Gunúng Tobaru')")
    elif volume=='japan':
        queries={'法隆寺':3,'Horyu-ji':3,'清水寺':1,'todaiji nara':4,'toshogu nikko':6,
                 '京師':1,'奈良市 東大寺':4,'京都府 宇治市':2}
        city='京師'
        field.fill('Tokyo')
        assert page.evaluate('within.length')==0
        for query in ['Uji','Uji Kyoto']:
            field.fill(query)
            assert page.evaluate('within.map(s=>s.num)')==[2,31]
        # Both temples are on Mount Kōya. Only the hall uses it in its title.
        for query in ('Koyasan','Mount Kōya','Mt. Koya','高野山'):
            field.fill(query)
            assert page.evaluate('within.map(s=>s.num)')==[67,82],query
        field.fill('京都')
        matches=page.evaluate('within.map(s=>s.num)')
        field.fill('Kyoto')
        assert page.evaluate('within.map(s=>s.num)')==matches
        for query,view in [('京都','kyoto'),('奈良','nara'),('日光','nikko'),('Nikko','nikko')]:
            field.fill(query)
            page.locator('#list .place').click()
            page.wait_for_function('!motion')
            assert page.evaluate('[view,markers.length>0]')==[view,True],query
        # The full pagoda name also loosely matches Hōryū-ji in Nara.
        for query,rank in [('Tō-ji',16),('Jo-an',37),('Tō-ji Five-Story Pagoda',16)]:
            field.fill(query)
            first=page.locator('.row:visible').first
            assert first.evaluate('(row,n)=>row===sites[n-1].row',rank),query
            field.press('Enter')
            assert page.evaluate('active.num')==rank,query
            page.locator('#back').click()
            page.wait_for_url('**/japan/')
        for query in ('Lotus Hall','東大寺法華堂'):
            field.fill(query)
            if query=='Lotus Hall':
                field.press('Enter')
            else:
                page.locator('.row:visible').click()
            plate=page.locator('#complex[open] article:not([inert]) .plate img')
            assert 'Lotus Hall' in plate.get_attribute('alt')
            page.go_back()
            assert page.locator('#monument').inner_text()=='Tōdai-ji'
            page.go_back()
            page.wait_for_url('**/japan/')
        field.fill('54')
        page.locator('#map').press('ArrowRight')
        page.wait_for_function('!motion')
        origin=page.evaluate('saveCamera()')
        field.press('Enter')
        page.locator('#centre').click()
        page.wait_for_function('!motion')
        assert page.evaluate('saveCamera()')!=origin
        page.go_back()
        page.wait_for_selector('#index')
        page.wait_for_function('!motion')
        assert page.evaluate('saveCamera()')==origin
    else:
        return
    for query,rank in queries.items():
        field.fill(query)
        assert page.evaluate('within[0]?.num')==rank,query
        assert page.locator('.row:visible').count()<VOLUMES[volume].get('entries',50)
    field.fill(city)
    page.get_by_role('button',name=f'Show {city} on map').click()
    # The previous fort is already zoomed in. India's worker can still
    # be drawing the new view after the camera animation has finished.
    page.wait_for_function("""city=>{
        if(motion||(saveCamera().z ?? saveCamera().level)<=1)return false;
        const {lon:x,lat:y}=findPlace(normal(city));
        const [u,v]=typeof sheet==='undefined'?project(x,y):project(sheet,x,y);
        return Math.abs(u-w/2)<1&&Math.abs(v-h/2)<h*.1
    }""",arg=city)
    field.fill('1')
    page.locator('#showResult').click()
    page.wait_for_selector('.pin.on:visible')
    assert page.locator('#centre').inner_text().startswith('Centre')

def interactions(browser,url):
    for volume in VOLUMES:
        path=url+volume+'/'
        p=browser.new_page(viewport=dict(width=390,height=844),has_touch=True,reduced_motion='reduce')
        p.set_default_timeout(8000)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(path)
        p.wait_for_selector('#map[data-ready]')
        p.locator('.filters button').nth(1).click()
        p.locator('.filters button').nth(1).press('Enter')
        assert p.locator('.row:visible').count()==VOLUMES[volume].get('entries',50)
        camera=p.evaluate('saveCamera()')
        row=p.locator('.row').nth(32)
        row.press('Enter')
        p.wait_for_selector('#entry')
        before=p.evaluate('scrollTopBefore')
        assert before>0
        p.locator('#next').click()
        assert p.evaluate('saveCamera()')==camera,volume+' moved while paging'
        location=p.url
        p.go_back()
        p.wait_for_selector('#index')
        assert p.url==path and row.evaluate('r=>r===document.activeElement')
        # Fractional row edges round to an integer on scrollTop assignment.
        assert abs(p.evaluate('list.scrollTop')-before)<=1
        p.go_forward()
        p.wait_for_selector('#entry')
        assert p.url==location
        p.keyboard.press('Escape')
        p.wait_for_url(path)
        p.locator('#map').focus()
        p.keyboard.press('+')
        zoom='(saveCamera().z ?? saveCamera().level)'
        p.wait_for_function(zoom+'>1 && !motion')
        before_resize=p.evaluate(zoom)
        p.set_viewport_size(dict(width=390,height=730))
        p.wait_for_function('h===frame.clientHeight && h<400')
        assert abs(p.evaluate(zoom)-before_resize)<.001
        if volume=='indonesia':
            p.keyboard.press('+')
            p.keyboard.press('ArrowRight')
            assert not p.locator('#views [aria-pressed=true]').count()
            p.locator('[data-view=java]').click()
            p.locator('[data-view=all]').click()
            assert p.evaluate('sheet.z')==1
        p.locator('#map').press('0')
        p.wait_for_function(zoom+'===1')
        if volume=='japan':
            p.wait_for_selector('#map[data-painted]')
            assert set(p.evaluate(Path('tools/japan_explore.js').read_text()))==set(range(1,VOLUMES[volume]['entries']+1))
        if volume=='indonesia':
            assert p.locator('.pin:visible').count()==9
            p.locator('#locator').tap()
            assert p.locator('.pin:visible').count()==41
            p.locator('[data-view=all]').tap()
            p.locator('#search').fill('borobudur')
            p.locator('.pin[data-rank="1"]').wait_for()
            assert p.locator('#locator').is_hidden()
            p.locator('#search').fill('')
            p.locator('#locator').wait_for()
            p.locator('.row').first.tap()
            assert p.locator('.pin[data-rank="1"]').is_visible()
            assert p.evaluate('saveCamera().view==="all" && sheet.z===1')
            p.locator('#back').tap()
            assert p.locator('.pin:visible').count()==9
        session=p.context.new_cdp_session(p)
        def touch(event,*xs):
            points=[dict(x=x,y=135,id=n) for n,x in enumerate(xs)]
            session.send('Input.dispatchTouchEvent',dict(type='touch'+event,touchPoints=points))
        touch('Start',150,220)
        touch('Move',130,240)
        touch('Move',100,270)
        touch('End')
        p.wait_for_function(zoom+'>2')
        center='(saveCamera().x ?? saveCamera().cx)'
        old=p.evaluate(center)
        touch('Start',170)
        touch('Move',190)
        touch('Move',235)
        touch('End')
        p.wait_for_function(center+'!=='+str(old))
        assert p.url==path and not p.locator('#entry').is_visible()
        check_splitter(p,session)
        p.locator('#home').click()
        p.wait_for_function(zoom+'===1')
        p.set_viewport_size(dict(width=568,height=320))
        p.wait_for_function('h===320')
        assert p.locator('#search').bounding_box()['width']>=160
        p.set_viewport_size(dict(width=390,height=330))
        p.wait_for_function('h===frame.clientHeight && h<320')
        assert p.evaluate('list.clientHeight')>=100
        if volume=='indonesia':
            assert p.locator('#locator').is_visible()
            assert p.locator('.pin:visible').count()==9
        height=555 if volume=='japan' else 750
        p.set_viewport_size(dict(width=1040,height=height))
        p.wait_for_function(f'h==={height}')
        p.locator('#plus').click()
        p.wait_for_function(zoom+'>1 && !motion')
        if volume=='indonesia':
            # Below the old dividing line, a wheel gesture still moves
            # the archipelago. Keep the camera through a phone round trip.
            box=p.locator('#map').bounding_box()
            start=p.evaluate('saveCamera()')
            p.mouse.move(box['x']+box['width']*.6,box['y']+box['height']*.73)
            p.mouse.wheel(0,-160)
            p.wait_for_function('z=>sheet.z>z && !scheduled && !motion',arg=start['z'])
            atlas=p.evaluate('saveCamera()')
            assert atlas['y']<start['y']
            p.locator('[data-view=java]').click()
            fitted=p.evaluate('saveCamera()')
            p.locator('#map').press('+')
            p.wait_for_function('z=>sheet.z>z',arg=fitted['z'])
            p.keyboard.press('ArrowRight')
            java=p.evaluate('saveCamera()')
        check_splitter(p)
        if volume=='indonesia':
            assert p.evaluate('saveCamera()')==java
            p.locator('[data-view=all]').click()
            assert p.evaluate('sheet.z')==1
            p.locator('[data-view=java]').click()
            assert p.evaluate('saveCamera()')==fitted
        before_leaving=p.evaluate('saveCamera()')
        p.locator('#search').fill('a')
        p.locator('.filters button').nth(1).click()
        p.locator('#list').evaluate('list=>list.scrollTop=200')
        p.locator('.contents').click()
        p.wait_for_url(url)
        p.go_back()
        p.wait_for_selector('#map[data-ready]')
        assert p.evaluate('search.value==="a" && tradition!=="all" && list.scrollTop===200')
        assert p.evaluate('saveCamera()')==before_leaving,(before_leaving,p.evaluate('saveCamera()'))
        p.reload()
        p.wait_for_selector('#map[data-ready]')
        assert p.evaluate('search.value==="" && tradition==="all" && list.scrollTop===0')
        opening=VOLUMES[volume].get('opening')
        if opening:assert p.evaluate('saveCamera().view')==opening
        else:assert p.evaluate(zoom)==1
        check_search(p,volume)
        assert not errors,errors
        p.close()
        print(volume,'navigation, resize and touch passed')

def check_lettering(page):
    # Repaint into the real canvas and check the transformed ink against
    # the visible buttons. Exclude the two pixels of padding on each side.
    page.wait_for_selector('#map[data-painted]')
    conflicts=page.evaluate("""()=>{
        const frameBox=frame.getBoundingClientRect(),boxes=[],bad=[];
        for(const el of frame.querySelectorAll('#views,.zoom,#locator:not([hidden]),.pin:not([hidden])')){
            const r=el.getBoundingClientRect();
            boxes.push([r.left-frameBox.left,r.top-frameBox.top,r.right-frameBox.left,
                        r.bottom-frameBox.top,el.id||el.textContent])
        }
        const original=inscribe;
        inscribe=(word,x,y,...args)=>{
            const a=word.a-2,b=word.b-2,p=sheet;
            if(x-a<p.left||x+a>p.right||y-b<p.top||y+b>p.bottom)bad.push(word.label+' clipped');
            for(const [l,t,r,d,label] of boxes){
                if(x+a>l&&x-a<r&&y+b>t&&y-b<d)bad.push(word.label+' overlaps '+label)
            }
            boxes.push([x-a,y-b,x+a,y+b,word.label]);
            original(word,x,y,...args)
        };
        try{ draw() }finally{ inscribe=original }
        return bad
    }""")
    assert not conflicts,conflicts

def check_gestures(browser,url):
    p=browser.new_page(viewport=dict(width=390,height=844),has_touch=True,is_mobile=True,
                       device_scale_factor=2,reduced_motion='no-preference')
    p.set_default_timeout(8000)
    p.goto(url+'indonesia/#borobudur')
    p.wait_for_selector('#map[data-ready] .pin.on')
    def sample():
        p.wait_for_function("!scheduled && !motion")
        # Compare the visible DOM centres to projected ground coordinates.
        return p.evaluate("""()=>{
            const cam=sheet,box=frame.getBoundingClientRect(),offsets={};
            if(coastPrint&&coastPrint.s!==cam.s)throw Error('Coast stretched during zoom');
            for(const {s} of markers){
                const r=s.button.getBoundingClientRect(),[x,y]=project(cam,s.lon,s.lat);
                offsets[s.num]=[r.left+r.width/2-box.left-x,r.top+r.height/2-box.top-y]
            }
            return {z:cam.z,x:cam.x,offsets}
        }""")
    def drift(a,b):
        return ((a[0]-b[0])**2+(a[1]-b[1])**2)**.5
    # Keep the selected pin in frame as Java expands and collapses repeatedly.
    box=p.locator('.pin.on').bounding_box()
    p.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2)
    def wheel(delta):
        old=p.evaluate('sheet.z')
        p.mouse.wheel(0,delta)
        p.wait_for_function('old=>sheet.z!==old',arg=old)
        return sample()
    import math
    # Chromium can scale wheel deltas by the emulated device pixel ratio.
    first=wheel(-550)
    speed=math.log(first['z'])/550
    threshold=p.evaluate('sheet.javaPlan.base/sheet.base')
    last=wheel(-round(math.log(threshold*.997/first['z'])/speed))
    step=round(.006/speed)
    jumps=[]
    for delta in [-step,step]*4:
        now=wheel(delta)
        assert min(last['z'],now['z'])<threshold<max(last['z'],now['z'])
        jumps.append(drift(last['offsets']['1'],now['offsets']['1']))
        last=now
    p.locator('#back').click()
    p.locator('[data-view=java]').click()
    session=p.context.new_cdp_session(p)
    def touch(event,*xs):
        points=[dict(x=x,y=190,id=i) for i,x in enumerate(xs)]
        session.send('Input.dispatchTouchEvent',dict(type='touch'+event,touchPoints=points))
    start=sample()
    touch('Start',135,215)
    frames=[]
    for distance in range(45,141,5):
        touch('Move',175-distance,175+distance)
        frames.append(sample())
    touch('End')
    pinch=frames[-1]
    touch('Start',150)
    for x in range(160,251,10):
        touch('Move',x)
        frames.append(sample())
    touch('End')
    # A pan may translate the coastline by a fraction of a pixel.
    # At rest its ink should line up with the device pixels again.
    p.wait_for_function('!panTimer && !scheduled && !motion')
    assert p.evaluate("""()=>{
        if(!coastPrint)return true;
        const {image,width,height,left,top,s}=coastPrint;
        const [x,y]=project(sheet,left,top);
        return s===sheet.s && exactCopy(image,x,y,width,height,devicePixelRatio)
    }""")
    p.close()
    assert pinch['z']>3*start['z'] and frames[-1]['x']<pinch['x']
    shifts=[drift(offset,start['offsets'][num]) for frame in frames
            for num,offset in frame['offsets'].items()]
    assert len(shifts)>500
    print(f"Borobudur transition {max(jumps):.4f}px, maximum drift {max(shifts):.4f}px across {len(shifts)} samples")
    assert max(jumps)<2 and max(shifts)<1,(max(jumps),max(shifts))

def check_variety(samples):
    report=Path('test-results/feature-variety.csv')
    report.parent.mkdir(exist_ok=True)
    gaps={}
    with report.open('w',newline='') as stream:
        out=csv.writer(stream)
        out.writerow(['volume','viewport_px','location','longitude','latitude','approx_width_deg',
                      'zoom','towns','other_kinds','other_symbols','status'])
        for volume,width,views in samples:
            for v in views:
                kinds=' '.join(v['kinds'])
                out.writerow([volume,width,v['name'],v['lon'],v['lat'],v['span'],round(v['zoom'],2),
                              v['towns'],kinds,' '.join(v['symbols']),v['status']])
                if v['status']=='review':
                    key=f"{volume} {width} {v['lon']},{v['lat']} {v['name']}"
                    gaps.setdefault(key,[]).append(f"{v['span']}={kinds or 'none'}")
    # A new town can push a view over the review threshold without
    # displacing any detail. Highlight changes without requiring a quota.
    current={key+' '+' '.join(spans) for key,spans in gaps.items()}
    known={line for line in Path('tests/known-variety-gaps.txt').read_text().splitlines()
           if line and not line.startswith('#')}
    for line in sorted(current-known):print('New or changed close-up:',line)
    for line in sorted(known-current):print('Resolved or changed close-up:',line)
    if current-known:
        print(f'::warning::{len(current-known)} new or changed locations to review in {report}')
    if current:
        print(f'Feature variety review covers {len(current)} locations and layouts. See {report}')

def review_views(page,volume,width,views,areas):
    # Show counterexamples too. The busiest mixed view can still be dull,
    # and a sparse area can be a convincing portrait of its landscape.
    chosen=[v for v in views if v['status']=='review']
    for status,pick in [('mixed',max),('sparse',min)]:
        group=[v for v in views if v['status']==status]
        if group:chosen.append(pick(group,key=lambda v:v['towns']))
    for v in views:
        if v['span']=='max' and v['name'] in areas and v not in chosen:chosen.append(v)
    cards=[]
    for v in chosen:
        page.evaluate('v=>drawAt(v.zoom,v,true)',v)
        shot=page.locator('#map').screenshot(type='jpeg',quality=90,scale='css')
        title=f"{v['name']} · {v['zoom']:.1f}×"
        count='1 town' if v['towns']==1 else f"{v['towns']} towns"
        role='Review' if v['status']=='review' else 'Comparison'
        kinds=', '.join(v['kinds']).replace('-', ' ') or 'no other kinds counted'
        detail=f"{role} · {count} · {kinds}"
        cards.append(f'<details><summary><strong>{escape(title)}</strong><br>{escape(detail)}'
                     f'<img alt="{escape(title)}" src="data:image/jpeg;base64,{b64encode(shot).decode()}"></summary></details>')
    page.evaluate('drawAt(1,sites[0])')
    return f'<h2>{escape(volume.title())} · {width} px</h2><section>{"".join(cards)}</section>'

def write_gallery(gallery):
    header='''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Atlas close-ups</title><style>
body{margin:3vw;background:#faf8f2;color:#282720;font:16px/1.45 system-ui}
h1,h2,strong{font-family:Georgia,serif}h2{margin-top:2em}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(350px,100%),1fr));gap:24px}
details[open]{grid-column:1/-1}summary{cursor:zoom-in}details[open] summary{cursor:zoom-out}
img{display:block;max-width:100%;margin-top:10px}strong{font-size:19px}
</style><h1>Atlas close-ups</h1>
<p>The counts exclude monument pins and transport routes. Select a map to enlarge it.
What can you discover beyond the towns?</p>'''
    Path('test-results/map-review.html').write_text('\n'.join([header,*gallery]))

def check_minimap(page,mobile):
    toggle=page.get_by_role('button',name='Minimap',exact=True)
    region=page.locator('#region')
    def check(enabled):
        page.wait_for_selector('#map[data-painted]')
        assert toggle.get_attribute('aria-pressed')==str(enabled).lower()
        assert region.is_visible()==enabled
    check(not mobile)
    if mobile:toggle.tap()
    else:toggle.press('Space')
    check(mobile)
    page.reload()
    check(mobile)
    toggle.click()
    check(not mobile)

def check_pin_tip(p,rank):
    pin=p.locator(f'.pin[data-rank="{rank}"]')
    # The empty space between the roof and the name can hold a group
    # count. Hover each mark itself and require the tip to clear both.
    for layer in (0,1):
        r=pin.locator('canvas').nth(layer).bounding_box()
        p.mouse.move(r['x']+r['width']/2,r['y']+r['height']/2)
        assert p.evaluate("rank=>hover===sites[rank-1] && tip.classList.contains('visible')",rank)
        t=p.locator('#tip').bounding_box()
        assert t['y']+t['height'] <= pin.bounding_box()['y']
        p.mouse.move(0,0)

def check_zoom(browser,url):
    samples=[]
    gallery=[]
    for volume,config in VOLUMES.items():
        for width,height,dpr in [(1360,860,1),(390,844,2)]:
            # The sweep replaces rasterisation with draw-call recorders.
            # Give it a fresh, unfiltered layout and discard the page after it.
            p=browser.new_page(viewport=dict(width=width,height=height),device_scale_factor=dpr,
                               is_mobile=width<500,has_touch=width<500)
            try:
                p.goto(url+volume+'/')
                p.wait_for_selector('#map[data-painted]')
                if volume=='japan':check_minimap(p,width<500)
                p.add_script_tag(path='tools/zoom_sweep.js')
                if volume=='japan':
                    if width==1360:
                        check_pin_tip(p,1)
                    print(volume,width,'terrain and inscriptions',p.evaluate(Path('tools/japan_motion.js').read_text()))
                    continue
                # Measure real pixels before installing the draw-call recorders.
                p.add_script_tag(path='tests/positions.js')
                p.add_script_tag(path='tests/clutter.js')
                p.wait_for_function("!letteringPending() && penStatus()!=='starting'")
                contrast=p.evaluate('limits=>checkMapClutter(limits)',config.get('maxContrastRise'))
                print(volume,width,'contrast',contrast)
                print(volume,width,'spatial stability',p.evaluate(Path('tools/spatial.js').read_text()))
                p.add_script_tag(path='tests/variety.js')
                areas=config.get('reviewAreas',[])
                views=p.evaluate(Path('tools/variety.js').read_text(),areas)
                gallery.append(review_views(p,volume,width,views,{a['name'] for a in areas}))
                samples.append((volume,width,views))
                print(volume,width,'feature variety',
                      {s:sum(v['status']==s for v in views) for s in ['mixed','review','sparse']})
                p.emulate_media(reduced_motion='reduce')
                print(volume,width,'centred zoom',p.evaluate(Path('tools/centred_zoom.js').read_text()))
                if 'riverSites' in config:
                    p.add_script_tag(path='tests/river-ink.js')
                    renderer='river_density' if p.evaluate('seaChart') else 'india_river_density'
                    coverage=p.evaluate(Path(f'tools/{renderer}.js').read_text(),config['riverSites'])
                    print(volume,width,'river coverage',coverage)
                result=p.evaluate(Path('tools/zoom_motion.js').read_text(),config.get('maxLabelGapEm'))
                print(volume,width,'zoom in and out',result)
            except Exception as error:
                raise AssertionError(f'{volume} at {width}px failed the zoom sweep') from error
            finally:
                p.close()
    check_variety(samples)
    write_gallery(gallery)

def visible_ranks(page):
    return set(page.locator('.pin:visible:not([inert])').evaluate_all("""pins=>pins.map(pin=>{
        const r=pin.getBoundingClientRect();
        if(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)!==pin)
            throw Error(location.pathname+' obscured pin '+pin.dataset.rank);
        return +pin.dataset.rank
    })"""))

def check_centred_site(p):
    # Inuyama Castle normally takes the space needed by Jo-an at this scale.
    p.locator('.row').nth(36).press('Enter')
    p.locator('#centre').click()
    p.wait_for_selector('#map[data-painted]')
    pin=p.locator('.pin[data-rank="37"]')
    before=pin.bounding_box()
    assert before and pin.locator('canvas').count()==2
    # A recipient opens the link in a fresh document, without the
    # sender's camera or the priority given to Jo-an over the castle.
    p.locator('.copyLink').click()
    p.get_by_text('Link copied',exact=True).wait_for()
    link=p.evaluate('navigator.clipboard.readText()')
    assert link.endswith('/japan/#jo-an')
    recipient=p.context.browser.new_page(viewport=p.viewport_size)
    recipient.goto(link)
    recipient.wait_for_selector('#map[data-ready]')
    assert recipient.locator('.pin.on:visible canvas').count()==2
    assert recipient.evaluate('active.num===37 && camera.lon===active.lon && camera.lat===active.lat')
    recipient.goto(link.replace('/#','/?view=nara#'))
    recipient.wait_for_selector('#map[data-ready]')
    assert recipient.evaluate('active.num===37 && view==="nara"')
    recipient.close()
    for action in ('close','pin','escape','history','index','close'):
        if p.locator('#entry').is_hidden():
            pin.click()
            assert p.locator('#monument').inner_text()=='Jo-an'
        if action=='pin':
            pin.click()
        elif action=='escape':
            p.keyboard.press('Escape')
        elif action=='history':
            p.go_back()
        elif action=='index':
            p.locator('#back').click()
        else:
            p.locator('#entry .close').click()
        p.wait_for_url('**/japan/')
        p.wait_for_selector('#map[data-painted]')
        assert pin.bounding_box()==before and pin.locator('canvas').count()==2
    p.locator('.filters [data-f="shrine"]').click()
    p.wait_for_selector('#map[data-painted]')
    assert pin.is_hidden()
    p.locator('.filters [data-f="all"]').click()
    p.wait_for_selector('#map[data-painted]')
    assert p.evaluate('!focusSite')
    p.locator('.row').nth(36).press('Enter')
    p.locator('#centre').click()
    p.locator('#entry .close').click()
    p.locator('#home').click()
    p.wait_for_selector('#map[data-painted]')
    assert p.evaluate('!focusSite')
    # At Byōdō-in the oval can sit above its drawing to clear the bank.
    # The tooltip must clear the entire pair.
    p.locator('.row').nth(1).click()
    p.locator('#centre').click()
    p.wait_for_selector('#map[data-painted]')
    check_pin_tip(p,2)
    p.locator('#back').click()
    p.wait_for_url('**/japan/')

def check_buildings(p):
    # Moving between buildings should leave the map and the reader in place.
    p.locator('.row').nth(3).press('Enter')
    gate=p.locator('.buildings button').nth(1)
    gate.scroll_into_view_if_needed()
    position='[saveCamera(),document.querySelector("#entry .page").scrollTop]'
    before=p.evaluate(position)
    gate.click()
    plate=p.locator('#complex article:not([inert]) .plate[data-state=ready] img')
    plate.wait_for()
    assert 'Great South Gate' in plate.get_attribute('alt')
    p.locator('.building-mark').last.click()
    plate.wait_for()
    assert 'Lotus Hall' in plate.get_attribute('alt')
    p.locator('.plan-key [aria-pressed=true]').press('ArrowRight')
    plate.wait_for()
    assert 'Great Buddha Hall' in plate.get_attribute('alt')
    plate.click()
    p.wait_for_selector('#print[open]')
    p.go_back()
    p.wait_for_selector('#print',state='hidden')
    assert plate.is_visible()
    p.go_forward()
    p.wait_for_selector('#print[open]')
    p.locator('#print .close').click()
    p.wait_for_function('!history.state?.buildingPhoto')
    assert plate.is_visible()
    p.go_back()
    p.wait_for_selector('#complex',state='hidden')
    assert p.evaluate(position)==before
    # A quick Back then Forward can reopen the site photo before the
    # previous close event arrives. Replay that ordering in one turn.
    reader_url=p.url
    p.locator('#entry .plate[data-state=ready]').click()
    p.wait_for_selector('#print[open]')
    p.evaluate("""()=>new Promise(resolve=>{
        $('#print').addEventListener('close',()=>resolve(true),{once:true});
        openFragment()
    })""")
    assert p.locator('#print').is_visible()
    p.keyboard.press('Escape')
    p.wait_for_url(reader_url)
    assert p.locator('#print').is_hidden()
    p.locator('#back').click()
    p.wait_for_selector('#index')

def check(browser,url):
    errors=[]
    p=browser.new_page(permissions=['clipboard-read','clipboard-write'])
    p.set_default_timeout(6000)
    p.on('pageerror',lambda error:errors.append(str(error)))
    p.on('response',lambda r:errors.append(r.url) if r.status>=400 else None)
    show(p,url)
    assert p.locator('h1').inner_text()=='An Atlas of Monuments'
    links=p.locator('nav a').evaluate_all("links=>links.map(a=>a.getAttribute('href')).sort()")
    assert links==sorted(volume+'/' for volume in VOLUMES),('Contents and registered volumes differ',links,list(VOLUMES))
    p.emulate_media(reduced_motion='reduce')
    for volume,config in VOLUMES.items():
        p.locator(f'nav a[href="{volume}/"]').press('Enter')
        p.wait_for_selector('#map[data-ready]')
        expected=config['fonts']
        loaded=p.evaluate("[...document.fonts].filter(f=>f.status==='loaded').map(f=>f.family)")
        assert expected and all(f in loaded for f in expected),(volume,expected,loaded)
        count=config.get('entries',50)
        assert p.locator('.row').count()==count
        if 'opening' in config:
            assert p.evaluate('saveCamera().view')==config['opening']
            if volume=='japan':
                here=p.evaluate('saveCamera()')
                shortcuts=p.locator('#views > :visible')
                assert shortcuts.all_text_contents()==['日本','京都','奈良']
                # The inset counts only the matching sites outside the frame.
                local=p.evaluate('within.filter(inView).length')
                assert not p.locator('#region').inner_text()
                label=p.locator('#region').get_attribute('aria-label')
                p.locator('#region').press('Enter')
                p.wait_for_selector('#map[data-painted]')
                extra=p.evaluate('within.filter(inView).length')-local
                assert extra>0 and label==f'Zoom out for {extra} more sites'
                assert shortcuts.all_text_contents()==['日本','京都','奈良']
                p.locator('[data-view=kyoto]').click()
                p.wait_for_selector('#map[data-painted]')
                assert p.evaluate('saveCamera()')==here
                p.locator('.site-group:visible:not([inert])').first.click()
                p.wait_for_selector('#map[data-painted]')
                assert p.evaluate('saveCamera().z')>here['z']
                assert shortcuts.all_text_contents()==['日本','京都','奈良']
            p.locator('#home').click()
            p.wait_for_function('!motion')
        # A volume can distribute its pins across the overview and shortcuts.
        home=p.evaluate('saveCamera()')
        opening=visible_ranks(p)
        ranks=opening.copy()
        for shortcut in p.locator('#views [data-view]').all():
            shortcut.click()
            p.wait_for_selector('#map[data-painted]')
            assert shortcut.get_attribute('aria-pressed')=='true',(volume,shortcut.inner_text())
            ranks.update(visible_ranks(p))
            # Each shortcut must lead back to the same full map by zoom alone.
            zoom='(saveCamera().z ?? saveCamera().level)'
            while (before:=p.evaluate(zoom))>1:
                assert p.locator('#minus').is_enabled(),(volume,shortcut.inner_text())
                p.locator('#map').press('-')
                p.wait_for_function('before=>'+zoom+'<before',arg=before)
            p.wait_for_selector('#minus:disabled')
            p.wait_for_selector('#map[data-painted]')
            assert p.evaluate('saveCamera()')==home,(volume,shortcut.inner_text())
            assert visible_ranks(p)==opening,(volume,shortcut.inner_text())
        expected=set(range(1,count+1))
        if volume=='japan':
            assert set(p.evaluate(Path('tools/japan_explore.js').read_text()))==expected
            assert p.evaluate('saveCamera()')==home
            # The index also reaches sites too close together for the shortcuts.
            for rank in sorted(expected-ranks):
                p.evaluate('rank=>{select(sites[rank-1]);centreButton.click();stopMotion()}',rank)
                assert rank in visible_ranks(p),(volume,rank)
                ranks.add(rank)
            p.locator('#back').click()
            p.wait_for_selector('#index')
            check_centred_site(p)
            check_buildings(p)
        assert ranks==expected,(volume,'unreachable or unexpected ranks',ranks^expected)
        p.locator('.contents').click()
        p.wait_for_url(url)
    p.emulate_media(reduced_motion='no-preference')
    p.locator('nav a[href="indonesia/"]').click()
    p.wait_for_selector('#map[data-ready]')
    for width,height in [(320,568),(390,844),(568,320),(734,550),(760,600),(761,600),(768,1024),(820,545),(900,720),(1024,768),(1360,860)]:
        p.set_viewport_size(dict(width=width,height=height))
        p.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))')
        p.wait_for_function('!frame.hasAttribute("data-resizing") && w===frame.clientWidth && h===frame.clientHeight')
        assert p.evaluate('document.body.scrollWidth<=innerWidth')
        ranks=set()
        for view,count in [('all',9),('java',41)]:
            if view=='java':
                p.locator('#locator').press('Enter')
                p.wait_for_function('!motion')
            assert p.locator('#views [aria-pressed=true]').get_attribute('data-view')==view
            assert p.evaluate('sheet.bottom-sheet.top > h*.85')
            buttons=p.locator('.pin:visible')
            assert buttons.count()==count,(width,height,count)
            check_lettering(p)
            ranks.update(visible_ranks(p))
        assert ranks==set(range(1,51))
        p.locator('[data-view=all]').click()
        p.wait_for_function('!motion')
        if width in (390,1360):
            print(width,'motion and town counts (min, median, max)',p.evaluate(Path('tools/chart_motion.js').read_text()))
        print(width,height,len(ranks))
    p.locator('#about').click()
    with p.expect_popup() as popup:
        p.locator('#info a[href="pen.html"]').click()
    proof=popup.value
    proof.wait_for_load_state()
    assert proof.evaluate('document.images.length===5 && [...document.images].every(i=>i.naturalWidth)')
    for width in [960,320]:
        proof.set_viewport_size(dict(width=width,height=720))
        proof.evaluate('document.fonts.ready.then(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true)))))')
        assert proof.evaluate('document.body.scrollWidth<=innerWidth')
        # Compare the canvas pixels directly so scrolling to a control
        # cannot change the position at which the browser takes the sample.
        canvas=proof.locator('#stroke canvas')
        def impression():
            return canvas.evaluate('el=>el.toDataURL()')
        ink,wash,trace=[proof.locator('#'+name) for name in ['showInk','showWash','trace']]
        reset=proof.locator('#reset')
        assert ink.is_checked() and wash.is_checked() and not trace.is_checked()
        initial=impression()
        for setting in ['nib','spread','grain']:
            proof.locator('#'+setting).press('End')
            assert impression()!=initial,setting
            reset.click()
            assert impression()==initial
        # Each layer must ignore the other layer's settings.
        wash.uncheck()
        ink_only=impression()
        proof.locator('#spread').press('End')
        assert impression()==ink_only
        ink.uncheck()
        paper=impression()
        wash.check()
        wash_only=impression()
        for setting in ['nib','grain']:
            proof.locator('#'+setting).press('End')
            assert impression()==wash_only,setting
        wash.uncheck()
        assert impression()==paper
        trace.check()
        assert len({initial,ink_only,wash_only,paper,impression()})==5
        reset.click()
        assert ink.is_checked() and wash.is_checked() and not trace.is_checked()
        assert impression()==initial
        # A fresh wash must register on exactly the same pen drawing.
        rose=proof.locator('#roseProof')
        def plate():
            return rose.evaluate('el=>el.toDataURL()')
        wash=plate()
        steps=proof.locator('.steps button')
        steps.nth(0).click()
        bearings=plate()
        steps.nth(1).press('Enter')
        assert len({wash,bearings,plate()})==3
        steps.nth(2).click()
        assert plate()==wash and impression()==initial
        assert proof.locator('.steps [aria-pressed=true]').inner_text()=='Wash'
    proof.close()
    p.keyboard.press('Escape')
    p.locator('#locator').click()
    p.wait_for_function('!motion')
    assert p.evaluate('saveCamera().view==="java" && sheet.z>1')
    pin=p.locator('.pin[data-rank="1"]')
    before=pin.bounding_box()
    pin.click()
    assert p.url==url+'indonesia/#borobudur'
    assert before==pin.bounding_box()
    assert '° S' in p.locator('.coords').inner_text()
    p.locator('.plate').click()
    p.locator('#print[open]').wait_for()
    p.keyboard.press('Escape')
    p.locator('#print').wait_for(state='hidden')
    p.locator('.copyLink').click()
    p.get_by_text('Link copied',exact=True).wait_for()
    assert p.evaluate('navigator.clipboard.readText()')==p.url
    p.reload()
    assert p.locator('#monument').inner_text()=='Borobudur'
    p.locator('#next').click()
    p.locator('#centre').click()
    p.locator('#back').click()
    p.locator('#home').click()
    p.locator('[data-view=yogya]').click()
    p.locator('#map').focus()
    for key in ['+','ArrowRight','0']: p.keyboard.press(key)
    p.locator('button[data-f=fort]').first.click()
    assert p.locator('.row:visible').count()==4
    p.locator('#search').fill('zzzzzz')
    p.get_by_text('Clear filters').click()
    assert p.locator('.row:visible').count()==50
    p.locator('#search').fill('gunongan')
    p.locator('#search').press('Enter')
    assert '° N' in p.locator('.coords').inner_text()
    assert not errors,errors
    p.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--refresh',action='store_true')
    parser.add_argument('--cards',action='store_true',help='render only the cards and their icons')
    args=parser.parse_args()
    stage()
    with serve() as url:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
            if args.refresh:refresh(browser,url)
            if args.cards or args.refresh:refresh_cards(browser,url)
            if not args.cards:
                check_zoom(browser,url)
                check(browser,url)
                interactions(browser,url)
                check_gestures(browser,url)
                check_responsive(browser,url,VOLUMES)
            browser.close()

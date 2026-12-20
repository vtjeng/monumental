"""Smoke test the staged website. With --refresh, render map crops and social cards."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse, os, subprocess, threading
from playwright.sync_api import sync_playwright
from PIL import Image

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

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
        page.wait_for_selector('#map[data-ready]')
        page.add_style_tag(content='#map>*:not(canvas){visibility:hidden!important}')
        if volume=='indonesia':
            page.evaluate("""() => {
                const p=panes[0]; p.x=111;p.y=-2.7;p.s=18;p.z=2;
                c.clearRect(0,0,w,h);paintWater(p);paintWords(p,[[215,317,315,405]]);rose(264,366,36);
            }""")
        else:
            page.evaluate('within=[];draw()')
        rect=page.locator('#map').bounding_box()
        x,y=(87,218) if volume=='india' else (200,161)
        path=Path('series/'+volume+'.webp')
        raw=page.screenshot(clip=dict(x=rect['x']+x,y=y,width=520,height=285))
        from io import BytesIO
        Image.open(BytesIO(raw)).save(path,quality=91)
    page.close()
    stage()
    page=browser.new_page(viewport={'width':1200,'height':630})
    for volume in ['series','indonesia']:
        show(page,url)
        page.add_style_tag(content="""
            body{height:606px;overflow:hidden}main{padding:0;width:1080px}
            h1{font-size:76px;margin-bottom:10px}
            nav{margin:24px 0 0;gap:40px}figure{margin:0}h2{margin:14px 0 0;font-size:35px}
            .volume,footer,small,.open,nav p,header p{display:none}
        """)
        if volume=='indonesia':
            page.evaluate("""() => {
              document.querySelector('h1').textContent='Monumental Indonesia';
              document.querySelector('.imprint').innerText='Fifty structures from before 1800';
              document.querySelector('nav').innerHTML='<img src="indonesia/plates/photo-1.webp" style="width:630px;margin:auto;border:3px double #333;padding:4px">';
              document.querySelector('nav').style.display='block';
            }""")
        page.evaluate('document.fonts.ready')
        page.evaluate("Promise.all([...document.images].map(i=>i.decode()))")
        path=volume+'/social-card.png'
        page.screenshot(path=path)
        subprocess.run(['convert',path,'-colors','256','-strip',path],check=True)
    page.close()
    stage()

def check(browser,url):
    errors=[]
    p=browser.new_page(permissions=['clipboard-read','clipboard-write'])
    p.set_default_timeout(6000)
    p.on('pageerror',lambda error:errors.append(str(error)))
    p.on('response',lambda r:errors.append(r.url) if r.status>=400 else None)
    show(p,url)
    assert p.locator('h1').inner_text()=='An Atlas of Monuments'
    for volume in ['india','indonesia']:
        p.locator(f'nav a[href="{volume}/"]').press('Enter')
        p.wait_for_selector('#map[data-ready]')
        assert p.locator('.row').count()==50
        p.locator('.contents').click()
        p.wait_for_url(url)
    p.locator('nav a').last.click()
    p.wait_for_selector('#map[data-ready]')
    for width,height in [(320,568),(390,844),(768,1024),(1024,768),(1360,860)]:
        p.set_viewport_size(dict(width=width,height=height))
        p.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))')
        assert p.evaluate('document.body.scrollWidth<=innerWidth')
        count=p.locator('.pin:visible').count()
        print(width,height,count)
        assert count==50
        assert p.evaluate("""[...document.querySelectorAll('.pin')].every(b=>{
           const r=b.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===b
        })""")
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
    args=parser.parse_args()
    stage()
    with ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory='public')) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        url=f'http://127.0.0.1:{server.server_port}/'
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
            if args.refresh:refresh(browser,url)
            check(browser,url)
            browser.close()
        server.shutdown()

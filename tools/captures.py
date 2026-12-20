"""Capture or check README views. Run from the checkout root."""
from argparse import ArgumentParser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
from tempfile import TemporaryDirectory
from PIL import Image,ImageChops,ImageStat
from playwright.sync_api import sync_playwright
import subprocess

parser=ArgumentParser()
parser.add_argument('--refresh',action='store_true')
args=parser.parse_args()
demo=Path('india/demo')
out=Path('test-results')
out.mkdir(exist_ok=True)
scenes={'atlas':('',1360,860),'mountain-detail':('?view=32.65,77.5,6.5',1360,860),'mobile-entry':('',390,844)}
if args.refresh:
    subprocess.run(['python3','tools/masthead.py'],check=True)
    subprocess.run(['bash','tools/imprint.sh'],check=True)
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def settle(p):
    p.locator('#map[data-ready][data-painted]').wait_for()
    p.evaluate('document.fonts.ready.then(()=>true)')
    p.evaluate('Promise.all([...document.images].filter(i=>i.offsetWidth).map(i=>i.decode()))')
    # A close view first uses the overview until the worker returns.
    if '?' in p.url:
        p.wait_for_function('typeof detail!=="undefined" && detail && covers(detail)')
    p.evaluate('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))')

def check_sharing(p):
    button=p.get_by_role('button',name='Copy link',exact=True)
    button.press('Enter')
    p.get_by_text('Link copied',exact=True).wait_for()
    assert p.evaluate('navigator.clipboard.readText()')==url+'#ellora-kailasa-temple'
    p.reload()
    settle(p)
    assert p.locator('#monument').inner_text()=='Kailasa Temple'
    p.locator('#next').click()
    assert p.url.endswith('#ajanta-cave-1')
    p.locator('#back').click()
    assert p.url==url
    p.goto(url+'#not-an-entry')
    p.locator('#index').wait_for()
    p.wait_for_url(url)

def check_about(p):
    p.get_by_role('button',name='About this atlas').click()
    note=p.locator('#info .kicker + .atlas-note')
    note.wait_for()
    text=' '.join(note.inner_text().split())
    assert 'AI model 6.3 Astra' in text and 'ranked' in text
    box=note.bounding_box()
    assert 0 <= box['x'] and box['x']+box['width'] <= p.viewport_size['width']
    assert 0 <= box['y'] and box['y']+box['height'] <= p.viewport_size['height']
    assert note.evaluate("""el => el.scrollWidth <= el.clientWidth &&
        getComputedStyle(el).backgroundColor !== 'rgba(0, 0, 0, 0)' &&
        getComputedStyle(el).backgroundColor !== getComputedStyle(el.closest('dialog')).backgroundColor""")
    p.keyboard.press('Escape')
    p.locator('#info').wait_for(state='hidden')

def capture(browser,name,query,w,h,folder):
    mobile=w<500
    page=browser.new_page(viewport={'width':w,'height':h},device_scale_factor=1,
                          has_touch=mobile,permissions=['clipboard-write','clipboard-read'])
    page.goto(url+query)
    settle(page)
    pin=page.locator('.pin[data-rank="1"]')
    if mobile:
        before=pin.bounding_box()
        page.locator('.row').first.tap()
        settle(page)
        assert before==pin.bounding_box()
    elif name=='atlas':
        page.get_by_role('button',name='Fit India').click()
        page.mouse.move(1,1)
        settle(page)
    frame=folder/(name+'.png')
    page.screenshot(path=frame)
    if mobile:check_sharing(page)
    if mobile or name=='atlas':check_about(page)
    page.close()
    return Image.open(frame).convert('RGB')

subprocess.run(['node','tools/stage.mjs'],check=True)
server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory='public'))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/india/'
failed=[]
try:
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser=pw.chromium.launch(args=['--disable-blink-features=OverlayScrollbars','--disable-features=OverlayScrollbar'],ignore_default_args=['--hide-scrollbars'])
        for name,scene in scenes.items():
            image=capture(browser,name,*scene,Path(tmp))
            path=demo/(name+'.jpg')
            if args.refresh:
                image.save(path,quality=94,subsampling=0)
                continue
            if not path.exists():
                image.save(out/(name+".png"))
                failed.append(name)
                continue
            expected=Image.open(path).convert('RGB')
            # Compare at quarter scale to attenuate JPEG and font hinting noise.
            size=tuple(n//4 for n in image.size)
            diff=ImageChops.difference(image.resize(size),expected.resize(size))
            error=sum(ImageStat.Stat(diff).mean)/3
            print(name,'mean channel error',round(error,3))
            if image.size!=expected.size or error>3:
                image.save(out/(name+'.png'))
                diff.point(lambda v:min(255,v*5)).save(out/(name+'-diff.png'))
                failed.append(name)
        browser.close()
finally:
    server.shutdown()
    server.server_close()
if set(p.stem for p in demo.glob('*'))!=set(scenes) or failed:
    raise SystemExit('Review missing, extra or changed captures: '+', '.join(failed))

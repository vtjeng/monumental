"""Benchmark the staged atlas in headless Chromium. Run npm run build first.

Each navigation uses a fresh browser context and a cold HTTP cache. The Chromium
process and host caches are shared. Set CHROMIUM to override Playwright's binary.
Each drag has 20 steps, moving 180 CSS pixels right on desktop (1360×860, DPR 1)
or 120 up using emulated touch on mobile (390×844, DPR 2).

All times are milliseconds. Index and map are the first animation callbacks
with the respective data-ready flags. Load gap is the longest callback interval
from probe installation until the drag, including at least 450 ms after map
readiness. Drag p95 measures callback intervals while holding the divider.

From pointer release, paint is Chromium Event Timing's next presentation
(rounded to 8 ms). Events may be omitted, including those shorter than 16 ms.
Layout is the first frame after resizing where pane and map dimensions match.
Detail requires the renderer's data-painted flag at those dimensions. Neither
layout nor detail measures screen presentation. Older builds may lack the flag.
"""
import argparse
from contextlib import ExitStack
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
from statistics import median
from threading import Thread

from playwright.sync_api import Error, sync_playwright

VOLUMES = ('india', 'indonesia')
DEVICES = {'desktop': (1360, 860, 1), 'mobile': (390, 844, 2)}

# Install before page scripts. Reading performance.now() on callback entry
# includes stalls that are invisible in the scheduled animation timestamps.
PROBE = """(() => {
  const m = window.atlasBenchmark = {frames:[performance.now()], live:false};
  if (PerformanceObserver.supportedEntryTypes.includes('event')) {
    new PerformanceObserver(list => {
      for (const e of list.getEntries()) {
        if (e.name === 'pointerup' && Math.abs(e.startTime - m.up) < 1)
          m.paint = e.duration;
      }
    }).observe({type:'event', durationThreshold:16});
  }
  let map;
  addEventListener('pointerdown', e => {
    if (e.target.id === 'splitter') m.down = e.timeStamp;
  }, true);
  addEventListener('pointerup', e => {
    if (m.down) m.up = e.timeStamp;
  }, true);
  function tick() {
    const t = performance.now();
    m.frames.push(t);
    if (!m.index && document.querySelector('#panel[data-ready]')) m.index = t;
    if (!m.map && (map = document.querySelector('#map[data-ready]'))) {
      m.map = t;
      m.start = [map.clientWidth, map.clientHeight];
      new ResizeObserver(() => {
        if (m.down && !m.up) m.live = true;
      }).observe(map);
    }
    // Older builds did not mark either ongoing resizes or completed detail.
    if (map?.matches('[data-painted],[data-resizing]')) m.hasDetail = true;
    if (m.up && !m.layout && !map.hasAttribute('data-resizing')) {
      const size = [map.clientWidth, map.clientHeight];
      if (size.some((n,i) => n !== m.start[i]) && w === size[0] && h === size[1]) {
        m.layout = t;
        m.end = size;
      }
    }
    if (m.layout && !m.detail && map.hasAttribute('data-painted')) m.detail = t;
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
})();"""


def drag(page, mobile):
    box = page.locator('#splitter').bounding_box()
    if not box:
        raise ValueError('No visible divider')
    x, y = (box['x'] + box['width']/2, box['y'] + box['height']/2)
    if mobile:
        session = page.context.new_cdp_session(page)

        def touch(event, points):
            session.send('Input.dispatchTouchEvent', {'type': 'touch'+event, 'touchPoints': points})

        touch('Start', [dict(x=x, y=y)])
        for step in range(1, 21):
            touch('Move', [dict(x=x, y=y-6*step)])
        touch('End', [])
    else:
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x+180, y, steps=20)
        page.mouse.up()


def timings(m, mobile):
    axis, distance = (1, 120) if mobile else (0, 180)
    if abs(m['start'][axis] - m['end'][axis] - distance) > 1:
        raise ValueError(f"Unexpected map resize {m['start']} to {m['end']}")
    intervals = list(zip(m['frames'], m['frames'][1:]))
    gaps = sorted(b-a for a, b in intervals if m['down'] < a < b < m['up'])
    if not gaps:
        raise ValueError('No animation frames during the drag')
    return dict(index=m['index'], map=m['map'],
                loadGap=max(b-a for a, b in intervals if b < m['down']),
                dragP95=gaps[math.ceil(.95*len(gaps))-1], paint=m.get('paint'),
                layout=m['layout']-m['up'],
                detail=m['detail']-m['up'] if 'detail' in m else None)


def measure(browser, url, device):
    width, height, scale = DEVICES[device]
    mobile = device == 'mobile'
    with browser.new_context(viewport=dict(width=width, height=height), device_scale_factor=scale,
                             has_touch=mobile, is_mobile=mobile) as context:
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.add_init_script(PROBE)
        page.set_default_timeout(60000)
        try:
            page.goto(url, wait_until='commit')
            page.wait_for_function("""() => {
                const m = atlasBenchmark;
                return m.index && m.map && performance.now() > m.map + 450 &&
                       (typeof words === 'undefined' || !words.pending)
            }""")
            drag(page, mobile)
            page.wait_for_function("""() => {
                const m = atlasBenchmark;
                return m.layout && performance.now() > m.layout + 450 && (!m.hasDetail || m.detail)
            }""")
            sample = page.evaluate('atlasBenchmark')
        finally:
            if errors:
                raise ValueError(errors[0])
    return dict(ms=timings(sample, mobile), live=sample['live'], samples=sample)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(stack, directory):
    for volume in VOLUMES:
        if not (directory / volume / 'index.html').is_file():
            raise ValueError(f'{directory} needs a staged {volume}/index.html. Run npm run build first.')
    server = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=directory)))
    Thread(target=server.serve_forever, daemon=True).start()
    stack.callback(server.shutdown)
    return f'http://127.0.0.1:{server.server_port}'


def report(cases):
    print('Medians in ms. Live counts runs where the map pane resized during the drag.')
    print('Paint uses only reported events. Seen counts them. A dash means unavailable.')
    keys = next(iter(cases.values()))[0]['ms']
    print(f"{'Build / volume / device':<29}", *(f'{k:>8}' for k in keys), '  Seen   Live')
    result = {}
    for name, trials in cases.items():
        ms = {}
        for key in keys:
            values = [run['ms'][key] for run in trials if run['ms'][key] is not None]
            ms[key] = median(values) if values else None
        seen = sum(run['ms']['paint'] is not None for run in trials)
        live = sum(run['live'] for run in trials)
        result[name] = dict(median_ms=ms, paint_events=seen, live_drags=live, runs=trials)
        values = [f'{v:8.1f}' if v is not None else '       -' for v in ms.values()]
        print(f'{name:<29}', *values, f'{seen:3}/{len(trials)} {live:4}/{len(trials)}')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--site', type=Path, default=Path('public'), help='staged root (default public)')
    parser.add_argument('--compare', type=Path, help='second staged root, alternating order each round')
    parser.add_argument('--runs', type=int, default=3, help='runs per case (default 3)')
    parser.add_argument('--json', type=Path, help='write medians and individual frame samples')
    args = parser.parse_args()
    if args.runs < 1:
        parser.error('--runs must be positive')
    roots = {'site': args.site}
    if args.compare:
        roots['compare'] = args.compare
    cases = {}
    with ExitStack() as stack:
        urls = [(name, serve(stack, path)) for name, path in roots.items()]
        pw = stack.enter_context(sync_playwright())
        browser = stack.enter_context(pw.chromium.launch(executable_path=os.getenv('CHROMIUM')))
        for i in range(args.runs):
            for volume in VOLUMES:
                for device in DEVICES:
                    for build, url in (urls[::-1] if i % 2 else urls):
                        name = f'{build} {volume} {device}'
                        print(f'Run {i+1}/{args.runs}  {name}', flush=True)
                        trial = measure(browser, f'{url}/{volume}/', device)
                        cases.setdefault(name, []).append(trial)
        data = dict(chromium=browser.version, sites=roots, devices=DEVICES, cases=report(cases))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(data, default=str, allow_nan=False, indent=2)+'\n')


if __name__ == '__main__':
    try:
        main()
    except (Error, OSError, ValueError) as error:
        raise SystemExit(f'Benchmark failed. {error}') from error

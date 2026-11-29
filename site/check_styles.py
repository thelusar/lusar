"""Verify appearance selection, independent colour modes, persistence and layouts."""
import argparse
import json
import subprocess
import tempfile
import threading
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import serve
from check_checkout import EDGE
from check_launch import PAGES

PRODUCT = next((serve.ROOT / 'dist/catalog/product').glob('*/index.html')).parent.name
STYLE_PAGES = ['', 'catalog', 'cart', 'checkout', 'account', 'favorites', 'compare', 'search', 'ai', 'catalog/product/' + PRODUCT, *PAGES]

CHECK = r'''<!doctype html><meta charset="utf-8"><output>WAIT</output><iframe width="1440" height="1050"></iframe>
<script>
(async()=>{const f=document.querySelector('iframe'),out=document.querySelector('output');
const tick=()=>new Promise(r=>setTimeout(r,15));
const require=(v,msg)=>{if(!v)throw Error(msg)};
const open=path=>new Promise(r=>{f.onload=r;f.src=path});let count=0;
try{localStorage.setItem('lusar-cookie-choice-v1','essential');localStorage.setItem('lusar-style','unknown');
await open('/contacts');let d=f.contentDocument,w=f.contentWindow;
require(d.documentElement.dataset.style==='classic','Invalid preference fallback');
let trigger=d.querySelector('#style-toggle');trigger.click();
require(!d.querySelector('#style-panel').hidden,'Chooser opens');
d.activeElement.dispatchEvent(new w.KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
require(d.documentElement.dataset.style==='signature','Arrow key selection');
d.activeElement.dispatchEvent(new w.KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
require(d.querySelector('#style-panel').hidden&&d.activeElement===trigger,'Escape restores focus');
d.querySelector('#theme-toggle').click();
require(d.documentElement.dataset.style==='signature','Colour mode changed style');
await open('/payment');d=f.contentDocument;
require(d.documentElement.dataset.style==='signature'&&d.documentElement.dataset.theme==='light','Navigation persistence');
await open('/payment');d=f.contentDocument;
require(d.documentElement.dataset.style==='signature','Reload persistence');
for(const path of PAGES){await open('/'+path);d=f.contentDocument;w=f.contentWindow;
const originalScene=d.querySelector('#scene-image')?.getAttribute('src');
const atmosphere=d.querySelector('.era-atmosphere');
require(atmosphere?.getAttribute('aria-hidden')==='true','Decorative layer exposed to assistive technology');
require(w.getComputedStyle(atmosphere).pointerEvents==='none','Decoration captures input');
for(const style of ['classic','signature','palace','future']){
d.querySelector('#style-toggle').click();d.querySelector('[data-style-choice='+style+']').click();
require(localStorage.getItem('lusar-style')===style,'Saved choice');
require((w.getComputedStyle(atmosphere).display!=='none')===['palace','future'].includes(style),'Era decoration leaked into another style');
if(style==='future')require(w.getComputedStyle(d.querySelector('.era-future')).animationName==='none','Reduced motion ignored');
require(d.querySelector('[data-style-choice='+style+']').getAttribute('aria-checked')==='true','Radio state');
for(const width of [320,390,1440]){f.width=width;await tick();
for(const lang of ['ru','hy','en']){const p=d.querySelector('#language');p.value=lang;p.dispatchEvent(new w.Event('change'));
for(const theme of ['dark','light']){d.documentElement.dataset.theme=theme;await tick();
require(d.documentElement.scrollWidth<=w.innerWidth+1,'Overflow '+path+'/'+style+'/'+theme+'/'+width+'/'+lang);
const panel=d.querySelector('#style-panel');panel.hidden=false;
const r=panel.getBoundingClientRect();require(r.left>=0&&r.right<=w.innerWidth+1,'Panel clipped');
const toggle=d.querySelector('#style-toggle').getBoundingClientRect();require(toggle.left>=0&&toggle.right<=w.innerWidth+1,'Toggle clipped');
require(originalScene===d.querySelector('#scene-image')?.getAttribute('src'),'Scene replaced');
if(originalScene&&width>=1440){const copy=d.querySelector('.hero-copy').getBoundingClientRect(),console=d.querySelector('.room-console').getBoundingClientRect();require(copy.right<=width*.24,'Copy reaches curtain');require(!console.height||copy.bottom+8<=console.top,'Copy overlaps scene controls');}
count++;}}}
d.querySelector('.style-close').click();}
}
out.textContent='PASS:'+count;
}catch(e){out.textContent='FAIL:'+e.message;}})();</script>'''


class Handler(serve.Handler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        route = urlsplit(self.path)
        if route.path == '/styles-check':
            markup = CHECK.replace('PAGES', json.dumps(STYLE_PAGES))
        elif route.path == '/styles-preview':
            args = parse_qs(route.query)
            style = args.get('style', ['classic'])[0]
            theme = args.get('theme', ['dark'])[0]
            width = int(args.get('width', ['1440'])[0])
            page = args.get('page', ['/contacts'])[0]
            menu = args.get('menu', ['1'])[0] == '1'
            markup = ('<style>body{margin:0;background:#111}iframe{border:0;display:block}</style>'
                      f'<iframe width="{width}" height="1050"></iframe><script>'
                      f'localStorage.setItem("lusar-style",{json.dumps(style)});'
                      f'localStorage.setItem("lusar-theme",{json.dumps(theme)});'
                      'localStorage.setItem("lusar-cookie-choice-v1","essential");'
                      f'const f=document.querySelector("iframe");f.onload=()=>{{if({str(menu).lower()})f.contentDocument.querySelector("#style-toggle").click();}};f.src={json.dumps(page)};</script>')
        else:
            return super().do_GET()
        body = markup.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--screenshots', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        serve.DATABASE = Path(tmp) / 'isolated.sqlite'
        with serve.ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            origin = f'http://127.0.0.1:{server.server_port}'
            common = [str(EDGE), '--headless=new', '--disable-gpu', '--no-first-run', '--force-prefers-reduced-motion']
            try:
                result = subprocess.run(common + ['--user-data-dir='+tmp+'/check', '--virtual-time-budget=180000', '--dump-dom', origin+'/styles-check'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
                output = result.stdout.partition('<output>')[2].partition('</output>')[0]
                assert output == 'PASS:'+str(len(STYLE_PAGES)*72), output or result.stderr[-600:]
                print(output, flush=True)
                if args.screenshots:
                    args.screenshots.mkdir(parents=True, exist_ok=True)
                    for style in ('classic','signature','palace','future'):
                        for theme in ('dark','light'):
                            target = args.screenshots.resolve() / f'{style}-{theme}.png'
                            subprocess.run(common+['--user-data-dir='+tmp+'/'+style+theme,'--window-size=1460,1100','--virtual-time-budget=3000','--screenshot='+str(target),origin+f'/styles-preview?style={style}&theme={theme}'],capture_output=True,timeout=30,check=True)
            finally:
                server.shutdown()


if __name__ == '__main__':
    main()

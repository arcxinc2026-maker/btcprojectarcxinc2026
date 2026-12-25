from playwright.sync_api import sync_playwright
from PIL import Image
import datetime
U='http://localhost:8123/index.html'
with sync_playwright() as p:
    b=p.chromium.launch(); e=[]; n=[0]
    def ctx(day=None, **k):
        x=b.new_context(viewport={'width':390,'height':k.get('h',740)},device_scale_factor=2,has_touch=True,is_mobile=True,timezone_id='America/New_York'); g=x.new_page(); g.on('pageerror',lambda q:e.append(str(q)[:300]))
        if day: g.clock.install(time=datetime.datetime.fromisoformat(day+'T17:00:00+00:00'))
        return x,g
    def shot(g): g.wait_for_timeout(150); g.screenshot(path=f'v{n[0]}.png'); n[0]+=1
    # A: stranger lands straight in a game
    x,g=ctx(); g.goto(U+'#play-cross'); g.wait_for_timeout(3000); f=g.frames[-1]; print('landed in', f.url.split('/')[-1], 'purse', g.evaluate("localStorage.getItem('gus-cross-coins')")); shot(g)
    # tap like mad until it ends, then keep tapping: must not be thrown out
    for i in range(140):
        g.touchscreen.tap(195,545); g.wait_for_timeout(90)
        if f.locator('.cityBack').count(): break
    for i in range(12): g.touchscreen.tap(195,545); g.wait_for_timeout(120)
    print('end card survives', len(g.frames)==2 and f.locator('.cityBack').count()); g.wait_for_timeout(800); shot(g); f.click('.cityBack button, button.cityBack'); g.wait_for_selector('#wTalk:not([hidden])',timeout=9000); shot(g); print('purse',g.inner_text('#wCoins')); g.click('#wActs .go'); g.wait_for_function("CITY.G.room&&!CITY.G.busy",timeout=9000); g.wait_for_timeout(300); shot(g); g.click('#wActs .go')
    g.evaluate("CITY.shelf('hat')"); g.click('.grid button:has-text("Red beanie")'); g.click('.act'); g.click('.shop .x'); g.wait_for_timeout(1200); shot(g); g.click('#wMap'); g.wait_for_timeout(900); g.click('#wLights'); shot(g); g.keyboard.press('Escape'); print('sheet closed by Escape', g.locator('#wSheet').is_hidden())
    # map opens shops
    g.click('#wMap'); g.wait_for_timeout(900); shot(g); bad=[]
    for s in g.evaluate("CITY.SHOPS.map(s=>s.id)"):
        if g.evaluate("!CITY.G.map"): g.click('#wMap'); g.wait_for_timeout(800)
        v=g.evaluate("(id)=>{const s=CITY.SHOPS.find(q=>q.id===id);let r=null,m=1e9;for(let a=2;a<388;a+=3)for(let q=70;q<640;q+=3){const w=CITY.world(a,q),d=Math.hypot(w[0]-s.x-s.w/2,w[1]-s.base+60);if(d<m){m=d;r=[a,q]}}return r}",s); g.touchscreen.tap(*v)
        try: g.wait_for_function("CITY.G.room&&!CITY.G.busy",timeout=9000); ok=g.evaluate("CITY.G.room.id")==s
        except Exception: ok=False
        if not ok: bad.append(s)
        g.wait_for_timeout(200)
        if s=='gift': g.locator('#wActs button').last.click() if g.locator('#wTalk').is_visible() else None; shot(g); g.evaluate("CITY.offer(CITY.G.room.goods()[1])"); shot(g); g.locator('#wActs button').last.click(); g.wait_for_timeout(200)
        g.click('#wMap'); g.wait_for_timeout(800)
    print('shops the map cannot open', bad)
    # next day
    st=x.storage_state(); x.close(); x=b.new_context(storage_state=st,viewport={'width':390,'height':740},device_scale_factor=2,has_touch=True,is_mobile=True,timezone_id='America/New_York'); g=x.new_page(); g.on('pageerror',lambda q:e.append(str(q)[:300])); g.clock.install(time=datetime.datetime.fromisoformat('2026-12-26T17:00:00+00:00')); g.goto(U); g.wait_for_timeout(1800); shot(g); print('day two:', g.inner_text('#wList').replace('\n',' | ')); x.close()
    # furnished home
    x,g=ctx(); g.goto(U); g.wait_for_timeout(500); g.evaluate("""()=>{const o={};for(const k of ['velvet','brass','coffeet','arc','rug','pizzar','agus','p-blue','g-dark','arcade','shelf','plant','player','tree'])o[k]=1;localStorage.setItem('gus-town',JSON.stringify({own:o,home:{seat:'velvet',bed:'brass',table:'coffeet',light:'arc',rug:'rug',art:'agus',fun:'arcade'},hearts:{mabel:3,otto:3,nina:3,luis:3},bag:{},gift:1,first:1}))}"""); g.reload(); g.wait_for_timeout(700); g.evaluate("CITY.inside(CITY.HOMEROOM)"); g.wait_for_timeout(1000); shot(g); x.close(); print(e,n)
    ims=[Image.open(f'v{i}.png').convert('RGB').resize((390,740)) for i in range(n[0])]; W=6
    m=Image.new('RGB',(390*W,740*((len(ims)+W-1)//W))); [m.paste(q,(390*(i%W),740*(i//W))) for i,q in enumerate(ims)]; m.save('vv.png')

from playwright.sync_api import sync_playwright
B='http://localhost:8200'; OV="()=>{const w=window.XG;w.G.dead={how:'car',t:0};w.over()}"
with sync_playwright() as p:
    b=p.chromium.launch(); kw=dict(viewport={'width':390,'height':740},has_touch=True,is_mobile=True); e=[]
    def new(ls=None,path='/',**k):
        x=b.new_context(**{**kw,**k}); g=x.new_page(); g.on('pageerror',lambda q:e.append(str(q)[:200]))
        if ls: x.add_init_script("if(!sessionStorage.i){sessionStorage.i=1;const o="+__import__('json').dumps(ls)+";for(const k in o)localStorage.setItem(k,o[k])}")
        g.goto(B+path); g.wait_for_timeout(1500); return g
    g=new(); g.screenshot(path='/tmp/lv/h1.png'); g.locator('#wList .go').tap(); g.wait_for_timeout(3000); f=g.frames[-1]; print('play now ->',f.url,f.evaluate("XG.G.phase")); g.screenshot(path='/tmp/lv/h2.png')
    f.evaluate(OV); g.wait_for_timeout(1200); g.screenshot(path='/tmp/lv/h3.png'); g.wait_for_timeout(6500); print('auto town',g.evaluate("[!CITY.G.playing,CITY.day.lit,localStorage.getItem('gus-cross-coins')]")); g.wait_for_timeout(2500); g.screenshot(path='/tmp/lv/h4.png')
    g=new(); g.locator('#wList .go').tap(); g.wait_for_timeout(3000); f=g.frames[-1]; f.evaluate(OV); g.wait_for_timeout(1300); f.locator('#xAgain').tap(); g.wait_for_timeout(6000); print('play again stays',g.evaluate("!!CITY.G.playing")); f.evaluate(OV); g.wait_for_timeout(1300); f.locator('.cityBack').tap(); g.wait_for_timeout(1800); print('button goes to town',g.evaluate("!CITY.G.playing"))
    g=new(); g.locator('#wList .alt').tap(); g.wait_for_timeout(500); g.screenshot(path='/tmp/lv/h5.png'); g.evaluate("document.getElementById('wDock').scrollLeft=9999"); g.wait_for_timeout(300); g.screenshot(path='/tmp/lv/h6.png'); g.locator('#wDock a').tap(); g.wait_for_timeout(1500); print('all games ->',g.url,g.locator('h1').first.inner_text()); g.goto(B+'/'); g.wait_for_timeout(1200); print('second visit greeting hidden',not g.locator('#wSheet').is_visible())
    for u in('/town','/today','/city','/games','/cross','/nonsense','/#vs-20261225-60-5','/#play-hoop'): g=new(None,u); print(u,'->',g.url,g.title(),g.evaluate("!!window.CITY"),g.locator('#wList.hello').count())
    g=new(None,'/cross'); g.evaluate("document.querySelector('#xPlay').click()"); g.wait_for_timeout(400); g.evaluate(OV); g.wait_for_timeout(900); g.evaluate("document.querySelector('#keyDrop')&&(document.querySelector('#keyDrop').style.display='none')"); print('cross all games',g.locator('#xHome').get_attribute('href')); g.locator('.townB').tap(); g.wait_for_timeout(2500); print('offer ->',g.url,g.evaluate("[CITY.day.lit,!!document.querySelector('#wList.hello')]"))
    g=new({'gus-cross-coins':'80','gus-cross-owned':'["everyday","red"]'}); print('old player',g.locator('#wList.hello').count(),g.evaluate("document.querySelector('#wrap,body').innerText.match(/He has[^.]*/)+''"))
    g=new(viewport={'width':320,'height':568}); g.screenshot(path='/tmp/lv/h7.png'); g=new(viewport={'width':667,'height':375}); g.screenshot(path='/tmp/lv/h8.png')
    print('errors',e); b.close()
from PIL import Image
o=Image.new('RGB',(390*6,740)); [o.paste(Image.open(f'/tmp/lv/h{i+1}.png').convert('RGB'),(390*i,0)) for i in range(6)]; o.save('/tmp/lv/hh.png')
o=Image.new('RGB',(1000,568)); o.paste(Image.open('/tmp/lv/h7.png'),(0,0)); o.paste(Image.open('/tmp/lv/h8.png'),(330,0)); o.save('/tmp/lv/hs.png')

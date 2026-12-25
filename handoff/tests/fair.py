from playwright.sync_api import sync_playwright
import json
D='/tmp/fk/f'
with sync_playwright() as p:
    b=p.chromium.launch(); g=b.new_context(viewport={'width':390,'height':740},has_touch=True,is_mobile=True,device_scale_factor=2).new_page(); e=[]; g.on('pageerror',lambda q:e.append(str(q)[:200]))
    g.goto('http://localhost:8141/index.html'); g.evaluate("localStorage.setItem('gus-town',JSON.stringify({own:{},hearts:{},bag:{},gift:1,first:1,seen:1}));localStorage.setItem('gus-cross-coins',20)"); g.reload(); g.wait_for_timeout(1500)
    calm=lambda:[(g.wait_for_timeout(420),g.locator('#wActs button').first.click(),g.wait_for_timeout(200)) for _ in range(3) if g.locator('#wTalk').is_visible()]
    g.evaluate("document.getElementById('wSheet').hidden=true"); calm()
    print('route from home',g.evaluate("(()=>{const q=CITY.P.find(p=>p.id==='fake').door;const r=CITY.route(515,476,q[0],q[1]);return r&&r.length&&r[r.length-1]})()"),'free',g.evaluate("CITY.free(1290,2422)"))
    g.evaluate("CITY.G.x=1200;CITY.G.y=2425;CITY.G.path=[]"); g.wait_for_timeout(1500); calm(); g.locator('#wDock button').last.scroll_into_view_if_needed(); g.locator('#wDock button',has_text='Fake Gus').tap(); g.wait_for_timeout(2600); calm(); g.screenshot(path=D+'1.png'); print('card',g.locator('#wName').inner_text(),'|',g.locator('#wSub').inner_text())
    g.locator('#wMap').tap(); g.wait_for_timeout(1300); g.screenshot(path=D+'2.png'); g.locator('#wMap').tap(); g.wait_for_timeout(1300)
    g.locator('#wDock button',has_text='Fake Gus').tap(); g.wait_for_timeout(900); g.locator('#wBtns button').first.tap(); g.wait_for_timeout(2600); f=g.frames[-1]; print('opened',f.url); g.screenshot(path=D+'3.png')
    f.locator('#gSolo').tap(); g.wait_for_timeout(600); f.evaluate("()=>{const r=FKG.net.r;for(let i=0;i<150;i++)r.step(.05)}"); g.wait_for_timeout(400); g.screenshot(path=D+'4.png'); print('home label',repr(f.locator('#gHome').inner_text()))
    f.locator('#gHome').tap(); g.wait_for_timeout(1800); print('left mid-game',g.evaluate("[!CITY.G.playing,CITY.day.lit]")); calm()
    g.evaluate("(()=>{const p=CITY.P.find(q=>q.id==='fake');CITY.enter(p,p)})()"); g.wait_for_timeout(2800); f=g.frames[-1]; f.locator('#gSolo').tap(); g.wait_for_timeout(300); f.evaluate("()=>{const r=FKG.net.r;for(let i=0;i<5000&&r.phase!=='final';i++)r.step(.05)}"); g.wait_for_timeout(600); g.screenshot(path=D+'5.png'); w=f.evaluate("FKG.G.won"); c=g.evaluate("+localStorage.getItem('gus-cross-coins')"); f.locator('#gTn').tap(); g.wait_for_timeout(2600); g.screenshot(path=D+'6.png'); print('finished: lit',g.evaluate("CITY.day.lit"),'won',w,'coins',c,'->',g.evaluate("+localStorage.getItem('gus-cross-coins')"))
    calm(); g.evaluate("(()=>{const p=CITY.P.find(q=>q.id==='race');CITY.enter(p,p)})()"); g.wait_for_timeout(2800); print('race still opens',g.frames[-1].url); g.evaluate("CITY.leave()"); g.wait_for_timeout(1500)
    print('errors',e); b.close()
from PIL import Image
o=Image.new('RGB',(585*6,1110)); [o.paste(Image.open(f'{D}{i+1}.png').convert('RGB').resize((585,1110)),(585*i,0)) for i in range(6)]; o.save(D+'all.png')

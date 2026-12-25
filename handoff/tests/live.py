from playwright.sync_api import sync_playwright
import json
B='http://localhost:8200'
with sync_playwright() as p:
    b=p.chromium.launch(); x=b.new_context(viewport={'width':390,'height':740},has_touch=True,is_mobile=True); g=x.new_page(); e=[]; bad=[]; ext=[]
    g.on('pageerror',lambda q:e.append(str(q)[:200])); g.on('response',lambda r:bad.append((r.status,r.url)) if r.status>=400 else None); g.on('request',lambda r:ext.append(r.url) if 'localhost' not in r.url and r.url.startswith('http') else None)
    G={'cross':'XG','build':'SG','fly':'FG','pack':'VG','pizza':'PG','pop':'TG','run':'RG','hoops':'HG'}
    for f,w in G.items():
        g.goto(f'{B}/{f}'); g.wait_for_timeout(1800); g.evaluate("()=>{const p=[...document.querySelectorAll('button')].find(b=>/Play$/.test(b.id));if(p)p.click()}"); g.wait_for_timeout(500)
        g.evaluate("()=>{const w="+w+";try{w.over()}catch(e){w.G.dead={how:'car',t:0};w.over()}}"); g.wait_for_timeout(900); t=g.locator('.townB'); print(f,'offer',t.count(),t.first.inner_text() if t.count() else ''); 
        if f in('cross','hoops'): g.screenshot(path=f'/tmp/lv/{f}.png')
    g.locator('.townB').scroll_into_view_if_needed(); g.locator('.townB').tap(); g.wait_for_timeout(3000); print(g.url,'lit',g.evaluate("CITY.day.lit"),g.evaluate("[localStorage.getItem('gus-cross-coins'),CITY.G.x,CITY.G.y]")); g.screenshot(path='/tmp/lv/town.png')
    cl=lambda:[(g.wait_for_timeout(400),g.locator('#wActs button').first.click(),g.wait_for_timeout(200)) for _ in range(2) if g.locator('#wTalk').is_visible()]
    g.wait_for_timeout(2500); cl(); g.click('#wLights'); g.wait_for_timeout(300); g.screenshot(path='/tmp/lv/list.png'); g.evaluate("document.getElementById('wSheet').hidden=true")
    for i in g.evaluate("CITY.P.map(p=>p.id)"):
        cl(); g.evaluate("i=>{const p=CITY.P.find(q=>q.id===i);CITY.enter(p,p)}",i); g.wait_for_timeout(3000); f=g.frames[-1]
        if i in('building','crowd'): g.evaluate("CITY.finished()")
        else: f.evaluate("()=>{const w=window.XG||window.SG||window.FG||window.VG||window.PG||window.TG||window.RG||window.HG;try{w.over()}catch(e){w.G.dead={how:'car',t:0};w.over()}}"); g.wait_for_timeout(1000); g.screenshot(path=f'/tmp/lv/t_{i}.png')
        o=f.evaluate("[...document.querySelectorAll('button,a')].filter(b=>b.offsetParent&&b.textContent.trim()).map(b=>b.textContent.trim().slice(0,30))"); g.evaluate("CITY.leave()"); g.wait_for_timeout(1800); print(i,f.url if not f.is_detached() else '',o,g.evaluate("i=>CITY.isLit(i)",i))
    g.evaluate("()=>{const p=CITY.P.find(q=>q.id==='stack');CITY.enter(p,p.extra)}"); g.wait_for_timeout(3000); print('daily',g.frames[-1].url,g.frames[-1].evaluate("document.body.innerText.slice(0,160)")); g.evaluate("CITY.leave()"); g.wait_for_timeout(1500); cl()
    g.evaluate("localStorage.setItem('gus-cross-coins',99);CITY.shelf('hat')"); g.wait_for_timeout(300); g.locator('.grid button').first.click(); g.locator('.act').click(); g.wait_for_timeout(800); g.locator('.x').click()
    # the daily puzzle on the live home page
    g.goto(B+'/today'); g.wait_for_timeout(2500)
    for k in range(14):
        if g.evaluate("G.phase")!='play': break
        q=g.evaluate("()=>{const t=W.targets[G.run.cur],rm=t.room,x=rm.x+t.sx,y=rm.y+RH-11-t.hh/2;zoomTo(x,y,1.6,0);return [x,y]}"); g.wait_for_timeout(500); s=g.evaluate("([x,y])=>{const r=document.querySelector('canvas').getBoundingClientRect();return [(x-view.x)*view.s+r.left,(y-view.y)*view.s+r.top]}",q); g.touchscreen.tap(*s); g.wait_for_timeout(700)
    g.wait_for_timeout(2500); g.evaluate("document.getElementById('keyDrop').hidden=true;document.getElementById('keyDrop').style.display='none'"); print('today',g.evaluate("G.phase"),g.locator('.townB').count()); g.locator('.townB').scroll_into_view_if_needed(); g.screenshot(path='/tmp/lv/today.png'); g.locator('.townB').tap(); g.wait_for_timeout(5500); print(g.url,g.evaluate("[localStorage.getItem('gus-cross-coins'),CITY.day.full]"))
    g.goto(B+'/'); g.wait_for_timeout(1500); print('home offers',g.locator('.townB').count()); g.screenshot(path='/tmp/lv/home.png')
    for u in('/town/','/today','/city','/nonsense'): r=x.request.get(B+u); print(u,r.status,r.url)
    g.goto(B+'/stats?key=t'); g.set_viewport_size({'width':760,'height':1400}); g.screenshot(path='/tmp/lv/stats.png'); print('errors',e,'bad',bad[:8],'outside',ext[:5]); b.close()

from playwright.sync_api import sync_playwright
import json
U='http://localhost:8123/index.html'
OLD={'gus-town':json.dumps({'own':{},'hearts':{},'bag':{},'gift':1,'first':1,'seen':1}),'gus-cross-coins':'50','gus-acc':'{"hat":"top"}','gus-acc-owned':'["top"]'}
VIS="[...document.querySelectorAll('button,a')].filter(b=>b.offsetParent&&b.textContent.trim()).map(b=>b.textContent.trim().slice(0,34)+(b.dataset.act?' ['+b.dataset.act+']':''))"
with sync_playwright() as p:
    b=p.chromium.launch(); x=b.new_context(viewport={'width':390,'height':740},has_touch=True,is_mobile=True); out=[]; x.on('page',lambda q:out.append(q.url)); g=x.new_page(); e=[]; g.on('pageerror',lambda q:e.append(str(q)[:200])); g.goto(U); g.evaluate("o=>{for(const k in o)localStorage.setItem(k,o[k])}",OLD); g.reload(); g.wait_for_timeout(900); g.evaluate("document.getElementById('wSheet').hidden=true")
    go=lambda i:(g.evaluate("i=>{const p=CITY.P.find(q=>q.id===i);CITY.enter(p,p)}",i),g.wait_for_timeout(3000))
    C=lambda:g.evaluate("localStorage.getItem('gus-cross-coins')")
    for i in ('crowd','building'):
        go(i); f=g.frames[-1]; print(i,'start',f.evaluate(VIS))
        if f.locator('#ciGo').count() and f.locator('#ciGo').is_visible(): f.locator('#ciGo').click(); g.wait_for_timeout(500)
        for k in range(16):
            if f.evaluate("G.phase")!='play': break
            q=f.evaluate("()=>{const t=W.targets[G.run.cur],rm=t.room,x=rm.x+t.sx,y=rm.y+RH-11-t.hh/2;zoomTo(x,y,1.6,0);return [x,y]}"); g.wait_for_timeout(500); s=f.evaluate("([x,y])=>{const r=document.querySelector('canvas').getBoundingClientRect();return [(x-view.x)*view.s+r.left,(y-view.y)*view.s+r.top]}",q); g.touchscreen.tap(*s); g.wait_for_timeout(700)
        g.wait_for_timeout(2500); print(i,'end',f.evaluate("G.phase"),f.evaluate(VIS)); g.screenshot(path=f'q_{i}.png'); g.evaluate("CITY.leave()"); g.wait_for_timeout(5200); print('coins',C(),'lit',g.evaluate("CITY.day.lit"))
        go(i); f=g.frames[-1]; print(i,'again',f.evaluate(VIS)); g.screenshot(path=f'q_{i}2.png'); g.evaluate("CITY.leave()"); g.wait_for_timeout(1600)
    for i,w in (('hoop','HG'),('pop','TG'),('cross','XG'),('stack','SG')):
        go(i); f=g.frames[-1]; g.wait_for_timeout(300); g.screenshot(path=f'q_{i}.png'); 
        if i=='stack': f.evaluate("SG.over()"); g.wait_for_timeout(1200); g.screenshot(path='q_stack.png'); print(f.evaluate("[...document.querySelectorAll('img')].filter(i=>i.offsetParent).map(i=>[i.naturalWidth/i.naturalHeight,i.width/i.height])"))
        g.evaluate("CITY.leave()"); g.wait_for_timeout(1500)
    print('errors',e,'other pages',out[1:]); b.close()
from PIL import Image
n=['crowd','crowd2','building','building2','hoop','pop','cross','stack']; o=Image.new('RGB',(390*4,1480))
for i,k in enumerate(n): o.paste(Image.open(f'q_{k}.png'),(390*(i%4),740*(i//4)))
o.save('qq.png')

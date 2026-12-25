from playwright.sync_api import sync_playwright
D='/tmp/fk/'
with sync_playwright() as p:
    b=p.chromium.launch(); e=[]
    for n,w,h in (('n',390,740),('s',320,568)):
        x=b.new_context(viewport={'width':w,'height':h},has_touch=True,is_mobile=True,device_scale_factor=2); g=x.new_page(); g.on('pageerror',lambda q:e.append(n+str(q)[:200])); g.on('requestfailed',lambda r:e.append('req '+r.url[:90])); g.on('response',lambda r:e.append(str(r.status)+r.url[:90]) if r.status>=400 else None); g.goto('http://localhost:8140/index.html'); g.wait_for_timeout(1300); g.screenshot(path=f'{D}{n}1.png'); g.locator('#gSolo').tap(); g.wait_for_timeout(800); g.screenshot(path=f'{D}{n}2.png')
        skip=lambda s:g.evaluate("s=>{const r=FKG.net.r;for(let i=0;i<s*20;i++)r.step(.05)}",s)
        role=g.evaluate("FKG.G.rd.role"); skip(7.2); g.wait_for_timeout(300); done=0
        for k in range(3):                                    # hide for real: tap each place and wait
            if g.evaluate("FKG.G.rd.phase")!='play' or g.evaluate("!!FKG.G.out[FKG.G.rd.me]"): break
            q=g.evaluate("k=>{const w=FKG.world(),s=FAKE.SPOTS[FKG.G.rd.list[k]];return [s[1]*w.Z+w.ox,s[2]*w.Z+w.oy]}",k); g.touchscreen.tap(*q); g.wait_for_timeout(150)
            if k==1: g.screenshot(path=f'{D}{n}3.png')
            skip(11); g.wait_for_timeout(200)
        print(n,role,'slices',g.evaluate("FKG.G.rd.got.length"),'caught',g.evaluate("!!FKG.G.out[FKG.G.rd.me]"))
        while g.evaluate("FKG.net.r.phase")=='play': skip(1)
        g.wait_for_timeout(300); g.screenshot(path=f'{D}{n}4.png'); skip(8.5); g.wait_for_timeout(200); print('round 2',g.evaluate("FKG.G.rd.role")); g.screenshot(path=f'{D}{n}5.png'); skip(7.5); g.wait_for_timeout(200); hit=0
        for t in range(14):                                   # spot like a person: watch the dings, point at whoever was standing at a slice most often
            if g.evaluate("FKG.net.r.phase")!='play': break
            skip(4); c=g.evaluate("()=>{const r=FKG.net.r,q=r.guys.filter(g=>!g.out).sort((a,b)=>b.sus-a.sus)[0];return [q.id,q.sus]}")
            if c[1]>=2 and g.evaluate("FKG.net.r.phase")=='play':
                g.wait_for_timeout(250); q=g.evaluate("i=>{const w=FKG.world(),g=FKG.G.g[i];return [g.x*w.Z+w.ox,(g.y-22)*w.Z+w.oy]}",c[0]); g.touchscreen.tap(*q); g.wait_for_timeout(120)
                if g.evaluate("FKG.G.sel")>=0: g.locator('#gAcc').tap(); g.wait_for_timeout(200)
        while g.evaluate("FKG.net.r.phase")=='play': skip(1)
        g.wait_for_timeout(300); g.screenshot(path=f'{D}{n}6.png'); print('spotted',g.evaluate("FKG.G.reveal.who.filter(w=>w[2]).length"),'of 3',g.evaluate("FKG.G.reveal.why")); skip(9); g.wait_for_timeout(300); g.screenshot(path=f'{D}{n}7.png'); print('final',g.evaluate("FKG.G.final.table.map(p=>p.name+p.score)"),'won',g.evaluate("localStorage.getItem('gus-cross-coins')")); g.locator('#gAg').tap(); g.wait_for_timeout(300); print('again',g.evaluate("FKG.G.rd.phase")); x.close()
    print('errors',e); b.close()
from PIL import Image
o=Image.new('RGB',(585*4,1110)); [o.paste(Image.open(f'{D}n{k}.png').convert('RGB').resize((585,1110)),(585*i,0)) for i,k in enumerate((2,3,4,7))]; o.save(D+'pn.png')
raise SystemExit
for i,k in enumerate((1,3,5)): o.paste(Image.open(f'{D}s{k}.png').convert('RGB').resize((480,852)),(480*i,0))
for i,k in enumerate((1,3)): o.paste(Image.open(f'{D}l{k}.png').convert('RGB').resize((1110,540)),(1440,560*i))
o.save(D+'ps.png')

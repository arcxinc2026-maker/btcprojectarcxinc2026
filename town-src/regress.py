from playwright.sync_api import sync_playwright
import json,datetime,time
U='http://localhost:8123/index.html'; res=[]
def ok(n,v,x=''): res.append(bool(v)); print('ok  ' if v else 'FAIL',n,x,flush=True)
OLD={'gus-town':json.dumps({'own':{},'hearts':{},'bag':{},'gift':1,'first':1,'seen':1}),'gus-cross-coins':'500'}
def page(x,ls=OLD,w=0):
    g=x.new_page(); g.e=[]; g.on('pageerror',lambda q:g.e.append(str(q)[:160])); g.goto(U); g.evaluate("o=>{localStorage.clear();for(const k in o)localStorage.setItem(k,o[k])}",ls); g.evaluate("sessionStorage.clear()"); g.reload(); g.wait_for_timeout(900); calm(g); return g
def calm(g):
    for _ in range(4):
        if g.locator('#wSheet').is_visible(): g.evaluate("document.getElementById('wSheet').hidden=true")
        if g.locator('#wTalk').is_visible(): g.wait_for_timeout(400); g.locator('#wActs button').first.click()
        g.wait_for_timeout(120)
coins=lambda g:int(g.evaluate("localStorage.getItem('gus-cross-coins')||0"))
def shop(g,i):
    g.evaluate("i=>{const s=CITY.SHOPS.find(q=>q.id===i);CITY.G.x=s.door[0];CITY.G.y=s.door[1];CITY.inside(s)}",i); g.wait_for_timeout(1500); calm(g)
with sync_playwright() as p:
    b=p.chromium.launch(args=['--autoplay-policy=user-gesture-required']); kw=dict(viewport={'width':390,'height':740},has_touch=True,is_mobile=True)
    # 1 presses of every length walk all the way
    x=b.new_context(**kw); g=page(x); cdp=x.new_cdp_session(g)
    for ms in (40,120,200,260,320,360):
        g.evaluate("CITY.G.x=515;CITY.G.y=560;CITY.G.path=[];CITY.G.look=null;CITY.G.card=null;CITY.G.cx=515;CITY.G.cy=540"); g.wait_for_timeout(500)
        q=g.evaluate("(()=>{const G=CITY.G;let r=null;for(let py=200;py<560&&!r;py+=10)for(let px=60;px<330;px+=10){const w=CITY.world(px,py),h=CITY.thingAt(...w);if(!h&&CITY.free(...w)&&Math.hypot(w[0]-G.x,w[1]-G.y)>110&&Math.hypot(w[0]-G.x,w[1]-G.y)<170){r=[px,py,...w];break}}return r})()")
        pt=[{'x':q[0],'y':q[1]}]; cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':pt}); g.wait_for_timeout(ms); cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]}); g.wait_for_timeout(2600)
        d=g.evaluate("q=>Math.hypot(CITY.G.x-q[2],CITY.G.y-q[3])",q); ok(f'press {ms} ms arrives',d<22,round(d))
    t=g.evaluate("(()=>{CITY.G.x=200;CITY.G.y=476;let m=0;for(const s of CITY.SHOPS){const a=performance.now();CITY.route(200,476,s.door[0],s.door[1]);m=Math.max(m,performance.now()-a)}return m})()"); ok('longest path search',t<400,f'{t:.0f} ms')
    # fishing then dock
    g.evaluate("CITY.fish();CITY.goTo(CITY.P[0])"); ok('dock stops fishing',g.evaluate("!CITY.G.fish")); ok('no errors',not g.e,g.e); x.close()
    # 2 shops
    x=b.new_context(**kw); g=page(x); shop(g,'tailor'); g.evaluate("CITY.shelf('hat')"); g.wait_for_timeout(200); c0=coins(g); n=g.locator('.grid button').nth(1); n.click(); g.locator('.act').dblclick(); g.wait_for_timeout(200)
    acc=g.evaluate("[localStorage.getItem('gus-acc'),localStorage.getItem('gus-acc-owned')]"); hat=json.loads(acc[0] or '{}').get('hat'); ok('double tap buys and wears a hat',hat and hat in acc[1] and coins(g)<c0,(acc,coins(g))); g.wait_for_timeout(2600); c1=coins(g)
    g.evaluate("CITY.shelf('seat')"); g.wait_for_timeout(200); tabs=g.locator('.grid button').count(); g.locator('.grid button').first.click(); g.locator('.act').dblclick(); g.wait_for_timeout(200); ok('double tap buys and places a chair',g.evaluate("CITY.T.home.seat&&CITY.T.own[CITY.T.home.seat]") and coins(g)<c1,coins(g))
    g.locator('.x').click(); g.reload(); g.wait_for_timeout(900); ok('kept after refresh',g.evaluate("!!CITY.T.home.seat") and g.evaluate("JSON.parse(localStorage.getItem('gus-acc')).hat")==hat)
    # 3 every game: opens, wears the hat, round finishes, pays, comes home
    WIN="(()=>{for(const k of ['XG','SG','FG','VG','PG','TG','RG','HG','KG','QG'])if(window[k])return window[k]})()"
    for q in [i for i in g.evaluate("CITY.P.map(p=>p.id)") if i!='fake']:      # Fake Gus talks to the town by itself and has no town copy
        calm(g); c0=coins(g); g.evaluate("i=>{const p=CITY.P.find(q=>q.id===i);CITY.enter(p,p)}",q); g.wait_for_timeout(2600); f=g.frames[-1]
        if q in('building','crowd'): g.evaluate("CITY.finished()")
        else:
            w=f.evaluate("typeof WEAR!=='undefined'&&WEAR.now.hat"); 
            if w!=hat: ok(q+' wears hat',0,w)
            f.evaluate("()=>{const w="+WIN+";try{w.over()}catch(e){w.G.dead={how:\"car\",t:w.G.t||0};w.over()}}"); g.wait_for_timeout(900)
            s=f.evaluate("[...document.querySelectorAll('.cityBack')].map(e=>e.textContent)"); 
            if not s: ok(q+' town button',0)
        if q=='fly': g.go_back()
        else: g.evaluate("CITY.leave()")
        g.wait_for_timeout(1700); ok(q+' lights, pays, comes home',g.evaluate("i=>CITY.isLit(i)&&!CITY.G.playing&&!CITY.G.busy&&document.getElementById('wGame').hidden",q) and coins(g)>c0 and g.url.startswith(U),coins(g)-c0)
        g.wait_for_timeout(300)
    # refresh on the end card
    g.evaluate("(()=>{const d=CITY.day;d.lit=d.lit.filter(q=>q!=='cross');localStorage.setItem('gus-walk',JSON.stringify(d))})()"); calm(g); g.evaluate("CITY.enter(CITY.P.find(q=>q.id==='cross'),CITY.P.find(q=>q.id==='cross'))"); g.wait_for_timeout(2600); g.frames[-1].evaluate("()=>{XG.G.dead={how:\"car\",t:0};XG.over()}"); g.wait_for_timeout(700); g.reload(); g.wait_for_timeout(1500); ok('refresh on end card keeps the light',g.evaluate("CITY.isLit('cross')")); ok('no errors',not g.e,g.e)
    # 4 two tabs
    h=x.new_page(); h.goto(U); h.wait_for_timeout(900); calm(h); c=coins(g); calm(g)
    g.evaluate("CITY.shelf('bed')"); g.wait_for_timeout(150); g.locator('.grid button').first.click(); g.locator('.act').click(); g.wait_for_timeout(300); bed=g.evaluate("CITY.T.home.bed"); h.evaluate("CITY.shelf('light')") ; h.wait_for_timeout(200); h.locator('.grid button').first.click(); h.locator('.act').click(); h.wait_for_timeout(300)
    own=json.loads(h.evaluate("localStorage.getItem('gus-town')"))['own']; ok('two tabs keep both buys',bed in own and h.evaluate("CITY.T.home.light") in own,list(own)); x.close()
    # 5 bad saves
    bad=0
    for k in ['gus-town','gus-walk','gus-acc','gus-acc-owned','gus-cross-owned','gus-fly-gear-owned','gus-cross-coins','gus-cross-fit']:
        for v in ['null','3','"x"','{}','[]','{bad','{"d":1}',json.dumps({'d':int(datetime.date.today().strftime('%Y%m%d'))})]:
            x=b.new_context(**kw); g=x.new_page(); e=[]; g.on('pageerror',lambda q:e.append(str(q)[:120])); g.goto(U); g.evaluate("([k,v])=>{localStorage.clear();localStorage.setItem(k,v)}",[k,v]); g.reload(); g.wait_for_timeout(350)
            if e or not g.evaluate("!!window.CITY"): bad+=1; print('   ',k,v,e)
            x.close()
    ok('64 damaged saves all start',bad==0,bad)
    # 6 a live-site save with no town data
    x=b.new_context(**kw); g=page(x,{'gus-cross-coins':'365','gus-cross-owned':'["everyday","red"]','gus-cross-fit':'red','gus-cross-best':'44'}); ok('old save kept',coins(g)>=375 and g.evaluate("localStorage.getItem('gus-cross-fit')")=='red' and g.evaluate("localStorage.getItem('gus-cross-best')")=='44',coins(g)); ok('no errors',not g.e,g.e); x.close()
    # 7 midnight
    x=b.new_context(viewport=kw['viewport'],timezone_id='America/New_York'); g=x.new_page(); g.clock.install(time=datetime.datetime(2026,12,28,4,57,tzinfo=datetime.timezone.utc)); g.goto(U); g.evaluate("o=>{for(const k in o)localStorage.setItem(k,o[k])}",OLD); g.reload(); g.wait_for_timeout(700); calm(g); d0=g.evaluate("CITY.day.d"); g.evaluate("CITY.enter(CITY.P.find(q=>q.id==='pop'),CITY.P.find(q=>q.id==='pop'))"); g.wait_for_timeout(2600); g.clock.fast_forward(300000); g.wait_for_timeout(300); g.frames[-1].evaluate("TG.over()"); g.wait_for_timeout(700); g.evaluate("CITY.leave()"); g.wait_for_timeout(2600); ok('finished after midnight counts today',g.evaluate("CITY.day.d")!=d0 and g.evaluate("CITY.isLit('pop')"),(d0,g.evaluate("CITY.day.d"))); x.close()
    # 8 looks
    for n,w,h in (('n',390,740),('s',320,568),('l',667,375)):
        x=b.new_context(viewport={'width':w,'height':h},has_touch=True,is_mobile=True); g=page(x,{**OLD,'gus-town':json.dumps({'own':{},'hearts':{},'bag':{'bun':1,'bread':1,'coffee':1,'flowers':1},'gift':1,'first':1,'seen':1})}); g.screenshot(path=f'z_{n}1.png'); g.evaluate("CITY.G.map=true;CITY.G.mz=1"); g.wait_for_timeout(300); g.screenshot(path=f'z_{n}2.png'); g.evaluate("CITY.G.map=false;CITY.G.mz=0"); shop(g,'tailor'); g.evaluate("CITY.shelf('hat')"); g.wait_for_timeout(200); g.locator('.act').click(); g.wait_for_timeout(300); g.screenshot(path=f'z_{n}3.png'); g.locator('.x').click(); g.evaluate("CITY.outside()"); g.wait_for_timeout(1000); g.evaluate("CITY.inside(CITY.HOMEROOM)"); g.wait_for_timeout(1300); g.screenshot(path=f'z_{n}4.png'); g.evaluate("CITY.outside()"); g.wait_for_timeout(1000); g.evaluate("CITY.today()"); g.wait_for_timeout(200); g.screenshot(path=f'z_{n}5.png'); x.close()
print(sum(res),'of',len(res))

from playwright.sync_api import sync_playwright
import datetime
U='http://localhost:8123/index.html'
with sync_playwright() as p:
    b=p.chromium.launch(); bad=[]
    for i in range(16):
        d=datetime.date(2026,12,26)+datetime.timedelta(days=i); x=b.new_context(viewport={'width':390,'height':740},timezone_id='America/New_York'); g=x.new_page(); e=[]; g.on('pageerror',lambda q:e.append(str(q)[:200]))
        g.clock.install(time=datetime.datetime(d.year,d.month,d.day,17,tzinfo=datetime.timezone.utc)); g.goto(U); g.evaluate("localStorage.setItem('gus-town',JSON.stringify({own:{},hearts:{},bag:{bun:1},gift:1,first:1,seen:1}));localStorage.setItem('gus-cross-coins',5)"); g.reload(); g.wait_for_timeout(900)
        g.evaluate("window.__stopCity=1"); 
        # play the errand through the to-do rows and the talking box, stepping the game's own clock
        step="(n)=>{for(let i=0;i<n&&!CITY.G.talk&&!CITY.G.busy;i++)CITY.update(1/30)}"
        for k in range(40):
            if g.evaluate("CITY.day.nw")==3: break
            if not g.locator('#wSheet').is_hidden(): g.click('#wList .go')
            if g.locator('#wTalk').is_visible():
                g.locator('#wActs button').last.click(); g.wait_for_timeout(60); continue
            if g.evaluate("!!CITY.G.room"):
                if d==datetime.date(2027,1,2): g.evaluate("CITY.T.bag.bun=1")
                g.evaluate("CITY.outside()"); g.wait_for_timeout(1000); continue
            st=g.evaluate("(()=>{const N=CITY.NW;return {s:CITY.day.nw,sit:N.sit||0,shake:N.shake||0,fish:N.fish||0,n:CITY.day.nwn}})()")
            if st['s']==1 and st['sit']: g.evaluate("(x)=>{CITY.sitAt(x)}",st['sit'][-1]); g.evaluate(step,1); g.clock.run_for(5200); continue
            if st['s']==1 and st['shake']: g.evaluate("CITY.shakeNext()"); g.wait_for_timeout(30); continue
            if st['s']==1 and st['fish']: g.evaluate("()=>{const G=CITY.G;if(G.fish){G.t=G.fish.bite+.2;CITY.tapped(200,300)}else CITY.fish()}"); g.wait_for_timeout(30); continue
            g.click('#wLights'); g.locator('#wList li').first.locator('button').click(); g.evaluate(step,900); g.wait_for_timeout(1100 if st['s'] else 60)
        ok=g.evaluate("CITY.day.nw")==3; print(d,'done' if ok else 'STUCK',g.evaluate("+localStorage.getItem('gus-cross-coins')"),e); 
        if not ok or e: bad.append(str(d))
        x.close()
    print('problems',bad)

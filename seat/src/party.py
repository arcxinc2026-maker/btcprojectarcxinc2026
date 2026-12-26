from playwright.sync_api import sync_playwright
import time
B='http://localhost:8200'; D='/tmp/ls/p'
AUTO="""(react,early)=>{window.__r=[];let done=0;setInterval(()=>{const G=LSG.G;if(!G.room||!G.rd)return;const m=G.m[G.room.you];if(!m||m.gone||G.phase!=='grab'||m.sat!==undefined||G.mine)return;const el=performance.now()/1000-G.stopAt;if(el<react||performance.now()/1000<G.lock)return;const f=G.rd.open.filter(i=>G.sat[i]===undefined).map(i=>[SEAT.dist([m.x,m.y],SEAT.spot(i)),i]).sort((a,b)=>a[0]-b[0])[0];if(!f)return;const v=LSG.view(),s=SEAT.spot(f[1]);document.getElementById('lCv').dispatchEvent(new PointerEvent('pointerdown',{clientX:s[0]*v.Z+v.ox,clientY:(s[1]-20)*v.Z+v.oy,bubbles:true}));window.__r.push([G.rd.n,f[1]])},16)}"""
LAG="""ms=>{const W=window.WebSocket;window.WebSocket=class extends W{send(d){setTimeout(()=>{try{super.send(d)}catch(e){}},ms)}set onmessage(f){super.onmessage=e=>setTimeout(()=>f(e),ms)}}}"""
with sync_playwright() as p:
    b=p.chromium.launch(); e=[]
    def phone(name,path,lag=0):
        x=b.new_context(viewport={'width':390,'height':740},has_touch=True,is_mobile=True); g=x.new_page(); 
        if lag: x.add_init_script("("+LAG+")("+str(lag)+")")
        g.on('pageerror',lambda q:e.append(name+': '+str(q)[:200])); g.goto(B+path); g.wait_for_timeout(1000); g.nm=name; return g
    a=phone('Kelly','/seat'); a.screenshot(path=D+'1.png'); a.locator('#lFr').tap(); a.fill('#lName','Kelly'); a.screenshot(path=D+'2.png'); a.locator('#lMk').tap(); a.wait_for_selector('.code'); code=a.locator('.code').inner_text(); L=[a]
    for n,l in (('Joy',0),('Slow',250)): g=phone(n,'/seat?r='+code,l); g.fill('#lName',n); g.locator('#lJoin').tap(); g.wait_for_selector('.code'); L.append(g)
    a.wait_for_timeout(500); a.screenshot(path=D+'3.png'); print('room',code,a.evaluate("LSG.G.room.players.map(q=>q.name)"))
    tot={n:[] for n in('Kelly','Joy','Slow')}
    for g in L: g.evaluate("("+AUTO+")(0.45)")
    for game in range(1):
        (a.locator('#lSt') if game==0 else a.locator('#lAgain')).tap(); a.wait_for_function("LSG.G.phase==='music'",timeout=15000)
        if game==0: a.wait_for_timeout(700); print('same car',[g.evaluate("[LSG.G.rd.n,LSG.G.rd.open.join('')]") for g in L]); a.wait_for_function("LSG.G.phase==='out'",timeout=30000); a.wait_for_timeout(500); print('same result',[g.evaluate("JSON.stringify([LSG.G.sat,LSG.G.out])") for g in L])
        a.wait_for_function("!!LSG.G.final",timeout=120000); a.wait_for_timeout(1700); rk=a.evaluate("LSG.G.final.rank.map(q=>q.name)"); [tot[n].append(rk.index(n)+1) for n in tot]
        if game==0: print('all agree on final',len({g.evaluate("JSON.stringify(LSG.G.final.rank)") for g in L})==1)
    print('places at equal reaction time',tot); a.screenshot(path=D+'4.png')
    # the friend who started leaves: someone else can go again
    a.context.close(); L[1].wait_for_timeout(800); print('new host can start',L[1].locator('#lAgain').count() or L[1].evaluate("LSG.G.room.host===LSG.G.room.you"))
    # strangers: two quick players land in the same car, a third while it is running gets a new one
    q1=phone('q1','/seat'); q1.locator('#lPlay').tap(); q1.wait_for_timeout(1500); q2=phone('q2','/seat#go'); q2.wait_for_timeout(700); print('strangers share',q1.evaluate("LSG.G.room.code")==q2.evaluate("LSG.G.room.code"),q1.evaluate("LSG.G.room.players.filter(q=>!q.ai).length")); q1.screenshot(path=D+'5.png')
    q1.wait_for_function("LSG.G.phase==='music'",timeout=15000); q3=phone('q3','/seat#go'); q3.wait_for_timeout(800); print('late one gets own car',q3.evaluate("LSG.G.room.code")!=q1.evaluate("LSG.G.room.code"))
    q1.wait_for_function("LSG.G.myPlace>0&&LSG.G.phase==='music'",timeout=60000); q1.wait_for_timeout(1500); q1.screenshot(path=D+'6.png'); print('scare enabled',q1.locator('#lSc').is_enabled()); d0=q2.evaluate("LSG.G.dip"); q1.locator('#lSc').tap(); q2.wait_for_timeout(300); print('flicker reaches others',q2.evaluate("LSG.G.dip")!=d0 or 'refused (too close to another)'); q1.locator('#lNew').tap(); q1.wait_for_timeout(1200); print('new game',q1.evaluate("LSG.G.phase"))
    # no live connections allowed on this network: bots straight away
    x=b.new_context(viewport={'width':390,'height':740},has_touch=True,is_mobile=True); x.add_init_script("window.WebSocket=class{constructor(){setTimeout(()=>this.onclose&&this.onclose(),50)}close(){}send(){}}"); z=x.new_page(); z.goto(B+'/seat#go'); z.wait_for_timeout(2500); print('blocked network',z.evaluate("[LSG.G.mode,LSG.G.phase]"))
    print('errors',e); b.close()
from PIL import Image
o=Image.new('RGB',(390*6,740)); [o.paste(Image.open(f'{D}{i+1}.png').convert('RGB'),(390*i,0)) for i in range(6)]; o.save('/tmp/ls/party.png')

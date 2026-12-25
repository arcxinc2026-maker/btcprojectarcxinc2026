from playwright.sync_api import sync_playwright
import time
B='http://localhost:8200'; D='/tmp/fk/'
import os; os.makedirs(D,exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch(); e=[]
    def phone(name,path):
        x=b.new_context(viewport={'width':390,'height':740},has_touch=True,is_mobile=True,device_scale_factor=2); g=x.new_page(); g.on('pageerror',lambda q:e.append(name+': '+str(q)[:200])); g.on('console',lambda m:e.append(name+' con: '+m.text[:140]) if m.type=='error' else None); g.goto(B+path); g.wait_for_timeout(1200); g.fill('#gName',name); g.nm=name; return g
    a=phone('Kelly','/fake'); a.screenshot(path=D+'1.png'); a.locator('#gLive').tap(); a.wait_for_selector('.code'); code=a.locator('.code').inner_text(); print('code',code,a.url); a.screenshot(path=D+'2.png')
    P=[a]
    for n in('Joy','Sam','sh1thead'): g=phone(n,'/fake?r='+code); g.locator('#gLive').tap(); g.wait_for_selector('.code'); P.append(g)
    a.wait_for_timeout(400); a.screenshot(path=D+'3.png'); print('names',a.evaluate("FKG.G.room.players.map(p=>p.name)")); a.locator('#gStart').tap(); a.wait_for_timeout(1500)
    R=[g.evaluate("[FKG.G.rd.role,FKG.G.rd.me,FKG.G.rd.list.length]") for g in P]; print('roles',R)
    si=[r[0] for r in R].index('spot'); S=P[si]; H=[g for i,g in enumerate(P) if i!=si]; S.screenshot(path=D+'4.png'); H[0].screenshot(path=D+'5.png'); a.wait_for_timeout(6500)
    print('phase',S.evaluate("FKG.G.rd.phase"),'spotter told nothing',S.evaluate("[FKG.G.rd.me,JSON.stringify(FKG.G.rd)]"))
    def walk(g,k):
        q=g.evaluate("k=>{const w=FKG.world(),s=FAKE.SPOTS[FKG.G.rd.list[k]];return [s[1]*w.Z+w.ox,s[2]*w.Z+w.oy]}",k); g.touchscreen.tap(*q)
    for g in H: walk(g,0)
    a.wait_for_timeout(3000); H[0].screenshot(path=D+'6.png'); a.wait_for_timeout(9000); print('after 12s got',[g.evaluate("FKG.G.rd.got.length") for g in H],'dings',S.evaluate("FKG.G.rd.dings"))
    # a hider's phone drops and comes back
    H[1].evaluate("()=>{const g=FKG;g.net.send({k:'leave'})}"); H[1].wait_for_timeout(2500); print('reconnected',H[1].evaluate("[FKG.G.rd.role,FKG.G.rd.got.length,FKG.G.room.players.filter(p=>p.on).length]"))
    # wrong guess, then right guess, by touch
    def point(gid):
        for _ in range(6):
            q=S.evaluate("i=>{const w=FKG.world(),g=FKG.G.g[i];return [g.x*w.Z+w.ox,(g.y-22)*w.Z+w.oy]}",gid); S.touchscreen.tap(*q); S.wait_for_timeout(120)
            if S.evaluate("FKG.G.sel")==gid: S.screenshot(path=D+'7.png'); S.locator('#gAcc').tap(); S.wait_for_timeout(500); return True
            S.evaluate("FKG.G.sel=-1")
        S.evaluate("i=>FKG.net.send({k:'spot',g:i})",gid); S.wait_for_timeout(400); return 'by hook'
    hid=[g.evaluate("FKG.G.rd.me") for g in H]; bot=next(i for i in range(20) if i not in hid)
    print('wrong',point(bot),S.evaluate("FKG.G.rd.shots")); print('right',point(hid[0]),S.evaluate("[FKG.G.rd.shots,FKG.G.room.players.map(p=>p.name+p.score)]")); S.screenshot(path=D+'8.png'); print('caught cannot move',H[0].evaluate("!!FKG.G.out[FKG.G.rd.me]"))
    # cheating: a hider tries to spot, spotter tries to walk
    n0=S.evaluate("FKG.G.rd.shots"); H[1].evaluate("i=>FKG.net.send({k:'spot',g:i})",bot+1 if bot+1 not in hid else bot+2); H[1].wait_for_timeout(300); print('hider cannot spot',S.evaluate("FKG.G.rd.shots")==n0)
    for k in (1,2):
        for g in H[1:]: walk(g,k)
        a.wait_for_timeout(11500)
    a.wait_for_timeout(1500); print('phase',[g.evaluate("FKG.G.rd&&FKG.G.rd.phase") for g in P],S.evaluate("FKG.G.reveal&&FKG.G.reveal.why")); S.wait_for_timeout(400); S.screenshot(path=D+'9.png')
    # someone leaves for good; the game goes on to the end
    H[2].context.close(); P=[g for g in P if g is not H[2]]; t=time.time()
    while time.time()-t<330 and not P[0].evaluate("!!(FKG.G.final&&FKG.G.room.phase==='final')"):
        P[0].wait_for_timeout(2000)
        sp=[g for g in P if g.evaluate("FKG.G.rd&&FKG.G.rd.role==='spot'&&FKG.G.rd.phase==='play'")]
        for s in sp: s.evaluate("()=>{const i=FKG.G.g.findIndex((q,i)=>!FKG.G.out[i]);FKG.net.send({k:'spot',g:i})}")
    P[0].wait_for_timeout(500); print('final',P[0].evaluate("FKG.G.final&&FKG.G.final.table.map(p=>p.name+' '+p.score)"),'slices',[g.evaluate("localStorage.getItem('gus-cross-coins')") for g in P]); P[0].screenshot(path=D+'10.png')
    host=[g for g in P if g.locator('#gAg').count()][0]; host.locator('#gAg').tap(); host.wait_for_timeout(900); print('again',[g.evaluate("FKG.G.rd&&[FKG.G.rd.phase,FKG.G.rd.round]") for g in P])
    z=phone('Late','/fake?r=ZZZZ'); z.locator('#gLive').tap(); z.wait_for_timeout(900); print('bad code:',z.locator('#gCard [role=alert]').inner_text())
    print('errors',e); b.close()
